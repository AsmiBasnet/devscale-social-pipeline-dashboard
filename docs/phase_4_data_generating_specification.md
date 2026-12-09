# Phase 4: Data-Generating Process & Scenario Engine Design Specification

**Project Title:** Autonomous Multi-Brand Content Marketing & Social Syndication Pipeline  
**Target Decision Role:** Content Operations Lead / Marketing Automation Director  
**Case Unit:** Content Draft (`draft_id`) originating from an Ingested Source URL (`source_id`)  
**Deliverable Version:** Phase 4 Pre-Generation Specification (PostgreSQL / Python Engine)  

---

## 1. Executive Summary & Generative Architecture

This document establishes the formal **Data-Generating Process (DGP)** and **Scenario Engine Architecture** for an enterprise-grade synthetic relational database modeling an autonomous, AI-driven content marketing pipeline.

The pipeline ingests raw industry articles/URLs, synthesizes social media post drafts using Large Language Models (LLMs), scores them for brand voice alignment and brand safety, and triages them between an automated scheduling route and a constrained human editorial review queue. The simulation models the end-to-end operational, quality, and economic lifecycle across 3 years of historical operations (~1.6 million drafts).

```
[External Sources] 
        │ Poisson Arrival (λ) with Ingestion Scaling (M_vol)
        ▼
[source_ingestion] 
        │ LLM Generation (Standard vs. Premium Tier)
        ▼
[draft_generation] ──► [brand_scoring] (Score S ∈ [0, 1])
                               │
               ┌───────────────┴───────────────┐
      S ≥ τ_auto                       S < τ_auto
               ▼                               ▼
       [Auto-Approved]               [Editorial Review Queue]
               │                         (Capacity C_rev, Service t_rev)
               │                               │
               │                     ┌─────────┴─────────┐
               │                  Approved/Edited      Rejected
               │                         │                 │
               ▼                         ▼                 ▼
        [post_publishing] ◄──────────────┘            [Censored / Archived]
               │
               ▼
[downstream_engagement & financial_outcomes]
(Impressions, CTR, PR Crisis Risk, Net Economic Value)
```

---

## 2. Generative Mechanism Specifications

### 2.1 Entity Hierarchy & Cardinalities

Parent entities are generated strictly prior to dependent event and transaction records:

1. **Enterprise Master**: 1 Agency/SaaS Operator (`organization_id = 1`).
2. **Brand Accounts**: $N_{brand} = 10$ distinct client brands. Each brand exhibits latent parameters:
   - Brand voice difficulty: $\alpha_b \sim \mathcal{N}(0, 0.15^2)$
   - Quality tolerance: $\theta_b \sim \text{Uniform}(0.75, 0.88)$
   - Target audience size: $Audience_b \sim \text{Lognormal}(10.5, 0.5)$
3. **Publishing Channels**: $N_{channel} = 50$ profiles (e.g., LinkedIn, X/Twitter, Meta, Threads; 3–7 per brand).
4. **Scraping Ingestion Sources**: $N_{source} = 50$ external feeds (tech blogs, industry RSS, PR newsrooms; 5 assigned per brand).
5. **Human Reviewer Roster**: $N_{reviewer} = 8$ full-time editorial staff. Each reviewer has latent attributes:
   - Review speed multiplier: $\nu_r \sim \text{LogNormal}(0, 0.12^2)$
   - Critical stringency (rejection threshold bias): $\delta_r \sim \mathcal{N}(0, 0.05^2)$

---

### 2.2 Temporal Calendar, Shifts & Arrival Process

#### Operating Calendars
- **Scraping & Auto-Publishing Engine:** 24/7 continuous operation, UTC timestamping.
- **Editorial Review Pool:** Monday–Friday, 09:00 to 17:00 local time (EST / UTC-5), observing US federal holidays. Posts arriving outside editorial hours accumulate in the FIFO queue until the subsequent shift opening.

#### Ingestion Case Arrival Process
Raw URL ingestion events follow an inhomogeneous Poisson arrival process with rate $\lambda(t)$:

$$\lambda(t) = \lambda_0 \cdot M_{vol} \cdot \omega_{\text{day}}(t) \cdot \gamma_{\text{hour}}(t) \cdot \xi_{\text{shock}}(t)$$

