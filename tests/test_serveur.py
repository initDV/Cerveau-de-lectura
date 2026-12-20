import http.client
import json
import threading

from atlas_fixture import write_complete_atlas

from cerveau.serveur import LocalTestService, make_server


class FakeEncoder:
    model_sha256 = "fake-model"
    tokenizer_version = "fake-tokenizer-v1"
    tokenizer_sha256 = "fake-tokenizer-sha"

    def embed(self, text, *, role):
        return [float(len(text)), 1.0]


def test_status_does_not_report_empty_folder_as_atlas_version(tmp_path):
    atlas = tmp_path / "empty-atlas"
    atlas.mkdir()
    service = LocalTestService(atlas, tmp_path / "index.json", tmp_path / "feedback.jsonl", FakeEncoder(), tmp_path / "export.jsonl")
    status = service.status()
    assert status["atlas_sha256"] is None
    assert "packs-index.json absent" in status["atlas_message"]


def test_local_server_analysis_verdict_and_redacted_report(tmp_path):
    atlas = tmp_path / "atlas"
    write_complete_atlas(atlas, [{"id": "card-1", "title_fr": "Sujet", "triggers": ["Sujet"]}])
    service = LocalTestService(atlas, tmp_path / "index.json", tmp_path / "feedback.jsonl", FakeEncoder(), tmp_path / "export.jsonl")
    server = make_server(0, service)
    assert server.server_address[0] == "127.0.0.1"
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    connection = http.client.HTTPConnection("127.0.0.1", server.server_address[1], timeout=3)
    try:
        connection.request("GET", "/", headers={"Host": "evil.example"})
        assert connection.getresponse().status == 403

        connection.request("GET", "/api/status")
        status = json.loads(connection.getresponse().read())
        assert status["weights_loaded"] is True
        assert status["index_state"] == "absent"

        body = json.dumps({"text": "# B - test\nTexte synthétique de test"})
        connection.request("POST", "/api/analyze", body, {"Content-Type": "application/json"})
        analyzed = json.loads(connection.getresponse().read())
        assert len(analyzed["results"]) == 1
        assert analyzed["results"][0]["line"] == 2
        assert analyzed["results"][0]["group"] == "B"
        assert analyzed["results"][0]["top3"][0]["id"] == "card-1"
        assert analyzed["results"][0]["decision"] == "à vérifier"
        assert analyzed["results"][0]["top1_top2_gap"] is None
        assert analyzed["results"][0]["near_top1_count"] == 1
        assert analyzed["results"][0]["ranking_uncertain"] is False

        body = json.dumps({"phrase": "Texte synthétique pour l'API", "selected_card_id": "card-1"})
        connection.request("POST", "/api/v1/second-opinion", body, {"Content-Type": "application/json"})
        opinion = json.loads(connection.getresponse().read())["results"][0]
        assert opinion["top3"][0]["id"] == "card-1"
        assert opinion["near_top1_count"] == 1
        assert opinion["second_opinion"]["status"] == "à vérifier"
        assert opinion["second_opinion"]["selected_in_top3"] is True
        assert not (tmp_path / "feedback.jsonl").exists()

        body = json.dumps({"phrases": ["Un", {"phrase": "Deux", "selected_card_id": "other"}]})
        connection.request("POST", "/api/v1/second-opinion", body, {"Content-Type": "application/json"})
        batch = json.loads(connection.getresponse().read())["results"]
        assert len(batch) == 2
        assert batch[1]["second_opinion"]["selected_in_top3"] is False

        body = json.dumps({"line": 2, "verdict": "top1_correct"})
        connection.request("POST", "/api/verdict", body, {"Content-Type": "application/json"})
        assert json.loads(connection.getresponse().read())["saved"] is True
        saved = (tmp_path / "feedback.jsonl").read_text(encoding="utf-8")
        assert "Texte synthétique" not in saved

        connection.request("POST", "/api/export", "{}", {"Content-Type": "application/json"})
        exported = json.loads(connection.getresponse().read())
        rows = [json.loads(line) for line in (tmp_path / "export.jsonl").read_text(encoding="utf-8").splitlines()]
        assert exported["rows"] == 1
        assert rows[0]["text"] == "Texte synthétique de test"
        assert rows[0]["group"] == "B"
        assert rows[0]["verdict"] == "top1_correct"
        assert "score" in rows[0]["top3"][0]

        connection.request("POST", "/api/report",  json.dumps({"examples": [2]}), {"Content-Type": "application/json"})
        report = json.loads(connection.getresponse().read())
        assert report["counts"]["top1_correct"] == 1
        assert report["examples"][0]["line"] == 2
        assert "text" not in report["examples"][0]
        assert "Texte synthétique" not in json.dumps(report)
    finally:
        connection.close()
        server.shutdown()
        server.server_close()
        thread.join(timeout=2)
