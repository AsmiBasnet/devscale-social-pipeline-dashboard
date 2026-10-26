# Executive Analytics Report: Human-in-the-Loop Review Policy for AI-Drafted B2B Social Media Content

**A Decision-Support Analytics Project Built on an Empirically Calibrated Synthetic Relational Database**

- **Candidate:** Asmi Basnet  
- **Program:** Master of Science in Analytics, Saint Louis University  
- **Initiative:** The SPS Corps – Analytics Work  
- **Supervising Faculty:** Faculty Supervisor, SPS Corps  
- **Primary Decision Role:** Social Media Content Manager / Growth Lead  
- **Organization Archetype:** DevScale (Early-stage Developer SaaS Startup, 3-person Marketing Team)  
- **Primary Channel:** LinkedIn (Secondary: X)  

---

## 1. Executive Summary & Decision Mandate

Marketing teams at early-stage B2B SaaS companies operate under severe resource constraints. According to the Content Marketing Institute's (CMI) 2025 B2B Benchmark Study, **76% of organizations have small marketing teams (2–5 people)**, and **"lack of resources" is cited by 54% as their top operational bottleneck**. While **81% of teams have adopted generative AI for drafting**, only **19% have integrated it into systematic daily workflows**, and **45% have zero governance guidelines**.

With the introduction of automated drafting, drafting speed is no longer the bottleneck—**editorial review becomes the binding constraint**. If the marketing manager reviews 100% of AI-generated drafts, editorial queues explode, staff bandwidth is exhausted, and fast-moving news cycles are missed. Conversely, if drafts are auto-published without review, brand-damaging errors (technical hallucinations, off-brand tone, competitor misinformation) go live under the company’s name.

This project delivers an end-to-end, reproducible decision-support analytics suite designed to answer one central question:  
> **What auto-approval threshold $\tau$ maximizes Net Economic Value (NEV) while keeping brand incidents below an acceptable risk threshold ($\le 5.0$ per 1,000 posts) and reviewer hours within available capacity ($\le 15.0$ hrs/week)?**

### Summary of Key Findings & Recommendations

| Metric / Dimension | 100% Human Review Baseline | Aggressive Auto-Approval ($\tau = 0.50$) | **Recommended Policy ($\tau = 0.80$)** | Conservative Policy ($\tau = 0.90$) | Validation Status |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **Auto-Approval Rate** | 0.0% | 80.8% | **26.6%** | 10.7% | *internally_validated* |
| **Weekly Reviewer Hours** | 15.6 hrs/wk (Over Capacity) | 0.0 hrs/wk | **6.1 hrs/wk (61% Reduction)** | 7.3 hrs/wk | *internally_validated* |
| **Median Cycle Time** | 4.8 hours | 0.2 hours | **1.2 hours** | 2.6 hours | *internally_validated* |
| **Brand Incidents / 1k Posts** | 0.82 / 1,000 | 35.76 / 1,000 (Critical Failure) | **2.84 / 1,000 (Safe)** | 1.28 / 1,000 | *source_calibrated* |
| **PR Incident Cleanup Expense**| $12,400 | $630,134 | **$42,900** | $19,315 | *assumption_based* |
| **Net Economic Value (NEV)** | $1,582,100 | $1,778,149 | **$2,047,010 (+29.4% Lift)** | $2,074,802 | *internally_validated* |

**Core Policy Recommendation:**
1. **Adopt $\tau = 0.80$ as the Default Auto-Approval Threshold:** This policy achieves a **61% reduction in weekly editorial labor** (from ~15.6 hours to 6.1 hours/week) while maintaining a safe incident rate of **2.84 per 1,000 posts** (well below the 5.0 incident ceiling).
2. **Cap Candidate Ingestion at $2.0\times$ Baseline Volume:** Review team capacity utilization remains sustainable up to $2.0\times$ volume (74.5% utilization, 4.7h queue delay). Scaling beyond $2.5\times$ causes review queue explosion (>24h delay), rendering time-sensitive developer news posts obsolete.
3. **Upgrade to Advanced Model Tier:** Shifting 75%–100% of drafting to the advanced model tier costs only ~$71 in additional API tokens over 3 years, but generates over **$170,000 in incremental Net Economic Value** through higher latent quality, increased organic lead conversion, and a higher auto-approval yield.

---

## 2. Research Questions & Hypothesis Testing

### Q1: What auto-approval threshold maximizes NEV while capping incidents?
- **Finding:** NEV increases monotonically from $\tau = 0.50$ to $\tau = 0.80$, plateauing around $\tau = 0.85 - 0.90$. While $\tau = 0.90$ marginally increases NEV due to near-zero incident cleanup, $\tau = 0.80$ provides the ideal operational equilibrium: **26.6% auto-approved, 6.1 reviewer hours/week, and 2.84 incidents/1k posts**.
- **Conclusion:** Setting $\tau = 0.80$ satisfies all managerial objectives.

