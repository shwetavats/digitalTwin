# Prototype acceptance criteria

The prototype is considered complete when all criteria below are satisfied.

## Functional

- [x] Five deterministic, clearly labelled synthetic breast-cancer patient journeys are available.
- [x] Each patient state is rebuilt from timestamped append-only events and has an incrementing state version.
- [x] Each accepted event triggers a stored, versioned model output and audit entries.
- [x] Validated canonical JSON and a constrained FHIR R4 Observation mapping are supported.
- [x] Current risk, longitudinal trajectory, confidence, completeness, warnings and explanations are visible.
- [x] What-if analysis does not mutate the twin and includes a non-causal warning.
- [x] A model card exposes held-out discrimination, calibration, subgroup checks and limitations.
- [x] A selected twin can be exported as a self-contained HTML research report.
- [x] The demonstration can be reset to its original state.

## Engineering

- [x] API, domain services, persistence, model code and UI are separated by responsibility.
- [x] SQLite transactions, foreign keys, indexed time ordering and rollback behaviour are used.
- [x] Input schemas reject extra canonical fields and unsupported feature ranges.
- [x] Every prediction records model version, state version, feature snapshot and explanation payload.
- [x] Reproducible setup, pinned dependencies, a container recipe and automated tests are included.
- [x] Security headers, constrained CORS and optional token protection are implemented.
- [x] The UI is responsive and requires no frontend build tool or external CDN.

## Safety and research integrity

- [x] Synthetic data and research-only status are prominent throughout the interface and report.
- [x] The system produces no diagnosis, therapy, drug, dosage or treatment recommendation.
- [x] Local explanations and what-if results are explicitly described as non-causal.
- [x] Missingness and distribution-distance warnings are surfaced rather than hidden.
- [x] Runtime patient updates cannot retrain or silently replace the population model.

## Verification evidence

Run `make test`, then open the application and exercise the add-event, FHIR, what-if, audit, model-card, report and reset flows. The exact automated test count and results are recorded in the final project handoff.
