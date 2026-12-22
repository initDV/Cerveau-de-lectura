.PHONY: test lint eval data eclair diagnostic
PYTHON ?= python
LECTURA_REFERENCE_DIR ?= reference/lectura-planificateur

test:
	$(PYTHON) -m pytest

lint:
	ruff check src tests tools

# Banc de référence externe, strictement épinglé ; corpus non copié dans ce dépôt.
eval:
	$(PYTHON) tools/eval/reference.py --lectura-root "$(LECTURA_REFERENCE_DIR)"

data:
	$(PYTHON) tools/donnees/pipeline.py --input data/annotations/annotations.jsonl --gold data/annotations/gold-pass-1.jsonl --output data/splits --seed 20261217

eclair:
	$(PYTHON) -m cerveau.eclair --input data/annotations/annotations.jsonl --output models/eclair.json

diagnostic:
	$(PYTHON) tools/donnees/diagnostic.py --input data/annotations/annotations.jsonl --output data/annotations/dataset-diagnostic.json
