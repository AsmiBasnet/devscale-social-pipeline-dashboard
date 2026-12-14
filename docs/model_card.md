# Model Card: Draft Acceptance Predictor

> **Simulated data.** The model is trained and tested on synthetic drafts from `generate_data.py` (seed 42). The numbers describe how the method performs inside the simulation, not on real social media content.

## At a glance

| | |
|---|---|
| **Script** | `predict_acceptance.py` |
| **Task** | Binary classification: will a human reviewer **approve this draft as-is** (no edits)? |
| **Chosen model** | Logistic regression (scikit-learn pipeline: one-hot + standard scaling) |
| **Holdout ROC-AUC** | **0.830** |
| **Holdout ECE** | **1.5%** (well calibrated) |
| **Outputs** | `model_evaluation/prediction_metrics.json`, `model_evaluation/calibration_and_discrimination_curves.png` |

## Intended use

- **Primary use:** order the human review queue so reviewers see the drafts most likely to pass first, and estimate expected review workload.
- **Users:** the social media content manager running the review policy in the dashboard.
- **Out of scope:** auto-publishing decisions. Those use the brand score and threshold τ in `policy_model.py`, not this model. It also shouldn't be used for judging reviewer performance or for real content without retraining on real data.

## Data

| Split | Period | Drafts | Accepted as-is |
|---|---|---:|---:|
| Train | Jan 2023 – Dec 2024 | 4,068 | 15.2% |
| Test (forward holdout) | Jan 2025 – Dec 2025 | 2,092 | 16.2% |

Only drafts routed to human review (brand score between 0.50 and τ) have a label, so the model learns from the reviewed population only (see Limitations).

## Features

All features exist **before** the review starts. Nothing about the review itself, the publication or later engagement is used.

| Type | Features |
|---|---|
| Categorical | `platform`, `model_tier_id`, `source_category` |
| Numeric | `observed_brand_score`, `extracted_text_length`, `prompt_tokens`, `completion_tokens`, `token_cost`, `token_ratio`, `hour_of_day`, `day_of_week`, `draft_variation_number` |

The hidden oracle table (true quality) is **never** used as a feature.

## Evaluation (2025 forward holdout)

| Model | ROC-AUC | PR-AUC | Brier | ECE |
|---|---:|---:|---:|---:|
| **Logistic regression** | **0.830** | **0.443** | **0.109** | **0.015** |
| Random forest | 0.821 | 0.407 | 0.113 | 0.040 |
| Gradient boosting (raw) | 0.805 | 0.370 | 0.117 | 0.042 |
| Gradient boosting (calibrated) | 0.815 | 0.383 | 0.114 | 0.028 |

- **Why logistic regression:** it's the best on every metric, the simplest to explain, and the best calibrated, which matters because the probabilities feed workload estimates.
- **PR-AUC context:** with a 16% base rate, a random model scores about 0.16, so 0.44 is roughly 2.7× better than chance.
- **Temporal split:** training on earlier years and testing on a later one mimics real deployment and avoids leaking future patterns into training.

## Limitations & risks

1. **Selection bias.** Labels exist only for drafts sent to review. Changing τ changes who gets reviewed, so the model should be re-checked whenever the threshold moves.
2. **Simulated relationships.** The link between brand score and acceptance comes from the simulator's design. A real scorer may relate to reviewer judgement very differently.
3. **No text understanding.** Features describe the draft (length, tokens, tier), not its content. A real system would likely add text embeddings.
4. **Stationarity.** The simulation has no drift in tone, topics or reviewer standards. Real deployments need monitoring and periodic retraining.
5. **Fairness.** Not applicable in the usual sense (no people are scored), but reviewer-level effects aren't modelled, so the model shouldn't be used to compare reviewers.

## How to reproduce

```bash
python generate_data.py
python predict_acceptance.py          # default split: 2025-01-01
python predict_acceptance.py --split_date 2024-07-01   # try another cutoff
```