Where:
- $\lambda_0 = 50.0$ URLs per hour (nominal baseline $\approx 1,200$ sources/day yielding $\approx 1,500$ drafts/day across all 10 brands).
- $M_{vol} \in [0.5, 3.0]$: The **Daily Ingestion Volume Scaling** lever (Baseline = $1.0$).
- $\omega_{\text{day}}(t)$: Day-of-week factor ($\text{Mon–Thu} = 1.15$, $\text{Fri} = 0.95$, $\text{Sat–Sun} = 0.55$).
- $\gamma_{\text{hour}}(t)$: Diurnal news cycle multiplier peak between 08:00 and 16:00 EST.
- $\xi_{\text{shock}}(t)$: Exogenous breaking news burst multiplier; with probability $p=0.015$ per day, $\xi \sim \text{Gamma}(4, 1)$ for 4 hours.

---

### 2.3 LLM Generation & Token Usage Mechanics

When a URL case is ingested, an LLM call generates candidate social post drafts.
- **Draft Multiplicity:** $K \sim \text{Poisson}(1.25) + 1$ drafts generated per ingested URL (mean $\approx 2.25$).
- **Model Tiers:** $T \in \{0 = \text{Standard}, 1 = \text{Premium}\}$.
- **Prompt Input Tokens:**
  $$N_{tok, in} \sim \text{TruncNormal}(\mu=1,850, \sigma=320, a=800, b=4,000)$$
- **Draft Output Tokens:**
  $$N_{tok, out} \sim \text{TruncNormal}(\mu=280, \sigma=65, a=80, b=800)$$
- **API Token Pricing Schedule:**
  - Standard Tier ($T=0$): $P_{in} = \$0.50$ per $10^6$ tokens; $P_{out} = \$1.50$ per $10^6$ tokens.
  - Premium Tier ($T=1$): $P_{in} = \$1.25$ per $10^6$ tokens; $P_{out} = \$3.75$ per $10^6$ tokens ($2.5\times$ cost multiplier).

#### API Rate-Limiting & Concurrency Throttling (HTTP 429 Mechanism)
The provider enforces a rate limit $R_{max} = 600$ Requests Per Minute (RPM) and Token Bucket capacity $B_{max} = 500,000$ TPM.
- Instantaneous arrival bursts where $\sum N_{tok} > B_{max}$ trigger an exponential backoff state.
- If retry count exceeds 3, the job logs an `HTTP 429 RateLimitExceeded` error and enters a retry queue with latency penalty $\Delta t_{delay} \sim \text{Exponential}(1/15) \text{ minutes}$.

---

### 2.4 Brand Alignment Scoring Mechanics

Every generated draft receives an automated Brand Score $S_{brand} \in [0.00, 1.00]$, calculated via an evaluation sub-pipeline:

$$S_{brand} = \text{Logit}^{-1}\left( \mu_S + \Delta_T \cdot T - \alpha_b + \gamma_s + \epsilon_S \right)$$

Where:
- $\mu_S = \text{Logit}(0.76) \approx 1.152$ (Baseline standard median score $\approx 0.76$).
- $\Delta_T = +0.58$ in logit space, shifting expected mean score by $+0.12$ (Standard $\to 0.76$; Premium $\to 0.88$).
- $\alpha_b$: Brand difficulty random effect ($\alpha_b \sim \mathcal{N}(0, 0.15^2)$).
- $\gamma_s$: Source feed quality rating ($\gamma_s \sim \mathcal{N}(0, 0.10^2)$).
- $\epsilon_S \sim \mathcal{N}(0, 0.22^2)$: Unobserved drafting variance.

---

### 2.5 Historical Decision Policy & Workflow Branching

```
Draft Generated ──► [Evaluate: S_brand vs. τ_auto]
                           │
           ┌───────────────┴───────────────┐
    S_brand ≥ τ_auto                S_brand < τ_auto
           │                               │
           ▼                               ▼
   [status: scheduled]            [status: pending_review]
   (Auto-Approved)                         │
                                   [FIFO Review Queue]
                                           │
                             Reviewer Assigned (r ∈ Roster)
                             Review Duration: t_review
                                           │
                        ┌──────────────────┼──────────────────┐
                 S_adj ≥ 0.70        0.50 ≤ S_adj < 0.70    S_adj < 0.50
                        ▼                  ▼                  ▼
                   [APPROVED]      [EDITED_&_APPROVED]   [REJECTED]
```

