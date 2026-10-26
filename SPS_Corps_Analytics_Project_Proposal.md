# Project Proposal: Human-in-the-Loop Review Policy for AI-Drafted B2B Social Media Content

**A decision-support analytics tool built on a synthetic, empirically calibrated relational database**

**Candidate:** Asmi Basnet  
**Program:** Master of Science in Analytics, Saint Louis University  
**Initiative:** The SPS Corps – Analytics Work  
**Expected Commitment:** ~25 Hours / Week  
**Faculty Supervisor:** Supervising Faculty, SPS Corps  

> **Status of this document.** The problem definition (Sections 1–4) and the data plan (Section 5) come first. The technology stack (Section 8) is deliberately provisional and will be finalized only after the problem is approved. Every number is labeled as **[Sourced]** (with a reference), **[Assumption]** (my design choice, to be tested by sensitivity analysis), or **[To source]** (evidence still to be found).

---

## 1. Executive Summary

**What this project is.** A decision-support tool that helps one named decision-maker, the Social Media Content Manager of a small B2B software company, decide how much AI-drafted LinkedIn content can be published with little or no human review, and how much must be reviewed first. The tool sits on a reproducible, synthetic relational database that simulates the full content workflow, from source article to published post to measured performance.

**Why the problem is worth studying (and the evidence for it).**

* **Small teams are the norm.** In the Content Marketing Institute's 2025 B2B survey (980 respondents, fielded June–August 2024), 76% had a dedicated content person or team, and 54% of those teams had two to five people. "Lack of resources" was the top organizational challenge (54%). *[Sourced: CMI 2025]*
* **AI drafting is widespread but loosely governed.** 81% of teams use generative AI, yet only 19% have it integrated into daily workflows, and 45% have no AI usage guidelines. *[Sourced: CMI 2025]*
* **Trust in AI output is limited.** Respondents rated their trust in AI output as high (4%), medium (67%), low (28%). Only 17% rated AI content quality as excellent or very good. *[Sourced: CMI 2025]*
* **Automated quality checks are themselves imperfect.** In FaithBench, a benchmark of human-annotated LLM summary hallucinations, the balanced accuracy of all tested automatic hallucination detectors was near 50% (best about 58%) on the benchmark's challenging samples. This does not measure brand-voice scoring directly, but it is a reason not to assume an automated quality score is reliable. The project therefore models the score as a *noisy* signal of true quality. *[Sourced: FaithBench, Bao et al. 2024]*
* **LinkedIn is the right primary channel.** 85% of surveyed B2B marketers named LinkedIn the best-value social platform; X was named by 7%. *[Sourced: CMI 2025]*

**What the project does *not* claim.**

* It does **not** claim that AI drafting saves 70% of content time, nor that engagement is maintained. The earlier draft of this proposal asserted both without evidence. Weekly baseline hours, time saved, and engagement effects are **inputs the model must be calibrated on, or assumptions to be stress-tested**, not conclusions. A 70% reduction is kept only as one *target level* that scenario results can be compared against.
* It does **not** claim real-world validity. Synthetic data can verify the implementation logic and recover relationships built into the data-generating process; without independent real data it cannot show the policy would work at a real company. Every result will carry a validation-status label (Section 5.7).

**What the project delivers.** (1) A documented decision problem; (2) a PostgreSQL database with a seeded Python generator; (3) a validation suite; (4) a prediction layer for draft acceptability, assessed on discrimination and calibration; (5) a what-if engine for three bounded levers; (6) a final report showing the trade-off between reviewer hours saved and expected brand-incident cost, with uncertainty.

---

## 2. Business Problem

### 2.1 Organization archetype  *[Assumption: a stylized archetype, not a real firm]*

