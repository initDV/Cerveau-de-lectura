import json
import threading
from datetime import datetime, timedelta, timezone
from http.server import ThreadingHTTPServer
from urllib.request import Request, urlopen

from cerveau.annoter import Handler


def test_blind_reannotation_requires_20_old_items_and_reports_disagreement(tmp_path):
    output = tmp_path / "annotations.jsonl"
    old = (datetime.now(timezone.utc) - timedelta(days=5)).isoformat()
    rows = []
    for i in range(20):
        rows.append(
            {
                "schema_version": "1.0",
                "text": f"Cas original {i}",
                "context_mode": "auto",
                "candidates": [],
                "decision": {"action": "accept", "card_id": "CARD-A"},
                "reason_code": "placed",
                "reason": "Sujet expliqué",
                "source": {"kind": "rak_correction", "license": "original"},
                "annotator": "Rak",
                "date": "2026-12-12",
                "created_at": old,
            }
        )
    output.write_text("".join(json.dumps(row) + "\n" for row in rows), encoding="utf-8")
    Handler.output = output
    Handler.reaudit_sessions = {}
    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    base = f"http://127.0.0.1:{server.server_port}"
    try:
        request = Request(
            base + "/reaudit/start", data=b"{}", headers={"Content-Type": "application/json"}
        )
        with urlopen(request) as response:
            session = json.loads(response.read())
        assert len(session["tasks"]) == 20
        assert all("decision" not in task for task in session["tasks"])
        answers = []
        for i, task in enumerate(session["tasks"]):
            answers.append(
                {
                    "task_id": task["task_id"],
                    "decision": {
                        "action": "reject" if i == 0 else "accept",
                        "card_id": "CARD-B" if i == 1 else "CARD-A",
                    },
                    "reason_code": "placed",
                }
            )
        finish = Request(
            base + "/reaudit/finish",
            data=json.dumps({"session_id": session["session_id"], "answers": answers}).encode(),
            headers={"Content-Type": "application/json"},
        )
        with urlopen(finish) as response:
            metrics = json.loads(response.read())
        assert metrics["disagreements"] == 2
        assert metrics["disagreement_rate"] == 10.0
        assert metrics["decision_disagreement_rate"] == 5.0
        assert metrics["card_disagreement_rate"] == 5.0
        assert metrics["reason_disagreement_rate"] == 0.0
        assert (tmp_path / "reannotations.jsonl").is_file()
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=2)
