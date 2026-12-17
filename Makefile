.PHONY: test lint eval data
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
	$(PYTHON) tools/donnees/pipeline.py --input data/annotations.jsonl --gold data/gold/or.jsonl --output data/splits --seed 20261217
