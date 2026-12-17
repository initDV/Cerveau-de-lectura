"""Interface d'annotation locale, autonome et sans dépendance tierce."""

from __future__ import annotations

import argparse
import json
import os
import secrets
from datetime import date, datetime, timedelta, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import ClassVar
from urllib.parse import urlparse

from cerveau.candidats.atlas import load_atlas_cards, suggest

PAGE = r"""<!doctype html><html lang="fr"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Annoter — Cerveau de Lectura</title>
<style>
:root{font:16px system-ui;color:#172033;background:#f4f6fb}body{max-width:1100px;margin:2rem auto;padding:0 1rem}h1{font-size:1.7rem}.grid{display:grid;grid-template-columns:1fr 1fr;gap:1rem}.card{background:white;border:1px solid #d8dfeb;border-radius:12px;padding:1rem;box-shadow:0 3px 12px #1122440b}textarea{width:100%;min-height:12rem;box-sizing:border-box;font:inherit;padding:.7rem;border:1px solid #bcc7d8;border-radius:8px}input,select,button{font:inherit;padding:.55rem;border:1px solid #bbc6d7;border-radius:7px}button{background:#173b70;color:#fff;cursor:pointer;margin:.2rem}button.secondary{background:#fff;color:#173b70}.row{display:flex;gap:.5rem;align-items:center;flex-wrap:wrap}.muted{color:#58677e;font-size:.9rem}.candidate{padding:.55rem;border-bottom:1px solid #e4e9f1}.badge{display:inline-block;background:#e8eef9;padding:.2rem .5rem;border-radius:99px}#status{min-height:1.5rem;color:#17633a}#text{min-height:17rem}.toolbar{position:sticky;top:0;background:#f4f6fb;padding:.5rem 0;z-index:2}@media(max-width:750px){.grid{grid-template-columns:1fr}}
</style>
<body><h1>Cerveau de Lectura — annotation locale</h1><p class="muted">Hors ligne, aucun texte envoyé sur Internet. Importez vos cas JSONL ou collez un passage.</p>
<div class="toolbar row"><button id="prev" class="secondary">← Précédent</button><button id="next" class="secondary">Suivant →</button><span id="progress" class="badge">0 / 0</span><label class="secondary">Importer texte / JSONL <input id="file" type="file" accept=".txt,.jsonl,.json"></label><button id="export">Enregistrer et exporter JSONL</button><button id="reauditStart" class="secondary">Ré-annoter 20 anciens cas (≥3 jours)</button></div><div id="status" role="status"></div>
<details class="card"><summary><b>Rappel des règles d’annotation</b></summary><p><b>Placer</b> si le passage explique réellement le sujet ; <b>s’abstenir</b> pour un mot cité en passant, une occurrence incidente ou un piège lexical. BANAL, table, page, programmation et dynamique seuls ne suffisent pas. Android/triste dépendent du contexte ; CPU-040 dans du HTML ou INFO-019 dans du JavaScript ne sont pas automatiquement pertinents. En cas d’ambiguïté, abstenez-vous avec « ambiguïté » et une note plutôt que deviner.</p><p>Les candidats automatiques viennent des déclencheurs Atlas et de la référence figée. Voyez <a href="/guide">le guide complet illustré, les classes et leurs exemples</a>.</p></details>
<div class="grid"><section class="card"><h2>Passage</h2><textarea id="text" placeholder="Collez un texte à annoter…"></textarea><div class="row"><label>Contexte <select id="mode"><option>auto</option><option>technique</option><option>recit</option></select></label><label>Source <select id="source"><option value="rak_correction">Correction de Rak</option><option value="reviewed_suggestion">Suggestion relue</option><option value="video">Texte vidéo</option><option value="synthetic">Synthétique</option><option value="other">Autre</option></select></label></div></section>
<section class="card"><h2>Candidats et moteur actuel</h2><p id="engine" class="muted">La référence épinglée propose les fiches à partir de l’Atlas.</p><div id="candidates"></div><textarea id="candidateJson" readonly aria-label="Candidats Atlas proposés"></textarea><div class="row"><input id="manualCard" placeholder="ID d’une fiche oubliée (facultatif)"><button id="addCard" class="secondary">Ajouter une fiche oubliée</button></div><p class="muted">Les suggestions apparaissent automatiquement. L’ajout manuel est réservé aux fiches oubliées.</p></section></div>
<section class="card"><h2>Décision humaine</h2><div class="row"><label>Décision <select id="decision"><option value="accept">Accepter</option><option value="reject">Refuser / abstention</option><option value="correct">Corriger la fiche</option></select></label><label>Fiche choisie / corrigée <input id="card" placeholder="ID de fiche Atlas"></label><label>Raison <select id="reason"><option value="placed">Placement pertinent</option><option value="simple_mention">Simple mention sans sujet</option><option value="recently_shown">Déjà montré récemment</option><option value="too_close">Trop proche du précédent</option><option value="out_of_context">Hors contexte</option><option value="weak_trigger">Accroche trop faible</option><option value="ambiguity">Ambiguïté</option><option value="user_blocked">Bloqué par l’utilisateur</option><option value="force_conflict">Conflit de forçage</option><option value="quota_reached">Quota atteint</option></select></label></div><label>Commentaire libre <textarea id="comment" style="min-height:4rem" placeholder="Note d’annotation (facultative)"></textarea></label><p class="muted">Raccourcis : Ctrl/Cmd+Entrée enregistre ; ← / → change de cas ; autosauvegarde locale du brouillon.</p></section>
<script>
const $=id=>document.getElementById(id), draftKey='cerveau-annoter-v1';let cases=[],index=0,saved=new Set(),reauditSession=null,reauditAnswers=[];
function parseCandidate(){try{return JSON.parse($('candidateJson').value||'[]')}catch(e){throw Error('Le JSON des candidats est invalide.')}}
function persistDraft(){try{localStorage.setItem(draftKey,JSON.stringify({text:$('text').value,mode:$('mode').value,source:$('source').value,candidateJson:$('candidateJson').value,decision:$('decision').value,card:$('card').value,reason:$('reason').value,comment:$('comment').value,index}))}catch(e){$('status').textContent='Brouillon local indisponible : '+e.message}}
function renderCandidates(){try{const rows=parseCandidate();$('candidates').innerHTML=rows.map(x=>`<div class="candidate"><button class="secondary choose-card" data-id="${escapeHtml(x.card_id||'')}">${escapeHtml(x.card_id||'')}</button> <b>${escapeHtml(x.title||'')}</b> <span class="badge">${escapeHtml(x.status||'Atlas')}</span><br><span class="muted">${escapeHtml((x.triggers||[]).join(', '))} · positions ${x.start??''}–${x.end??''} · score ${x.score??''}</span></div>`).join('')||'<p class="muted">Aucun candidat proposé. Abstenez-vous ou ajoutez une fiche Atlas oubliée.</p>';document.querySelectorAll('.choose-card').forEach(b=>b.onclick=()=>{$('card').value=b.dataset.id})}catch(e){$('candidates').textContent=e.message}}
function refresh(){const c=cases[index];if(c){$('text').value=c.text||'';$('mode').value=c.context_mode||'auto';$('candidateJson').value=JSON.stringify(c.candidates||[],null,2);$('engine').textContent='Proposition actuelle : '+(c.engine_choice||'référence Lectura épinglée');$('decision').value=c.decision?.action||'accept';$('card').value=c.decision?.card_id||'';$('reason').value=c.reason_code||'placed';} $('progress').textContent=`${cases.length?index+1:0} / ${cases.length} · ${saved.size} exporté(s)`;renderCandidates();persistDraft();if(c&&c.text)scheduleSuggest()}
function escapeHtml(s){return String(s).replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]))}
let suggestTimer;async function runSuggest(){const text=$('text').value;if(!text.trim())return;try{$('engine').textContent='Analyse des accroches Atlas avec le planificateur de référence…';const r=await fetch('/suggest',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({text})});const result=await r.json();if(!r.ok)throw Error(result.error);$('candidateJson').value=JSON.stringify(result.candidates,null,2);$('engine').textContent=`${result.candidates.length} suggestion(s) de la référence ${result.reference_commit.slice(0,8)} · ${result.atlas_count} fiches Atlas chargées`;renderCandidates();persistDraft()}catch(e){$('engine').textContent='Suggestions indisponibles : '+e.message}}
function scheduleSuggest(){clearTimeout(suggestTimer);suggestTimer=setTimeout(runSuggest,350)}
function move(d){if(reauditSession){$('status').textContent='En ré-annotation, enregistrez la réponse pour passer au texte suivant.';return}if(cases.length){index=Math.max(0,Math.min(cases.length-1,index+d));refresh()}}
async function save(){const text=$('text').value.trim();if(!text){$('status').textContent='Ajoutez un texte avant l’enregistrement.';return}let candidates;try{candidates=parseCandidate()}catch(e){$('status').textContent=e.message;return}const action=$('decision').value;const record={schema_version:'1.0',text,context_mode:$('mode').value,candidates,decision:{action,card_id:$('card').value.trim()},reason_code:$('reason').value,reason:$('comment').value.trim(),source:{kind:$('source').value,license:'à documenter'},annotator:'Rak',date:new Date().toISOString().slice(0,10)};if(reauditSession){reauditAnswers.push({task_id:cases[index].task_id,decision:record.decision,reason_code:record.reason_code});if(index+1<cases.length){index++;refresh();$('status').textContent=`Ré-annotation : ${reauditAnswers.length} / 20`;return}try{const response=await fetch('/reaudit/finish',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({session_id:reauditSession,answers:reauditAnswers})});const result=await response.json();if(!response.ok)throw Error(result.error);$('status').textContent=`Ré-annotation terminée : désaccord global ${result.disagreement_rate}% (${result.disagreements}/20), décision ${result.decision_disagreement_rate}%, fiche ${result.card_disagreement_rate}%, raison ${result.reason_disagreement_rate}%. `;reauditSession=null;reauditAnswers=[];cases=[];index=0;refresh()}catch(e){$('status').textContent='Erreur de mesure de cohérence : '+e.message}return}try{const r=await fetch('/save',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(record)});const data=await r.json();if(!r.ok)throw Error(data.error);saved.add(data.id);$('status').textContent='Annotation enregistrée localement dans '+data.file;refresh()}catch(e){$('status').textContent='Échec de sauvegarde : '+e.message}}
$('prev').onclick=()=>move(-1);$('next').onclick=()=>move(1);$('export').onclick=save;$('reauditStart').onclick=async()=>{if(reauditSession){$('status').textContent='Terminez la session de ré-annotation en cours.';return}try{const r=await fetch('/reaudit/start',{method:'POST',headers:{'Content-Type':'application/json'},body:'{}'});const d=await r.json();if(!r.ok)throw Error(d.error);cases=d.tasks;index=0;reauditSession=d.session_id;reauditAnswers=[];refresh();$('status').textContent=`Ré-annotation aveugle lancée : 1 / 20. Les labels d’origine ne sont pas affichés.`}catch(e){$('status').textContent='Ré-annotation indisponible : '+e.message}};$('text').addEventListener('input',()=>{persistDraft();scheduleSuggest()});for(const id of ['mode','source','candidateJson','decision','card','reason','comment'])$(id).addEventListener('input',persistDraft);$('addCard').onclick=()=>{const id=$('manualCard').value.trim();if(!id)return;const rows=parseCandidate();if(rows.some(x=>x.card_id===id))return;rows.push({card_id:id,title:'Fiche ajoutée manuellement — à vérifier dans l’Atlas',triggers:[],status:'manual_addition'});$('candidateJson').value=JSON.stringify(rows,null,2);$('manualCard').value='';renderCandidates();persistDraft()};
$('file').onchange=async e=>{const f=e.target.files[0];if(!f)return;const t=await f.text();if(f.name.endsWith('.jsonl')){cases=t.split(/\r?\n/).filter(Boolean).map(JSON.parse)}else if(f.name.endsWith('.json')){const x=JSON.parse(t);cases=Array.isArray(x)?x:(x.records||[x])}else{cases=[{text:t,context_mode:'auto',candidates:[]}]}index=0;refresh();$('status').textContent=`${cases.length} cas importé(s) localement.`};
document.onkeydown=e=>{if((e.ctrlKey||e.metaKey)&&e.key==='Enter'){e.preventDefault();save()}else if(e.key==='ArrowLeft'&&!['TEXTAREA','INPUT','SELECT'].includes(document.activeElement.tagName))move(-1);else if(e.key==='ArrowRight'&&!['TEXTAREA','INPUT','SELECT'].includes(document.activeElement.tagName))move(1)};
try{const d=JSON.parse(localStorage.getItem(draftKey)||'null');if(d){for(const k of ['text','mode','source','candidateJson','decision','card','reason','comment'])if(d[k]!=null)$(({'candidateJson':'candidateJson'}[k]||k)).value=d[k];index=d.index||0}}catch(e){}refresh();
</script></body></html>"""


