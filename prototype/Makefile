.PHONY: setup train run test reset

setup:
	python3 -m venv .venv
	.venv/bin/python -m pip install --upgrade pip
	.venv/bin/python -m pip install -r requirements.txt
	.venv/bin/python scripts/train_model.py

train:
	.venv/bin/python scripts/train_model.py

run:
	.venv/bin/python run.py

test:
	.venv/bin/python -m pytest -q

reset:
	.venv/bin/python scripts/reset_demo.py