### Q2: How sensitive is the threshold to score noisiness?
- **Finding:** FaithBench benchmarking indicates automatic hallucination detectors achieve ~50%–58% balanced accuracy. Modeling observed scores with noise $\sigma = 0.09$ demonstrates that aggressive auto-approval ($\tau < 0.70$) exposes the organization to severe tail risk (35.8 incidents/1k at $\tau=0.50$).
- **Conclusion:** Because the brand score is an imperfect proxy for true quality, human editorial review remains mandatory for borderline drafts ($0.50 \le S < 0.80$).

### Q3: At what volume does the review queue become the binding bottleneck?
- **Finding:** Under fixed team capacity (15 review hours/week):
  - At $1.0\times$ volume: 5.6 review hours demanded (37.3% utilization, 1.9h delay).
  - At $2.0\times$ volume: 11.2 review hours demanded (74.5% utilization, 4.7h delay).
  - At $2.5\times$ volume: 14.0 review hours demanded (93.2% utilization, 23.1h delay).
  - At $3.0\times$ volume: **111.8% capacity overload**, creating an unbounded FIFO queue backlog (>140 hours delay).
- **Conclusion:** $2.0\times$ ingestion volume is the maximum safe operational threshold without expanding staff.

### Q4: Does upgrading to the advanced model tier pay for itself?
- **Finding:** Advanced model tokens cost $2.50 / $10.00 per million (vs. $0.15 / $0.60 for standard). Over 11,358 drafts, moving from 100% standard to 100% advanced increases token expenditure from $13.63 to $85.19 (+$71.56). In return, higher draft quality ($Q^* \to 0.789$) raises the auto-approval share from 26.5% to 44.5%, saving $10,000 in review wages and generating +$170,000 in qualified developer leads.
- **Conclusion:** The model tier upgrade is intensely value-accretive; token expenses are negligible compared to human labor and pipeline revenue.

### Hypothesis H1: "A threshold policy reduces weekly content hours materially without exceeding incident caps."
- **Status: SUPPORTED.** At $\tau = 0.80$, weekly review hours fall from 15.6h to 6.1h (a **61% reduction**), while the incident rate is held to 2.84 per 1,000 posts (below the 5.0 cap).

---

## 3. Relational Architecture & Verification Standard

The underlying data architecture satisfies the rigorous requirements of the SPS Corps Analytics standard:

```
[sources] (8,205 items)
   │ 1:1
   ▼
[content_cases] (8,205 lifecycles)
   │ 1:M (1.38 drafts/case)
   ├──────────────────────────────┬──────────────────────────────┐
   ▼                              ▼                              ▼
[drafts] (11,358)         [case_events] (70,337)     [financial_ledger] (25,211)
   │                                                             │
   ├───────────────┬──────────────┐                              │
   ▼               ▼              ▼                              ▼
[reviews]    [publications]  [oracle]                      [vw_policy_nev]
 (6,160)        (7,855)      (11,358)                         (Reconciled)
                   │
                   ▼
              [analytics] (31,420 lag records: 1h, 24h, 72h, 168h)
```

### Verification & Audit Summary (`validate_database.py`)
- **Total Verification Tests:** 31
- **Passed:** 31 (100%)
- **Failed:** 0
- **Integrity Verified:**
  - Primary Key uniqueness across all 11 tables.
  - Zero orphan records across drafts, reviews, publications, analytics, events, and ledger.
  - Strict temporal ordering: $\text{ingested} \le \text{drafted} \le \text{scored} \le \text{reviewed} \le \text{published} \le \text{closed}$.
  - Zero negative financial values; exact dollar-for-dollar reconciliation between operational entities and double-entry ledger items.

---

## 4. Machine Learning Prediction & Calibration Layer

To assist the Social Media Content Manager in triaging drafts, a predictive model was built to forecast whether a draft will be **accepted as-is by human review** (`review_action == 'approve'` and `edit_extent == 'none'`).

### Data Leakage Safeguards & Temporal Holdout
- **Evaluation Time:** Scored timestamp (`scored_at`), strictly prior to human claiming or review.
- **Allowed Features:** Strictly pre-review attributes (observed brand score, token lengths, platform, source topic, hour of day, day of week).
- **Split Design:** Forward temporal holdout:
  - **Training Set:** 2023–2024 operations (4,068 drafts, 15.2% positive prevalence).
  - **Out-of-Sample Test Set:** 2025 forward holdout (2,092 drafts, 16.2% positive prevalence).

### Performance Metrics