class Handler(BaseHTTPRequestHandler):
    output: Path
    atlas_root: Path
    lectura_root: Path
    reaudit_min_age_days: ClassVar[int] = 3
    reaudit_sessions: ClassVar[dict[str, list[dict[str, object]]]] = {}

    def eligible_for_reaudit(self) -> list[dict[str, object]]:
        if not self.output.exists():
            return []
        cutoff = datetime.now(timezone.utc) - timedelta(days=self.reaudit_min_age_days)
        eligible = []
        for line in self.output.read_text(encoding="utf-8").splitlines():
            try:
                row = json.loads(line)
                stamped = datetime.fromisoformat(row.get("created_at", "").replace("Z", "+00:00"))
            except (json.JSONDecodeError, ValueError, TypeError):
                continue
            if stamped <= cutoff and row.get("source", {}).get("kind") != "reannotation":
                eligible.append(row)
        return eligible

    def do_GET(self) -> None:
        route = urlparse(self.path).path
        if route == "/guide":
            import html

            guide = Path("docs/GUIDE-ANNOTATION.md")
            content = guide.read_text(encoding="utf-8") if guide.exists() else "Guide indisponible."
            body = (
                "<!doctype html><meta charset='utf-8'><title>Guide d’annotation</title>"
                "<style>body{max-width:850px;margin:2rem auto;font:16px system-ui}pre{white-space:pre-wrap}</style>"
                f"<pre>{html.escape(content)}</pre>"
            ).encode()
        elif route == "/":
            body = PAGE.encode("utf-8")
        else:
            self.send_error(404)
            return
        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def do_POST(self) -> None:
        route = urlparse(self.path).path
        origin = self.headers.get("Origin")
        host = self.headers.get("Host")
        if origin and host and urlparse(origin).netloc != host:
            self.send_error(403, "Origine différente refusée")
            return
        try:
            length = int(self.headers.get("Content-Length", "0"))
            if length <= 0 or length > 2_000_000:
                raise ValueError("Taille de requête invalide (maximum 2 Mo).")
            body = json.loads(self.rfile.read(length))
            if route == "/reaudit/start":
                eligible = self.eligible_for_reaudit()
                if len(eligible) < 20:
                    raise ValueError(
                        f"{len(eligible)} annotation(s) ont au moins {self.reaudit_min_age_days} jours ; il en faut 20. Les annotations sans date de création fiable sont exclues."
                    )
                chosen = __import__("random").SystemRandom().sample(eligible, 20)
                session_id = secrets.token_urlsafe(24)
                tasks = []
                originals = []
                for index, row in enumerate(chosen):
                    task_id = f"{session_id[:8]}-{index:02d}"
                    originals.append(
                        {
                            "task_id": task_id,
                            "text": row["text"],
                            "decision": row["decision"],
                            "reason_code": row.get("reason_code", ""),
                        }
                    )
                    tasks.append(
                        {
                            "task_id": task_id,
                            "text": row["text"],
                            "context_mode": row.get("context_mode", "auto"),
                            "candidates": row.get("candidates", []),
                        }
                    )
                self.reaudit_sessions[session_id] = originals
                payload = json.dumps(
                    {"session_id": session_id, "tasks": tasks}, ensure_ascii=False
                ).encode()
                self.send_response(200)
            elif route == "/reaudit/finish":
                session_id = body.get("session_id") if isinstance(body, dict) else None
                originals = self.reaudit_sessions.pop(session_id, None)
                answers = body.get("answers") if isinstance(body, dict) else None
                if originals is None or not isinstance(answers, list) or len(answers) != 20:
                    raise ValueError("Session invalide : 20 réponses aveugles sont requises.")
                by_id = {
                    answer.get("task_id"): answer for answer in answers if isinstance(answer, dict)
                }
                if set(by_id) != {row["task_id"] for row in originals}:
                    raise ValueError("Les réponses ne correspondent pas aux 20 textes tirés.")
                total_decision = total_card = total_reason = total_disagree = 0
                output_path = self.output.with_name("reannotations.jsonl")
                output_path.parent.mkdir(parents=True, exist_ok=True)
                with output_path.open("a", encoding="utf-8") as stream:
                    for original in originals:
                        answer = by_id[original["task_id"]]
                        first = (
                            original["decision"] if isinstance(original["decision"], dict) else {}
                        )
                        second = answer.get("decision", {})
                        action_diff = first.get("action") != second.get("action")
                        card_diff = first.get("card_id", "") != second.get("card_id", "")
                        reason_diff = original.get("reason_code", "") != answer.get(
                            "reason_code", ""
                        )
                        total_decision += action_diff
                        total_card += card_diff
                        total_reason += reason_diff
                        total_disagree += action_diff or card_diff or reason_diff
                        record = {
                            "schema_version": "1.0",
                            "task_id": original["task_id"],
                            "text": original["text"],
                            "original_decision": first,
                            "repeat_decision": second,
                            "original_reason_code": original.get("reason_code", ""),
                            "repeat_reason_code": answer.get("reason_code", ""),
                            "disagreement": bool(action_diff or card_diff or reason_diff),
                            "source": "reaudit",
                            "date": date.today().isoformat(),
                        }
                        stream.write(json.dumps(record, ensure_ascii=False) + "\n")
                payload = json.dumps(
                    {
                        "disagreements": total_disagree,
                        "disagreement_rate": round(total_disagree * 5, 1),
                        "decision_disagreement_rate": round(total_decision * 5, 1),
                        "card_disagreement_rate": round(total_card * 5, 1),
                        "reason_disagreement_rate": round(total_reason * 5, 1),
                        "file": output_path.name,
                    }
                ).encode()
                self.send_response(200)
            elif route == "/suggest":
                text = body.get("text", "") if isinstance(body, dict) else ""
                if not isinstance(text, str) or not text.strip():
                    raise ValueError("Le texte à analyser est vide.")
                rows = suggest(text, self.atlas_root, self.lectura_root)
                payload = json.dumps(
                    {
                        "candidates": rows,
                        "atlas_count": len(load_atlas_cards(self.atlas_root)),
                        "reference_commit": "e563bbbdea5553ec62842a0e1a7b214bffeb1fd4",
                    },
                    ensure_ascii=False,
                ).encode()
                self.send_response(200)
            elif route == "/save":
                record = body
                required = {
                    "schema_version",
                    "text",
                    "context_mode",
                    "candidates",
                    "decision",
                    "reason",
                    "source",
                    "annotator",
                    "date",
                }
                if not isinstance(record, dict) or not required.issubset(record):
                    raise ValueError("Champs requis manquants.")
                if (
                    record["schema_version"] != "1.0"
                    or not isinstance(record["text"], str)
                    or not record["text"].strip()
                ):
                    raise ValueError("Version ou texte invalide.")
                record["created_at"] = datetime.now(timezone.utc).isoformat()
                self.output.parent.mkdir(parents=True, exist_ok=True)
                with self.output.open("a", encoding="utf-8") as stream:
                    stream.write(json.dumps(record, ensure_ascii=False) + "\n")
                payload = json.dumps(
                    {
                        "id": f"{date.today().isoformat()}-{self.output.stat().st_size}",
                        "file": self.output.name,
                    }
                ).encode()
                self.send_response(200)
            else:
                self.send_error(404)
                return
        except (ValueError, json.JSONDecodeError, OSError, RuntimeError) as error:
            payload = json.dumps({"error": str(error)}, ensure_ascii=False).encode()
            self.send_response(400)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(payload)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(payload)

    def log_message(self, fmt: str, *args: object) -> None:
        print("[annotation locale] " + fmt % args)


def main() -> None:
    parser = argparse.ArgumentParser(description="Lancer l'outil d'annotation local hors ligne.")
    parser.add_argument("--host", default="127.0.0.1", help="Par défaut boucle locale seulement")
    parser.add_argument("--port", type=int, default=8765)
    parser.add_argument("--output", type=Path, default=Path("data/annotations.jsonl"))
    parser.add_argument(
        "--atlas-dir",
        type=Path,
        default=Path(os.environ.get("LECTURA_ATLAS_DIR", "reference/atlas")),
    )
    parser.add_argument(
        "--lectura-root",
        type=Path,
        default=Path(os.environ.get("LECTURA_REFERENCE_DIR", "reference/lectura-planificateur")),
    )
    args = parser.parse_args()
    Handler.output = args.output
    Handler.atlas_root = args.atlas_dir
    Handler.lectura_root = args.lectura_root
    server = ThreadingHTTPServer((args.host, args.port), Handler)
    print(f"Annotation locale : http://{args.host}:{args.port} — sortie {args.output}")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nArrêt de l'outil.")
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
