# OncoTwin-BRCA

**An explainable, event-sourced digital twin for longitudinal breast-cancer recurrence-risk monitoring.**

This repository contains a complete final-year software-engineering project: the functional prototype, reproducible model pipeline, synthetic demonstration data, automated tests, architecture and research-paper plan, plus the submission-ready synopsis and presentation.

> **Research prototype only.** OncoTwin-BRCA is not a medical device and must not be used for diagnosis, prognosis, treatment selection, dosage or clinical decision-making. All bundled patient journeys and model-development records are synthetic.

## What is implemented

- A FastAPI and SQLite event-sourced patient-twin backend
- Five longitudinal synthetic breast-cancer patient journeys
- A calibrated extremely-randomised-trees model with a logistic-regression baseline
- Version-linked risk trajectories, confidence, completeness and distribution warnings
- Directional local model explanations with explicit non-causal boundaries
- Canonical event and constrained FHIR R4 `Observation` ingestion
- An append-only audit trail and late-arriving-event handling
- A responsive dashboard, what-if laboratory, model card and report export
- Reproducible model training, Docker configuration and automated tests

## Quick start

Python 3.11 or 3.12 is recommended.

```bash
cd prototype
./scripts/setup.sh
.venv/bin/python run.py
```

Open [http://127.0.0.1:8000](http://127.0.0.1:8000). The interactive API documentation is available at [http://127.0.0.1:8000/api/docs](http://127.0.0.1:8000/api/docs).

## Repository map

| Path | Contents |
|---|---|
| [`prototype/`](prototype/) | Runnable application, model pipeline, tests and technical documentation |
| [`prototype/docs/ARCHITECTURE.md`](prototype/docs/ARCHITECTURE.md) | Event-to-state design, model lifecycle and deliberate constraints |
| [`prototype/docs/RESEARCH_PAPER_PLAN.md`](prototype/docs/RESEARCH_PAPER_PLAN.md) | Defensible research questions, experiments, claims and paper structure |
| [`final_deliverables/`](final_deliverables/) | Synopsis, presentation, PDF exports and shareable prototype archive |
| [`tools/`](tools/) | Reproducible document and slide generation tooling |

## Verification

```bash
cd prototype
.venv/bin/python -m pytest -q
```

The completed handoff passed **11 automated model/API tests** and a headless-Chrome workflow covering dashboard rendering, FHIR ingestion, state advancement, non-persistent what-if analysis, audit history, model-card rendering, report export and the mobile navigation layout.

The bundled held-out metrics are computed on a deterministic **synthetic** teaching cohort. They verify the software and evaluation pipeline; they are not evidence of real-world clinical performance.

## Research-paper positioning

The strongest defensible contribution is the integration and evaluation of a traceable digital-twin architecture—not a clinical-effectiveness claim. The included [research-paper plan](prototype/docs/RESEARCH_PAPER_PLAN.md) defines experiments for deterministic state replay, calibration, explanation stability, failure handling and user comprehension, and clearly separates current software claims from later ethics-approved clinical validation.

## Submission files

- `OncoTwin_BRCA_Project_Synopsis_2026-27.docx` and PDF
- `OncoTwin_BRCA_Project_Presentation_2026-27.pptx` and PDF
- `OncoTwin-BRCA-Functional-Prototype.zip`

Replace the student, roll-number, project-ID and supervisor placeholders in the synopsis and presentation before college submission.
