"""Interface d'annotation locale, autonome et sans dépendance tierce."""

from __future__ import annotations

import argparse
import json
import os
import secrets
import threading
from datetime import datetime, timedelta, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any, ClassVar
from urllib.parse import urlparse

from cerveau.annotation_queue import AnnotationQueue
from cerveau.candidats.atlas import analyze, load_atlas_cards, search_candidates, suggest
from cerveau.eclair import compare_gold
from cerveau.eclair import train as train_eclair

PAGE = r'''<!doctype html>
<html lang="fr"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Cerveau — annotation rapide</title>
<style>
:root{color-scheme:dark;font:20px system-ui,sans-serif;background:#10151d;color:#eff5fc}*{box-sizing:border-box}body{max-width:1350px;margin:0 auto;padding:1rem 1.4rem}h1{font-size:1.7rem;margin:.2rem 0}.top{display:flex;align-items:center;justify-content:space-between;gap:1rem;flex-wrap:wrap;background:#1b2430;padding:.8rem 1rem;border-radius:12px;position:sticky;top:0;z-index:4}.stats{display:flex;gap:1.1rem;align-items:center;flex-wrap:wrap}.stat{font-size:.9rem;color:#c5d3e3}.stat b{font-size:1.1rem;color:#fff}.goal{width:160px;height:12px;background:#384455;border-radius:99px;overflow:hidden}.goal i{display:block;height:100%;background:#34d399;width:0}.card{background:#1b2430;border:1px solid #354253;border-radius:14px;padding:1.1rem;margin:1rem 0}.muted{color:#a8b7ca;font-size:.88rem}.big{font-size:1.35rem;padding:.85rem 1.2rem;font-weight:750;border:0;border-radius:12px;cursor:pointer}.green{background:#16a36a;color:white}.blue{background:#2864b7;color:white}.gray{background:#3c4858;color:white}.red{background:#a62d3b;color:white}.row{display:flex;align-items:center;gap:.6rem;flex-wrap:wrap}.queue-input{width:100%;min-height:190px;background:#111923;color:#eff5fc;border:1px solid #526174;border-radius:10px;padding:1rem;font:inherit}.queue-file{padding:.65rem;border:1px solid #526174;border-radius:8px}.text-body{font-size:1.42rem;line-height:2.25;white-space:pre-wrap;overflow-wrap:anywhere}.word{cursor:pointer;border-radius:3px;padding:0 1px}.word:hover{background:#334860}.word.placed{background:#135b46;color:#fff}.word.refused{background:#682632;color:#fff;text-decoration:line-through}.word.uncertain{background:#4b4122}.pills{display:flex;flex-wrap:wrap;gap:.55rem;margin:.8rem 0}.pill-wrap{display:inline-flex;flex-direction:column;gap:.35rem;max-width:100%}.pill{font-size:.9rem;padding:.55rem .8rem;border-radius:999px;cursor:pointer;font-weight:650;max-width:100%;text-align:left}.pill.placed{background:#128558;color:#fff;border:2px solid #42d99a}.pill.refused{background:#762a37;color:white;border:2px solid #ed6b78;text-decoration:line-through}.pill.excluded{background:transparent;color:#dbe6f4;border:2px dashed #91a4bb}.pill.added{background:#235eac;color:#fff;border:2px solid #77b5ff}.reasons{display:flex;flex-wrap:wrap;gap:.25rem}.reason{font-size:.7rem;padding:.28rem .45rem;background:#303c4c;color:#e3edf9;border:1px solid #57677b;border-radius:999px;cursor:pointer}.reason.active{background:#9c4352;border-color:#ffc0ca}.actions{display:grid;grid-template-columns:2fr 2fr 1fr 1fr;gap:.65rem}.actions .big{width:100%}.shortcuts{font-size:.82rem;color:#bac8d9}.time{font-variant-numeric:tabular-nums;font-weight:800;color:#f4cf73}.modal{position:fixed;inset:0;display:none;align-items:center;justify-content:center;background:#000b;z-index:10;padding:1rem}.modal.show{display:flex}.modalbox{background:#202b39;border:1px solid #526174;border-radius:15px;max-width:700px;width:100%;padding:1.1rem;max-height:85vh;overflow:auto}.modalbox input{font:inherit;width:100%;padding:.7rem;background:#10151d;color:white;border:1px solid #64748b;border-radius:8px}.result{display:block;width:100%;text-align:left;background:#2c394a;color:white;border:1px solid #526174;border-radius:9px;padding:.7rem;margin:.45rem 0;cursor:pointer;font:inherit}.result:hover{border-color:#57b5ff}.review-list button{display:block;width:100%;text-align:left;margin:.4rem 0;padding:.7rem;background:#273444;color:white;border:1px solid #536478;border-radius:8px;font:inherit}#status{min-height:1.4em;color:#91f0bc}.hidden{display:none!important}details{margin:.8rem 0}summary{cursor:pointer;font-weight:700}hr{border:0;border-top:1px solid #405064;margin:1rem 0}@media(max-width:760px){body{padding:.6rem}.actions{grid-template-columns:1fr 1fr}.top{position:static}.text-body{font-size:1.2rem}.goal{width:110px}}
</style></head><body>
<header class="top"><div><h1>Cerveau · Annotation rapide</h1><div class="shortcuts">Entrée Tout est bon · Espace Valider · P Passer · D Difficile · Z Annuler</div></div><div class="stats"><span class="stat">Aujourd’hui<br><b id="doneToday">0</b> / 150</span><span class="stat">Moyenne<br><b id="avgTime">—</b></span><span class="goal" aria-label="Objectif quotidien"><i id="goalBar"></i></span><button id="pause" class="gray" type="button">Pause</button></div></header>
<div id="status" role="status"></div>
<main id="welcome" class="card"><h2>Ajouter des textes</h2><p class="muted">Collez plusieurs passages séparés par une ligne vide, ou choisissez un fichier .txt. La file se découpe automatiquement.</p><textarea id="bulkText" class="queue-input" placeholder="Collez ici vos textes, séparés par une ligne vide…"></textarea><div class="row" style="margin-top:.8rem"><button id="addTexts" class="big blue">Ajouter des textes</button><label class="queue-file">Ou choisir un fichier .txt <input id="txtFile" type="file" accept=".txt"></label><button id="loadExamples" class="big gray">Essayer 10 exemples</button></div><p id="queueSummary" class="muted"></p>
<details><summary>Outils</summary><p><a href="/train" style="color:#9bd3ff">Ouvrir la page Entraîner · Cerveau Éclair</a></p><p class="muted">Import JSONL et jeu d’or isolé. Les données exportées sont locales dans <code>data/annotations/</code>.</p><label>Licence/provenance à confirmer avant entraînement <input id="sourceLicense" placeholder="ex. original, CC-BY-4.0, autorisation…"></label><div class="row"><label class="queue-file">Importer JSONL <input id="jsonlFile" type="file" accept=".jsonl,.json"></label></div><hr><h3>Jeu d’or (isolé, jamais entraîné)</h3><p class="muted">Importer exactement 200 textes. La seconde passe est verrouillée jusqu’à trois jours après la première.</p><div class="row"><label class="queue-file">Fichier TXT de 200 passages <input id="goldFile" type="file" accept=".txt"></label><button id="goldImport" class="gray">Importer le jeu d’or</button><button id="goldRepeat" class="gray">Lancer la seconde passe</button><button id="goldCompare" class="gray">Comparer les deux passes</button></div><p id="goldInfo" class="muted"></p><hr><h3>Ré-audit aveugle</h3><p class="muted">Revoir 20 textes annotés depuis au moins trois jours. La décision initiale reste cachée.</p><button id="reauditStart" class="gray">Démarrer un ré-audit</button><div id="reauditPanel" class="hidden"><p id="reauditProgress"></p><blockquote id="reauditText"></blockquote><label>Décision <select id="reauditDecision"><option value="accept">Placer</option><option value="reject">Ne pas placer</option></select></label><label>Fiche ID <input id="reauditCard" placeholder="Identifiant de fiche"></label><label>Raison <select id="reauditReason"><option value="placed">Placé</option><option value="simple_mention">Simple mention</option><option value="recently_shown">Déjà montré</option><option value="too_close">Trop proche</option><option value="out_of_context">Hors contexte</option><option value="weak_trigger">Accroche trop faible</option><option value="ambiguity">Ambigu</option></select></label><button id="reauditNext" class="blue">Enregistrer et suivant</button><p id="reauditResult"></p></div></details></main>
<main id="annotation" class="hidden"><section class="card"><div class="row" style="justify-content:space-between"><div><b id="queueProgress">File</b><span class="muted"> · </span><span class="time" id="timer">00:00</span></div><div class="row"><button id="reviewToggle" class="gray">À revoir</button><button id="pauseInline" class="gray">Pause</button></div></div><div id="reviewPanel" class="review-list hidden"></div><hr><div id="passage" class="text-body" aria-label="Texte à annoter"></div><p class="muted">Les pastilles vertes viennent du moteur. Pointillé = candidat écarté. Cliquez sur un mot pour chercher une fiche.</p><div id="pills" class="pills"></div></section><section class="actions"><button id="allGood" class="big green">Tout est bon<br><span class="shortcuts">Entrée</span></button><button id="correct" class="big blue">Valider ma correction<br><span class="shortcuts">Espace</span></button><button id="skip" class="big gray">Passer<br><span class="shortcuts">P</span></button><button id="difficult" class="big red">Texte difficile<br><span class="shortcuts">D</span></button></section><div class="row" style="justify-content:flex-end"><button id="undo" class="gray">Annuler le dernier clic · Z</button><span id="autosave" class="muted">Chaque clic est sauvegardé.</span></div></main>
<div id="candidateModal" class="modal"><div class="modalbox"><div class="row" style="justify-content:space-between"><h2>Ajouter un hologramme</h2><button id="closeModal" class="gray">Fermer</button></div><p id="clickedWord" class="muted"></p><input id="search" type="search" placeholder="Rechercher un sujet ou une fiche…"><div id="searchResults"></div></div></div>
<script>
const $=id=>document.getElementById(id);const REASONS=[['simple_mention','Simple mention'],['recently_shown','Déjà montré'],['too_close','Trop proche'],['out_of_context','Hors contexte'],['weak_trigger','Accroche trop faible'],['ambiguity','Ambigu']];
const EXAMPLES=["Le TLB traduit une adresse virtuelle à l’aide d’une table de pages.","Le mot Android apparaît dans la liste des plateformes prises en charge.","Android gère ici son cycle de vie et ses composants.","Elle est triste après la nouvelle, puis reprend son chemin.","La table de pages associe les adresses virtuelles aux cadres physiques.","La page du livre est tournée sans parler du Web.","La programmation dynamique mémorise les sous-problèmes déjà calculés.","Le terme dynamique figure seulement dans le titre.","CPU-040 apparaît dans un fragment HTML, sans explication du processeur.","INFO-019 est cité dans un commentaire JavaScript, sans expliquer l’algorithme.","Le cache mémoire exploite la localité temporelle pour accélérer les accès.","Le mot cache est écrit sur une étiquette, sans contexte informatique.","Un capteur convertit une grandeur physique en signal électrique.","Capteur apparaît dans la liste du matériel, sans décrire sa fonction.","La récursivité résout un problème en appelant une version plus petite.","Le terme récursivité figure seulement dans l’index du chapitre.","Elle hésite, relit la lettre, puis décide de répondre.","Le prénom Paul est cité dans le dialogue sans décrire son émotion.","Une transaction atomique applique toutes ses opérations ou aucune.","Le mot transaction est utilisé comme simple exemple dans la phrase."];
let current=null,engineCandidates=[],selections={},openedAt=0,elapsedBeforePause=0,pauseAt=0,isPaused=false,timerHandle=null,modalPosition=0;
async function api(path,payload){const opts=payload===undefined?{}:{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(payload)};const response=await fetch(path,opts);const data=await response.json();if(!response.ok)throw Error(data.error||`Erreur ${response.status}`);return data}
function esc(x){return String(x).replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]))}
function timeSpent(){if(!openedAt)return 0;return elapsedBeforePause+(isPaused?pauseAt:performance.now())-openedAt}
function formatTime(ms){const seconds=Math.floor(ms/1000);return `${String(Math.floor(seconds/60)).padStart(2,'0')}:${String(seconds%60).padStart(2,'0')}`}
async function updateStats(){try{const x=await api('/api/stats');$('doneToday').textContent=x.done_today;$('avgTime').textContent=x.done_today?`${x.average_seconds}s`:'—';$('goalBar').style.width=`${x.progress_percent}%`;$('queueSummary').textContent=x.queue.pending?`${x.queue.pending} texte(s) en attente · ${x.queue.done} terminé(s)`:'Aucune file active.';const g=await api('/api/gold');$('goldInfo').textContent=`Jeu d’or : ${g.pass1_count}/200 annotés à la première passe.`}catch(e){$('status').textContent=e.message}}
function candidateState(candidate){const saved=selections[candidate.card_id];return saved?{placed:saved.placed,reason:saved.reason,kind:saved.kind,explicit:true}:{placed:!!candidate.engine_placed,reason:'unspecified',kind:candidate.engine_placed?'engine':'excluded',explicit:false}}
function renderPassage(){const text=current.text;let html='';for(const match of text.matchAll(/\S+|\s+/gu)){const token=match[0],start=match.index,end=start+token.length;if(/^\s+$/u.test(token)){html+=esc(token);continue}const state=engineCandidates.filter(c=>c.start<end&&start<c.end).map(candidateState);let cls='word';if(state.some(s=>s.placed))cls+=' placed';else if(state.some(s=>s.explicit&&!s.placed))cls+=' refused';else if(state.length)cls+=' uncertain';html+=`<span class="${cls}" data-start="${start}" data-end="${end}" title="Cliquez pour chercher une fiche">${esc(token)}</span>`} $('passage').innerHTML=html}
function renderPills(){const all=[...engineCandidates];for(const [id,choice] of Object.entries(selections)){if(!all.some(c=>c.card_id===id))all.push(choice.candidate)}$('pills').innerHTML=all.map(c=>{const s=candidateState(c);const cls=s.placed?(s.kind==='added'?'added':'placed'):s.explicit?'refused':'excluded';const label=s.placed?'●':s.explicit?'✕':'⋯';const reasonButtons=!s.placed?`<div class="reasons"><span class="muted">Raison : ${esc(REASONS.find(r=>r[0]===s.reason)?.[1]||'non précisée')}</span>${REASONS.map(([id,label])=>`<button class="reason ${s.reason===id?'active':''}" data-reason="${id}" data-card="${esc(c.card_id)}">${label}</button>`).join('')}</div>`:'';return `<div class="pill-wrap"><button class="pill ${cls}" data-card="${esc(c.card_id)}" title="Cliquer pour basculer">${label} ${esc(c.title)} <span class="shortcuts">${c.engine_placed?'moteur':s.kind==='added'?'ajouté':'écarté'}</span></button>${reasonButtons}</div>`}).join('')||'<span class="muted">Aucun candidat. Cliquez un mot pour chercher une fiche.</span>';document.querySelectorAll('.pill').forEach(button=>button.onclick=()=>toggleCandidate(button.dataset.card));document.querySelectorAll('.reason').forEach(button=>button.onclick=()=>setReason(button.dataset.card,button.dataset.reason))}
function render(){renderPassage();renderPills();$('queueProgress').textContent=`${current.scope==='user'?'File':current.scope==='demo'?'Exemples':'Jeu d’or'} · ${current.progress.done+1} / ${current.progress.total}`;}
async function loadCurrent(){try{const response=await api('/api/current');if(!response.item){$('annotation').classList.add('hidden');$('welcome').classList.remove('hidden');await updateStats();return}current=response.item;engineCandidates=response.candidates;selections=response.item.selections||{};$('welcome').classList.add('hidden');$('annotation').classList.remove('hidden');elapsedBeforePause=0;openedAt=performance.now();isPaused=false;pauseAt=0;render();await updateStats();startTimer()}catch(e){$('status').textContent=e.message}}
function startTimer(){clearInterval(timerHandle);timerHandle=setInterval(()=>{$('timer').textContent=formatTime(timeSpent())},300)}
async function toggleCandidate(id){const candidate=engineCandidates.find(c=>c.card_id===id)||selections[id]?.candidate;if(!candidate)return;const state=candidateState(candidate);const next=!state.placed;try{const result=await api('/api/click',{text_id:current.id,candidate,placed:next,reason:'unspecified'});selections[id]=result.selection;render();$('autosave').textContent='Sauvegardé automatiquement.'}catch(e){$('status').textContent=e.message}}
async function setReason(id,reason){const candidate=engineCandidates.find(c=>c.card_id===id)||selections[id]?.candidate;if(!candidate)return;try{const result=await api('/api/click',{text_id:current.id,candidate,placed:false,reason});selections[id]=result.selection;render()}catch(e){$('status').textContent=e.message}}
function openSearch(start){modalPosition=start;const word=(current.text.slice(start).match(/^\S+/u)||[''])[0];$('clickedWord').textContent=word?`Mot sélectionné : « ${word} »`:'Recherche dans l’Atlas';$('search').value='';$('candidateModal').classList.add('show');searchCards('')}
async function searchCards(query){try{const result=await api('/api/candidates',{text:current.text,position:modalPosition,query});$('searchResults').innerHTML=result.candidates.map(c=>`<button class="result" data-card="${esc(c.card_id)}"><b>${esc(c.title)}</b><br><span class="muted">${esc(c.triggers.join(' · '))}</span></button>`).join('')||'<p class="muted">Aucune fiche trouvée. Essayez un autre mot.</p>';document.querySelectorAll('.result').forEach(button=>button.onclick=()=>selectSearched(result.candidates.find(c=>c.card_id===button.dataset.card)))}catch(e){$('searchResults').textContent=e.message}}
async function selectSearched(candidate){if(!candidate)return;candidate.manual_add=!engineCandidates.some(c=>c.card_id===candidate.card_id);try{const result=await api('/api/click',{text_id:current.id,candidate,placed:true,reason:'unspecified'});selections[candidate.card_id]=result.selection;if(candidate.manual_add)engineCandidates.push({...candidate,engine_placed:false});$('candidateModal').classList.remove('show');render()}catch(e){$('status').textContent=e.message}}
$('passage').addEventListener('click',event=>{const word=event.target.closest('.word');if(word&&current)openSearch(Number(word.dataset.start))});$('search').addEventListener('input',()=>{clearTimeout(window.searchDelay);window.searchDelay=setTimeout(()=>searchCards($('search').value.trim()),150)});$('closeModal').onclick=()=>$('candidateModal').classList.remove('show');$('candidateModal').addEventListener('click',e=>{if(e.target===$('candidateModal'))$('candidateModal').classList.remove('show')});
async function finish(action){if(!current||isPaused)return;try{await api('/api/finish',{text_id:current.id,action,elapsed_ms:Math.round(timeSpent())});clearInterval(timerHandle);$('status').textContent=action==='skip'?'Texte passé.':action==='difficult'?'Texte ajouté à À revoir.':'Texte enregistré.';await loadCurrent()}catch(e){$('status').textContent=e.message}}
$('allGood').onclick=()=>finish('all_good');$('correct').onclick=()=>finish('corrected');$('skip').onclick=()=>finish('skip');$('difficult').onclick=()=>finish('difficult');$('undo').onclick=async()=>{if(!current)return;try{await api('/api/undo',{text_id:current.id});const x=await api('/api/current');current=x.item;selections=current.selections||{};engineCandidates=x.candidates;render()}catch(e){$('status').textContent=e.message}};
function setPause(){if(!current)return;if(!isPaused){pauseAt=performance.now();isPaused=true}else{elapsedBeforePause+=pauseAt-openedAt;openedAt=performance.now();isPaused=false}$('pause').textContent=$('pauseInline').textContent=isPaused?'Reprendre':'Pause';$('timer').textContent=formatTime(timeSpent())}$('pause').onclick=setPause;$('pauseInline').onclick=setPause;
$('addTexts').onclick=async()=>{try{const data=await api('/api/import',{text:$('bulkText').value,scope:'user',source:'paste',license:$('sourceLicense').value});$('bulkText').value='';$('status').textContent=`${data.added} textes ajoutés à la file.`;await loadCurrent()}catch(e){$('status').textContent=e.message}};$('txtFile').onchange=async e=>{const file=e.target.files[0];if(!file)return;$('bulkText').value=await file.text();$('addTexts').click()};
$('loadExamples').onclick=async()=>{try{await api('/api/import',{text:EXAMPLES.join('\n\n'),scope:'demo',source:'synthetic-demo'});$('status').textContent=data.added?`${data.added} exemple(s) de démonstration ajoutés; exclus de l’entraînement réel.`:'Ces exemples ont déjà été utilisés; ils ne sont pas remis en file.';await loadCurrent()}catch(e){$('status').textContent=e.message}};
$('jsonlFile').onchange=async e=>{const file=e.target.files[0];if(!file)return;try{const rows=(await file.text()).split(/\r?\n/).filter(Boolean).map(JSON.parse);const texts=rows.map(r=>r.text).filter(Boolean);if(!texts.length)throw Error('Aucun champ text trouvé.');await api('/api/import',{text:texts.join('\n\n'),scope:'user',source:'jsonl-import',license:$('sourceLicense').value});$('status').textContent=`${texts.length} textes importés.`;await loadCurrent()}catch(err){$('status').textContent=err.message}};
$('goldFile').onchange=e=>{const f=e.target.files[0];if(f)window.goldText=f.text()};$('goldImport').onclick=async()=>{try{if(!window.goldText)throw Error('Choisissez d’abord le fichier TXT.');const text=await window.goldText;const result=await api('/api/gold/import',{text,license:$('sourceLicense').value});$('goldInfo').textContent=`${result.added} textes importés dans le jeu d’or séparé.`;await updateStats()}catch(e){$('goldInfo').textContent=e.message}};$('goldRepeat').onclick=async()=>{try{const result=await api('/api/gold/repeat',{});$('goldInfo').textContent=`Seconde passe : ${result.added} textes en file.`;await loadCurrent()}catch(e){$('goldInfo').textContent=e.message}};$('goldCompare').onclick=async()=>{try{const result=await api('/api/gold/consistency',{});$('goldInfo').textContent=`Cohérence gold : ${result.disagreement_rate_percent}% de textes en désaccord (${result.disagreements}/200).`}catch(e){$('goldInfo').textContent=e.message}};
$('reviewToggle').onclick=async()=>{const panel=$('reviewPanel');panel.classList.toggle('hidden');if(panel.classList.contains('hidden'))return;try{const r=await api('/api/review');panel.innerHTML='<b>À revoir</b>'+r.items.map(i=>`<button data-id="${i.id}">${esc(i.text.slice(0,180))}</button>`).join('')||'<p>Aucun texte difficile.</p>';panel.querySelectorAll('button').forEach(b=>b.onclick=async()=>{await api('/api/requeue',{text_id:b.dataset.id});panel.classList.add('hidden');await loadCurrent()})}catch(e){panel.textContent=e.message}};
document.addEventListener('keydown',event=>{if($('candidateModal').classList.contains('show')){if(event.key==='Escape')$('candidateModal').classList.remove('show');if(event.key==='Enter'){const first=$('searchResults').querySelector('.result');if(first)first.click()}return}if(document.activeElement.matches('textarea,input,button'))return;const key=event.key.toLowerCase();if(key==='enter'){event.preventDefault();finish('all_good')}else if(key===' '){event.preventDefault();finish('corrected')}else if(key==='p')finish('skip');else if(key==='d')finish('difficult');else if(key==='z')$('undo').click()});
let reaudit=null,reauditIndex=0,reauditAnswers=[];function showReauditTask(){if(!reaudit)return;$('reauditPanel').classList.remove('hidden');const task=reaudit.tasks[reauditIndex];$('reauditProgress').textContent=`Texte ${reauditIndex+1} / ${reaudit.tasks.length}`;$('reauditText').textContent=task.text;$('reauditDecision').value='accept';$('reauditCard').value='';$('reauditReason').value='placed'}$('reauditStart').onclick=async()=>{try{reaudit=await api('/reaudit/start',{});reauditIndex=0;reauditAnswers=[];showReauditTask()}catch(e){$('reauditResult').textContent=e.message}};$('reauditNext').onclick=async()=>{const task=reaudit.tasks[reauditIndex];reauditAnswers.push({task_id:task.task_id,decision:{action:$('reauditDecision').value,card_id:$('reauditCard').value.trim()},reason_code:$('reauditReason').value});reauditIndex++;if(reauditIndex<reaudit.tasks.length){showReauditTask();return}try{const r=await api('/reaudit/finish',{session_id:reaudit.session_id,answers:reauditAnswers});$('reauditPanel').classList.add('hidden');$('reauditResult').textContent=`Ré-audit terminé : ${r.disagreements}/20 désaccords; ${r.file}.`;reaudit=null}catch(e){$('reauditResult').textContent=e.message}};
updateStats();loadCurrent();
</script></body></html>'''