* An early-stage B2B software company selling to developers and technical buyers.
* A marketing team of three: a **Social Media Content Manager / Growth Lead** (the decision-maker), a content writer/designer, and a part-time marketing-operations person. This fits the 2–5 person team size reported by CMI.
* Primary channel: **LinkedIn**, published through the company page plus a small number of leadership/employee accounts. X is an optional second platform and is out of the core scope.
* Content is mainly developer-marketing and thought-leadership posts built around external material: industry news, blog posts, open-source releases, conference talks.

### 2.2 The problem today, without AI drafting

* Every post is researched, written, approved, and scheduled by hand by a team that also has other duties.
* Posts about fast-moving news lose value as time passes, so slow turnaround means missed news cycles. *[Assumption: modeled as a timeliness decay on expected engagement; decay rate to be calibrated]*
* Output is inconsistent, and results are hard to attribute. 47% of CMI respondents named measuring content results as a top challenge. *[Sourced: CMI 2025]*

### 2.3 The problem once AI drafting is added

* Drafting is no longer the constraint. **Review becomes the constraint.** The team can generate far more candidate drafts per day than three people can read carefully.
* If every draft is reviewed, the reviewer becomes the bottleneck, queue delays grow, and the time-sensitivity benefit is lost.
* If too many drafts are auto-approved, some flawed posts (inaccurate technical claims, off-brand tone, tone-deaf timing) go out under the company's name.
* The company has no defensible rule for where to draw the line. 45% of marketers report having no AI usage guidelines at all. *[Sourced: CMI 2025]*
* **The core problem is therefore a policy-setting problem under uncertainty:** which drafts should skip review, which must be reviewed, and what does each choice cost in staff time, missed timeliness, and brand risk?

### 2.4 Two kinds of error the manager can make

| | What happens | Cost mechanism (to be modeled in `financial_ledger`) |
|---|---|---|
| **Error A: a poor draft is published unreviewed** | Inaccurate, off-brand, or inappropriate post goes live | Expected incident cost = P(incident) × cost per incident (cleanup labor, lost leads, possible reputational harm). Incidents are *rare events*. *[Assumption: P and cost to be set from a stated range, then stress-tested]* |
| **Error B: a good draft is reviewed unnecessarily** | Reviewer time spent; post published later | Reviewer minutes × loaded hourly rate, plus lost timeliness value. *[To source: hourly rate, e.g., BLS wage data; review minutes per draft]* |

(The earlier draft called these "false positives / false negatives" without defining the positive class; the two error types above are defined explicitly instead.)

### 2.5 What "better decisions" means

* **Operational:** reviewer hours per week, share of drafts auto-approved, median time from source ingestion to publication, review-queue backlog.
* **Quality:** brand incidents per 1,000 published posts; share of reviewed drafts that humans reject or materially edit.
* **Outcome:** impressions, click-through rate, and lead conversions per post.
* **Financial (primary objective):**  
  `Net Economic Value (NEV) = value of leads + labor cost avoided − token/API cost − reviewer cost − expected incident cost`  
  Each term is a column or aggregate in `financial_ledger`, so profitability is tied to a concrete mechanism rather than asserted.

### 2.6 Decision questions and hypotheses (replacing the earlier "70%" research question)