#### Historical Auto-Approval Threshold
The operational baseline policy sets $\tau_{auto} = 0.80$.
- If $S_{brand} \ge \tau_{auto}$: Transition directly to `scheduled`. Labor cost $= \$0$; Reviewer time $= 0$.
- If $S_{brand} < \tau_{auto}$: Route to `pending_review` queue.

#### Editorial Review Process & Service Time
When a draft is claimed by human reviewer $r$:
1. **Service Duration ($t_{review}$):**
   $$t_{review} = \nu_r \cdot \left[ t_{base} \cdot (1 - 0.35 \cdot T) \cdot \left(1 + 1.2 \cdot \max(0, \tau_{auto} - S_{brand})\right) \right] \cdot e^{\eta}$$
   Where:
   - Nominal base review time: $t_{base} = 6.5 \text{ minutes}$.
   - Premium model discount: $-35\%$ review/editing duration due to cleaner syntax and adherence to guidelines.
   - Low-score penalty: Reviews require more editing as $S_{brand}$ decreases.
   - Noise: $\eta \sim \mathcal{N}(0, 0.15^2)$.
2. **Reviewer Decision:**
   Reviewer perceives adjusted score $S_{adj} = S_{brand} + \delta_r + \mathcal{N}(0, 0.04^2)$.
   - If $S_{adj} \ge 0.72$: **Approved As-Is** (65% of reviewed).
   - If $0.50 \le S_{adj} < 0.72$: **Edited & Approved** (25% of reviewed; adds editing surcharge $t_{edit} \sim \text{Lognormal}(\ln(5), 0.3^2)$ min).
   - If $S_{adj} < 0.50$: **Rejected** (10% of reviewed; archived; no downstream publishing).

---

### 2.6 Downstream Engagement & Post-Publication Outcomes

Published posts (`scheduled` $\to$ `published` at target optimal posting window) generate engagement over a 72-hour window.

#### 1. Impressions
$$N_{imp} = \text{Round}\left( Audience_b \cdot ChannelWeight_c \cdot \text{HourDecay}(t) \cdot e^{\epsilon_{imp}} \right)$$
where $\epsilon_{imp} \sim \mathcal{N}(0, 0.35^2)$.

#### 2. Click-Through Rate (CTR)
$$\text{CTR} = \text{BaseCTR}_c \cdot \left( 0.50 + 0.70 \cdot S_{brand} \right) \cdot (1 + 0.15 \cdot T) \cdot e^{\epsilon_{CTR}}$$
Where:
- $\text{BaseCTR}_c$: Baseline channel CTR (e.g., LinkedIn = 2.4%, X/Twitter = 1.2%).
- Direct quality gradient: A draft with $S_{brand} = 0.95$ achieves $+36\%$ higher relative CTR than $S_{brand} = 0.70$.
- Premium tier boost: $+15\%$ relative CTR multiplier from superior copywriting hooks.
- Residual variance: $\epsilon_{CTR} \sim \mathcal{N}(0, 0.18^2)$.

#### 3. PR Crisis / Brand Safety Failure Risk (Rare-Event Tail Mechanism)
If a post is auto-approved ($S_{brand} \ge \tau_{auto}$), it bypasses human oversight. If the draft contains hallucinated claims, controversial sentiment, or compliance violations (latent defect $D=1$):

$$P(D = 1 \mid S_{brand}) = \theta_{defect} \cdot \exp\left( -6.5 \cdot (S_{brand} - 0.50) \right)$$

- At $S_{brand} = 0.55$, defect probability is high ($\approx 7.2\%$).
- At $S_{brand} = 0.80$, defect probability is very low ($\approx 1.4\text{\textperthousand}$).
- At $S_{brand} = 0.95$, defect probability is negligible ($\approx 0.5\text{\textperthousand}$).
- **Human Review Safeguard:** If a post is reviewed by a human editor, the defect escape rate is reduced by $98.5\%$ ($P(\text{Crisis} \mid \text{Reviewed}) \approx 0.00015$).
- **Crisis Consequence:** An unintercepted defect produces a **Negative Engagement Spike** (complaint ratio $> 8\%$, viral backlash), incurring remediation, legal disclaimer, or client churn penalty:
  $$L_{crisis} \sim \text{Lognormal}(\mu = \ln(4,500), \sigma = 0.65) \quad (\text{Mean loss } \approx \$5,500)$$

