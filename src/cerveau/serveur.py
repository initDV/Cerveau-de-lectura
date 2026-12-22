"""Serveur web local de test E5, strictement lié à la boucle locale IPv4."""
from __future__ import annotations

import json
import os
import re
import tempfile
import threading
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any
from uuid import uuid4

from cerveau.atlas_index import (
    IndexStatus,
    _atlas_content_sha256,
    _matches,
    _read_index,
    load_or_rebuild_index,
    sha256_file,
)

VERDICTS = {
    "top1_correct",
    "correct_in_top3",
    "no_correct_but_exists",
    "no_card_exists",
}
MAX_BODY_BYTES = 2_000_000
MAX_PHRASES = 300
# Signal d'inspection seulement : ce seuil n'entraîne aucune décision automatique.
NEAR_TOP1_UNCERTAIN_THRESHOLD = 10


class LocalTestService:
    def __init__(
        self,
        atlas_path: Path,
        index_path: Path,
        feedback_path: Path,
        encoder=None,
        export_path: Path | None = None,
    ):
        self.atlas_path = atlas_path.expanduser()
        self.index_path = index_path.expanduser()
        self.feedback_path = feedback_path.expanduser()
        self.export_path = (export_path or (
            Path.home() / ".local/share/cerveau/exports" / "phrases-dev-export.jsonl"
        )).expanduser()
        repository = Path(__file__).resolve().parents[2]
        if self.export_path.resolve().is_relative_to(repository):
            raise ValueError("L’export JSONL complet doit rester hors du dépôt Git.")
        self.encoder = encoder
        self.model_error: str | None = None
        self.session_id = uuid4().hex
        self.results: dict[int, dict[str, Any]] = {}
        self.lock = threading.Lock()
        if self.encoder is None:
            try:
                from cerveau.e5_onnx import E5OnnxEncoder

                self.encoder = E5OnnxEncoder()
            except (OSError, RuntimeError, ValueError) as error:
                self.model_error = str(error)

    def status(self) -> dict[str, Any]:
        try:
            atlas_sha = _atlas_content_sha256(self.atlas_path.resolve())
            from cerveau.candidats.atlas import load_atlas_cards

            load_atlas_cards(self.atlas_path)
            atlas_error = None
        except (OSError, ValueError) as error:
            atlas_sha = None
            atlas_error = str(error)
        index = _read_index(self.index_path)
        if not self.index_path.is_file():
            index_state, index_message = "absent", "Index absent; une reconstruction sera tentée à l'analyse."
        elif atlas_sha is None:
            index_state, index_message = "périmé", atlas_error or "Atlas indisponible."
        elif self.encoder is None:
            index_state = "périmé"
            index_message = "Poids E5 non chargés; validité de l'index impossible à vérifier. " + (self.model_error or "")
        elif _matches(index, atlas_sha, self.encoder):
            index_state, index_message = "valide", "Atlas, poids et tokenizer correspondent à l'index."
        else:
            index_state, index_message = "périmé", "L'empreinte Atlas, les poids ou le tokenizer ne correspondent pas."
        return {
            "atlas_sha256": atlas_sha,
            "atlas_message": atlas_error or "Atlas détecté.",
            "index_state": index_state,
            "index_message": index_message,
            "weights_loaded": self.encoder is not None,
            "weights_message": "Poids E5 chargés et SHA vérifié." if self.encoder else self.model_error,
            "index_path": str(self.index_path),
            "session_id": self.session_id,
        }

    def analyze(self, text: str, *, remember: bool = True) -> list[dict[str, Any]]:
        lines = text.splitlines()
        if len(lines) > MAX_PHRASES:
            raise ValueError(f"Limite: {MAX_PHRASES} phrases par analyse.")
        output = []
        group: str | None = None
        for line_number, line in enumerate(lines, start=1):
            phrase = line.strip()
            if not phrase:
                continue
            if phrase.startswith("#"):
                heading = phrase[1:].strip()
                # Format courant : « # A - intitulé »; autres commentaires restent ignorés.
                match = re.match(r"^([A-D])(?:\s|$)", heading, re.IGNORECASE)
                if match:
                    group = match.group(1).upper()
                continue
            if self.encoder is None:
                state = IndexStatus.VERIFY
                top3 = []
                atlas_sha = self.status()["atlas_sha256"]
                top1_top2_gap = None
                near_top1_count = 0
                reason = "Poids E5 manquants ou refusés; abstention, aucune prédiction produite. " + (self.model_error or "")
            else:
                result = load_or_rebuild_index(
                    self.atlas_path, self.index_path, encoder=self.encoder, query=phrase
                )
                state, atlas_sha, top3 = result.status, result.atlas_sha256, list(result.top3)
                top1_top2_gap = result.top1_top2_gap
                near_top1_count = result.near_top1_count
                reason = (
                    result.reason
                    if state is IndexStatus.VERIFY
                    else "E5 propose des fiches; aucune preuve de règle NON/BACKLOG n'est fournie."
                )
            uncertain = near_top1_count >= NEAR_TOP1_UNCERTAIN_THRESHOLD
            item = {
                "line": line_number,
                "group": group,
                "text": phrase,
                "top3": top3,
                "decision": "à vérifier",
                "reason": reason,
                "atlas_sha256": atlas_sha,
                "index_sha256": sha256_file(self.index_path) if self.index_path.is_file() else None,
                "index_state": state.value,
                "top1_top2_gap": top1_top2_gap,
                "near_top1_count": near_top1_count,
                "ranking_uncertain": uncertain,
                "ranking_uncertain_threshold": NEAR_TOP1_UNCERTAIN_THRESHOLD,
                "model_sha256": getattr(self.encoder, "model_sha256", None),
                "tokenizer_sha256": getattr(self.encoder, "tokenizer_sha256", None),
                "tokenizer_version": getattr(self.encoder, "tokenizer_version", None),
                "verdict": None,
            }
            output.append(item)
        if remember:
            with self.lock:
                self.results = {item["line"]: item for item in output}
        return output

    def second_opinion(self, requests: list[dict[str, Any]]) -> list[dict[str, Any]]:
        """Return retrieval evidence; the service never confirms a Lectura choice itself."""
        if not requests or len(requests) > MAX_PHRASES:
            raise ValueError(f"Fournir de 1 à {MAX_PHRASES} phrases.")
        phrases = []
        for item in requests:
            phrase = item.get("phrase")
            selected = item.get("selected_card_id")
            if not isinstance(phrase, str) or not phrase.strip() or "\n" in phrase or "\r" in phrase:
                raise ValueError("Chaque phrase doit être une chaîne non vide sur une seule ligne.")
            if selected is not None and (not isinstance(selected, str) or not selected.strip()):
                raise ValueError("selected_card_id doit être une chaîne non vide.")
            phrases.append(phrase.strip())
        ranked = self.analyze("\n".join(phrases), remember=False)
        output = []
        for request, result in zip(requests, ranked, strict=True):
            selected_id = request.get("selected_card_id")
            candidates = result["top3"]
            found = next((row for row in candidates if row["id"] == selected_id), None) if selected_id else None
            output.append({
                "phrase": result["text"],
                "selected_card_id": selected_id,
                "top3": candidates,
                "near_top1_count": result["near_top1_count"],
                "ranking_uncertain": result["ranking_uncertain"],
                "second_opinion": {
                    "status": "à vérifier",
                    "selected_in_top3": found is not None if selected_id else None,
                    "selected_rank": candidates.index(found) + 1 if found else None,
                    "reason": (
                        "Le Cerveau fournit un second avis de récupération, pas une confirmation humaine. "
                        "La fiche et son adéquation au contexte doivent être vérifiées."
                    ),
                },
            })
        return output

    def record_verdict(self, line_number: int, verdict: str) -> dict[str, Any]:
        if verdict not in VERDICTS:
            raise ValueError("Verdict inconnu")
        with self.lock:
            item = self.results.get(line_number)
        if item is None:
            raise ValueError("Phrase inconnue; relancer l'analyse")
        self.feedback_path.parent.mkdir(parents=True, exist_ok=True)
        with self.lock:
            self.results[line_number]["verdict"] = verdict
        record = {
            "timestamp_utc": datetime.now(timezone.utc).isoformat(),
            "session_id": self.session_id,
            "line": line_number,
            "verdict": verdict,
            "top3_ids": [candidate["id"] for candidate in item["top3"]],
        }
        with self.feedback_path.open("a", encoding="utf-8") as stream:
            stream.write(json.dumps(record, ensure_ascii=False) + "\n")
        return record

    def export_jsonl(self) -> dict[str, Any]:
        """Persist the full local development set; this file must stay outside Git."""
        with self.lock:
            rows = [dict(item) for _, item in sorted(self.results.items())]
        self.export_path.parent.mkdir(parents=True, exist_ok=True)
        fd, temporary = tempfile.mkstemp(prefix=f".{self.export_path.name}.", dir=self.export_path.parent)
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as stream:
                for row in rows:
                    stream.write(json.dumps(row, ensure_ascii=False, allow_nan=False) + "\n")
                stream.flush()
                os.fsync(stream.fileno())
            os.replace(temporary, self.export_path)
        finally:
            if os.path.exists(temporary):
                os.unlink(temporary)
        return {"path": str(self.export_path.resolve()), "rows": len(rows)}

    def report(self, selected_examples: list[int]) -> dict[str, Any]:
        records = []
        if self.feedback_path.is_file():
            for line in self.feedback_path.read_text(encoding="utf-8").splitlines():
                try:
                    row = json.loads(line)
                except json.JSONDecodeError:
                    continue
                if row.get("verdict") in VERDICTS:
                    records.append(row)
        counts = {verdict: 0 for verdict in sorted(VERDICTS)}
        for row in records:
            counts[row["verdict"]] += 1
        denominator = len(records)
        percentages = {
            verdict: round(count * 100 / denominator, 2) if denominator else 0.0
            for verdict, count in counts.items()
        }
        examples = []
        if selected_examples:
            with self.lock:
                for line_number in selected_examples:
                    item = self.results.get(line_number)
                    if item is None:
                        continue
                    verdict_row = next(
                        (row for row in reversed(records)
                         if row["session_id"] == self.session_id and row["line"] == line_number),
                        None,
                    )
                    examples.append({
                        "line": line_number,
                        "verdict": verdict_row["verdict"] if verdict_row else None,
                        "top3": item["top3"],
                        "decision": item["decision"],
                        "reason": item["reason"],
                    })
        return {
            "report_type": "local_e5_test_redacted",
            "counts": counts,
            "percentages": percentages,
            "total_verdicts": denominator,
            "atlas_sha256": self.status()["atlas_sha256"],
            "examples": examples,
            "contains_source_phrases": False,
        }


