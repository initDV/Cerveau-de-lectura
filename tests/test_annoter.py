import json
import threading
from http.server import ThreadingHTTPServer
from urllib.error import HTTPError
from urllib.request import Request, urlopen

from cerveau.annoter import PAGE, Handler


def test_annotation_page_has_no_remote_assets():
    assert "https://" not in PAGE
    assert "http://" not in PAGE
    assert "localStorage" in PAGE
    assert "FileReader" not in PAGE  # import uses native File.text(), not a remote library


def test_local_server_saves_one_jsonl_record(tmp_path):
    output = tmp_path / "annotations.jsonl"
    Handler.output = output
    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    base = f"http://127.0.0.1:{server.server_port}"
    try:
        with urlopen(base + "/") as response:
            assert response.status == 200
            page = response.read().decode()
            assert "1. Votre texte" in page
            assert "3. Votre correction" in page
            assert "Raison" not in page
            assert "Rappel des règles" in page
        with urlopen(base + "/guide") as response:
            assert response.status == 200
            assert "CPU-040" in response.read().decode()
        record = {
            "schema_version": "1.0",
            "text": "Un texte annoté.",
            "context_mode": "auto",
            "candidates": [],
            "decision": {"action": "reject", "card_id": ""},
            "reason_code": "weak_trigger",
            "reason": "Accroche insuffisante.",
            "comment": "Je m’abstiens ici.",
            "source": {"kind": "synthetic", "license": "original"},
            "annotator": "test",
            "date": "2026-12-17",
        }
        request = Request(
            base + "/save",
            data=json.dumps(record).encode(),
            headers={"Content-Type": "application/json"},
        )
        with urlopen(request) as response:
            assert response.status == 200
        stored = [json.loads(line) for line in output.read_text(encoding="utf-8").splitlines()]
        assert len(stored) == 1
        assert {key: value for key, value in stored[0].items() if key != "created_at"} == record
        assert stored[0]["created_at"]
        bad = Request(base + "/save", data=b"{}", headers={"Content-Type": "application/json"})
        try:
            urlopen(bad)
            raise AssertionError("La requête invalide aurait dû être rejetée")
        except HTTPError as error:
            assert error.code == 400
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=2)