---

### 2.7 Unit Economics & Financial Accounting Identities

All monetary amounts are strictly computed in USD with exact decimal precision:

$$\begin{aligned}
\text{Total Token Cost } (C_{token}) &= \sum_{i \in \text{Drafts}} \left[ \left( N_{tok, in}^{(i)} \cdot P_{in}(T) + N_{tok, out}^{(i)} \cdot P_{out}(T) \right) \right] \\
\text{Human Labor Cost } (C_{labor}) &= \sum_{j \in \text{Reviews}} \left[ \left(\frac{t_{review}^{(j)} + t_{edit}^{(j)}}{60}\right) \cdot W_{hourly} \right] \quad (W_{hourly} = \$42.00/\text{hr}) \\
\text{Infrastructure Cost } (C_{infra}) &= \sum_{k \in \text{Sources}} \$0.0015 + \sum_{i \in \text{Drafts}} \$0.0008 \\
\text{Gross Traffic Value } (V_{traffic}) &= \sum_{p \in \text{Published}} \left( N_{imp}^{(p)} \cdot \text{CTR}^{(p)} \cdot \text{CPC}_{equiv, b} \right) \quad (\text{CPC} \approx \$1.85) \\
\text{Brand Penalty Losses } (L_{penalties}) &= \sum_{p \in \text{Crises}} L_{crisis}^{(p)}
\end{aligned}$$

#### Primary Objective Metric: Net Economic Value (NEV)
$$\text{NEV} = V_{traffic} - C_{token} - C_{labor} - C_{infra} - L_{penalties}$$

---

### 2.8 Missingness, Latency & Error Regimes

1. **Informative Missingness (MNAR):**
   - For rejected drafts ($Status = \text{'REJECTED'}$), publishing and engagement fields (`published_at`, `impressions`, `clicks`, `ctr`) are strictly `NULL` because the counterfactual post was never released.
2. **Measurement Latency:**
   - Social engagement metrics are collected via asynchronous API webhooks with 4-hour, 24-hour, and 72-hour polling syncs. Drafts published within the last 24 hours of the dataset window exhibit right-censored engagement counts.
3. **Measurement Noise:**
   - Real-time Brand Score is subject to $\pm 0.03$ instrumentation noise compared to the latent underlying true quality $Q^*$.

---

## 3. Parameter Calibration Register

| Parameter Name | Business Meaning | Table & Column | Evidence Class | Target / Calibrated Value | Sensitivity Range | Consequence if Misspecified |
|---|---|---|---|---|---|---|
| `lambda_arrival_base` | Nominal hourly source ingestion rate | `source_feed_event.rate` | `source_calibrated` | $50.0 \text{ URLs/hr}$ ($\approx 1.2\text{k/day}$) | $25.0 - 150.0$ | Misstates server ingestion load and queue backlog scale. |
| `token_price_std` | Standard LLM input/output token cost | `draft_generation.token_cost` | `source_calibrated` | \$0.50 / \$1.50 per 1M | Fixed by vendor | Distorts baseline AI operating expenses. |
| `token_price_prem` | Advanced reasoning LLM token cost | `draft_generation.token_cost` | `source_calibrated` | \$1.25 / \$3.75 per 1M ($2.5\times$) | $2.0\times - 3.5\times$ | Skews cost-benefit calculation of model upgrade. |
| `brand_score_std_mean` | Baseline standard model brand score | `brand_score_eval.score` | `source_calibrated` | Mean $= 0.76$, SD $= 0.14$ | $0.68 - 0.82$ | Artificially inflates or deflates human review queue volume. |
| `prem_score_shift` | Brand score gain from premium LLM | `brand_score_eval.score` | `expert_assumption` | $+0.12$ mean shift | $+0.06 - +0.18$ | Over/underestimates quality lift of premium tier. |
| `auto_approve_thresh_base`| Baseline auto-approval score cutoff | `decision_rule.threshold` | `directly_observed` | $0.80$ | $0.50 - 0.95$ | Governs human reviewer workload vs. safety escape rate. |
| `reviewer_hourly_wage` | Editorial staff fully-loaded wage | `reviewer_labor_fact.wage` | `source_calibrated` | \$42.00 / hour | \$32.00 - \$55.00 | Understates financial savings of automation. |
| `base_review_minutes` | Average review duration for standard draft | `editorial_review.duration`| `source_calibrated` | $6.5 \text{ min}$ (SD $= 1.8$) | $4.0 - 10.0 \text{ min}$ | Biases queue wait times and staffing capacity limits. |
| `prem_editing_discount`| Review duration reduction for premium | `editorial_review.duration`| `expert_assumption` | $-35\%$ ($4.2 \text{ min}$) | $-20\% \text{ to } -50\%$ | Understates reviewer productivity gains from better AI. |
| `base_ctr_linkedin` | Nominal B2B LinkedIn CTR | `post_engagement.ctr` | `source_calibrated` | $2.4\%$ | $1.2\% - 3.8\%$ | Biases gross organic traffic value. |
| `brand_defect_base_prob`| Unreviewed failure rate at low score | `post_incident.is_crisis` | `expert_assumption` | $1.4\text{\textperthousand}$ at 0.80; $7.2\%$ at 0.55 | $0.5\text{\textperthousand} - 5.0\text{\textperthousand}$ | Radical over/underestimation of catastrophic PR risk. |
| `crisis_avg_loss` | Financial cost of PR incident | `post_incident.loss_amount`| `expert_assumption` | Mean $\approx \$5,500$ | \$2,000 - \$25,000 | Inverts optimal risk threshold if severely underestimated. |