PAGE = r'''<!doctype html><html lang="fr"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Test local Cerveau E5</title>
<style>body{font:16px system-ui;max-width:1100px;margin:2rem auto;padding:0 1rem;color:#17212b}textarea{width:100%;min-height:150px}button{margin:.25rem;padding:.5rem}.banner,.card{border:1px solid #ccd5de;border-radius:8px;padding:1rem;margin:1rem 0}.bad{color:#a21d2d}.good{color:#176b42}pre{white-space:pre-wrap}</style>
<h1>Test local Cerveau · E5</h1><section class="banner" id="status">Chargement de l’état…</section>
<label>Fichier texte (.txt), une phrase par ligne <input id="file" type="file" accept="text/plain,.txt"></label><p>Ou coller les phrases ci-dessous :</p><textarea id="text"></textarea><p><button id="analyze">Analyser</button> <button id="exportFull">Exporter JSONL complet (local)</button> <button id="report">Télécharger le rapport expurgé</button></p><div id="exportStatus" role="status"></div><div id="results"></div><a id="download" hidden> Télécharger JSON rapport</a>
<script>
const $=id=>document.getElementById(id);let resultMap=new Map();
async function refresh(){try{const s=await (await fetch('/api/status')).json();$('status').className='banner '+(s.index_state==='valide'?'good':'bad');$('status').textContent=`Atlas ${s.atlas_sha256||'indisponible'} (${s.atlas_message}) · index ${s.index_state}: ${s.index_message} · poids E5 ${s.weights_loaded?'chargés':'non chargés'}: ${s.weights_message||''}`}catch(e){$('status').textContent=e.message}}
$('file').onchange=async e=>{if(e.target.files[0])$('text').value=await e.target.files[0].text()};
$('analyze').onclick=async()=>{const r=await fetch('/api/analyze',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({text:$('text').value})});const d=await r.json();if(!r.ok){alert(d.error);return}const root=$('results');root.replaceChildren();resultMap.clear();for(const item of d.results){resultMap.set(item.line,item);const card=document.createElement('section');card.className='card';const title=document.createElement('h3');title.textContent=`${item.group?`Groupe ${item.group} · `:''}Ligne ${item.line}: ${item.text}`;card.append(title);const list=document.createElement('ol');for(const candidate of item.top3){const li=document.createElement('li');li.textContent=`${candidate.id} — ${candidate.title} · score ${String(candidate.score)}`;list.append(li)}card.append(list);const metrics=document.createElement('p');metrics.textContent=`Écart top-1/top-2 : ${item.top1_top2_gap===null?'n/a':String(item.top1_top2_gap)} · fiches à moins de 0,01 du top-1 (top-1 inclus) : ${item.near_top1_count}`;card.append(metrics);if(item.ranking_uncertain){const flag=document.createElement('p');flag.className='bad';flag.textContent=`Classement incertain : ${item.near_top1_count} fiches à moins de 0,01 (signal exploratoire; seuil d’affichage ${item.ranking_uncertain_threshold}).`;card.append(flag)}const decision=document.createElement('p');decision.textContent=`Décision : ${item.decision} — ${item.reason}`;card.append(decision);for(const [v,label] of [['top1_correct','Top-1 bon'],['correct_in_top3','Bon dans le top-3'],['no_correct_but_exists','Aucune bonne alors qu’une fiche existait'],['no_card_exists','Aucune fiche n’existe']]){const b=document.createElement('button');b.textContent=label;b.onclick=async()=>{const res=await fetch('/api/verdict',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({line:item.line,verdict:v})});const data=await res.json();if(!res.ok)alert(data.error);else b.textContent=label+' ✓'};card.append(b)}const label=document.createElement('label');const check=document.createElement('input');check.type='checkbox';check.dataset.example=String(item.line);label.append(check,document.createTextNode(' Inclure cet exemple expurgé dans l’export'));card.append(label);root.append(card)}await refresh()};
$('exportFull').onclick=async()=>{const r=await fetch('/api/export',{method:'POST',headers:{'Content-Type':'application/json'},body:'{}'});const d=await r.json();$('exportStatus').textContent=r.ok?`JSONL local : ${d.path} · ${d.rows} phrases (verdicts vides si non saisis).`:(d.error||'Export impossible')};$('report').onclick=async()=>{const examples=[...document.querySelectorAll('[data-example]:checked')].map(x=>Number(x.dataset.example));const r=await fetch('/api/report',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({examples})});const report=await r.json();const blob=new Blob([JSON.stringify(report,null,2)+'\n'],{type:'application/json'});const link=$('download');link.href=URL.createObjectURL(blob);link.download='rapport-test-cerveau-expurge.json';link.hidden=false;link.click()};refresh();
</script></html>'''


