# Architecture and design rationale

## System context

OncoTwin-BRCA demonstrates the **software architecture** of a breast-cancer digital twin. The twin is not a 3-D organ model. It is a versioned computational representation of selected patient variables, reconstructed from longitudinal events and linked to reproducible model outputs.

```mermaid
flowchart LR
    U["Student / research user"] --> UI["Responsive browser dashboard"]
    UI --> API["FastAPI REST boundary"]
    FHIR["FHIR R4 Observation"] --> MAP["Constrained mapping + validation"] --> API
    API --> TWIN["Twin service"]
    TWIN --> DB[("SQLite event store")]
    TWIN --> MODEL["Registered calibrated model"]
    MODEL --> QUALITY["Completeness + distribution checks"]
    MODEL --> EXPLAIN["Local feature ablation"]
    TWIN --> AUDIT["Append-only audit log"]
```

## State transition

1. A canonical or mapped FHIR observation is schema-validated.
2. Domain validation normalises the value and enforces the supported research range.
3. The event is appended with effective time, received time, source and schema version.
4. All events up to that effective time are ordered and projected over the patient baseline.
5. The registered model imputes any missing values, evaluates quality, calibrates the score and creates local attributions.
6. The prediction stores its state version, model version, complete feature snapshot and warnings.
7. Audit records make ingestion and derived output traceable. A late historical event is retained at its effective time and triggers a fresh current-state prediction at receipt time.

Old events remain intact. A late-arriving historical event can therefore be used to reconstruct the state at its own effective time without overwriting provenance.

## Data model

| Table | Purpose | Key traceability fields |
|---|---|---|
| `patients` | Synthetic identity and minimal baseline | patient ID, baseline JSON, timestamps |
| `events` | Immutable clinical observations | effective/received times, source, payload, schema version |
| `predictions` | Derived risk snapshots | event ID, state/model versions, feature and explanation JSON |
| `audit_log` | Human-readable system actions | patient ID, action, timestamp, detail JSON |

## Model lifecycle

The training script generates a deterministic synthetic METABRIC-style cohort and uses patient-level stratified train/validation/test partitions. An extremely-randomised-trees candidate is calibrated on untouched validation predictions using Platt scaling. A class-weighted logistic-regression baseline and the candidate are evaluated on the held-out test set with AUROC, AUPRC, Brier score, expected calibration error, classification metrics and simple age/ER subgroup slices.

At runtime, median imputation is disclosed through completeness warnings. Distribution distance is approximated with the largest absolute development-set z-score. Local explanation values are raw-model log-odds changes produced by replacing one feature at a time with its training median. This is interpretable and dependency-light, but it is not causal and is not claimed to be SHAP.

## Deliberate constraints

- The FHIR adapter accepts only `Observation`; a production integration would use authenticated bundles, profiles, terminology services and consent controls.
- SQLite is appropriate for a single-machine demonstration, not a multi-site clinical deployment.
- The synthetic model supports software validation only; its numerical metrics are not clinical evidence.
- Authentication is optional for local demonstration and would need institutional identity, role controls and encrypted infrastructure in a real study.
- The five-year output is a fixed research target; treatment and survival simulation are excluded.

## Research extension path

A defensible paper can evaluate event-sourced state reconstruction, uncertainty visibility, explanation stability, data-latency handling and clinician/user comprehension. Clinical performance claims require a separate, ethics-approved study on governed data with temporal and external validation.