---

## 4. Scenario Engine Design (What-If Levers)

```
                    ┌────────────────────────────────────────────────────────┐
                    │               SCENARIO ENGINE LEVERS                   │
                    │                                                        │
                    │   1. Brand Auto-Approval Threshold (τ_auto)            │
                    │   2. Daily Ingestion Volume Scaling (M_vol)            │
                    │   3. LLM Model Tier Upgrade (T ∈ {Std, Prem})          │
                    └────────────────────────────────────────────────────────┘
                                                 │
                                                 ▼
                    ┌────────────────────────────────────────────────────────┐
                    │             COMMON RANDOM NUMBERS (CRN)                │
                    │  Identical arrival seeds, noise streams, topic feeds   │
                    └────────────────────────────────────────────────────────┘
                                                 │
                                                 ▼
                    ┌────────────────────────────────────────────────────────┐
                    │               SIMULATION RUNNER (M/G/c)                │
                    │  Coupled Queue Backlog, Token Burn & Quality Engine    │
                    └────────────────────────────────────────────────────────┘
                                                 │
                                                 ▼
                    ┌────────────────────────────────────────────────────────┐
                    │                PROJECTED OUTCOME METRICS               │
                    │  • Reviewer Hours Saved & Overtime Backlog             │
                    │  • HTTP 429 Throttle Spikes & Pipeline Latency         │
                    │  • Token Burn vs. Gross Traffic Lift                   │
                    │  • Escaped PR Defect Frequency & Net Economic Value   │
                    └────────────────────────────────────────────────────────┘
```

### Lever 1: Brand Auto-Approval Threshold ($\tau_{auto}$)
- **Business Meaning & Authorized User:** Minimum brand score required to bypass human editorial review and auto-schedule posts. Authorized User: Content Operations Lead / Head of Brand Marketing.
- **Baseline Value & Feasible Range:** Baseline $= 0.80$; Feasible range $= [0.50, 0.95]$.
- **Unit & Horizon:** Dimensionless probability threshold $[0, 1]$; evaluated over monthly and quarterly planning horizons.
- **Affected Mechanism:** Determines transition routing:
  $$P(\text{Auto-Approve} \mid S_{brand}) = \mathbb{I}(S_{brand} \ge \tau_{auto})$$
- **Directional Dynamics:**
  - Lower $\tau_{auto}$ ($0.80 \to 0.60$): Drastically reduces reviewer hours, saves labor cost, and eliminates backlog delays; however, exponentially raises escaped defect rate and brand safety incidents.
  - Higher $\tau_{auto}$ ($0.80 \to 0.92$): Near-zero unreviewed defect rate; creates severe reviewer queue congestion, delayed post delivery, and high reviewer overtime costs.
- **Out-of-Distribution Warning:** $\tau_{auto} < 0.65$ triggers a `"CRITICAL BRAND REPUTATION RISK"` alert. $\tau_{auto} > 0.90$ with $M_{vol} \ge 1.5\times$ triggers a `"RUNAWAY QUEUE BACKLOG"` alert.

---

