"""Queue and append-only local annotation exports for the click-driven annotator."""
from __future__ import annotations

import json
import threading
import uuid
from datetime import date, datetime, timezone
from pathlib import Path
from typing import Any

REASONS = {
    "simple_mention": "Simple mention",
    "recently_shown": "Déjà montré",
    "too_close": "Trop proche",
    "out_of_context": "Hors contexte",
    "weak_trigger": "Accroche trop faible",
    "ambiguity": "Ambigu",
}


class AnnotationQueue:
    """Small JSON state store; every UI mutation is persisted before returning."""

    def __init__(self, root: Path):
        self.root = root
        self.root.mkdir(parents=True, exist_ok=True)
        self.state_path = root / "queue-state.json"
        self.events_path = root / "events.jsonl"
        self.results_path = root / "annotations.jsonl"
        self.review_path = root / "to-review.jsonl"
        self._lock = threading.RLock()
        self.state = self._load()

    def _load(self) -> dict[str, Any]:
        if not self.state_path.exists():
            return {"items": [], "active_scope": "user"}
        try:
            state = json.loads(self.state_path.read_text(encoding="utf-8"))
            if isinstance(state.get("items"), list):
                return state
        except (OSError, json.JSONDecodeError):
            pass
        return {"items": [], "active_scope": "user"}

    def _persist(self) -> None:
        tmp = self.state_path.with_suffix(".tmp")
        tmp.write_text(json.dumps(self.state, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        tmp.replace(self.state_path)

    def _event(self, item: dict[str, Any], action: str, payload: dict[str, Any]) -> None:
        record = {"at": datetime.now(timezone.utc).isoformat(), "text_id": item["id"],
                  "scope": item["scope"], "event": action, **payload}
        with self.events_path.open("a", encoding="utf-8") as stream:
            stream.write(json.dumps(record, ensure_ascii=False) + "\n")

    @staticmethod
    def split_texts(text: str) -> list[str]:
        import re

        return [part.strip() for part in re.split(r"\n\s*\n+", text) if part.strip()]

    def add_texts(self, text: str, scope: str = "user", source: str = "paste", license_name: str = "à documenter") -> int:
        parts = self.split_texts(text)
        if not parts:
            raise ValueError("Aucun texte trouvé. Séparez les passages par une ligne vide.")
        if len(parts) > 5000:
            raise ValueError("Maximum 5 000 textes par import.")
        with self._lock:
            if scope == "demo":
                known = {" ".join(item["text"].casefold().split()) for item in self.state["items"]
                         if item.get("scope") == "demo"}
                fresh = []
                for part in parts:
                    key = " ".join(part.casefold().split())
                    if key not in known:
                        fresh.append(part)
                        known.add(key)
                parts = fresh
                if not parts:
                    return 0
            for part in parts:
                self.state["items"].append({
                    "id": uuid.uuid4().hex, "text": part, "scope": scope, "source": source,
                    "license": license_name.strip() or "à documenter", "status": "pending", "selections": {}, "history": [],
                    "created_at": datetime.now(timezone.utc).isoformat(),
                })
            self.state["active_scope"] = scope
            self._persist()
        return len(parts)

    def current(self) -> dict[str, Any] | None:
        with self._lock:
            scope = self.state.get("active_scope", "user")
            return next((item for item in self.state["items"] if item["scope"] == scope and item["status"] == "pending"), None)

    def progress(self) -> dict[str, int]:
        with self._lock:
            scope = self.state.get("active_scope", "user")
            items = [i for i in self.state["items"] if i["scope"] == scope]
            return {"total": len(items), "done": sum(i["status"] == "done" for i in items),
                    "pending": sum(i["status"] == "pending" for i in items),
                    "difficult": sum(i["status"] == "difficult" for i in items),
                    "skipped": sum(i["status"] == "skipped" for i in items)}

    def click(self, text_id: str, candidate: dict[str, Any], placed: bool, reason: str = "unspecified") -> dict[str, Any]:
        with self._lock:
            item = self._find(text_id)
            if item["status"] != "pending":
                raise ValueError("Ce texte n’est plus dans la file active.")
            candidate_id = str(candidate.get("card_id", ""))
            if not candidate_id:
                raise ValueError("Fiche candidate sans identifiant.")
            previous = item["selections"].get(candidate_id)
            item["history"].append({"candidate_id": candidate_id, "previous": previous})
            item["selections"][candidate_id] = {
                "candidate": candidate, "placed": bool(placed),
                "kind": "added" if placed and not candidate.get("engine_placed") else "engine",
                "reason": reason if not placed and reason in REASONS else "unspecified",
            }
            self._event(item, "click", {"candidate_id": candidate_id, "placed": bool(placed),
                                         "reason": item["selections"][candidate_id]["reason"]})
            self._persist()
            return item["selections"][candidate_id]

    def undo(self, text_id: str) -> None:
        with self._lock:
            item = self._find(text_id)
            if not item["history"]:
                return
            entry = item["history"].pop()
            if entry["previous"] is None:
                item["selections"].pop(entry["candidate_id"], None)
            else:
                item["selections"][entry["candidate_id"]] = entry["previous"]
            self._event(item, "undo", {"candidate_id": entry["candidate_id"]})
            self._persist()

    def finish(self, text_id: str, action: str, elapsed_ms: int, engine_candidates: list[dict[str, Any]]) -> dict[str, Any]:
        if action not in {"all_good", "corrected", "skip", "difficult"}:
            raise ValueError("Action de fin inconnue.")
        with self._lock:
            item = self._find(text_id)
            if item["status"] != "pending":
                raise ValueError("Absence de clic ne valide jamais un texte : bouton de validation requis.")
            if action in {"skip", "difficult"}:
                item["status"] = "skipped" if action == "skip" else "difficult"
                self._event(item, action, {"elapsed_ms": max(0, int(elapsed_ms))})
                if action == "difficult":
                    self._append(self.review_path, self._base_record(item, [], action, elapsed_ms))
                self._persist()
                return {"saved": False, "status": item["status"]}

            selected: dict[str, dict[str, Any]] = {}
            for candidate in engine_candidates:
                candidate_id = candidate["card_id"]
                choice = item["selections"].get(candidate_id)
                if action == "corrected" and choice:
                    selected[candidate_id] = choice
                elif candidate.get("engine_placed"):
                    # Both explicit validation buttons confirm unchanged green engine placements.
                    selected[candidate_id] = {"candidate": candidate, "placed": True, "kind": "engine", "reason": "unspecified"}
                else:
                    selected[candidate_id] = {"candidate": candidate, "placed": False, "kind": "unselected", "reason": "unspecified"}
            for candidate_id, choice in item["selections"].items():
                selected[candidate_id] = choice
            decisions = []
            for candidate_id, choice in selected.items():
                candidate = choice["candidate"]
                decision = ("added" if choice.get("kind") == "added" and choice["placed"] else
                            "placed" if choice["placed"] else
                            "not_selected" if choice.get("kind") == "unselected" else "refused")
                decisions.append({"candidate_id": candidate_id, "title": candidate.get("title", ""),
                                  "triggers": candidate.get("triggers", []),
                                  "engine_placed": bool(candidate.get("engine_placed")),
                                  "decision": decision, "reason": choice.get("reason", "unspecified"),
                                  "start": candidate.get("start"), "end": candidate.get("end"),
                                  "score": candidate.get("score")})
            record = self._base_record(item, decisions, action, elapsed_ms)
            self._append(self._result_path(item), record)
            item["status"] = "done"
            item["completed_at"] = record["completed_at"]
            item["elapsed_ms"] = record["elapsed_ms"]
            self._event(item, action, {"elapsed_ms": record["elapsed_ms"], "decision_count": len(decisions)})
            self._persist()
            return {"saved": True, "status": "done", "decisions": decisions}

    def review_items(self) -> list[dict[str, Any]]:
        with self._lock:
            return [{"id": i["id"], "text": i["text"]} for i in self.state["items"] if i["status"] == "difficult"]

    def requeue(self, text_id: str) -> None:
        with self._lock:
            item = self._find(text_id)
            if item["status"] != "difficult":
                raise ValueError("Ce texte n’est pas dans À revoir.")
            item["status"] = "pending"
            item["history"] = []
            item["selections"] = {}
            self.state["active_scope"] = item["scope"]
            self._persist()

    def stats(self) -> dict[str, Any]:
        today = date.today().isoformat()
        records = []
        if self.results_path.exists():
            for line in self.results_path.read_text(encoding="utf-8").splitlines():
                try:
                    row = json.loads(line)
                    if row.get("date") == today and row.get("scope") == "user":
                        records.append(row)
                except json.JSONDecodeError:
                    continue
        total = len(records)
        avg = sum(row.get("elapsed_ms", 0) for row in records) / total if total else 0
        annotation_counts = {}
        for scope in ("user", "demo"):
            result_path = self.results_path if scope == "user" else self.root / "demo.jsonl"
            if result_path.exists():
                entries = [json.loads(line) for line in result_path.read_text(encoding="utf-8").splitlines()
                           if line.strip()]
                annotation_counts[scope] = sum(1 for row in entries
                                               if scope == "demo" or row.get("statut") == "valide")
            else:
                annotation_counts[scope] = 0
        backlog_path = self.root.parent / "backlog" / "manque_catalogue.jsonl"
        annotation_counts["backlog"] = (sum(1 for line in backlog_path.read_text(encoding="utf-8").splitlines()
                                             if line.strip()) if backlog_path.exists() else 0)
        return {"done_today": total, "average_seconds": round(avg / 1000, 1),
                "goal": 150, "progress_percent": min(100, round(total * 100 / 150)),
                "annotation_counts": annotation_counts, "queue": self.progress()}

    def gold_status(self) -> dict[str, Any]:
        first = self.root / "gold-pass-1.jsonl"
        completed = []
        if first.exists():
            completed = [json.loads(line) for line in first.read_text(encoding="utf-8").splitlines() if line.strip()]
        return {"pass1_count": len(completed), "target": 200}

    def gold_repeat(self) -> int:
        """Enqueue gold pass two only after all 200 first-pass texts are at least three days old."""
        first = self.root / "gold-pass-1.jsonl"
        second = self.root / "gold-pass-2.jsonl"
        if second.exists() or any(item["scope"] == "gold-pass-2" for item in self.state["items"]):
            raise ValueError("La seconde passe gold a déjà été lancée.")
        if not first.exists():
            raise ValueError("Aucune première passe gold n’est disponible.")
        rows = [json.loads(line) for line in first.read_text(encoding="utf-8").splitlines() if line.strip()]
        if len(rows) != 200:
            raise ValueError(f"Première passe : {len(rows)}/200 textes. Les 200 sont requis.")
        cutoff = datetime.now(timezone.utc).timestamp() - 3 * 86400
        if any(datetime.fromisoformat(row["completed_at"]).timestamp() > cutoff for row in rows):
            raise ValueError("Attendez au moins trois jours après la première passe avant la ré-annotation gold.")
        texts = "\n\n".join(row["text"] for row in rows)
        n = self.add_texts(texts, scope="gold-pass-2", source="gold")
        with self._lock:
            pending = [item for item in self.state["items"] if item["scope"] == "gold-pass-2" and item["status"] == "pending"]
            for item, row in zip(pending[-n:], rows, strict=True):
                item["gold_key"] = row.get("gold_key", row["text_id"])
                item["license"] = row.get("source", {}).get("license", "à documenter")
            self._persist()
        return n

    def gold_consistency(self) -> dict[str, Any]:
        first_path, second_path = self.root / "gold-pass-1.jsonl", self.root / "gold-pass-2.jsonl"
        if not first_path.exists() or not second_path.exists():
            raise ValueError("Les deux passes gold doivent être terminées.")
        first = {row.get("gold_key", row["text_id"]): row for row in map(json.loads, first_path.read_text(encoding="utf-8").splitlines()) if row}
        second = {row.get("gold_key", row["text_id"]): row for row in map(json.loads, second_path.read_text(encoding="utf-8").splitlines()) if row}
        shared = set(first) & set(second)
        if len(shared) != 200:
            raise ValueError(f"Passes gold correspondantes : {len(shared)}/200.")
        disagreements = 0
        for key in shared:
            labels1 = {(d["candidate_id"], d["decision"], d["reason"]) for d in first[key]["decisions"]}
            labels2 = {(d["candidate_id"], d["decision"], d["reason"]) for d in second[key]["decisions"]}
            disagreements += labels1 != labels2
        result = {"texts": len(shared), "disagreements": disagreements,
                  "disagreement_rate_percent": round(100 * disagreements / len(shared), 1),
                  "gold_excluded_from_training": True}
        (self.root / "gold-consistency.json").write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
        return result

    def _result_path(self, item: dict[str, Any]) -> Path:
        if item["scope"] == "user":
            return self.results_path
        if item["scope"] in {"gold-pass-1", "gold-pass-2"}:
            return self.root / f"{item['scope']}.jsonl"
        return self.root / f"{item['scope']}.jsonl"

    def _base_record(self, item: dict[str, Any], decisions: list[dict[str, Any]], action: str, elapsed_ms: int) -> dict[str, Any]:
        now = datetime.now(timezone.utc).isoformat()
        source_kind = "gold" if item["scope"].startswith("gold-") else item.get("source", "paste")
        reason_code = next((d["reason"] for d in decisions if d["decision"] == "refused" and d["reason"] in REASONS), "placed")
        source = {"kind": source_kind, "license": item.get("license", "à documenter")}
        return {"schema_version": "1.0", "text_id": item["id"], "gold_key": item.get("gold_key", item["id"]), "text": item["text"],
                "scope": item["scope"], "statut": "valide", "decision": {"action": action}, "placements": decisions,
                "context_mode": "auto", "date": date.today().isoformat(), "completed_at": now,
                "elapsed_ms": max(0, int(elapsed_ms)), "candidates": decisions,
                "reason_code": reason_code, "reason": "Décision issue des placements candidat par candidat.",
                "annotator": "local", "source": source}

    def _append(self, path: Path, record: dict[str, Any]) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("a", encoding="utf-8") as stream:
            stream.write(json.dumps(record, ensure_ascii=False) + "\n")

    def _find(self, text_id: str) -> dict[str, Any]:
        for item in self.state["items"]:
            if item["id"] == text_id:
                return item
        raise ValueError("Texte introuvable dans la file.")
