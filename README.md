# AI-Drafted Social Content: Human-in-the-Loop Review Policy

**Decision-support analytics for a simulated autonomous social media content pipeline**

[![CI](https://github.com/AsmiBasnet/devscale-social-pipeline-dashboard/actions/workflows/ci.yml/badge.svg)](https://github.com/AsmiBasnet/devscale-social-pipeline-dashboard/actions/workflows/ci.yml)
![Python](https://img.shields.io/badge/python-3.10%2B-blue)
![Streamlit](https://img.shields.io/badge/dashboard-Streamlit-ff4b4b)
![Data](https://img.shields.io/badge/data-simulated-orange)

> **All data in this project is simulated.** "DevScale" is a fictional B2B developer-tools startup. Its sources, AI drafts, reviewers, posts, engagement and finances come from a seeded, reproducible simulator. The project shows the analytics and decision method; it makes no claims about any real company.

Built by **Asmi Basnet** for the **SPS Corps Analytics Initiative**, M.S. in Analytics, Saint Louis University.

---

## Project timeline

| When | Milestone |
|---|---|
| Oct 12, 2026 | Course brief and data-generation specification ([docs/phase_4_data_generating_specification.md](docs/phase_4_data_generating_specification.md)) |
| Oct 15, 2026 | Project proposal ([docs/SPS_Corps_Analytics_Project_Proposal.md](docs/SPS_Corps_Analytics_Project_Proposal.md)) |
| Oct 25–26, 2026 | Simulator, schema and first dashboard; repository published |
| Dec 9, 2026 | v1.1: shared policy model, NEV correction, dashboard rebuild, tests and CI |
| Dec 2026 | v1.2: sensitivity analysis, review-queue prioritization, new dashboard pages, documentation |

## The question

A three-person marketing team uses LLMs to turn industry articles into LinkedIn and X posts. Each draft gets an automatic brand-safety score. The team has to decide:

> **Which AI-written posts should publish automatically, and which need a human reviewer?**

If they review everything, the queue grows as volume grows and timely posts go stale. If they auto-publish everything, hallucinations and off-brand posts go out under the company's name. The lever is an **auto-approval threshold τ**: drafts scoring ≥ τ publish directly, drafts between 0.50 and τ go to a reviewer, and drafts below 0.50 are discarded.

**Objective:** maximise 3-year Net Economic Value (NEV) subject to
- brand incidents ≤ **5 per 1,000 posts**
- reviewer time ≤ **15 hours/week**
- review queue wait ≤ **4 hours**

## Dashboard

![Dashboard demo: moving the threshold, scaling volume, and the Sensitivity and Review queue pages](docs/images/dashboard_demo.gif)

![Review policy page](docs/images/dashboard_policy.png)

![Growth tab](docs/images/dashboard_scaling.png)

Three settings (threshold, draft volume, share of drafts from the advanced model) drive every number and chart. The main page states what the chosen policy does in one sentence, marks any broken limit in red, and suggests a threshold. Tabs cover the trade-off, growth, model mix, history, the prediction model, the money, and the assumptions. Three more pages: **Sensitivity**, **Review queue** and **About**.

## Key findings (simulated)

| | Review everything | τ = 0.50 | **τ = 0.80 (recommended)** | τ = 0.90 |
|---|---|---|---|---|
| Auto-approved | 0% | 80.8% | **26.6%** | 10.7% |
| Reviewer hours / week | 8.4 | 0.0 | **6.4** | 7.7 |
| Incidents per 1,000 posts | 1.00 | 35.75 (over the limit) | **2.84** | 1.28 |
| 3-year NEV | $2.11M | $1.72M | **$2.08M** | $2.11M |
| Still within limits at 1.5× volume? | No (7.3 h wait) | No | **Yes (3.3 h wait)** | No (5.3 h wait) |

1. **τ = 0.80 is the robust default.** At today's volume, every threshold from 0.75 up meets the limits and NEV varies by only ~1.5%, because review is cheap compared with lead value. τ = 0.80 is the best threshold that **still works after 50% growth**, where full review and τ ≥ 0.85 exceed the 4-hour queue limit. It also cuts reviewer time by 23% today.
2. **About 1.5× volume is the ceiling for the current team.** At 2× volume no threshold satisfies all three limits, so the team would need more reviewers or better drafts.
3. **A better drafting model pays off.** Moving fully to the advanced tier costs about $60 more in tokens over 3 years and adds ~$443k NEV, through higher quality, more auto-approvals and fewer review hours. This depends on the simulated quality gap, so it should be piloted on real drafts first.
4. **Acceptance can be predicted before review.** A logistic regression trained on 2023–24 predicts whether 2025 drafts are accepted as-is (ROC-AUC 0.83, ECE 1.5%), using only information available before review.

Full write-up: [docs/Final_Decision_Support_Report.md](docs/Final_Decision_Support_Report.md)

## How it works

```mermaid
flowchart LR
    A[Industry sources<br/>RSS, blogs, PR] --> B[LLM drafting<br/>standard / advanced tier]
    B --> C[Brand-safety score S]
    C -->|S ≥ τ| D[Auto-publish]
    C -->|0.50 ≤ S < τ| E[Human review queue<br/>approve / edit / reject]
    C -->|S < 0.50| F[Discard]
    E --> D
    D --> G[Engagement & leads<br/>1h, 24h, 72h, 168h]
    D --> H[Brand incidents]
    G & H --> I[(Financial ledger<br/>NEV)]
```

| Stage | Script | What it does |
|---|---|---|
| 1. Simulate | `generate_data.py` | Seeded 3-year simulation: 8,205 cases, 11,358 drafts, 6,160 reviews, 7,855 posts, 70,337 process events and a reconciled financial ledger. Exports SQLite and CSV. Includes a hidden **oracle** table with each draft's true quality, used for counterfactuals. |
| 2. Validate | `validate_database.py` | 31 checks: primary and foreign keys, event chronology, value ranges, routing rules, and dollar-for-dollar ledger reconciliation. |
| 3. Predict | `predict_acceptance.py` | Forward temporal holdout (train 2023–24, test 2025) with only pre-review features. Compares logistic regression, random forest and gradient boosting on discrimination and calibration. |
| 4. Simulate policies | `policy_model.py` | **One shared what-if engine.** Expected-value counterfactuals over τ, volume and model mix, with constraint checks and the decision rule. |
| 5. Scenarios | `run_scenarios.py` | Batch sweeps plus a τ × volume robustness grid, written to CSV and a 4-panel chart. |
| 6. Decide | `app.py` | Interactive Streamlit dashboard built on the same engine, so the screen always matches the exports. |

**Decision rule:** keep thresholds that meet all three limits, then choose the lowest τ whose NEV is within 1% of the best feasible NEV. You get the same economics with faster publishing and fewer reviewer hours.

## Run it

```bash
git clone https://github.com/AsmiBasnet/devscale-social-pipeline-dashboard.git
cd devscale-social-pipeline-dashboard
pip install -r requirements.txt

python tools/pack_database.py unpack   # fastest: rebuild the committed database from data/db_chunks/
# ...or regenerate it from scratch:
python generate_data.py          # ~5 s, simulates 3 years and writes data_exports/*.csv
python build_database.py         # ~1 s, streams the CSVs into a keyed, indexed SQLite database in chunks
python validate_database.py      # 31 integrity checks
python predict_acceptance.py     # model evaluation -> model_evaluation/
python run_scenarios.py          # policy sweeps -> scenario_results/
pytest -q                        # unit tests for the policy model
streamlit run app.py             # dashboard at http://localhost:8501
```

The dashboard rebuilds the database from the committed chunks on first launch (or generates it if they're missing), so it deploys to [Streamlit Community Cloud](https://streamlit.io/cloud) with no extra steps (main file: `app.py`).

## The SQLite database

The database ships with the repo as compressed, checksummed chunks in [`data/db_chunks/`](data/db_chunks/) (44 MB → 7.5 MB).

| Step | Tool | What it does |
|---|---|---|
| Build | `build_database.py` | Streams `data_exports/*.csv` into SQLite **in chunks of 20,000 rows** (one transaction per chunk), so memory stays flat for much larger runs. Adds column types, primary keys, enforced foreign keys, 22 indexes and the analytical views, then runs `integrity_check`, `foreign_key_check` and row-count checks before atomically replacing the file. |
| Pack | `tools/pack_database.py pack` | Gzips the database deterministically and splits it into parts of at most 20 MB (GitHub rejects files over 100 MB). A `manifest.json` stores a SHA-256 for every part and for the original file. |
| Unpack | `tools/pack_database.py unpack` | Joins the parts, checks every checksum and rebuilds a byte-identical database. |
| Verify | `tools/pack_database.py verify` | Confirms the committed chunks are complete and unmodified (runs in CI). |

The build is deterministic: the same CSVs and chunk size give a byte-identical file, so re-running it doesn't create spurious changes to the committed chunks. After regenerating the data, run `build_database.py` then `tools/pack_database.py pack` to refresh them.

## Repository layout

```
├── app.py                    Streamlit dashboard
├── policy_model.py           Shared policy simulation engine
├── generate_data.py          Synthetic data generator (seeded)
├── build_database.py         Chunked CSV → SQLite loader with keys, indexes and checks
├── validate_database.py      Integrity & reconciliation audit
├── predict_acceptance.py     Acceptance prediction & calibration
├── run_scenarios.py          Batch scenario analysis
├── schema.sql                Relational schema (PostgreSQL DDL, constraints, views)
├── data_exports/             CSV export of every table
├── data/db_chunks/           The SQLite database as checksummed, compressed chunks
├── model_evaluation/         Metrics JSON + ROC / PR / calibration plots
├── scenario_results/         Scenario CSVs + 4-panel summary chart
├── tests/                    pytest suite
└── docs/
    ├── Final_Decision_Support_Report.md
    ├── SPS_Corps_Analytics_Project_Proposal.md / .html
    ├── phase_4_data_generating_specification.md
    ├── course-materials/     Prompt templates and memo provided for the course
    └── archive/              Earlier proposal drafts
```

## Assumptions & limitations

- **Synthetic data.** Distributions are calibrated to published benchmarks where possible (e.g. CMI 2025 B2B study, LLM token prices), but there's no real operating data behind them. Treat results as a demonstration of the method, not external evidence.
- **Reviewer behaviour** follows fixed quality cut-offs (approve ≥ 0.78, edit 0.58–0.78, reject < 0.58). Review minutes per action are measured from the simulated log.
- **Queue wait** is a congestion heuristic, not a fitted queueing model, so the 1.5× ceiling is approximate.
- **Incident rates and costs** are assumptions; real PR-incident data is proprietary.
- **Model-tier effect** uses the simulated quality gap (+0.076). The real gap would need an A/B test.
- The Phase 4 spec planned up to ~1.6M drafts. The delivered default run is 3 years at 11,358 drafts so it builds in seconds. Use `--days` to change the horizon.

## More analysis & docs

| | |
|---|---|
| [Notebook walkthrough](notebooks/walkthrough.ipynb) | The whole analysis in six steps with charts, readable directly on GitHub (rebuild with `python notebooks/build_walkthrough.py`) |
| [Decision memo](docs/decision_memo.md) | One-page recommendation for a non-technical manager |
| [Sensitivity analysis](sensitivity_analysis.py) | Does τ = 0.80 survive a noisier scorer or different cost assumptions? Results in `sensitivity_results/` |
| [Data dictionary](docs/data_dictionary.md) | All 11 tables and 108 columns, with keys, allowed values and an ER diagram (rebuilt by `tools/build_data_dictionary.py`) |
| [Model card](docs/model_card.md) | Intended use, features, holdout metrics and limitations of the acceptance predictor |
| Sensitivity page | Dashboard sidebar → **Sensitivity**: move scorer accuracy and cost sliders and watch the recommended τ respond |
| Review queue page | Dashboard sidebar → **Review queue**: ranking the review queue by predicted acceptance clears publishable drafts **15% sooner** than first-come-first-served (2025 replay; [`queue_prioritizer.py`](queue_prioritizer.py)) |
| About page | Dashboard sidebar → **About**: project summary, timeline and author |
| Downloads | The Trade-off tab's threshold table can be downloaded as CSV, and the selected policy as JSON |
| `python run_all.py` | Runs the whole pipeline (data → validation → model → scenarios → sensitivity → docs → tests) in about 20 seconds |
| Codespaces | **Code → Codespaces → Create** opens a ready-to-run environment (`.devcontainer/`), with the dashboard forwarded on port 8501 |

**Sensitivity headline (simulated):** halving or doubling lead value, incident cost or reviewer pay doesn't change the growth-ready threshold (0.80 at 1.5× volume). Scorer accuracy does: if the brand scorer's errors are 50% larger than simulated, τ = 0.80 exceeds the incident cap and the threshold should rise to 0.85–0.90. Measuring the scorer on real drafts is the first thing to validate.

![Sensitivity analysis](sensitivity_results/sensitivity_summary.png)

## Changelog

**v1.2 (Dec 2026):** notebook walkthrough, dashboard demo GIF, chunked SQLite build with keys and indexes, database committed as checksummed chunks, Sensitivity and Review queue dashboard pages, editorial redesign of the dashboard (light theme, IBM Plex Sans, plain-language summary), review-queue prioritizer, sensitivity analysis with tests, data dictionary generator, model card, decision memo, one-command `run_all.py`, Codespaces dev container.

**v1.1 (Dec 2026)**
- Added `policy_model.py` so the dashboard and scenario analysis share one engine.
- Fixed NEV double-counting labor savings.
- Replaced hard-coded volume and tier rates with values measured from the data.
- Added the robustness grid and an explicit decision rule.
- Rebuilt the dashboard: live sweeps, constraint badges, robustness, model-tier and assumptions tabs.
- The dashboard now auto-builds its database and resolves paths from its own folder.
- Fixed the validator's default path.
- Added `requirements.txt`, tests and CI, and moved docs into `docs/`.
- Updated the report with the corrected figures.

**v1.0 (Oct 2026):** initial release.