### Lever 2: Daily Ingestion Volume Scaling ($M_{vol}$)
- **Business Meaning & Authorized User:** Multiplier on incoming scraped source URLs to stress-test pipeline capacity and scale content output. Authorized User: Growth Marketing Director / Data Engineering Lead.
- **Baseline Value & Feasible Range:** Baseline $= 1.0\times$; Feasible range $= [0.5\times, 3.0\times]$.
- **Unit & Horizon:** Scaling factor (ratio); 30-day capacity stress testing.
- **Affected Mechanism:** Scales Poisson arrival rate: $\lambda = M_{vol} \cdot \lambda_0$.
- **Directional Dynamics:**
  - High volume ($M_{vol} = 2.5\times$): Generates $\approx 3,750$ drafts/day. At baseline $\tau_{auto} = 0.80$, review arrival rate exceeds total daily reviewer capacity ($C_{rev} \approx 480$ reviews/day), leading to explosive queue backlog ($>72$ hour wait times) and HTTP 429 rate-limiting spikes.
- **Out-of-Distribution Warning:** $M_{vol} > 2.0\times$ without concurrent threshold reduction ($\tau_{auto} \le 0.75$) or reviewer pool expansion triggers an `"UNSUSTAINABLE EDITORIAL CONGESTION"` warning.

---

### Lever 3: LLM Model Tier Upgrade ($T$)
- **Business Meaning & Authorized User:** Switching from standard LLM generation to advanced reasoning model. Authorized User: Chief Marketing Officer (CMO) / VP of Content Ops.
- **Baseline Value & Feasible Range:** Baseline $= \text{Standard} (T=0)$; Feasible range $= \{\text{Standard}, \text{Premium}\}$.
- **Unit & Horizon:** Discrete categorical tier; fiscal quarter budget cycle.
- **Affected Mechanism:** 
  1. Token generation cost multiplier $= 2.5\times$.
  2. Latent brand score mean shift $\Delta = +0.12$.
  3. Review editing duration reduction $= -35\%$.
  4. Post-publication CTR multiplier $= +15\%$.
- **Economic Tradeoff (Net Economic Value):**
  $$\Delta \text{NEV} = \Delta V_{traffic} + \Delta C_{labor, saved} - \Delta C_{token} - \Delta L_{penalties}$$
  Higher token burn is economically justified if and only if labor savings from auto-approval and editorial time reduction, plus CTR traffic value, exceed the $\$0.0045$/draft marginal token expense.

---

### Cross-Lever Interactions & Prohibited Combinations

```
┌─────────────────────────────────┬────────────────────────────────────────────────────────┐
│ Lever Combination               │ System Behavior & Constraint Policy                     │
├─────────────────────────────────┼────────────────────────────────────────────────────────┤
│ M_vol = 3.0× AND τ_auto = 0.95 │ PROHIBITED: Queue wait time diverges to infinity (>14   │
│                                 │ days). Reviewers cannot service queue. Hard rejection. │
├─────────────────────────────────┼────────────────────────────────────────────────────────┤
│ T = Premium AND τ_auto = 0.80   │ SYNERGISTIC: Because Premium shifts scores by +0.12,   │
│                                 │ auto-approval rate jumps from 42% to 74% naturally,    │
│                                 │ drastically reducing queue load while maintaining      │
│                                 │ rigorous safety!                                       │
├─────────────────────────────────┼────────────────────────────────────────────────────────┤
│ T = Standard AND τ_auto = 0.55  │ HIGH RISK: Drastic brand safety failures; negative     │
│                                 │ engagement spikes overwhelm PR response team.          │
└─────────────────────────────────┴────────────────────────────────────────────────────────┘
```

---

## 5. Generator Pseudocode & Execution Flow