TRAIN_PAGE = r'''<!doctype html><html lang="fr"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Entraîner — Cerveau Éclair</title><style>body{margin:0;background:#10151d;color:#eff5fc;font:20px system-ui;display:grid;min-height:100vh;place-items:center}.panel{max-width:760px;padding:2rem;background:#1b2430;border:1px solid #405064;border-radius:18px}button{font:800 1.5rem system-ui;background:#15865b;color:white;border:0;border-radius:12px;padding:1rem 2rem;cursor:pointer}progress{width:100%;height:18px}#verdict{font-size:1.2rem;color:#9af0c1;min-height:3rem}.muted{color:#bbc9d9}</style><main class="panel"><h1>Entraîner · Cerveau Éclair</h1><p class="muted">Le jeu d’or reste séparé. Seules les annotations utilisateur validées sont entraînées; les lignes de démonstration et le backlog sont exclus. Sans jeu d’or exploitable, aucun score de qualité n’est affiché.</p><button id="start">Entraîner Éclair</button><p class="muted" id="counts">Annotations prises en compte : chargement…</p><p id="phase">Prêt.</p><progress id="progress" max="100" value="0"></progress><p id="verdict" aria-live="polite"></p><pre id="mistakes"></pre><p><button id="back" type="button">Retour aux questions</button> <a href="/" style="color:#9bd3ff">Ouvrir l’annotateur</a></p></main><script>const $=id=>document.getElementById(id);async function poll(){try{const r=await fetch('/api/train/status');const s=await r.json();$('phase').textContent=s.phase;$('progress').value=s.progress;$('verdict').textContent=s.verdict||'';$('mistakes').textContent=(s.mistakes||[]).map(x=>JSON.stringify(x)).join('\n');if(s.running)setTimeout(poll,500);else $('start').disabled=false;const stats=await (await fetch('/api/stats')).json();$('counts').textContent=`Pris en compte : ${stats.annotation_counts.user} texte(s) utilisateur · ${stats.annotation_counts.demo} démonstration (exclus), ${stats.annotation_counts.backlog} backlog (exclus).`}catch(e){$('phase').textContent=e.message}}$('start').onclick=async()=>{ $('start').disabled=true;$('verdict').textContent='';$('phase').textContent='Démarrage du job…';try{const r=await fetch('/api/train',{method:'POST',headers:{'Content-Type':'application/json'},body:'{}'});const result=await r.json();if(!r.ok)throw Error(result.error||`HTTP ${r.status}`);poll()}catch(e){$('phase').textContent=`Erreur de démarrage : ${e.message}`;$('start').disabled=false}};$('back').onclick=()=>window.location.assign(new URL('/',window.location.href).href);poll();</script></html>'''


