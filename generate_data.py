"""
==============================================================================
SPS Corps Analytics Initiative: B2B SaaS Social Media Content Pipeline
Reproducible Data Generator & Empirical Simulation Engine

Candidate: Asmi Basnet
Target Decision Role: Social Media Content Manager / Growth Lead
Domain: B2B Developer SaaS Startup (3-person Marketing Team)

Generates:
1. Canonical relational tables (sources, content_cases, drafts, reviews,
   publications, analytics, case_events, financial_ledger, model_tiers, reviewers)
2. Hidden Oracle evaluation ground-truth table (oracle.ground_truth_evaluations)
3. Direct export to SQLite database (b2b_social_pipeline.db) and CSV exports.

Calibration Anchor:
- Team size: 3 people (CMI 2025 B2B Survey)
- AI adoption & noisy scoring: FaithBench (Bao et al. 2024)
- Period: 36 months of operational history
- Scale: ~7,800 cases, ~11,000 drafts, ~4,500 published posts
==============================================================================
"""

import argparse
import datetime
import json
import os
import sqlite3
import numpy as np
import pandas as pd


def get_random_state(seed: int = 42):
    return np.random.RandomState(seed)


def generate_pipeline_dataset(
    start_date_str: str = "2023-01-01",
    num_days: int = 1095,  # 36 months (~3 years)
    seed: int = 42,
    baseline_tau: float = 0.80,
    export_dir: str = "data_exports",
    sqlite_db_path: str = "b2b_social_pipeline.db"
):
    rng = get_random_state(seed)
    start_date = datetime.datetime.strptime(start_date_str, "%Y-%m-%d").replace(tzinfo=datetime.timezone.utc)

    print(f"[*] Initializing Simulation with seed={seed}, start_date={start_date_str}, duration={num_days} days...")

    # --------------------------------------------------------------------------
    # 1. Reference Tables: Model Tiers & Reviewers
    # --------------------------------------------------------------------------
    model_tiers = [
        {
            "tier_id": "tier_std",
            "tier_name": "Standard Tier (GPT-4o-mini / Claude 3 Haiku)",
            "provider": "OpenAI / Anthropic",
            "input_cost_per_million_tokens": 0.1500,
            "output_cost_per_million_tokens": 0.6000,
            "description": "Fast, high-throughput utility LLM for high-volume first drafts",
            "created_at": start_date.isoformat()
        },
        {
            "tier_id": "tier_adv",
            "tier_name": "Advanced Tier (GPT-4o / Claude 3.5 Sonnet)",
            "provider": "OpenAI / Anthropic",
            "input_cost_per_million_tokens": 2.5000,
            "output_cost_per_million_tokens": 10.0000,
            "description": "High-reasoning frontier model with nuanced technical tone",
            "created_at": start_date.isoformat()
        }
    ]

    # 3-person marketing team archetypes
    reviewers = [
        {
            "reviewer_id": "rev_01",
            "full_name": "Alex Mercer",
            "email": "alex.mercer@devscale.io",
            "role": "Social Media Content Manager / Growth Lead",
            "loaded_hourly_rate": 55.00,
            "speed_multiplier": 1.15,
            "is_active": True,
            "created_at": start_date.isoformat()
        },
        {
            "reviewer_id": "rev_02",
            "full_name": "Jordan Chen",
            "email": "jordan.chen@devscale.io",
            "role": "Technical Content Writer / Developer Advocate",
            "loaded_hourly_rate": 42.00,
            "speed_multiplier": 0.95,
            "is_active": True,
            "created_at": start_date.isoformat()
        },
        {
            "reviewer_id": "rev_03",
            "full_name": "Taylor Hayes",
            "email": "taylor.hayes@devscale.io",
            "role": "Marketing Operations Specialist (Part-time Reviewer)",
            "loaded_hourly_rate": 32.00,
            "speed_multiplier": 0.85,
            "is_active": True,
            "created_at": start_date.isoformat()
        }
    ]

    # Categories and base probabilities
    source_categories = [
        "engineering_blog",
        "product_release",
        "industry_news",
        "conference_talk",
        "competitor_update"
    ]
    category_weights = [0.35, 0.25, 0.20, 0.12, 0.08]

    # Containers for generated rows
    sources_data = []
    cases_data = []
    drafts_data = []
    reviews_data = []
    publications_data = []
    analytics_data = []
    case_events_data = []
    financial_ledger_data = []
    oracle_data = []

    case_counter = 1
    draft_counter = 1
    review_counter = 1
    pub_counter = 1
    analytics_counter = 1
    event_counter = 1
    ledger_counter = 1

    # Hourly rate lookup
    reviewer_lookup = {r["reviewer_id"]: r for r in reviewers}
    reviewer_ids = [r["reviewer_id"] for r in reviewers]

    print("[*] Simulating arrival process and operational workflow...")

    for day_idx in range(num_days):
        current_day = start_date + datetime.timedelta(days=day_idx)
        is_weekend = current_day.weekday() >= 5

        # News arrival intensity
        if is_weekend:
            expected_sources = 2.0  # Lighter arrivals on weekend
        else:
            # Weekday baseline ~ 10 candidate sources per day
            # Occasional news spikes (breaking releases, conferences)
            is_spike = rng.rand() < 0.04
            expected_sources = 18.0 if is_spike else 9.5

        num_sources = rng.poisson(expected_sources)

        for _ in range(num_sources):
            # Arrival time throughout the day (concentrated in business hours 08:00 - 18:00 UTC)
            arrival_hour = int(np.clip(rng.normal(loc=13.0, scale=3.5), 0, 23))
            arrival_minute = rng.randint(0, 60)
            arrival_second = rng.randint(0, 60)
            arrival_time = current_day.replace(hour=arrival_hour, minute=arrival_minute, second=arrival_second)

            source_id = f"src_{case_counter:06d}"
            category = rng.choice(source_categories, p=category_weights)
            text_length = int(np.clip(rng.lognormal(mean=7.2, sigma=0.55), 300, 8000))
            
            sources_data.append({
                "source_id": source_id,
                "source_url": f"https://techradar.example.com/item/{source_id}",
                "title": f"DevOps & Platform Engineering Brief #{case_counter}: {category.replace('_', ' ').title()}",
                "category": category,
                "extracted_text_length": text_length,
                "summary_text": f"Summary of technical briefing on {category} covering architecture and release updates.",
                "ingestion_timestamp": arrival_time.isoformat(),
                "created_at": arrival_time.isoformat()
            })

            case_id = f"case_{case_counter:06d}"
            case_created_at = arrival_time

            # Log case ingestion event
            case_events_data.append({
                "event_id": event_counter,
                "case_id": case_id,
                "activity_name": "source_ingested",
                "event_timestamp": arrival_time.isoformat(),
                "actor_type": "system",
                "actor_id": "rss_ingest_daemon",
                "payload_metadata": json.dumps({"source_id": source_id, "category": category, "text_length": text_length}),
                "created_at": arrival_time.isoformat()
            })
            event_counter += 1

            # Drafting process (time delta: 1 - 5 minutes after ingestion)
            draft_time = arrival_time + datetime.timedelta(seconds=int(rng.uniform(60, 300)))
            
            # Draft multiplicity: usually 1 draft, sometimes a second variant (e.g. LinkedIn primary, X secondary)
            has_x_variant = rng.rand() < 0.38
            num_drafts = 2 if has_x_variant else 1

            case_drafts = []
            case_has_published_post = False
            case_final_status = "ingested"

            for draft_idx in range(num_drafts):
                platform = "linkedin" if draft_idx == 0 else "x"
                draft_id = f"dft_{draft_counter:06d}"

                # Model Tier: 80% standard tier, 20% advanced tier in baseline
                tier = "tier_adv" if rng.rand() < 0.20 else "tier_std"
                tier_cfg = model_tiers[1] if tier == "tier_adv" else model_tiers[0]

                # Token usage
                prompt_tokens = int(np.clip(rng.normal(loc=1400, scale=250), 600, 3200))
                completion_tokens = int(np.clip(rng.normal(loc=260, scale=50), 100, 600)) if platform == "linkedin" else int(np.clip(rng.normal(loc=90, scale=25), 40, 200))
                
                token_cost = (
                    (prompt_tokens / 1_000_000.0) * tier_cfg["input_cost_per_million_tokens"] +
                    (completion_tokens / 1_000_000.0) * tier_cfg["output_cost_per_million_tokens"]
                )

                # Latent Quality Q* ~ Beta distribution shifted by tier and category
                # Advanced tier shifts quality upwards by ~0.10
                base_alpha, base_beta = (5.5, 2.2) if tier == "tier_adv" else (4.2, 2.4)
                if category == "engineering_blog":
                    base_alpha += 0.8
                elif category == "product_release":
                    base_alpha += 0.5
                
                latent_quality = float(np.clip(rng.beta(base_alpha, base_beta), 0.05, 0.99))

                # Observed Brand Score S = Q* + noise
                # FaithBench calibration: detector balanced accuracy is noisy (~50-58% on subtle hallucinations)
                noise_sigma = 0.09
                measurement_noise = float(rng.normal(0, noise_sigma))
                observed_brand_score = float(np.clip(latent_quality + measurement_noise, 0.00, 1.00))

                scored_time = draft_time + datetime.timedelta(seconds=int(rng.uniform(15, 60)))

                # Triage logic based on auto-approval threshold tau
                floor_reject = 0.50
                if observed_brand_score >= baseline_tau:
                    triage_decision = "auto_approve"
                elif observed_brand_score >= floor_reject:
                    triage_decision = "route_to_review"
                else:
                    triage_decision = "auto_reject"

                draft_row = {
                    "draft_id": draft_id,
                    "case_id": case_id,
                    "platform": platform,
                    "model_tier_id": tier,
                    "draft_variation_number": draft_idx + 1,
                    "draft_text": f"Technical insights on {category.replace('_', ' ')}: Accelerating developer velocity with clean abstractions. #SoftwareEngineering #{platform.capitalize()}",
                    "prompt_tokens": prompt_tokens,
                    "completion_tokens": completion_tokens,
                    "token_cost": round(token_cost, 5),
                    "observed_brand_score": round(observed_brand_score, 4),
                    "triage_decision": triage_decision,
                    "generated_at": draft_time.isoformat(),
                    "scored_at": scored_time.isoformat()
                }
                drafts_data.append(draft_row)
                case_drafts.append(draft_row)

                # Log Draft Generated & Scored Events
                case_events_data.append({
                    "event_id": event_counter,
                    "case_id": case_id,
                    "activity_name": "draft_generated",
                    "event_timestamp": draft_time.isoformat(),
                    "actor_type": "system",
                    "actor_id": f"llm_engine_{tier}",
                    "payload_metadata": json.dumps({"draft_id": draft_id, "platform": platform, "tokens": prompt_tokens + completion_tokens}),
                    "created_at": draft_time.isoformat()
                })
                event_counter += 1

                case_events_data.append({
                    "event_id": event_counter,
                    "case_id": case_id,
                    "activity_name": "brand_scored",
                    "event_timestamp": scored_time.isoformat(),
                    "actor_type": "system",
                    "actor_id": "brand_evaluator_v1",
                    "payload_metadata": json.dumps({"draft_id": draft_id, "score": round(observed_brand_score, 4), "triage": triage_decision}),
                    "created_at": scored_time.isoformat()
                })
                event_counter += 1

                # Financial Ledger: LLM token cost entry
                financial_ledger_data.append({
                    "entry_id": ledger_counter,
                    "case_id": case_id,
                    "transaction_timestamp": scored_time.isoformat(),
                    "ledger_category": "cost",
                    "cost_revenue_type": "llm_token_expense",
                    "amount": round(token_cost, 4),
                    "currency": "USD",
                    "reference_table": "drafts",
                    "reference_id": draft_id,
                    "notes": f"LLM inference tokens for draft {draft_id} ({tier})",
                    "created_at": scored_time.isoformat()
                })
                ledger_counter += 1

                # Hidden Oracle Evaluation Data
                true_flaw_flag = bool(latent_quality < 0.60)
                # Counterfactual probability of incident if published unreviewed:
                # High if latent quality is poor, near 0 if quality is high
                if latent_quality < 0.50:
                    cf_incident_prob = 0.22
                elif latent_quality < 0.65:
                    cf_incident_prob = 0.08
                elif latent_quality < 0.80:
                    cf_incident_prob = 0.015
                else:
                    cf_incident_prob = 0.001

                oracle_data.append({
                    "draft_id": draft_id,
                    "case_id": case_id,
                    "true_latent_quality": round(latent_quality, 4),
                    "measurement_noise": round(measurement_noise, 4),
                    "true_flaw_flag": true_flaw_flag,
                    "counterfactual_incident_prob": round(cf_incident_prob, 4),
                    "counterfactual_advanced_quality": round(float(np.clip(latent_quality + 0.12, 0.0, 1.0)), 4),
                    "simulation_seed": seed,
                    "created_at": scored_time.isoformat()
                })

                # Triage Execution
                if triage_decision == "auto_approve":
                    case_events_data.append({
                        "event_id": event_counter,
                        "case_id": case_id,
                        "activity_name": "triage_auto_approved",
                        "event_timestamp": scored_time.isoformat(),
                        "actor_type": "system",
                        "actor_id": "triage_policy_engine",
                        "payload_metadata": json.dumps({"draft_id": draft_id, "tau": baseline_tau}),
                        "created_at": scored_time.isoformat()
                    })
                    event_counter += 1

                    # Labor avoided benefit: ~8 minutes of editorial time avoided @ $45/hr avg = ~$6.00
                    labor_avoided = 6.00
                    financial_ledger_data.append({
                        "entry_id": ledger_counter,
                        "case_id": case_id,
                        "transaction_timestamp": scored_time.isoformat(),
                        "ledger_category": "cost_avoidance",
                        "cost_revenue_type": "labor_avoided_value",
                        "amount": labor_avoided,
                        "currency": "USD",
                        "reference_table": "drafts",
                        "reference_id": draft_id,
                        "notes": "Estimated editorial labor avoided via automated approval",
                        "created_at": scored_time.isoformat()
                    })
                    ledger_counter += 1

                    # Schedule and publish
                    sched_time = scored_time + datetime.timedelta(minutes=int(rng.uniform(10, 180)))
                    pub_time = sched_time + datetime.timedelta(seconds=int(rng.uniform(5, 30)))
                    
                    # Unreviewed post incident risk: depends on true latent quality
                    incident_drawn = (rng.rand() < cf_incident_prob)
                    incident_type = None
                    incident_cost = 0.0
                    if incident_drawn:
                        incident_type = rng.choice([
                            "technical_inaccuracy",
                            "off_brand_tone",
                            "hallucinated_feature",
                            "timing_sensitivity_backlash"
                        ])
                        incident_cost = round(float(rng.lognormal(mean=7.5, sigma=0.6)), 2) # ~$1,800 avg

                    pub_id = f"pub_{pub_counter:06d}"
                    publications_data.append({
                        "publication_id": pub_id,
                        "draft_id": draft_id,
                        "case_id": case_id,
                        "platform": platform,
                        "account_handle": "@devscale_hq" if platform == "linkedin" else "@devscale_tech",
                        "final_post_text": draft_row["draft_text"],
                        "approval_route": "auto_approved",
                        "scheduled_at": sched_time.isoformat(),
                        "published_at": pub_time.isoformat(),
                        "api_status_code": 200 if rng.rand() > 0.005 else 500,
                        "post_url": f"https://{platform}.com/devscale/post/{pub_id}",
                        "is_brand_incident": incident_drawn,
                        "incident_type": incident_type,
                        "incident_cost": incident_cost
                    })

                    # Events for post
                    case_events_data.append({
                        "event_id": event_counter,
                        "case_id": case_id,
                        "activity_name": "post_scheduled",
                        "event_timestamp": sched_time.isoformat(),
                        "actor_type": "system",
                        "actor_id": "scheduler_service",
                        "payload_metadata": json.dumps({"publication_id": pub_id, "scheduled_at": sched_time.isoformat()}),
                        "created_at": sched_time.isoformat()
                    })
                    event_counter += 1

                    case_events_data.append({
                        "event_id": event_counter,
                        "case_id": case_id,
                        "activity_name": "post_published",
                        "event_timestamp": pub_time.isoformat(),
                        "actor_type": "publisher_bot",
                        "actor_id": "social_api_client",
                        "payload_metadata": json.dumps({"publication_id": pub_id, "platform": platform}),
                        "created_at": pub_time.isoformat()
                    })
                    event_counter += 1

                    if incident_drawn:
                        case_events_data.append({
                            "event_id": event_counter,
                            "case_id": case_id,
                            "activity_name": "brand_incident_flagged",
                            "event_timestamp": (pub_time + datetime.timedelta(hours=2)).isoformat(),
                            "actor_type": "system",
                            "actor_id": "pr_monitoring_service",
                            "payload_metadata": json.dumps({"publication_id": pub_id, "incident_type": incident_type, "incident_cost": incident_cost}),
                            "created_at": (pub_time + datetime.timedelta(hours=2)).isoformat()
                        })
                        event_counter += 1

                        financial_ledger_data.append({
                            "entry_id": ledger_counter,
                            "case_id": case_id,
                            "transaction_timestamp": (pub_time + datetime.timedelta(hours=2)).isoformat(),
                            "ledger_category": "cost",
                            "cost_revenue_type": "brand_incident_cleanup_cost",
                            "amount": incident_cost,
                            "currency": "USD",
                            "reference_table": "publications",
                            "reference_id": pub_id,
                            "notes": f"Remediation, PR advisory, and customer communications for {incident_type}",
                            "created_at": (pub_time + datetime.timedelta(hours=2)).isoformat()
                        })
                        ledger_counter += 1

                    # Analytics tracking at lags: 1h, 24h, 72h, 168h (7 days)
                    base_reach = 1200 if platform == "linkedin" else 450
                    # Quality boost on reach
                    quality_factor = 0.6 + 0.8 * latent_quality
                    
                    cum_impressions = 0
                    cum_clicks = 0
                    cum_leads = 0

                    for lag in [1, 24, 72, 168]:
                        lag_time = pub_time + datetime.timedelta(hours=lag)
                        # Growth curve across lags: ~15% at 1h, ~60% at 24h, ~85% at 72h, 100% at 168h
                        lag_growth = {1: 0.18, 24: 0.65, 72: 0.88, 168: 1.00}[lag]
                        total_expected_imp = int(rng.negative_binomial(n=10, p=0.008) * quality_factor) + base_reach
                        cur_impressions = int(total_expected_imp * lag_growth)
                        
                        ctr = float(np.clip(rng.beta(2.5, 95.0), 0.005, 0.065))
                        cur_clicks = int(cur_impressions * ctr)
                        shares = int(cur_clicks * rng.uniform(0.05, 0.20))
                        comments = int(cur_clicks * rng.uniform(0.04, 0.18))
                        reactions = int(cur_impressions * rng.uniform(0.01, 0.04))
                        
                        # Lead conversions from clicks (B2B whitepaper/trial signups)
                        lead_conv_rate = float(np.clip(rng.beta(1.2, 40.0), 0.005, 0.05))
                        new_leads = int(cur_clicks * lead_conv_rate)
                        est_lead_value = new_leads * 150.0  # $150 average value per qualified developer lead

                        analytics_row_id = f"an_{analytics_counter:07d}"
                        analytics_data.append({
                            "analytics_id": analytics_row_id,
                            "publication_id": pub_id,
                            "measurement_lag_hours": lag,
                            "recorded_at": lag_time.isoformat(),
                            "impressions": cur_impressions,
                            "clicks": cur_clicks,
                            "shares": shares,
                            "reactions": reactions,
                            "comments": comments,
                            "lead_conversions": new_leads,
                            "estimated_lead_value": est_lead_value
                        })
                        analytics_counter += 1

                        # On final 168h lag, credit lead value to financial ledger
                        if lag == 168 and est_lead_value > 0:
                            financial_ledger_data.append({
                                "entry_id": ledger_counter,
                                "case_id": case_id,
                                "transaction_timestamp": lag_time.isoformat(),
                                "ledger_category": "revenue",
                                "cost_revenue_type": "lead_conversion_revenue",
                                "amount": est_lead_value,
                                "currency": "USD",
                                "reference_table": "analytics",
                                "reference_id": analytics_row_id,
                                "notes": f"Attributed pipeline value from {new_leads} signups ({platform})",
                                "created_at": lag_time.isoformat()
                            })
                            ledger_counter += 1

                    pub_counter += 1
                    case_has_published_post = True
                    case_final_status = "published"

                elif triage_decision == "route_to_review":
                    case_events_data.append({
                        "event_id": event_counter,
                        "case_id": case_id,
                        "activity_name": "triage_routed_to_review",
                        "event_timestamp": scored_time.isoformat(),
                        "actor_type": "system",
                        "actor_id": "triage_policy_engine",
                        "payload_metadata": json.dumps({"draft_id": draft_id, "score": round(observed_brand_score, 4)}),
                        "created_at": scored_time.isoformat()
                    })
                    event_counter += 1

                    # Review queue arrival: human reviewer claims draft
                    # Queue wait duration: depends on business hours (typically 20m to 4 hours)
                    wait_minutes = rng.exponential(scale=65.0) + 15.0
                    review_start = scored_time + datetime.timedelta(minutes=wait_minutes)
                    
                    chosen_reviewer_id = rng.choice(reviewer_ids)
                    chosen_reviewer = reviewer_lookup[chosen_reviewer_id]

                    # Human decision depends on true latent quality
                    if latent_quality >= 0.78:
                        action = "approve"
                        edit_extent = "none"
                        base_duration = 4.0
                    elif latent_quality >= 0.58:
                        action = "edit"
                        edit_extent = "minor_polish" if rng.rand() < 0.70 else "material_rewrite"
                        base_duration = 9.5 if edit_extent == "minor_polish" else 18.0
                    else:
                        action = "reject"
                        edit_extent = "none"
                        base_duration = 5.0

                    review_duration = float(np.clip(
                        rng.lognormal(mean=np.log(base_duration), sigma=0.25) / chosen_reviewer["speed_multiplier"],
                        1.5,
                        45.0
                    ))
                    review_finish = review_start + datetime.timedelta(minutes=review_duration)
                    labor_cost = round((review_duration / 60.0) * chosen_reviewer["loaded_hourly_rate"], 2)

                    review_id = f"rev_{review_counter:06d}"
                    reviews_data.append({
                        "review_id": review_id,
                        "draft_id": draft_id,
                        "case_id": case_id,
                        "reviewer_id": chosen_reviewer_id,
                        "review_action": action,
                        "edit_extent": edit_extent,
                        "edited_text": f"[Edited by {chosen_reviewer['full_name']}]: {draft_row['draft_text']}" if action == "edit" else None,
                        "review_started_at": review_start.isoformat(),
                        "review_completed_at": review_finish.isoformat(),
                        "duration_minutes": round(review_duration, 2),
                        "labor_cost": labor_cost,
                        "reviewer_comments": f"Action: {action}. Extent: {edit_extent}."
                    })
                    review_counter += 1

                    # Events for review
                    case_events_data.append({
                        "event_id": event_counter,
                        "case_id": case_id,
                        "activity_name": "review_claimed",
                        "event_timestamp": review_start.isoformat(),
                        "actor_type": "reviewer",
                        "actor_id": chosen_reviewer_id,
                        "payload_metadata": json.dumps({"draft_id": draft_id, "reviewer": chosen_reviewer_id}),
                        "created_at": review_start.isoformat()
                    })
                    event_counter += 1

                    activity_action_map = {
                        "approve": "review_completed_approved",
                        "edit": "review_completed_edited",
                        "reject": "review_completed_rejected"
                    }
                    case_events_data.append({
                        "event_id": event_counter,
                        "case_id": case_id,
                        "activity_name": activity_action_map[action],
                        "event_timestamp": review_finish.isoformat(),
                        "actor_type": "reviewer",
                        "actor_id": chosen_reviewer_id,
                        "payload_metadata": json.dumps({"review_id": review_id, "duration": round(review_duration, 2), "action": action}),
                        "created_at": review_finish.isoformat()
                    })
                    event_counter += 1

                    # Financial ledger: Reviewer labor cost
                    financial_ledger_data.append({
                        "entry_id": ledger_counter,
                        "case_id": case_id,
                        "transaction_timestamp": review_finish.isoformat(),
                        "ledger_category": "cost",
                        "cost_revenue_type": "reviewer_labor_expense",
                        "amount": labor_cost,
                        "currency": "USD",
                        "reference_table": "reviews",
                        "reference_id": review_id,
                        "notes": f"Editorial labor by {chosen_reviewer['full_name']} ({round(review_duration, 1)}m)",
                        "created_at": review_finish.isoformat()
                    })
                    ledger_counter += 1

                    # If approved or edited, post is scheduled and published
                    if action in ("approve", "edit"):
                        sched_time = review_finish + datetime.timedelta(minutes=int(rng.uniform(10, 120)))
                        pub_time = sched_time + datetime.timedelta(seconds=int(rng.uniform(5, 30)))
                        
                        # Human review filters out 99% of incidents!
                        incident_drawn = (rng.rand() < 0.001)
                        incident_type = None
                        incident_cost = 0.0
                        if incident_drawn:
                            incident_type = "technical_inaccuracy"
                            incident_cost = round(float(rng.lognormal(mean=7.0, sigma=0.5)), 2)

                        pub_id = f"pub_{pub_counter:06d}"
                        final_text = (f"[Polished]: {draft_row['draft_text']}" if action == "edit" else draft_row["draft_text"])
                        publications_data.append({
                            "publication_id": pub_id,
                            "draft_id": draft_id,
                            "case_id": case_id,
                            "platform": platform,
                            "account_handle": "@devscale_hq" if platform == "linkedin" else "@devscale_tech",
                            "final_post_text": final_text,
                            "approval_route": "human_approved",
                            "scheduled_at": sched_time.isoformat(),
                            "published_at": pub_time.isoformat(),
                            "api_status_code": 200,
                            "post_url": f"https://{platform}.com/devscale/post/{pub_id}",
                            "is_brand_incident": incident_drawn,
                            "incident_type": incident_type,
                            "incident_cost": incident_cost
                        })

                        case_events_data.append({
                            "event_id": event_counter,
                            "case_id": case_id,
                            "activity_name": "post_scheduled",
                            "event_timestamp": sched_time.isoformat(),
                            "actor_type": "system",
                            "actor_id": "scheduler_service",
                            "payload_metadata": json.dumps({"publication_id": pub_id}),
                            "created_at": sched_time.isoformat()
                        })
                        event_counter += 1

                        case_events_data.append({
                            "event_id": event_counter,
                            "case_id": case_id,
                            "activity_name": "post_published",
                            "event_timestamp": pub_time.isoformat(),
                            "actor_type": "publisher_bot",
                            "actor_id": "social_api_client",
                            "payload_metadata": json.dumps({"publication_id": pub_id}),
                            "created_at": pub_time.isoformat()
                        })
                        event_counter += 1

                        if incident_drawn:
                            case_events_data.append({
                                "event_id": event_counter,
                                "case_id": case_id,
                                "activity_name": "brand_incident_flagged",
                                "event_timestamp": (pub_time + datetime.timedelta(hours=2)).isoformat(),
                                "actor_type": "system",
                                "actor_id": "pr_monitoring_service",
                                "payload_metadata": json.dumps({"publication_id": pub_id, "incident_type": incident_type, "incident_cost": incident_cost}),
                                "created_at": (pub_time + datetime.timedelta(hours=2)).isoformat()
                            })
                            event_counter += 1

                            financial_ledger_data.append({
                                "entry_id": ledger_counter,
                                "case_id": case_id,
                                "transaction_timestamp": (pub_time + datetime.timedelta(hours=2)).isoformat(),
                                "ledger_category": "cost",
                                "cost_revenue_type": "brand_incident_cleanup_cost",
                                "amount": incident_cost,
                                "currency": "USD",
                                "reference_table": "publications",
                                "reference_id": pub_id,
                                "notes": f"Remediation, PR advisory, and communications for reviewed post {incident_type}",
                                "created_at": (pub_time + datetime.timedelta(hours=2)).isoformat()
                            })
                            ledger_counter += 1

                        # Analytics for human approved post (quality is preserved or improved)
                        effective_quality = min(1.0, latent_quality + (0.15 if action == "edit" else 0.0))
                        base_reach = 1200 if platform == "linkedin" else 450
                        quality_factor = 0.6 + 0.8 * effective_quality

                        for lag in [1, 24, 72, 168]:
                            lag_time = pub_time + datetime.timedelta(hours=lag)
                            lag_growth = {1: 0.18, 24: 0.65, 72: 0.88, 168: 1.00}[lag]
                            total_expected_imp = int(rng.negative_binomial(n=10, p=0.008) * quality_factor) + base_reach
                            cur_impressions = int(total_expected_imp * lag_growth)
                            
                            ctr = float(np.clip(rng.beta(2.8, 92.0), 0.008, 0.070))
                            cur_clicks = int(cur_impressions * ctr)
                            shares = int(cur_clicks * rng.uniform(0.06, 0.22))
                            comments = int(cur_clicks * rng.uniform(0.05, 0.20))
                            reactions = int(cur_impressions * rng.uniform(0.015, 0.045))
                            
                            lead_conv_rate = float(np.clip(rng.beta(1.3, 38.0), 0.006, 0.055))
                            new_leads = int(cur_clicks * lead_conv_rate)
                            est_lead_value = new_leads * 150.0

                            analytics_row_id = f"an_{analytics_counter:07d}"
                            analytics_data.append({
                                "analytics_id": analytics_row_id,
                                "publication_id": pub_id,
                                "measurement_lag_hours": lag,
                                "recorded_at": lag_time.isoformat(),
                                "impressions": cur_impressions,
                                "clicks": cur_clicks,
                                "shares": shares,
                                "reactions": reactions,
                                "comments": comments,
                                "lead_conversions": new_leads,
                                "estimated_lead_value": est_lead_value
                            })
                            analytics_counter += 1

                            if lag == 168 and est_lead_value > 0:
                                financial_ledger_data.append({
                                    "entry_id": ledger_counter,
                                    "case_id": case_id,
                                    "transaction_timestamp": lag_time.isoformat(),
                                    "ledger_category": "revenue",
                                    "cost_revenue_type": "lead_conversion_revenue",
                                    "amount": est_lead_value,
                                    "currency": "USD",
                                    "reference_table": "analytics",
                                    "reference_id": analytics_row_id,
                                    "notes": f"Attributed pipeline revenue from reviewed post ({platform})",
                                    "created_at": lag_time.isoformat()
                                })
                                ledger_counter += 1

                        pub_counter += 1
                        case_has_published_post = True
                        case_final_status = "published"
                    else:
                        if not case_has_published_post:
                            case_final_status = "rejected"

                else: # triage_decision == "auto_reject"
                    case_events_data.append({
                        "event_id": event_counter,
                        "case_id": case_id,
                        "activity_name": "triage_auto_rejected",
                        "event_timestamp": scored_time.isoformat(),
                        "actor_type": "system",
                        "actor_id": "triage_policy_engine",
                        "payload_metadata": json.dumps({"draft_id": draft_id, "score": round(observed_brand_score, 4)}),
                        "created_at": scored_time.isoformat()
                    })
                    event_counter += 1
                    if not case_has_published_post:
                        case_final_status = "rejected"

                draft_counter += 1

            # Determine case closure
            case_closed_time = scored_time + datetime.timedelta(hours=int(rng.uniform(1, 48)))
            cases_data.append({
                "case_id": case_id,
                "source_id": source_id,
                "lifecycle_status": case_final_status,
                "assigned_reviewer_id": chosen_reviewer_id if any(d["triage_decision"] == "route_to_review" for d in case_drafts) else None,
                "applied_threshold_tau": baseline_tau,
                "created_at": case_created_at.isoformat(),
                "closed_at": case_closed_time.isoformat()
            })
            case_counter += 1

    print(f"[+] Simulation Complete:")
    print(f"    - Sources: {len(sources_data):,}")
    print(f"    - Cases: {len(cases_data):,}")
    print(f"    - Drafts: {len(drafts_data):,}")
    print(f"    - Reviews: {len(reviews_data):,}")
    print(f"    - Publications: {len(publications_data):,}")
    print(f"    - Analytics Records: {len(analytics_data):,}")
    print(f"    - Case Events: {len(case_events_data):,}")
    print(f"    - Financial Ledger Entries: {len(financial_ledger_data):,}")
    print(f"    - Oracle Hidden Rows: {len(oracle_data):,}")

    # Convert to DataFrames
    dfs = {
        "model_tiers": pd.DataFrame(model_tiers),
        "reviewers": pd.DataFrame(reviewers),
        "sources": pd.DataFrame(sources_data),
        "content_cases": pd.DataFrame(cases_data),
        "drafts": pd.DataFrame(drafts_data),
        "reviews": pd.DataFrame(reviews_data),
        "publications": pd.DataFrame(publications_data),
        "analytics": pd.DataFrame(analytics_data),
        "case_events": pd.DataFrame(case_events_data),
        "financial_ledger": pd.DataFrame(financial_ledger_data),
        "oracle_ground_truth": pd.DataFrame(oracle_data)
    }

    # Export to CSV
    os.makedirs(export_dir, exist_ok=True)
    print(f"[*] Exporting CSV files to {export_dir}...")
    for table_name, df in dfs.items():
        csv_path = os.path.join(export_dir, f"{table_name}.csv")
        df.to_csv(csv_path, index=False)
    print(f"[+] Successfully exported {len(dfs)} CSV tables.")

    # Export to SQLite database
    print(f"[*] Exporting relational tables to SQLite ({sqlite_db_path})...")
    conn = sqlite3.connect(sqlite_db_path)
    for table_name, df in dfs.items():
        df.to_sql(table_name, conn, if_exists="replace", index=False)

    # Create analytical views in SQLite
    cur = conn.cursor()
    cur.execute("DROP VIEW IF EXISTS vw_content_throughput;")
    cur.execute("""
    CREATE VIEW vw_content_throughput AS
    SELECT 
        c.case_id,
        s.category AS source_category,
        c.lifecycle_status,
        c.created_at AS ingestion_time,
        p.published_at,
        p.approval_route
    FROM content_cases c
    JOIN sources s ON c.source_id = s.source_id
    LEFT JOIN publications p ON c.case_id = p.case_id;
    """)

    cur.execute("DROP VIEW IF EXISTS vw_review_performance;")
    cur.execute("""
    CREATE VIEW vw_review_performance AS
    SELECT 
        r.reviewer_id,
        rv.full_name AS reviewer_name,
        COUNT(r.review_id) AS total_reviews_handled,
        SUM(CASE WHEN r.review_action = 'approve' THEN 1 ELSE 0 END) AS approved_as_is,
        SUM(CASE WHEN r.review_action = 'edit' THEN 1 ELSE 0 END) AS edited,
        SUM(CASE WHEN r.review_action = 'reject' THEN 1 ELSE 0 END) AS rejected,
        ROUND(AVG(r.duration_minutes), 2) AS avg_duration_minutes,
        ROUND(SUM(r.duration_minutes) / 60.0, 2) AS total_hours_spent,
        ROUND(SUM(r.labor_cost), 2) AS total_labor_expense
    FROM reviews r
    JOIN reviewers rv ON r.reviewer_id = rv.reviewer_id
    GROUP BY r.reviewer_id, rv.full_name;
    """)

    cur.execute("DROP VIEW IF EXISTS vw_policy_nev;")
    cur.execute("""
    CREATE VIEW vw_policy_nev AS
    WITH pub_summary AS (
        SELECT 
            COALESCE(c.applied_threshold_tau, 0.80) AS auto_approval_threshold_tau,
            COUNT(DISTINCT c.case_id) AS total_cases,
            COUNT(DISTINCT d.draft_id) AS total_drafts,
            COUNT(DISTINCT p.publication_id) AS total_publications,
            COUNT(DISTINCT CASE WHEN p.approval_route = 'auto_approved' THEN p.publication_id END) AS auto_approved_count,
            COUNT(DISTINCT CASE WHEN p.approval_route = 'human_approved' THEN p.publication_id END) AS human_reviewed_count,
            COUNT(DISTINCT CASE WHEN p.is_brand_incident = 1 THEN p.publication_id END) AS total_brand_incidents
        FROM content_cases c
        LEFT JOIN drafts d ON c.case_id = d.case_id
        LEFT JOIN publications p ON c.case_id = p.case_id
        GROUP BY COALESCE(c.applied_threshold_tau, 0.80)
    ),
    ledger_summary AS (
        SELECT 
            COALESCE(c.applied_threshold_tau, 0.80) AS auto_approval_threshold_tau,
            ROUND(SUM(CASE WHEN fl.cost_revenue_type = 'lead_conversion_revenue' THEN fl.amount ELSE 0 END), 2) AS total_lead_revenue,
            ROUND(SUM(CASE WHEN fl.cost_revenue_type = 'labor_avoided_value' THEN fl.amount ELSE 0 END), 2) AS total_labor_avoided_value,
            ROUND(SUM(CASE WHEN fl.cost_revenue_type = 'llm_token_expense' THEN fl.amount ELSE 0 END), 2) AS total_token_expense,
            ROUND(SUM(CASE WHEN fl.cost_revenue_type = 'reviewer_labor_expense' THEN fl.amount ELSE 0 END), 2) AS total_reviewer_expense,
            ROUND(SUM(CASE WHEN fl.cost_revenue_type = 'brand_incident_cleanup_cost' THEN fl.amount ELSE 0 END), 2) AS total_incident_costs
        FROM content_cases c
        JOIN financial_ledger fl ON c.case_id = fl.case_id
        GROUP BY COALESCE(c.applied_threshold_tau, 0.80)
    )
    SELECT 
        p.auto_approval_threshold_tau,
        p.total_cases,
        p.total_drafts,
        p.total_publications,
        p.auto_approved_count,
        p.human_reviewed_count,
        p.total_brand_incidents,
        ROUND(1000.0 * p.total_brand_incidents / NULLIF(p.total_publications, 0), 2) AS incidents_per_1000_posts,
        l.total_lead_revenue,
        l.total_labor_avoided_value,
        l.total_token_expense,
        l.total_reviewer_expense,
        l.total_incident_costs,
        ROUND(
            l.total_lead_revenue + l.total_labor_avoided_value - l.total_token_expense - l.total_reviewer_expense - l.total_incident_costs,
            2
        ) AS net_economic_value
    FROM pub_summary p
    LEFT JOIN ledger_summary l ON p.auto_approval_threshold_tau = l.auto_approval_threshold_tau;
    """)

    conn.commit()
    conn.close()
    print(f"[+] SQLite database build complete at {sqlite_db_path}.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Synthetic Relational Data Generator for B2B Social Media Review Policy")
    parser.add_argument("--days", type=int, default=1095, help="Number of operational days to simulate (default 1095 = 3 years)")
    parser.add_argument("--seed", type=int, default=42, help="Random seed for reproducibility")
    parser.add_argument("--tau", type=float, default=0.80, help="Baseline auto-approval threshold tau (default 0.80)")
    parser.add_argument("--export_dir", type=str, default="data_exports", help="Directory for exported CSV tables")
    parser.add_argument("--db_path", type=str, default="b2b_social_pipeline.db", help="Target SQLite database file")

    args = parser.parse_args()
    generate_pipeline_dataset(
        num_days=args.days,
        seed=args.seed,
        baseline_tau=args.tau,
        export_dir=args.export_dir,
        sqlite_db_path=args.db_path
    )