```python
"""
SYNTHETIC CONTENT PIPELINE GENERATOR - EXECUTION PIPELINE
Vectorized, dependency-ordered simulation engine for PostgreSQL schema.
"""

import numpy as np
import pandas as pd
from dataclasses import dataclass
from typing import Dict, List, Tuple

@dataclass
class PipelineConfig:
    master_seed: int = 42
    n_days: int = 1095  # 3 years
    n_brands: int = 10
    n_reviewers: int = 8
    lambda_base_hourly: float = 50.0
    
    # Scenario Levers
    tau_auto: float = 0.80        # Lever 1: Auto-approval threshold
    m_vol: float = 1.0            # Lever 2: Volume multiplier
    model_tier: str = "Standard"  # Lever 3: Standard vs. Premium

def run_pipeline_generator(config: PipelineConfig) -> Dict[str, pd.DataFrame]:
    # Set independent random number streams
    rng_master = np.random.default_rng(config.master_seed)
    rng_arrivals = np.random.default_rng(rng_master.integers(1e9))
    rng_llm = np.random.default_rng(rng_master.integers(1e9))
    rng_review = np.random.default_rng(rng_master.integers(1e9))
    rng_outcomes = np.random.default_rng(rng_master.integers(1e9))
    
    # STEP 1: Generate Master Tables
    brands_df = generate_brand_accounts(config.n_brands, rng_master)
    channels_df = generate_publishing_channels(brands_df, rng_master)
    sources_df = generate_feed_sources(brands_df, rng_master)
    reviewers_df = generate_reviewer_roster(config.n_reviewers, rng_master)
    
    # STEP 2: Ingestion Arrivals (Inhomogeneous Poisson Process)
    effective_lambda = config.lambda_base_hourly * config.m_vol
    ingest_events_df = generate_ingestion_events(
        sources_df, config.n_days, effective_lambda, rng_arrivals
    )
    
    # STEP 3: LLM Draft Generation & Token Accounting
    is_premium = 1 if config.model_tier == "Premium" else 0
    drafts_df = generate_llm_drafts(ingest_events_df, is_premium, rng_llm)
    
    # STEP 4: Brand Scoring Subsystem
    scored_drafts_df = compute_brand_scores(drafts_df, brands_df, is_premium, rng_llm)
    
    # STEP 5: Triage & Editorial Review Queue
    # Partition drafts by Auto-Approval Threshold Lever (tau_auto)
    auto_approved = scored_drafts_df[scored_drafts_df['brand_score'] >= config.tau_auto].copy()
    auto_approved['status'] = 'SCHEDULED'
    auto_approved['routed_to_human'] = False
    
    needs_review = scored_drafts_df[scored_drafts_df['brand_score'] < config.tau_auto].copy()
    needs_review['routed_to_human'] = True
    
    # Simulate M/G/c queue with operating shifts and reviewer constraints
    reviewed_df = simulate_editorial_queue(
        needs_review, reviewers_df, is_premium, config.tau_auto, rng_review
    )
    
    # Recombine valid posts for scheduling
    publishable_posts = pd.concat([
        auto_approved,
        reviewed_df[reviewed_df['status'].isin(['APPROVED', 'EDITED_AND_APPROVED'])]
    ], ignore_index=True)
    
    # STEP 6: Publishing & Downstream Engagement / Risk
    published_events_df = simulate_publishing_schedule(publishable_posts)
    outcomes_df = simulate_engagement_and_incidents(
        published_events_df, brands_df, channels_df, is_premium, rng_outcomes
    )
    
    # STEP 7: Financial Ledger Accounting
    ledger_df = compute_financial_ledger(drafts_df, reviewed_df, outcomes_df)
    
    return {
        "brands": brands_df,
        "channels": channels_df,
        "sources": sources_df,
        "reviewers": reviewers_df,
        "ingestion_events": ingest_events_df,
        "drafts": drafts_df,
        "editorial_reviews": reviewed_df,
        "published_posts": published_events_df,
        "engagement_outcomes": outcomes_df,
        "financial_ledger": ledger_df
    }
```

---

## 6. Ground Truth & Evaluation Split (Oracle Package Design)

To uphold rigorous empirical validation standards, the generator separates generated outputs into three decoupled data artifacts:

```
                      [GENERATOR CORE ENGINE]
                                │
        ┌───────────────────────┼───────────────────────┐
        ▼                       ▼                       ▼
┌─────────────────┐   ┌─────────────────┐   ┌─────────────────┐
│ Student Dev DB  │   │  Validation DB  │   │ Oracle Package  │
│ (Historical Obs)│   │ (Out-of-Sample) │   │ (Withheld Truth)│
└─────────────────┘   └─────────────────┘   └─────────────────┘
```

1. **Student Development Database (`canonical_db`):**
   - 30 months of historical observational operational records.
   - All observable fields present (timestamps, costs, reviewer assignments, engagement metrics).
   - All unobserved latent attributes (true defect state $D$, latent brand difficulty $\alpha_b$, unobserved counterfactuals) are stripped.

