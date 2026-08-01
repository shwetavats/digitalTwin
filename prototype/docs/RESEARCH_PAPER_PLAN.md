# Research-paper plan built around the prototype

## Recommended positioning

**Working title:** *OncoTwin-BRCA: An Event-Sourced and Explainable Digital-Twin Architecture for Longitudinal Breast-Cancer Recurrence-Risk Monitoring*

The defensible contribution is the integration and evaluation of a versioned digital-twin architecture—not a claim that a synthetic-data model improves clinical care. The paper should present the included model as a reproducible software demonstrator, then distinguish it from any later experiment on governed clinical data.

## Central research question

How can an event-sourced patient digital twin maintain a traceable longitudinal breast-cancer state while exposing calibrated risk, data-quality uncertainty and non-causal model explanations safely enough for research evaluation?

## Candidate contributions

1. A reproducible event-to-state architecture that separates clinical effective time, ingestion time, patient state version and population-model version.
2. A safety-oriented explanation layer that exposes missingness, distribution distance, confidence and local feature sensitivity alongside every output.
3. A constrained FHIR R4 ingestion adapter and audit model suitable for demonstrating interoperability and provenance.
4. An evaluation protocol covering state correctness, model calibration, explanation stability and user comprehension.

## Research questions and experiments

| RQ | Question | Prototype experiment | Reportable measure |
|---|---|---|---|
| RQ1 | Does event replay reconstruct the same state deterministically? | Shuffle receipt order, retain effective times, replay and compare state hashes | reconstruction agreement, state-version correctness |
| RQ2 | Are model outputs discriminative and calibrated? | Locked train/validation/test pipeline; later repeat temporally and externally on governed data | AUROC, AUPRC, Brier, ECE, calibration curve with confidence intervals |
| RQ3 | Are explanations stable under small plausible perturbations? | Repeated one-feature perturbations and rank comparison | rank correlation, top-k agreement, direction consistency |
| RQ4 | Does uncertainty disclosure reduce unsafe interpretation? | Small structured user study comparing output-only and safety-layer views | task accuracy, time, trust calibration, qualitative themes |
| RQ5 | Is the architecture operationally traceable? | Inject late, invalid and FHIR-mapped events | rejection rate, audit completeness, latency, lineage coverage |

## Paper structure

1. **Introduction** — narrow breast-cancer scope, longitudinal fragmentation problem, research gap and contributions.
2. **Related work** — digital twins in oncology, recurrence-risk modelling, interoperability, explainable AI and clinical-AI governance.
3. **Methods** — system boundary, event schema, twin-state projection, model/calibration pipeline, explanation method and safety constraints.
4. **Experimental design** — cohort rules, leakage controls, split strategy, baselines, ablations, subgroup analysis and statistical uncertainty.
5. **Results** — software correctness first; model and explanation results separately; no clinical-effectiveness language.
6. **Discussion** — what the architecture demonstrates, threats to validity, clinical translation requirements and failure modes.
7. **Conclusion** — concise contribution and the next validation step.

## Minimum figures and tables

- System architecture and event-to-prediction sequence.
- Example twin trajectory with state and model versions.
- Reliability/calibration plot and discrimination table.
- Explanation-stability plot or top-k agreement table.
- Failure-mode table covering missing, invalid, out-of-distribution and late-arriving data.
- Comparison with a static non-twin baseline: no event history, no replay, no state version, no audit linkage.

## Claims that are currently supported

- The software reconstructs synthetic patient states from timestamped events.
- Predictions are reproducible, model-versioned and linked to state versions.
- The prototype exposes calibration, quality warnings, audit history and directional local explanations.
- Automated tests and browser checks exercise the principal workflows.

## Claims that must wait

- Clinical validity, superiority to an established recurrence tool, improved outcomes, clinician acceptance, generalisability, or safety in practice.
- Any conclusion based only on the synthetic cohort about real patient subgroups.
- Causal treatment effects or personalised therapy recommendations.

## Path from college paper to stronger submission

For the college paper, report the artifact as a design-science and software-evaluation study, using synthetic model numbers only to verify the pipeline. For a stronger later paper, register the protocol; secure ethics/data approvals; define an index date and five-year label precisely; use patient-level temporal splits; compare against a calibrated logistic baseline; bootstrap confidence intervals; audit missingness and subgroup performance; and perform external validation on an independent governed cohort. METABRIC or TCGA-derived data may support retrospective experiments if licensing, outcome definitions and institutional requirements are satisfied, but neither should be represented as prospective clinical validation.
