import json
import threading
import time
from http.server import ThreadingHTTPServer
from urllib.request import Request, urlopen

from cerveau.annotation_queue import AnnotationQueue
from cerveau.annoter import TRAIN_PAGE, Handler


def test_demo_import_is_not_recycled_and_real_counter_excludes_demo(tmp_path):
    queue = AnnotationQueue(tmp_path)
    text = "Passage de démonstration unique."
    assert queue.add_texts(text, scope="demo", source="synthetic-demo") == 1
    assert queue.add_texts(text, scope="demo", source="synthetic-demo") == 0
    assert queue.add_texts("Passage de démonstration unique.\n\nNouveau texte de démonstration.", scope="demo") == 1
    item = queue.current()
    candidate = {"card_id": "demo", "title": "Demo", "engine_placed": True}
    queue.finish(item["id"], "all_good", 500, [candidate])
    counts = queue.stats()["annotation_counts"]
    assert counts["user"] == 0 and counts["demo"] == 1


def test_train_page_posts_json_and_reports_http_errors():
    assert "headers:{'Content-Type':'application/json'},body:'{}'" in TRAIN_PAGE
    assert "if(!r.ok)throw Error" in TRAIN_PAGE
    assert "annotation_counts.user" in TRAIN_PAGE
    assert "annotation_counts.demo" in TRAIN_PAGE
    assert "annotation_counts.backlog" in TRAIN_PAGE
    assert "id=\"back\"" in TRAIN_PAGE
    assert "window.location.assign(new URL('/',window.location.href).href)" in TRAIN_PAGE


def test_training_button_starts_background_job(tmp_path, monkeypatch):
    Handler.queue = AnnotationQueue(tmp_path)
    Handler.train_state = {"running": False, "phase": "Prêt.", "progress": 0, "verdict": "", "mistakes": []}
    monkeypatch.setattr(Handler, "_train_worker", lambda self: self.train_state.update(
        running=False, phase="Test terminé", progress=100))
    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    base = f"http://127.0.0.1:{server.server_port}"
    try:
        request = Request(base + "/api/train", data=b"{}", headers={"Content-Type": "application/json"})
        with urlopen(request) as response:
            assert json.loads(response.read()) == {"started": True}
        for _ in range(50):
            with urlopen(base + "/api/train/status") as response:
                state = json.loads(response.read())
            if state["phase"] == "Test terminé":
                break
            time.sleep(0.01)
        assert state["phase"] == "Test terminé"
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=2)
