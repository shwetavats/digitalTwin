#!/usr/bin/env sh
set -eu

cd "$(dirname "$0")/.."
python3 -m venv .venv
.venv/bin/python -m pip install --upgrade pip
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python scripts/train_model.py

printf '%s\n' "Setup complete. Start with: .venv/bin/python run.py"