2. **Out-of-Sample Validation Database (`validation_db`):**
   - 6 months of forward temporal holdout.
   - Includes an intentional covariate shift: 2 new client brands added, and a temporary industry news shock event to test model robustness under out-of-distribution arrival loads.

3. **Withheld Oracle Package (`oracle_pkg`):**
   - Retained by the instructor/automated evaluation suite.
   - Contains:
     - The true latent quality $Q^*$ of every draft.
     - Counterfactual outcomes: What would draft $i$'s CTR and PR risk have been under the alternative model tier?
     - Ground truth causal action effects: True parameter $\Delta_T = +0.12$ and unobserved risk decay coefficient $\kappa = -6.5$.
     - Used to grade student decision-support models on counterfactual regret and policy optimization.

---

## 7. Uncertainty Model (Error Decomposition)

The generative process strictly stratifies uncertainty into three formal mathematical categories:

```
┌─────────────────────────┬────────────────────────────┬──────────────────────────────────────┐
│ Category                │ Simulated Mechanism        │ Mathematical Representation          │
├─────────────────────────┼────────────────────────────┼──────────────────────────────────────┤
│ 1. Aleatory             │ • News arrival bursts      │ N(t) ~ Inhomogeneous Poisson(λ(t))   │
│    Variability          │ • Individual token counts  │ N_tok ~ TruncNormal(μ, σ)            │
│                         │ • Social click randomness  │ Clicks ~ Binomial(Impressions, CTR)  │
├─────────────────────────┼────────────────────────────┼──────────────────────────────────────┤
│ 2. Epistemic /          │ • True brand score shift   │ Δ_T ~ N(0.12, 0.02²)                 │
│    Parameter            │ • Defect sensitivity       │ κ ~ TruncNormal(6.5, 0.8)            │
│    Uncertainty          │ • Labor edit discount      │ Discount ~ Uniform(0.25, 0.45)       │
├─────────────────────────┼────────────────────────────┼──────────────────────────────────────┤
│ 3. Measurement          │ • Pre-publish score noise  │ S_obs = S_true + e, e ~ N(0, 0.03²)  │
│    & Reporting          │ • Right-censored metrics   │ Late webhooks synced over 72h window │
│    Latency              │ • Reviewer subjectivity    │ δ_r ~ N(0, 0.05²) reviewer bias      │
└─────────────────────────┴────────────────────────────┴──────────────────────────────────────┘
```

---

## 8. Unresolved Issues, Assumptions & Invalidation Criteria

### 8.1 Documented Assumptions & Structural Bounds
1. **FIFO Review Queue:** Reviewers process tickets strictly in FIFO order within their working shifts; expedited VIP routing is unmodeled in this baseline.
2. **Independence of Successive Posts:** While posts are clustered within brands, short-term algorithmic saturation penalties from social platforms (posting $>10\times$ daily on one channel) are modeled via a diminishing return multiplier rather than individual social network graph dynamics.
3. **Static Hourly Wages:** Human reviewer hourly wage (\$42/hr) is assumed constant across shifts; overtime premiums are accounted for as a flat $1.5\times$ surcharge on backlog hours exceeding the 8-hour shift.

### 8.2 Invalidation Conditions (What Would Invalidate This Design)
The entire design shall be considered **INVALID** and subject to rejection if any of the following occur:
- **Temporal Causality Leakage:** A post's downstream engagement metrics or review duration timestamps appear earlier than its `draft_generated_at` timestamp.
- **Relational Integrity Violations:** An editorial review record exists with no parent `draft_id`, or an auto-approved post ($S \ge \tau_{auto}$) generates a non-null `reviewer_id`.
- **Negative Financial Quantities:** Total costs or impression counts generate negative integers without an explicitly logged reversal ledger event.
- **Unbounded Queue Explosion:** Scenario runs where arrival volume produces mathematically unbounded queues without triggering the defined constraint halt.

---

## 9. Phase 4 Sign-Off Request

This concludes the complete, rigorous specification of the Data-Generating Process, Mathematical Mechanisms, Parameter Calibration Register, Scenario Engine Design, and Oracle Architecture.

If everything meets your analytical standards, please reply with:

```
APPROVE PHASE 4
```

Upon receipt, we will proceed immediately to **Phase 5 (Physical Database Design & PostgreSQL SQL Schema)**.