class Handler(BaseHTTPRequestHandler):
    queue: ClassVar[AnnotationQueue]
    atlas_root: ClassVar[Path]
    lectura_root: ClassVar[Path]
    _engine_cache: ClassVar[dict[str, list[dict[str, object]]]] = {}
    output: ClassVar[Path] = Path("data/annotations/annotations.jsonl")
    reaudit_min_age_days: ClassVar[int] = 3
    reaudit_sessions: ClassVar[dict[str, list[dict[str, object]]]] = {}
    train_state: ClassVar[dict[str, Any]] = {"running": False, "phase": "Prêt.", "progress": 0,
                                              "verdict": "", "mistakes": []}

    def _train_worker(self) -> None:
        try:
            self.train_state.update(running=True, phase="Entraînement CPU…", progress=15, verdict="", mistakes=[])
            model = train_eclair(self.queue.results_path, Path("models/eclair.json"))
            self.train_state.update(phase="Évaluation gold…", progress=75)
            if model["training_mode"] == "données de démonstration":
                verdict = f"Données de démonstration — {model['annotated_texts']}/150 textes; aucun chiffre de qualité publié."
                mistakes = []
            else:
                sample_note = (f"{model['annotated_texts']} textes utilisateur utilisés" +
                               (" (petit échantillon; aucune qualité estimée). " if model["small_sample_warning"] else ". "))
                try:
                    comparison = compare_gold(model, self.queue.root / "gold-pass-1.jsonl")
                    delta = comparison["difference_points"]
                    lead = "meilleur" if delta > 0 else "moins bon" if delta < 0 else "à égalité"
                    verdict = sample_note + f"{lead} de {abs(delta):.2f} points sur {comparison['examples']} décisions gold."
                    mistakes = comparison["mistakes"]
                except (ValueError, FileNotFoundError) as error:
                    verdict = sample_note + f"Verdict indisponible : {error}"
                    mistakes = []
            self.train_state.update(running=False, phase="Terminé.", progress=100, verdict=verdict, mistakes=mistakes)
        except (ValueError, OSError, RuntimeError, json.JSONDecodeError) as error:
            self.train_state.update(running=False, phase="Échec.", progress=0, verdict=str(error), mistakes=[])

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

    def _reaudit_start(self) -> dict[str, object]:
        eligible = self.eligible_for_reaudit()
        if len(eligible) < 20:
            raise ValueError(f"{len(eligible)} annotation(s) ont au moins {self.reaudit_min_age_days} jours ; il en faut 20.")
        chosen = __import__("random").SystemRandom().sample(eligible, 20)
        session_id = secrets.token_urlsafe(24)
        originals, tasks = [], []
        for index, row in enumerate(chosen):
            task_id = f"{session_id[:8]}-{index:02d}"
            originals.append({"task_id": task_id, "text": row["text"], "decision": row.get("decision", {}),
                              "reason_code": row.get("reason_code", "")})
            tasks.append({"task_id": task_id, "text": row["text"], "context_mode": row.get("context_mode", "auto"),
                          "candidates": row.get("candidates", row.get("placements", []))})
        self.reaudit_sessions[session_id] = originals
        return {"session_id": session_id, "tasks": tasks}

    def _reaudit_finish(self, body: dict[str, object]) -> dict[str, object]:
        session_id = body.get("session_id")
        originals = self.reaudit_sessions.pop(session_id, None)
        answers = body.get("answers")
        if originals is None or not isinstance(answers, list) or len(answers) != 20:
            raise ValueError("Session invalide : 20 réponses aveugles sont requises.")
        by_id = {answer.get("task_id"): answer for answer in answers if isinstance(answer, dict)}
        if set(by_id) != {row["task_id"] for row in originals}:
            raise ValueError("Les réponses ne correspondent pas aux 20 textes tirés.")
        totals = {"decision": 0, "card": 0, "reason": 0, "all": 0}
        out = self.output.with_name("reannotations.jsonl")
        out.parent.mkdir(parents=True, exist_ok=True)
        with out.open("a", encoding="utf-8") as stream:
            for old in originals:
                answer = by_id[old["task_id"]]
                first = old["decision"] if isinstance(old["decision"], dict) else {}
                second = answer.get("decision", {})
                action_diff = first.get("action") != second.get("action")
                card_diff = first.get("card_id", "") != second.get("card_id", "")
                reason_diff = old.get("reason_code", "") != answer.get("reason_code", "")
                totals["decision"] += action_diff
                totals["card"] += card_diff
                totals["reason"] += reason_diff
                totals["all"] += action_diff or card_diff or reason_diff
                row = {"schema_version": "1.0", "task_id": old["task_id"], "text": old["text"],
                       "original_decision": first, "repeat_decision": second,
                       "original_reason_code": old.get("reason_code", ""),
                       "repeat_reason_code": answer.get("reason_code", ""),
                       "disagreement": bool(action_diff or card_diff or reason_diff), "source": "reaudit"}
                stream.write(json.dumps(row, ensure_ascii=False) + "\\n")
        return {"disagreements": totals["all"], "disagreement_rate": round(totals["all"] * 5, 1),
                "decision_disagreement_rate": round(totals["decision"] * 5, 1),
                "card_disagreement_rate": round(totals["card"] * 5, 1),
                "reason_disagreement_rate": round(totals["reason"] * 5, 1), "file": out.name}

    def _json(self, status: int, obj: object) -> None:
        payload = json.dumps(obj, ensure_ascii=False).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(payload)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(payload)

    def _engine(self, item: dict[str, object]) -> list[dict[str, object]]:
        key = str(item["id"])
        if key not in self._engine_cache:
            self._engine_cache[key] = analyze(str(item["text"]), self.atlas_root, self.lectura_root)["placements"]
        return self._engine_cache[key]

    def do_GET(self) -> None:
        route = urlparse(self.path).path
        if route == "/":
            body = PAGE.encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(body)
            return
        if route == "/train":
            body = TRAIN_PAGE.encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(body)
            return
        if route == "/api/train/status":
            return self._json(200, self.train_state)
        if route == "/api/stats":
            return self._json(200, self.queue.stats())
        if route == "/api/gold":
            return self._json(200, self.queue.gold_status())
        if route == "/api/current":
            item = self.queue.current()
            if not item:
                return self._json(200, {"item": None})
            engine = self._engine(item)
            progress = self.queue.progress()
            return self._json(200, {"item": {**item, "progress": progress}, "candidates": engine})
        if route == "/api/review":
            return self._json(200, {"items": self.queue.review_items()})
        return self._json(404, {"error": "Route introuvable."})

    def do_POST(self) -> None:
        host = self.headers.get("Host")
        origin = self.headers.get("Origin")
        if origin and host and urlparse(origin).netloc != host:
            return self._json(403, {"error": "Origine différente refusée."})
        try:
            length = int(self.headers.get("Content-Length", "0"))
            if not 0 < length <= 2_000_000:
                raise ValueError("Taille de requête invalide (maximum 2 Mo).")
            body = json.loads(self.rfile.read(length))
            route = urlparse(self.path).path
            if route == "/suggest":
                text = body.get("text", "") if isinstance(body, dict) else ""
                if not isinstance(text, str) or not text.strip():
                    raise ValueError("Le texte à analyser est vide.")
                result = {"candidates": suggest(text, self.atlas_root, self.lectura_root),
                          "atlas_count": len(load_atlas_cards(self.atlas_root)),
                          "reference_commit": "e563bbbdea5553ec62842a0e1a7b214bffeb1fd4"}
            elif route == "/api/train":
                if self.train_state.get("running"):
                    raise ValueError("Un entraînement est déjà en cours.")
                self.train_state.update(running=True, phase="Mise en file…", progress=5, verdict="", mistakes=[])
                threading.Thread(target=self._train_worker, daemon=True).start()
                result = {"started": True}
            elif route == "/reaudit/start":
                result = self._reaudit_start()
            elif route == "/reaudit/finish":
                if not isinstance(body, dict):
                    raise ValueError("Corps de requête invalide.")
                result = self._reaudit_finish(body)
            elif route == "/api/import":
                n = self.queue.add_texts(body.get("text", ""), body.get("scope", "user"), body.get("source", "paste"), body.get("license", "à documenter"))
                result = {"added": n}
            elif route == "/api/click":
                result = {"selection": self.queue.click(body["text_id"], body["candidate"], body["placed"], body.get("reason", "unspecified"))}
            elif route == "/api/undo":
                self.queue.undo(body["text_id"]); result = {"ok": True}
            elif route == "/api/finish":
                item = self.queue._find(body["text_id"])
                result = self.queue.finish(body["text_id"], body["action"], body.get("elapsed_ms", 0), self._engine(item))
            elif route == "/api/candidates":
                item = self.queue._find(self.queue.current()["id"])
                found = search_candidates(body.get("text", item["text"]), body.get("position"),
                                          self.atlas_root, self.lectura_root,
                                          query_text=body.get("query", ""))
                result = {"candidates": found[:5]}
            elif route == "/api/requeue":
                self.queue.requeue(body["text_id"]); result = {"ok": True}
            elif route == "/api/gold/import":
                texts = self.queue.split_texts(body.get("text", ""))
                if len(texts) != 200: raise ValueError(f"Le jeu d’or doit contenir exactement 200 textes (reçu {len(texts)}).")
                n = self.queue.add_texts(body["text"], scope="gold-pass-1", source="gold", license_name=body.get("license", "à documenter"))
                result = {"added": n}
            elif route == "/api/gold/repeat":
                n = self.queue.gold_repeat(); result = {"added": n}
            elif route == "/api/gold/consistency":
                result = self.queue.gold_consistency()
            else:
                return self._json(404, {"error": "Route introuvable."})
            return self._json(200, result)
        except (ValueError, KeyError, TypeError, json.JSONDecodeError, OSError, RuntimeError) as error:
            return self._json(400, {"error": str(error)})

    def log_message(self, fmt: str, *args: object) -> None:
        print("[annotation locale] " + fmt % args)


