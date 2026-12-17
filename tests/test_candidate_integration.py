import json
import os
import threading
from http.server import ThreadingHTTPServer
from pathlib import Path
from urllib.request import Request, urlopen

import pytest

from cerveau.annoter import Handler
from cerveau.candidats.atlas import load_atlas_cards, suggest


@pytest.mark.skipif(
    not os.environ.get("LECTURA_ATLAS_DIR") or not os.environ.get("LECTURA_REFERENCE_DIR"),
    reason="checkouts externes épinglés disponibles uniquement en CI/intégration",
)
def test_reference_proposes_cpu040_from_atlas_but_not_incidental_info019():
    atlas = Path(os.environ["LECTURA_ATLAS_DIR"])
    lectura = Path(os.environ["LECTURA_REFERENCE_DIR"])
    assert len(load_atlas_cards(atlas)) >= 450
    placed = suggest(
        "Le TLB traduit une adresse virtuelle via les tables de pages et un cadre physique.",
        atlas,
        lectura,
    )
    assert any(item["card_id"] == "cpu-040-tlb-traduction-adresse" for item in placed)
    incidental = suggest(
        "INFO-019 apparaît comme commentaire dans un fichier JavaScript.", atlas, lectura
    )
    assert not any(item["card_id"] == "info-019-programmation-dynamique" for item in incidental)


def test_annotation_endpoint_returns_atlas_candidates_when_checkouts_are_available():
    if not os.environ.get("LECTURA_ATLAS_DIR") or not os.environ.get("LECTURA_REFERENCE_DIR"):
        pytest.skip("checkouts externes épinglés absents")
    Handler.atlas_root = Path(os.environ["LECTURA_ATLAS_DIR"])
    Handler.lectura_root = Path(os.environ["LECTURA_REFERENCE_DIR"])
    Handler.output = Path("/tmp/cerveau-test-annotations.jsonl")
    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        request = Request(
            f"http://127.0.0.1:{server.server_port}/suggest",
            data=json.dumps(
                {
                    "text": "Le TLB traduit une adresse virtuelle par les tables de pages et un cadre physique."
                }
            ).encode(),
            headers={"Content-Type": "application/json"},
        )
        with urlopen(request) as response:
            result = json.loads(response.read())
        assert result["atlas_count"] >= 450
        assert any(
            row["card_id"] == "cpu-040-tlb-traduction-adresse" for row in result["candidates"]
        )
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=2)