1. **Q1.** What auto-approval threshold maximizes NEV while keeping the expected incident rate below a stated cap?
2. **Q2.** How sensitive is that threshold to the noisiness of the automated quality score?
3. **Q3.** At what ingestion volume does the review queue become the binding constraint?
4. **Q4.** Does upgrading to a more expensive model tier pay for itself through fewer rejected drafts and higher engagement? *(The model tier's effect on quality is an assumption; the answer is conditional on it.)*
5. **Hypothesis H1 (to be tested, not assumed):** A threshold policy reduces weekly content-handling hours materially (a 70% reduction is one target level) without raising the incident rate above the cap.

### 2.7 Unit of analysis

* **Case** = one *content item lifecycle*: source item → drafts → review decision → publication → performance. Row grain is stated per table in Section 5.3.

---

## 3. Decision-Maker and Decision Framework

* **Decision-maker:** Social Media Content Manager / Growth Lead.
* **Two linked decisions** (the earlier draft blurred these):
  * **Policy decision (weekly):** set the **auto-approval threshold τ** on the brand-alignment score, and the review band below it.
  * **Case decision (daily):** for each draft routed to the review queue, **approve as-is, edit, or reject**.
* **Information available at decision time:** draft text metadata, source category, platform, model tier, automated brand score, recent approval history, current queue length. **Not available:** the post's eventual engagement or any incident outcome. The prediction layer may only use the former (no leakage).
* **Constraints:** reviewer hours per day, a maximum number of posts per day, and a timeliness window after which a news-based post loses value.
* **Prediction target (Section 5.5):** whether a draft will be *accepted as-is* by a human reviewer, predicted at the moment the draft is scored, before review.

---

## 4. End-to-End Workflow (Tool-Neutral)

The workflow is described by stage and event, independent of any software product:

```
Source item ingested -> Draft generated -> Draft scored -> Triage
     Triage: score >= tau  -> auto-approved -> scheduled
             floor <= score < tau -> human review -> approve / edit / reject
             score < floor -> auto-rejected (regenerate or discard)
-> Published -> Performance measured at fixed lags -> Ledger updated
```

1. **Ingestion:** a source item (article, release note, talk transcript) enters the system with a category and timestamp.
2. **Drafting:** an LLM produces one or more LinkedIn drafts (optional X variant).
3. **Scoring:** an automated evaluator assigns a continuous brand-alignment score between 0 and 1.
4. **Triage:** the score and policy parameters route the draft to auto-approve, human review, or auto-reject.
5. **Publishing:** approved drafts are scheduled into posting windows.
6. **Performance tracking:** impressions, clicks, shares, and lead conversions are recorded at fixed lags after publication.

Each stage writes an event to a case event log (`case_events`), so the workflow can be analyzed with process-mining methods.

---

## 5. Data Plan

### 5.1 Approach and why synthetic

* No real company's workflow data is available, and none would be shareable. The project therefore generates **synthetic data from a documented data-generating process (DGP)** using a seeded Python generator.
* A synthetic design also allows a hidden "oracle" record of true draft quality and true incident status, so policies can be evaluated against ground truth, which is impossible with real data.
* The limitation is stated plainly: realism comes only from the calibration evidence (Section 5.6), not from the data being synthetic.

### 5.2 Scale and period  *[Assumption: to be revisited when evidence is gathered]*

* **Period:** 36 months of simulated history, in a fictional calendar.
* **Volume:** about 10 candidate source items per weekday, giving roughly **7,800 cases**, about 1.4 drafts per case (~11,000 drafts), and ~4,000–5,000 publications.
* **Largest table:** `case_events`, roughly 60,000–70,000 rows. This is below the course's default of 100,000–1,000,000 rows; the shortfall is justified because a three-person team has genuinely low volume. If a larger table is required, the period or the volume multiplier (Lever 2) can scale it.

### 5.3 Tables, grain, and keys

| Table | Row grain | Purpose |
|---|---|---|
| `sources` | one ingested source item | URL/category, extracted text length, ingestion timestamp |
| `content_cases` | one case | lifecycle state, links source to downstream records |
| `drafts` | one generated draft | platform, model tier, tokens used, brand score (observed), timestamps |
| `reviews` | one human review action | action (approve/edit/reject), reviewer, review duration, edit extent |
| `publications` | one published post | platform, account, published time, API status code |
| `analytics` | one post at one measurement lag | impressions, clicks, shares, leads at lag (1h, 24h, 72h, 7d) |
| `case_events` | one event in a case | activity, timestamp, resource (process-mining log) |
| `financial_ledger` | one cost or revenue entry | token/API cost, reviewer cost, lead revenue, incident cost |
| `reviewers`, `model_tiers` | one reviewer / one tier | reference tables (hourly rate, price per token) |
| `oracle_*` (separate schema) | one case | hidden true quality and incident flag; not visible to analysts |

* Primary keys on every table; foreign keys between all linked tables; CHECK constraints on scores (0–1), non-negative counts and costs, valid enumerations, and timestamp ordering.
* **Analytical views:** `vw_content_throughput` (ingestion-to-publication cycle time), `vw_review_performance` (approve/edit/reject rates by reviewer and topic), `vw_policy_nev` (NEV and incident rate by threshold).

### 5.4 Key variables and how each is generated

| Variable | Planned mechanism | Calibration status |
|---|---|---|
| Daily case arrivals | Poisson with weekday pattern and occasional news-driven spikes | [Assumption] |
| Latent draft quality | Beta distribution, shifted by source category and model tier | [Assumption] |
| Observed brand score | Latent quality + noise; noise level is a sensitivity parameter | [Assumption, informed by FaithBench detector accuracy near 50%] |
| Human review outcome | Multinomial choice (approve/edit/reject), depends on latent quality | [Assumption] |
| Review duration | Lognormal, longer for edits | [To source] |
| Impressions | Heavy-tailed (negative binomial/lognormal), with posting-time, account, and timeliness effects | [To source] |
| Click-through rate | Beta, depends on topic and quality | [To source] |
| Lead conversions | Poisson in clicks | [To source] |
| Brand incident | Rare Bernoulli; probability rises as latent quality falls, and is higher if unreviewed | [Assumption, wide range] |
| Token cost | Tokens × price per model tier | [To source: current vendor price list] |
| Reviewer cost | Minutes × loaded hourly rate | [To source] |
| Missingness/latency | Analytics polling delays, occasional API failures | [Assumption, documented] |

### 5.5 Prediction task

* **Unit:** a draft. **Target:** accepted as-is by the reviewer (yes/no). **Prediction time:** right after scoring, before review. **Features allowed:** pre-review variables only. **Action following prediction:** informs the triage band.
* **Evaluation:** discrimination (AUC) and **calibration** (calibration plot and slope/intercept), using a time-based split. A single accuracy figure will not be reported.

### 5.6 Calibration evidence

* **Sources used so far:** CMI 2025 B2B report (team size, AI adoption, trust and quality ratings, platform value); FaithBench (detector reliability).
* **Source reviewed and set aside:** the Casted 2022 survey (33 hours/week on content creation) covers 100 marketers at firms with at least $10M revenue, which does not match a three-person startup. It is not used as a baseline. Baseline weekly hours is therefore an **explicit input range**, varied in sensitivity analysis. *[To source]*
* **Still to find:** LinkedIn organic engagement and click-through benchmarks (vendor benchmark reports are weaker evidence and will be labeled accordingly), reviewer time per draft, loaded wage rates, current LLM token prices, brand-incident base rates.
* Where no source is found, the parameter is marked [Assumption] and given a range, not a point value.

### 5.7 Validation plan

* **Integrity:** uniqueness, no orphan rows, chronology (ingested < drafted < reviewed < published), ledger reconciliation to underlying events.
* **Statistical fidelity:** simulated rates and distributions compared with calibration targets within stated tolerances, including conditional relationships (not only averages), and subgroup checks.
* **Process fidelity:** event sequences follow allowed transitions; durations are plausible.
* **Reproducibility:** same seed gives identical output; different seeds keep target properties within tolerance.
* **Predictive validity:** AUC plus calibration on held-out time periods.
* **Scenario validity:** each lever has a feasible range, a stated mechanism, and sensitivity analysis on assumed effects.
* **Status labels on every reported result:** *internally validated*, *source-calibrated*, or *assumption-based*. No result will be described as "realistic" or "valid" on the basis that the code runs.

---

## 6. What-If Scenario Analysis

| Lever | Feasible range | Mechanism affected | Outputs the manager cares about |
|---|---|---|---|
| **Auto-approval threshold τ** | 0.50–0.95 [Assumption] | Share of drafts reviewed vs auto-approved | Reviewer hours, incident rate, NEV, time-to-publish |
| **Daily ingestion volume** | 0.5× to 3× baseline [Assumption] | Queue load against fixed reviewer capacity | Backlog, delay, missed-timeliness loss |
| **Model tier** | Standard vs advanced [Assumption: quality gain and price ratio are inputs, not findings] | Draft quality distribution and token cost | Rejection rate, engagement, net cost |

* Combinations that make no operational sense (for example volume far above reviewer capacity with a threshold of 0.95) are flagged as infeasible.
* Effects that rest on assumptions are reported with sensitivity bands, not as discovered facts.

---

## 7. Risks and Limitations

* **External validity:** results show how a policy behaves under *stated assumptions*, not that it works at a real company.
* **Assumption dependence:** incident probability, incident cost, and model-tier effects are the most uncertain inputs; they receive the widest ranges.
* **Score reliability:** if the automated score is weakly related to true quality, auto-approval is inherently risky; this is modeled, not assumed away.
* **Scope control:** X, live publishing, and any real LLM integration are excluded from the core and may be added only after the core is validated.

---

## 8. Technical Stack (Provisional, to be finalized after the problem is approved)

The earlier stack (LangGraph, LangChain, FireCrawl, Arcade/OAuth, Slack) was designed to build a live agent. Because this project simulates the workflow with synthetic data, those tools add complexity without strengthening the analysis, so they are removed from the core.

* **Database:** PostgreSQL (keys, constraints, views).
* **Data generation and analysis:** Python 3.11+ with pandas, NumPy, SQLAlchemy/psycopg.
* **Modeling:** scikit-learn and statsmodels for the prediction and calibration work.
* **Testing:** pytest for integrity, process, and reproducibility checks.
* **Reporting layer:** a notebook or lightweight dashboard, chosen after the schema is stable.
* **Optional extension (only after core validation):** generating a handful of real LLM drafts for face-validity review.

---

## 9. Weekly Work Plan (~25 Hours/Week)

To meet the standards of the SPS Corps analytics initiative and fulfill university and OPT requirements, the candidate will commit twenty-five hours per week across four workstreams:

| Workstream | Description | Weekly Commitment |
|---|---|---|
| **Problem Definition & Evidence Gathering** | Refining the decision problem, building the source and calibration registers, documenting assumptions | 6.0 Hours |
| **Database Design & Data Generation** | PostgreSQL schema, constraints, views, seeded Python generator | 8.0 Hours |
| **Validation, Prediction & Scenarios** | Integrity and fidelity tests, prediction with calibration, what-if analysis | 7.0 Hours |
| **Documentation & Reporting** | Timesheets, version-controlled commits, design memos, final report | 4.0 Hours |
| **Total Commitment** | **Documented Applied Analytics Engagement** | **25.0 Hours / Week** |

**Order of work:** (1) confirm problem and decision-maker, (2) gather evidence, (3) conceptual model and schema, (4) small test database and integrity checks, (5) full generation and fidelity checks, (6) prediction and scenario layers, (7) formal validation and final report.

---

## References

* Content Marketing Institute. *B2B Content Marketing Benchmarks, Budgets, and Trends: Outlook for 2025* (survey of 980 B2B marketers, fielded June 25 – Aug. 16, 2024). https://contentmarketinginstitute.com/b2b-research/b2b-content-marketing-trends-research-2025
* Bao, F. S., et al. *FaithBench: A Diverse Hallucination Benchmark for Summarization by Modern LLMs.* arXiv:2410.13210. https://arxiv.org/pdf/2410.13210
* Casted. *The State of The Content Marketer Report* (2022; n = 100, firms ≥ $10M revenue), as reported by ContentGrip. Reviewed, not used for calibration. https://www.contentgrip.com/report-b2b-content-marketers/

---

**Submitted by:**  
**Asmi Basnet**  
Saint Louis University | SPS Corps – Analytics Work  
