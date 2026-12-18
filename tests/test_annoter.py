import json
import threading
from http.server import ThreadingHTTPServer
from urllib.error import HTTPError
from urllib.request import Request, urlopen

import pytest

from cerveau.annotation_queue import AnnotationQueue
from cerveau.annoter import PAGE, Handler
from tools.donnees.pipeline import read_jsonl


def test_annotation_page_has_click_workflow_and_no_remote_assets():
    assert "https://" not in PAGE
    assert "localStorage" not in PAGE
    assert "Tout est bon" in PAGE and "Valider ma correction" in PAGE
    assert "Raison :" in PAGE and "À revoir" in PAGE


def test_queue_export_decisions_only_after_explicit_validation(tmp_path):
    queue = AnnotationQueue(tmp_path)
    queue.add_texts("Texte test.")
    item = queue.current()
    candidate = {"card_id": "c1", "title": "Fiche", "engine_placed": True, "start": 0, "end": 5}
    queue.click(item["id"], candidate, False, "simple_mention")
    assert not queue.results_path.exists()
    result = queue.finish(item["id"], "corrected", 4100, [candidate])
    assert result["saved"]
    row = json.loads(queue.results_path.read_text().splitlines()[0])
    assert row["elapsed_ms"] == 4100
    assert row["placements"][0]["decision"] == "refused"
    assert row["placements"][0]["reason"] == "simple_mention"


def test_click_export_is_readable_by_data_pipeline_when_license_is_documented(tmp_path):
    queue = AnnotationQueue(tmp_path)
    queue.add_texts("Le TLB traduit une adresse.", license_name="CC-BY-4.0")
    item = queue.current()
    candidate = {"card_id": "tlb", "title": "TLB", "triggers": ["TLB"],
                 "engine_placed": True, "start": 3, "end": 6}
    queue.finish(item["id"], "all_good", 900, [candidate])
    rows = read_jsonl(queue.results_path)
    assert rows[0]["placements"][0]["decision"] == "placed"
    assert rows[0]["source"]["license"] == "CC-BY-4.0"


def test_queue_does_not_save_when_skipped_or_difficult(tmp_path):
    queue = AnnotationQueue(tmp_path)
    queue.add_texts("À passer.\n\nDifficile.")
    first = queue.current()
    queue.finish(first["id"], "skip", 1000, [])
    second = queue.current()
    queue.finish(second["id"], "difficult", 2000, [])
    assert not queue.results_path.exists()
    assert len(queue.review_items()) == 1


def test_queue_adds_candidate_and_tracks_undo(tmp_path):
    queue = AnnotationQueue(tmp_path)
    queue.add_texts("Texte.")
    item = queue.current()
    candidate = {"card_id": "new", "title": "Fiche ajoutée", "engine_placed": False}
    queue.click(item["id"], candidate, True)
    assert queue.current()["selections"]["new"]["kind"] == "added"
    queue.undo(item["id"])
    assert "new" not in queue.current()["selections"]


def test_gold_second_pass_requires_200_completed_and_three_days(tmp_path):
    queue = AnnotationQueue(tmp_path)
    with pytest.raises(ValueError, match="Aucune première passe"):
        queue.gold_repeat()
    queue.add_texts("\n\n".join(f"Gold {i}" for i in range(200)), scope="gold-pass-1")
    with pytest.raises(ValueError, match="Aucune première passe"):
        queue.gold_repeat()


def test_server_home_and_explicit_validation_gate(tmp_path):
    Handler.queue = AnnotationQueue(tmp_path)
    Handler.atlas_root = tmp_path
    Handler.lectura_root = tmp_path
    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    base = f"http://127.0.0.1:{server.server_port}"
    try:
        with urlopen(base + "/") as response:
            page = response.read().decode()
            assert response.status == 200 and "Essayer 10 exemples" in page
        request = Request(base + "/api/import", data=json.dumps({"text": "Un texte."}).encode(), headers={"Content-Type": "application/json"})
        with urlopen(request):
            pass
        request = Request(base + "/api/finish", data=json.dumps({"text_id": Handler.queue.current()["id"], "action": "nonsense"}).encode(), headers={"Content-Type": "application/json"})
        with pytest.raises(HTTPError) as error:
            urlopen(request)
        assert error.value.code == 400
        assert not Handler.queue.results_path.exists()
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=2)
