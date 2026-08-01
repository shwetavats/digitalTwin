# OncoTwin-BRCA functional research prototype

OncoTwin-BRCA is a final-year software-engineering prototype of an **event-sourced digital twin for longitudinal breast-cancer recurrence-risk monitoring**. It combines a versioned patient state, calibrated machine-learning inference, transparent local feature attribution, FHIR R4 Observation ingestion, an audit trail, and an interactive browser dashboard.

> **Research prototype only.** It is not a medical device and must not be used for diagnosis, prognosis, treatment selection, dosage, or clinical decision-making. The included patients and model-development cohort are synthetic.

## Run locally

Python 3.11 or 3.12 is recommended.

```bash
cd prototype
./scripts/setup.sh
.venv/bin/python run.py
```

Open <http://127.0.0.1:8000>. Interactive API documentation is at <http://127.0.0.1:8000/api/docs>.

The setup step creates a virtual environment, installs pinned dependencies, and reproducibly trains the bundled synthetic demonstration model. On first application start, the database is created and five synthetic patient journeys are seeded automatically.

## Demonstrable workflows

- Select one of five synthetic patient twins and inspect its reconstructed state.
- Follow the calibrated risk trajectory across every dated observation.
- Inspect completeness, out-of-distribution warnings, confidence, model version, and local feature contributions.
- Append a validated canonical observation; the twin advances and a new prediction is recorded.
- Submit the same observation as a FHIR R4 `Observation` and inspect its canonical mapping.
- Run a non-persistent what-if sensitivity check without modifying the stored twin.
- Inspect the event history and append-only audit log.
- Review the registered model card, held-out metrics, subgroup checks, and calibration curve.
- Export a self-contained research report for the selected synthetic twin.
- Reset all demonstration data to its deterministic initial state.

## Architecture at a glance

```text
Browser dashboard
      │ REST / JSON
      ▼
FastAPI boundary ── FHIR adapter ── validation
      │
      ├── Twin service ── SQLite event, prediction and audit store
      │
      └── Registered calibrated tree-ensemble model
                ├── quality / distribution checks
                └── local one-feature ablation explanations
```

The population model is immutable at runtime. Patient events update only the individual twin state and trigger inference; retraining is an offline, governed operation.

## Commands

```bash
make test       # isolated model and API tests
make train      # rebuild model artifact, metadata and synthetic cohort
make reset      # restore five deterministic demo twins
make run        # start on 127.0.0.1:8000
```

To use another port: `ONCOTWIN_PORT=8080 .venv/bin/python run.py`. To protect data endpoints during a networked demonstration, set `ONCOTWIN_API_TOKEN` and supply it as `X-Research-Token` or a Bearer token. The bundled browser UI is intended for local, token-free demonstration.

## Container option

```bash
docker compose up --build
```

SQLite state is retained in the named `oncotwin-data` volume.

## Project map

- `app/main.py` — API routes, application lifecycle, security headers and UI serving
- `app/services/twin.py` — event projection, versioning, inference and audit behaviour
- `app/services/fhir.py` — constrained FHIR R4 Observation adapter
- `app/ml/train.py` — deterministic cohort, tree ensemble, train/validation/test split, calibration and model card
- `app/ml/inference.py` — inference, quality gates and local explanations
- `app/static/` — responsive no-build dashboard
- `tests/` — model, event-state and API contract tests
- `docs/` — architecture, acceptance criteria and research/clinical boundary
- `artifacts/` — reproducible registered model and metadata

## Scientific interpretation

The displayed probability is a calibrated model output on a synthetic teaching cohort, not a validated patient prognosis. Explanation bars show how replacing one current feature with its development-set median changes the raw model log-odds. They are directional model-behaviour diagnostics—not SHAP values, biological mechanisms, or causal effects. A publishable clinical study would still require governed real-world data, temporal/external validation, bias analysis, a prespecified protocol, and appropriate ethics review.