def main() -> None:
    parser = argparse.ArgumentParser(description="Lancer l'outil d'annotation local hors ligne.")
    parser.add_argument("--host", default="127.0.0.1", help="Par défaut boucle locale seulement")
    parser.add_argument("--port", type=int, default=8765)
    parser.add_argument("--output", type=Path, default=Path("data/annotations"))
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
    Handler.queue = AnnotationQueue(args.output.parent if args.output.name == "annotations.jsonl" else args.output)
    if not Handler.queue.state["items"]:
        demo = (
            "Le TLB traduit une adresse virtuelle à l’aide d’une table de pages.\n\n"
            "Le mot Android apparaît dans la liste des plateformes prises en charge.\n\n"
            "Android gère ici son cycle de vie et ses composants.\n\n"
            "Elle est triste après la nouvelle, puis reprend son chemin.\n\n"
            "La table de pages associe les adresses virtuelles aux cadres physiques.\n\n"
            "La page du livre est tournée sans parler du Web.\n\n"
            "La programmation dynamique mémorise les sous-problèmes déjà calculés.\n\n"
            "Le terme dynamique figure seulement dans le titre.\n\n"
            "CPU-040 apparaît dans un fragment HTML, sans explication du processeur.\n\n"
            "INFO-019 est cité dans un commentaire JavaScript, sans expliquer l’algorithme."
        )
        Handler.queue.add_texts(demo, scope="demo", source="synthetic-demo")
    Handler.output = Handler.queue.results_path
    Handler.reaudit_sessions = {}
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
