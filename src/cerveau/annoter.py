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

PAGE = r"""<!doctype html>
<html lang="fr"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Annotation — Cerveau de Lectura</title>
<style>
:root{font:16px system-ui;color:#172033;background:#f4f6fb}body{max-width:880px;margin:2rem auto;padding:0 1rem}h1{font-size:1.65rem}.card{background:white;border:1px solid #d8dfeb;border-radius:12px;padding:1.1rem;margin:1rem 0;box-shadow:0 3px 12px #1122440b}textarea{width:100%;min-height:10rem;box-sizing:border-box;font:inherit;padding:.8rem;border:1px solid #bcc7d8;border-radius:8px}button,input{font:inherit;padding:.62rem .9rem;border:1px solid #bbc6d7;border-radius:8px}button{background:#173b70;color:white;cursor:pointer}.muted{color:#58677e;font-size:.92rem}.row{display:flex;gap:.6rem;align-items:center;flex-wrap:wrap}.candidate{padding:.8rem;margin:.55rem 0;border-left:4px solid #416cae;background:#f4f7fc;border-radius:6px}.candidate b{display:block}.excerpt{background:#fff2b3;padding:0 .15rem;border-radius:3px}#status{min-height:1.5rem;color:#17633a}#planText{line-height:1.9;white-space:pre-wrap}.main-button{font-size:1.05rem}details{margin:1rem 0}summary{cursor:pointer;font-weight:600}.small{font-size:.88rem}#correction{min-height:8rem}#comment{min-height:4.5rem}.help{background:#f7f9fc;padding:.7rem;border-radius:7px}@media(max-width:650px){body{margin:1rem auto}.row>*{max-width:100%}}
</style></head><body>
<h1>Cerveau de Lectura — annotation</h1><p class="muted">Collez votre texte, vérifiez le plan du moteur, puis corrigez-le si besoin. Les données restent locales.</p>
<section class="card"><label for="rawText"><b>1. Votre texte</b></label><textarea id="rawText" placeholder="Collez ou saisissez le texte brut…"></textarea><div class="row"><button id="analyze" class="main-button">Analyser et afficher le plan</button><span id="engine" class="muted">En attente du texte.</span></div></section>
<section class="card"><h2>2. Plan du moteur</h2><div id="planText" class="help">Le plan s’affichera ici, avec les passages visés mis en évidence.</div><div id="placements"></div></section>
<section class="card"><label for="correction"><b>3. Votre correction (facultative)</b></label><p class="muted">Collez soit le texte corrigé, soit vos placements manuels (une ligne par fiche : <code>fiche-id — extrait exact</code>). Laissez vide si le plan du moteur vous convient.</p><textarea id="correction" placeholder="Texte corrigé OU fiche-id — extrait où vous placeriez l’hologramme…"></textarea><label for="comment"><b>Commentaire</b></label><textarea id="comment" placeholder="Expliquez simplement votre choix…"></textarea><div class="row"><button id="save" class="main-button">Enregistrer mon annotation</button><span class="muted">Ctrl/Cmd + Entrée pour enregistrer</span></div></section>
<p id="status" role="status"></p>
<details class="card"><summary>Outils facultatifs : import, ré-annotation et règles</summary><div class="row"><label>Importer un fichier texte ou JSONL <input id="file" type="file" accept=".txt,.jsonl,.json"></label><button id="prev" type="button">Précédent</button><button id="next" type="button">Suivant</button><span id="progress" class="muted"></span></div><p class="muted">Ré-annotation aveugle de 20 annotations âgées d’au moins trois jours :</p><button id="reauditStart" type="button">Lancer la ré-annotation</button><details><summary>Rappel des règles</summary><p>Placer si le passage explique réellement le sujet ; s’abstenir pour une mention incidente ou un mot banal. BANAL, table, page, programmation et dynamique seuls ne suffisent pas. Android/triste dépendent du contexte ; CPU-040 dans du HTML et INFO-019 dans du JavaScript ne sont pas automatiquement pertinents. En cas d’ambiguïté, abstenez-vous plutôt que deviner.</p><a href="/guide">Guide complet illustré et exemples de raisons</a></details></details>
<script>
const $=id=>document.getElementById(id),draftKey='cerveau-annotation-simple-v2';let cases=[],index=0,saved=new Set(),reauditSession=null,reauditAnswers=[],candidates=[],analyzedText='';
function esc(value){return String(value).replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]))}
function persist(){try{localStorage.setItem(draftKey,JSON.stringify({text:$('rawText').value,correction:$('correction').value,comment:$('comment').value,candidates,index}))}catch(e){$('status').textContent='Brouillon local indisponible.'}}
function showPlan(){const text=$('rawText').value;let cursor=0,html='';for(const p of candidates){const start=Math.max(cursor,Math.min(text.length,p.start)),end=Math.max(start,Math.min(text.length,p.end));html+=esc(text.slice(cursor,start))+`<mark class="excerpt" title="${esc(p.card_id)}">${esc(text.slice(start,end))}</mark>`;cursor=end}html+=esc(text.slice(cursor));$('planText').innerHTML=html||'Aucun texte soumis.';$('placements').innerHTML=candidates.length?candidates.map(p=>`<div class="candidate"><b>${esc(p.title)} · ${esc(p.card_id)}</b><span>${esc(text.slice(p.start,p.end))}</span><div class="muted">Déclencheurs : ${esc((p.triggers||[]).join(' · '))} · score de référence ${esc(p.score)}</div></div>`).join(''):'<p class="muted">Aucun hologramme proposé : le moteur s’abstient sur ce texte.</p>'}
async function analyze(){const text=$('rawText').value.trim();if(!text){$('status').textContent='Collez d’abord votre texte.';return}candidates=[];$('placements').textContent='Analyse…';$('engine').textContent='Analyse des déclencheurs Atlas…';try{const response=await fetch('/suggest',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({text})});const result=await response.json();if(!response.ok)throw Error(result.error);candidates=result.candidates||[];analyzedText=text;showPlan();$('engine').textContent=`${candidates.length} placement(s) proposé(s) · ${result.atlas_count} fiches Atlas`;$('status').textContent='Plan prêt. Corrigez le texte ou indiquez vos placements si nécessaire.';persist()}catch(e){$('engine').textContent='Analyse indisponible';$('status').textContent=e.message}}
function manualPlacements(value,text){const lines=value.split(/\r?\n/).map(s=>s.trim()).filter(Boolean);if(!lines.length)return null;const parsed=lines.map(line=>{const m=line.match(/^([a-z0-9][a-z0-9._-]*)\s*[—|:]\s*(.+)$/i);if(!m)return null;const excerpt=m[2].trim(),start=text.indexOf(excerpt);return {card_id:m[1],excerpt,start:start<0?null:start,end:start<0?null:start+excerpt.length}});return parsed.every(Boolean)?parsed:null}
async function save(){const text=$('rawText').value.trim(),correction=$('correction').value.trim(),comment=$('comment').value.trim();if(!text){$('status').textContent='Collez d’abord votre texte.';return}if(!comment){$('status').textContent='Ajoutez un court commentaire pour expliquer votre choix.';$('comment').focus();return}if(analyzedText!==text){await analyze();if(analyzedText!==text){$('status').textContent='Analysez ce texte avant de l’enregistrer.';return}}const manual=manualPlacements(correction,text);if(manual&&manual.some(p=>p.start===null)){$('status').textContent='L’extrait d’un placement doit correspondre exactement au texte brut.';return}const correctedText=correction&&!manual?correction:'';const decision={action:correction?'correct':'accept',card_id:manual?.[0]?.card_id||''};if(reauditSession){reauditAnswers.push({task_id:cases[index].task_id,decision,reason_code:'unspecified'});if(index+1<cases.length){index++;loadCase();$('status').textContent=`Ré-annotation : ${reauditAnswers.length} / 20`;return}try{const r=await fetch('/reaudit/finish',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({session_id:reauditSession,answers:reauditAnswers})});const result=await r.json();if(!r.ok)throw Error(result.error);$('status').textContent=`Cohérence sur 20 cas : désaccord ${result.disagreement_rate}% (action ${result.decision_disagreement_rate}%, fiche ${result.card_disagreement_rate}%, raison ${result.reason_disagreement_rate}%).` ;reauditSession=null;reauditAnswers=[];cases=[];index=0;return}catch(e){$('status').textContent='Mesure impossible : '+e.message;return}}
const record={schema_version:'1.0',text,context_mode:'auto',candidates,engine_placements:candidates,corrected_text:correctedText,manual_placements:manual||[],decision,reason_code:'unspecified',reason:comment,comment,source:{kind:'rak_correction',license:'à documenter'},annotator:'Rak',date:new Date().toISOString().slice(0,10)};try{const r=await fetch('/save',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(record)});const result=await r.json();if(!r.ok)throw Error(result.error);saved.add(result.id);$('status').textContent='Annotation enregistrée localement. Vous pouvez soumettre le texte suivant.';$('rawText').value='';$('correction').value='';$('comment').value='';candidates=[];showPlan();$('engine').textContent='En attente du texte.';persist()}catch(e){$('status').textContent='Échec de sauvegarde : '+e.message}}
function loadCase(){const c=cases[index];if(!c)return;$('rawText').value=c.text||'';$('correction').value='';$('comment').value='';candidates=c.candidates||[];showPlan();$('engine').textContent='Texte chargé — analysez-le pour voir le plan moteur.';$('progress').textContent=`${index+1} / ${cases.length}`;persist()}
$('analyze').onclick=analyze;$('save').onclick=save;$('rawText').addEventListener('input',()=>{analyzedText='';$('engine').textContent='Texte modifié — cliquez sur Analyser.';persist()});$('correction').addEventListener('input',persist);$('comment').addEventListener('input',persist);$('prev').onclick=()=>{if(!reauditSession&&cases.length){index=Math.max(0,index-1);loadCase()}};$('next').onclick=()=>{if(!reauditSession&&cases.length){index=Math.min(cases.length-1,index+1);loadCase()}};
$('file').onchange=async e=>{const f=e.target.files[0];if(!f)return;const data=await f.text();if(f.name.endsWith('.jsonl'))cases=data.split(/\r?\n/).filter(Boolean).map(JSON.parse);else if(f.name.endsWith('.json')){const parsed=JSON.parse(data);cases=Array.isArray(parsed)?parsed:(parsed.records||[parsed])}else cases=[{text:data}];index=0;loadCase();$('status').textContent=`${cases.length} texte(s) importé(s).`};
$('reauditStart').onclick=async()=>{if(reauditSession)return;try{const r=await fetch('/reaudit/start',{method:'POST',headers:{'Content-Type':'application/json'},body:'{}'});const d=await r.json();if(!r.ok)throw Error(d.error);cases=d.tasks;index=0;reauditSession=d.session_id;reauditAnswers=[];loadCase();$('status').textContent='Ré-annotation aveugle : les réponses originales restent cachées.'}catch(e){$('status').textContent=e.message}};
document.onkeydown=e=>{if((e.ctrlKey||e.metaKey)&&e.key==='Enter'){e.preventDefault();save()}};try{const draft=JSON.parse(localStorage.getItem(draftKey)||'null');if(draft){$('rawText').value=draft.text||'';$('correction').value=draft.correction||'';$('comment').value=draft.comment||'';candidates=draft.candidates||[];if($('rawText').value){showPlan();$('engine').textContent='Brouillon récupéré — cliquez sur Analyser pour rafraîchir le plan.'}}}catch(e){}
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
                    "comment",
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
                if not isinstance(record["comment"], str) or not record["comment"].strip():
                    raise ValueError("Un commentaire est requis pour expliquer l’annotation.")
                if not isinstance(record["candidates"], list) or not isinstance(
                    record["decision"], dict
                ):
                    raise ValueError("Candidats ou décision invalides.")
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