def make_server(port: int, service: LocalTestService) -> ThreadingHTTPServer:
    class Handler(BaseHTTPRequestHandler):
        server_version = "CerveauLocal/1"

        def _local_request(self) -> bool:
            host = self.headers.get("Host", "").split(":", 1)[0].strip("[]").lower()
            origin = self.headers.get("Origin")
            if host not in {"127.0.0.1", "localhost"}:
                self.send_error(403, "Host local requis")
                return False
            if origin:
                from urllib.parse import urlparse

                if urlparse(origin).hostname not in {"127.0.0.1", "localhost"}:
                    self.send_error(403, "Origine locale requise")
                    return False
            return True

        def _json(self, value: Any, status: int = 200) -> None:
            body = json.dumps(value, ensure_ascii=False).encode("utf-8")
            self.send_response(status)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(body)

        def _body(self) -> dict:
            length = int(self.headers.get("Content-Length", "0"))
            if length < 1 or length > MAX_BODY_BYTES:
                raise ValueError("Corps vide ou supérieur à 2 MB")
            value = json.loads(self.rfile.read(length))
            if not isinstance(value, dict):
                raise TypeError("Objet JSON attendu")
            return value

        def do_GET(self):
            if not self._local_request():
                return
            if self.path == "/":
                body = PAGE.encode("utf-8")
                self.send_response(200)
                self.send_header("Content-Type", "text/html; charset=utf-8")
                self.send_header("Content-Length", str(len(body)))
                self.send_header("Content-Security-Policy", "default-src 'none'; script-src 'unsafe-inline'; style-src 'unsafe-inline'; connect-src 'self'; base-uri 'none'; form-action 'none'")
                self.end_headers()
                self.wfile.write(body)
            elif self.path == "/api/status":
                self._json(service.status())
            else:
                self.send_error(404)

        def do_POST(self):
            if not self._local_request():
                return
            try:
                body = self._body()
                if self.path == "/api/v1/second-opinion":
                    raw = body.get("phrases", body.get("phrase"))
                    if isinstance(raw, str):
                        requests = [{"phrase": raw, "selected_card_id": body.get("selected_card_id")}]
                    elif isinstance(raw, list):
                        requests = [
                            {"phrase": item} if isinstance(item, str) else item
                            for item in raw
                        ]
                        if any(not isinstance(item, dict) for item in requests):
                            raise ValueError("phrases doit contenir des chaînes ou des objets phrase/selected_card_id")
                    else:
                        raise ValueError("Fournir phrase (chaîne) ou phrases (liste).")
                    self._json({"results": service.second_opinion(requests)})
                elif self.path == "/api/analyze":
                    results = service.analyze(body.get("text", ""))
                    self._json({"results": results})
                elif self.path == "/api/verdict":
                    record = service.record_verdict(int(body.get("line", -1)), body.get("verdict", ""))
                    self._json({"saved": True, "record": record})
                elif self.path == "/api/export":
                    self._json(service.export_jsonl())
                elif self.path == "/api/report":
                    examples = body.get("examples", [])
                    if not isinstance(examples, list) or any(not isinstance(item, int) for item in examples):
                        raise ValueError("examples doit être une liste de numéros de ligne")
                    self._json(service.report(examples))
                else:
                    self.send_error(404)
            except (TypeError, ValueError, json.JSONDecodeError) as error:
                self._json({"error": str(error)}, 400)

        def log_message(self, format, *args):
            return

    server = ThreadingHTTPServer(("127.0.0.1", port), Handler)
    server.daemon_threads = True
    return server