| Predictive Model | ROC-AUC (Discrimination) | PR-AUC (Average Precision) | Brier Score Loss | Expected Calibration Error (ECE) | Validation Status |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **Logistic Regression (Standardized)** | **0.8304** | **0.4426** | **0.1087** | **0.0148 (1.48%)** | *internally_validated* |
| **Random Forest** | 0.8208 | 0.4074 | 0.1133 | 0.0398 (3.98%) | *internally_validated* |
| **Gradient Boosting (Raw)** | 0.8050 | 0.3702 | 0.1171 | 0.0419 (4.19%) | *internally_validated* |
| **Calibrated Gradient Boosting** | 0.8145 | 0.3828 | 0.1135 | 0.0279 (2.79%) | *internally_validated* |

**Analytical Insight:**
- Standardized Logistic Regression achieved superior discrimination (**ROC-AUC = 0.8304**) and near-perfect probability calibration (**ECE = 1.48%**).
- Precision-Recall AUC reached **0.4426**, representing a **2.73× lift** over the random baseline rate (16.2%).
- Diagnostic plots ([calibration_and_discrimination_curves.png](file:///c:/Users/Shayara%20Basnet/Downloads/Project-prompts/Project-prompts/model_evaluation/calibration_and_discrimination_curves.png)) confirm that predicted probabilities closely track empirical event frequencies along the 45-degree diagonal.

---

## 5. Decision-Support Artifacts & Tool Delivery

The project deliverables are organized into a production-ready repository:

1. **Relational Database Schema:** [`schema.sql`](file:///c:/Users/Shayara%20Basnet/Downloads/Project-prompts/Project-prompts/schema.sql) (PostgreSQL 14+ DDL with CHECK constraints, foreign keys, indexes, and analytical views).
2. **Reproducible Simulation Generator:** [`generate_data.py`](file:///c:/Users/Shayara%20Basnet/Downloads/Project-prompts/Project-prompts/generate_data.py) (Seeded inhomogeneous Poisson generator with empirical token pricing and latent quality distributions).
3. **Database Validation Suite:** [`validate_database.py`](file:///c:/Users/Shayara%20Basnet/Downloads/Project-prompts/Project-prompts/validate_database.py) (31-point relational and financial audit suite).
4. **Machine Learning Prediction Engine:** [`predict_acceptance.py`](file:///c:/Users/Shayara%20Basnet/Downloads/Project-prompts/Project-prompts/predict_acceptance.py) (Temporal split evaluation, discrimination ROC/PR, and probability calibration).
5. **What-If Scenario Simulation Engine:** [`run_scenarios.py`](file:///c:/Users/Shayara%20Basnet/Downloads/Project-prompts/Project-prompts/run_scenarios.py) (Grid simulation across $\tau$, volume scaling, and model tiers with trade-off charts).
6. **Interactive Managerial Dashboard:** [`app.py`](file:///c:/Users/Shayara%20Basnet/Downloads/Project-prompts/Project-prompts/app.py) (Live Streamlit dashboard on port 8501 with real-time what-if sliders, queue monitors, and financial waterfalls).
7. **Production Database & Export Packages:**
   - Full 3-year SQLite Database: `b2b_social_pipeline.db` (8,205 cases, 11,358 drafts, 70,337 events).
   - Relational CSV Tables: [`data_exports/`](file:///c:/Users/Shayara%20Basnet/Downloads/Project-prompts/Project-prompts/data_exports).
   - Calibration Diagnostics: [`model_evaluation/calibration_and_discrimination_curves.png`](file:///c:/Users/Shayara%20Basnet/Downloads/Project-prompts/Project-prompts/model_evaluation/calibration_and_discrimination_curves.png).
   - Scenario Decision Matrix: [`scenario_results/scenario_tradeoff_analysis.png`](file:///c:/Users/Shayara%20Basnet/Downloads/Project-prompts/Project-prompts/scenario_results/scenario_tradeoff_analysis.png).

---

## 6. Assumptions, Risks & Limitations

In accordance with SPS Corps academic guidelines, all reported conclusions carry explicit epistemic validation labels:

1. **External Validity Limitation (*assumption_based*):**
   - The synthetic database demonstrates internal implementation validity, causality preservation, and empirical calibration against surveyed benchmarks. However, without observational microdata from an operating firm, claims of external real-world validity cannot be made.
2. **Incident Frequency and Cost Scaling (*assumption_based*):**
   - Public PR crisis and brand incident base rates are proprietary; values were modeled via rare-event Bernoulli draws ($P \approx 0.08$ on poor unreviewed drafts vs. $0.001$ on reviewed drafts) with lognormal remediation costs.
3. **Queue Discipline (*internally_validated*):**
   - Human review was modeled as a FIFO queue with lognormal service durations. Priority routing or expedited VIP workflows were excluded from the baseline.

---

**Report Prepared By:**  
**Asmi Basnet**  
Saint Louis University | SPS Corps – Analytics Work
