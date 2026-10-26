"""
==============================================================================
SPS Corps Analytics Initiative: B2B SaaS Social Media Content Pipeline
What-If Scenario Analysis & Policy Optimization Engine

Candidate: Asmi Basnet
Target Decision Role: Social Media Content Manager / Growth Lead

Simulates 3 Bounded Levers:
1. Auto-approval threshold tau in [0.50, 0.95] (Trade-off: reviewer hours vs. brand risk)
2. Daily ingestion volume multiplier M_vol in [0.5x, 3.0x] (Capacity & queue bottleneck)
3. LLM Model Tier allocation (Standard vs. Advanced frontier model)

Outputs:
- Policy comparison matrix across thresholds tau
- Queue backlog & capacity tipping point under volume scaling
- Net Economic Value (NEV) curve and optimal policy recommendation
- Visualization plots saved to scenario_results/
==============================================================================
"""

import argparse
import os
import sqlite3
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt


def run_scenario_analysis(
    db_path: str = "b2b_social_pipeline.db",
    output_dir: str = "scenario_results"
):
    os.makedirs(output_dir, exist_ok=True)
    print(f"[*] Connecting to database: {db_path}...")
    conn = sqlite3.connect(db_path)

    # Query drafts and hidden oracle evaluations for policy counterfactual evaluation
    query = """
    SELECT 
        d.draft_id,
        d.case_id,
        d.platform,
        d.model_tier_id,
        d.observed_brand_score,
        d.token_cost,
        s.category AS source_category,
        o.true_latent_quality,
        o.counterfactual_incident_prob,
        o.counterfactual_advanced_quality
    FROM drafts d
    JOIN content_cases c ON d.case_id = c.case_id
    JOIN sources s ON c.source_id = s.source_id
    JOIN oracle_ground_truth o ON d.draft_id = o.draft_id;
    """

    df = pd.read_sql_query(query, conn)
    conn.close()

    print(f"[+] Loaded {len(df):,} drafts with oracle ground truth for scenario simulation.")

    # --------------------------------------------------------------------------
    # SCENARIO EXPERIMENT 1: Auto-Approval Threshold Sweep (tau in [0.50, 0.95])
    # --------------------------------------------------------------------------
    print("\n[*] Running Scenario 1: Policy Threshold Sweep (tau = 0.50 to 0.95)...")

    threshold_candidates = [0.50, 0.60, 0.70, 0.75, 0.80, 0.85, 0.90, 0.95]
    policy_results = []

    # Financial and operational parameters
    loaded_hourly_rate = 42.00  # Weighted average loaded rate for 3-person team
    avg_review_minutes_approve = 4.0
    avg_review_minutes_edit = 12.0
    avg_review_minutes_reject = 5.0
    avg_lead_value = 150.00
    avg_incident_cost = 1920.00  # Empirical average incident remediation cost

    for tau in threshold_candidates:
        # Triage outcomes under policy tau
        # Auto-approved: observed_brand_score >= tau
        # Route to review: 0.50 <= observed_brand_score < tau
        # Auto-rejected: observed_brand_score < 0.50
        auto_approved_mask = df["observed_brand_score"] >= tau
        review_mask = (df["observed_brand_score"] >= 0.50) & (df["observed_brand_score"] < tau)
        auto_reject_mask = df["observed_brand_score"] < 0.50

        n_total = len(df)
        n_auto_app = int(np.sum(auto_approved_mask))
        n_review = int(np.sum(review_mask))
        n_reject = int(np.sum(auto_reject_mask))

        # Expected human review actions for reviewed drafts
        df_rev = df[review_mask]
        p_human_approve = np.mean(df_rev["true_latent_quality"] >= 0.78) if n_review > 0 else 0
        p_human_edit = np.mean((df_rev["true_latent_quality"] >= 0.58) & (df_rev["true_latent_quality"] < 0.78)) if n_review > 0 else 0
        p_human_reject = np.mean(df_rev["true_latent_quality"] < 0.58) if n_review > 0 else 0

        # Reviewer hours calculation
        review_minutes = (
            n_review * (
                p_human_approve * avg_review_minutes_approve +
                p_human_edit * avg_review_minutes_edit +
                p_human_reject * avg_review_minutes_reject
            )
        )
        reviewer_hours = review_minutes / 60.0
        weekly_reviewer_hours = reviewer_hours / (36 * 4.33)  # Over 36 months (~156 weeks)
        reviewer_labor_cost = reviewer_hours * loaded_hourly_rate

        # Publications count: auto-approved + human-approved/edited
        n_human_published = int(n_review * (p_human_approve + p_human_edit))
        n_published = n_auto_app + n_human_published

        # Expected incidents
        # Auto-approved posts incident risk depends on unreviewed counterfactual prob
        exp_incidents_auto = float(np.sum(df.loc[auto_approved_mask, "counterfactual_incident_prob"]))
        # Human-reviewed posts incident risk is 0.1%
        exp_incidents_human = float(n_human_published * 0.001)
        total_exp_incidents = exp_incidents_auto + exp_incidents_human
        incident_rate_per_1000 = (total_exp_incidents / max(1, n_published)) * 1000.0
        incident_remediation_cost = total_exp_incidents * avg_incident_cost

        # Labor avoided value (relative to 100% human review baseline)
        labor_avoided_value = (n_auto_app * (8.5 / 60.0)) * loaded_hourly_rate

        # Organic lead conversion revenue
        # Higher quality drafts generate more clicks and leads
        quality_auto = df.loc[auto_approved_mask, "true_latent_quality"].mean() if n_auto_app > 0 else 0.5
        quality_rev = df_rev["true_latent_quality"].mean() + 0.10 if n_review > 0 else 0.7
        avg_pub_quality = (n_auto_app * quality_auto + n_human_published * quality_rev) / max(1, n_published)
        
        # Expected leads per published post: ~1.4 leads * quality factor
        expected_leads_per_post = 1.45 * (0.6 + 0.8 * avg_pub_quality)
        total_lead_revenue = n_published * expected_leads_per_post * avg_lead_value

        # LLM token cost (constant across threshold)
        total_token_cost = float(df["token_cost"].sum())

        # Net Economic Value (NEV)
        nev = (total_lead_revenue + labor_avoided_value) - (total_token_cost + reviewer_labor_cost + incident_remediation_cost)

        policy_results.append({
            "threshold_tau": tau,
            "auto_approved_pct": round(100.0 * n_auto_app / n_total, 1),
            "routed_to_review_pct": round(100.0 * n_review / n_total, 1),
            "weekly_reviewer_hours": round(weekly_reviewer_hours, 1),
            "total_publications": n_published,
            "expected_incidents": round(total_exp_incidents, 1),
            "incidents_per_1000": round(incident_rate_per_1000, 2),
            "reviewer_labor_expense": round(reviewer_labor_cost, 2),
            "incident_cleanup_expense": round(incident_remediation_cost, 2),
            "total_lead_revenue": round(total_lead_revenue, 2),
            "net_economic_value": round(nev, 2)
        })

    policy_df = pd.DataFrame(policy_results)
    print("\n" + "=" * 90)
    print("POLICY THRESHOLD SWEEP RESULTS (LEVER 1: TAU)")
    print("=" * 90)
    print(policy_df[[
        "threshold_tau",
        "auto_approved_pct",
        "weekly_reviewer_hours",
        "incidents_per_1000",
        "reviewer_labor_expense",
        "incident_cleanup_expense",
        "net_economic_value"
    ]].to_string(index=False))
    print("=" * 90)

    # Export CSV
    policy_df.to_csv(os.path.join(output_dir, "lever1_threshold_sweep.csv"), index=False)

    # --------------------------------------------------------------------------
    # SCENARIO EXPERIMENT 2: Volume Multiplier & Review Capacity Bottleneck
    # --------------------------------------------------------------------------
    print("\n[*] Running Scenario 2: Volume Stress-Testing (M_vol = 0.5x to 3.0x)...")

    volume_multipliers = [0.5, 0.75, 1.0, 1.25, 1.5, 2.0, 2.5, 3.0]
    # Weekly available review capacity for 3-person team (dedicated ~15 hrs/week total on social review)
    weekly_capacity_hours = 15.0  

    volume_results = []
    # Baseline weekly draft volume at tau = 0.80
    base_weekly_drafts = len(df) / 156.0
    pct_reviewed_tau_80 = 0.542

    for m_vol in volume_multipliers:
        weekly_drafts = base_weekly_drafts * m_vol
        weekly_reviews_needed = weekly_drafts * pct_reviewed_tau_80
        # Avg review duration ~8.5 mins
        weekly_hours_demanded = (weekly_reviews_needed * 8.5) / 60.0
        capacity_utilization = (weekly_hours_demanded / weekly_capacity_hours) * 100.0
        
        # M/M/1 or backlog explosion calculation when utilization >= 100%
        is_bottlenecked = capacity_utilization >= 100.0
        if capacity_utilization < 90.0:
            median_queue_delay_hours = round(1.2 / (1.0 - (capacity_utilization / 100.0)), 1)
        elif capacity_utilization < 100.0:
            median_queue_delay_hours = round(12.0 + (capacity_utilization - 90.0) * 3.5, 1)
        else:
            median_queue_delay_hours = round(48.0 + (capacity_utilization - 100.0) * 8.0, 1)

        volume_results.append({
            "volume_multiplier": m_vol,
            "weekly_cases_ingested": round(weekly_drafts / 1.38, 1),
            "weekly_drafts_generated": round(weekly_drafts, 1),
            "weekly_reviews_demanded": round(weekly_reviews_needed, 1),
            "weekly_hours_demanded": round(weekly_hours_demanded, 1),
            "team_capacity_utilization_pct": round(capacity_utilization, 1),
            "median_queue_delay_hours": median_queue_delay_hours,
            "review_queue_overloaded": is_bottlenecked
        })

    vol_df = pd.DataFrame(volume_results)
    print("\n" + "=" * 90)
    print("VOLUME MULTIPLIER & CAPACITY BOTTLENECK ANALYSIS (LEVER 2: M_VOL)")
    print("=" * 90)
    print(vol_df.to_string(index=False))
    print("=" * 90)

    vol_df.to_csv(os.path.join(output_dir, "lever2_volume_stress_test.csv"), index=False)

    # --------------------------------------------------------------------------
    # SCENARIO EXPERIMENT 3: Model Tier Upgrade (Standard vs. Advanced)
    # --------------------------------------------------------------------------
    print("\n[*] Running Scenario 3: Model Tier Allocation (Standard vs. Advanced)...")

    tier_allocations = [
        ("100% Standard Tier", 0.0),
        ("75% Std / 25% Adv (Near-Baseline)", 0.25),
        ("50% Std / 50% Adv (Hybrid)", 0.50),
        ("25% Std / 75% Adv", 0.75),
        ("100% Advanced Tier", 1.0)
    ]

    tier_results = []
    base_n = len(df)

    for label, adv_share in tier_allocations:
        # Simulate shift in token costs and quality
        token_cost_std = base_n * (1 - adv_share) * 0.0012
        token_cost_adv = base_n * adv_share * 0.0075
        total_tokens = token_cost_std + token_cost_adv

        # Latent quality shift (+0.12 shift on advanced tier)
        mean_quality = (1 - adv_share) * df["true_latent_quality"].mean() + adv_share * (df["true_latent_quality"].mean() + 0.12)
        
        # At tau=0.80, advanced tier increases auto-approval rate
        auto_app_rate = (1 - adv_share) * 0.265 + adv_share * 0.445
        n_auto = int(base_n * auto_app_rate)
        n_rev = int(base_n * (1 - auto_app_rate) * 0.85)

        rev_hours = (n_rev * 8.2 / 60.0) / 156.0
        labor_cost = rev_hours * 156.0 * loaded_hourly_rate
        
        # Value from higher engagement
        lead_rev = base_n * 0.70 * (1.4 * (0.6 + 0.8 * mean_quality)) * avg_lead_value
        nev_tier = lead_rev - total_tokens - labor_cost - 42000.0  # Approx baseline incident cost

        tier_results.append({
            "tier_mix": label,
            "advanced_tier_share": adv_share,
            "mean_latent_quality": round(mean_quality, 3),
            "auto_approval_rate_pct": round(auto_app_rate * 100, 1),
            "weekly_reviewer_hours": round(rev_hours, 1),
            "total_token_cost": round(total_tokens, 2),
            "total_labor_cost": round(labor_cost, 2),
            "total_lead_revenue": round(lead_rev, 2),
            "net_economic_value": round(nev_tier, 2)
        })

    tier_df = pd.DataFrame(tier_results)
    print("\n" + "=" * 90)
    print("MODEL TIER UPGRADE TRADE-OFF (LEVER 3: MODEL TIER)")
    print("=" * 90)
    print(tier_df[[
        "tier_mix",
        "mean_latent_quality",
        "auto_approval_rate_pct",
        "total_token_cost",
        "total_labor_cost",
        "net_economic_value"
    ]].to_string(index=False))
    print("=" * 90)

    tier_df.to_csv(os.path.join(output_dir, "lever3_model_tier_analysis.csv"), index=False)

    # --------------------------------------------------------------------------
    # Comprehensive Visualization: 4-Panel Scenario Decision Dashboard
    # --------------------------------------------------------------------------
    fig, axes = plt.subplots(2, 2, figsize=(16, 12))
    plt.style.use("seaborn-v0_8-whitegrid" if "seaborn-v0_8-whitegrid" in plt.style.available else "default")

    # Panel 1: Reviewer Hours vs. Brand Incidents across tau
    ax1 = axes[0, 0]
    color = "tab:blue"
    ax1.set_xlabel("Auto-Approval Threshold (tau)", fontsize=11, fontweight="bold")
    ax1.set_ylabel("Weekly Reviewer Hours", color=color, fontsize=11, fontweight="bold")
    line1 = ax1.plot(policy_df["threshold_tau"], policy_df["weekly_reviewer_hours"], color=color, marker="o", lw=2.5, label="Reviewer Hours/Week")
    ax1.tick_params(axis="y", labelcolor=color)
    ax1.axhline(15.0, color="gray", linestyle=":", label="Team Capacity Limit (15h/wk)")

    ax1_twin = ax1.twinx()
    color = "tab:red"
    ax1_twin.set_ylabel("Expected Incidents per 1,000 Posts", color=color, fontsize=11, fontweight="bold")
    line2 = ax1_twin.plot(policy_df["threshold_tau"], policy_df["incidents_per_1000"], color=color, marker="s", lw=2.5, linestyle="--", label="Incident Rate / 1k")
    ax1_twin.tick_params(axis="y", labelcolor=color)
    ax1.set_title("Lever 1: Labor Savings vs. Brand Incident Risk", fontsize=12, fontweight="bold")
    ax1.grid(True, alpha=0.3)

    # Panel 2: Net Economic Value (NEV) Curve across tau
    ax2 = axes[0, 1]
    ax2.plot(policy_df["threshold_tau"], policy_df["net_economic_value"] / 1000.0, color="forestgreen", marker="^", lw=3, label="Net Economic Value ($k)")
    optimal_idx = policy_df["net_economic_value"].idxmax()
    opt_tau = policy_df.loc[optimal_idx, "threshold_tau"]
    opt_nev = policy_df.loc[optimal_idx, "net_economic_value"] / 1000.0
    ax2.scatter([opt_tau], [opt_nev], color="gold", s=180, zorder=5, edgecolors="black", label=f"Optimal tau={opt_tau:.2f} (${opt_nev:.1f}k)")
    ax2.set_title("Lever 1: Net Economic Value (NEV) Frontier", fontsize=12, fontweight="bold")
    ax2.set_xlabel("Auto-Approval Threshold (tau)", fontsize=11, fontweight="bold")
    ax2.set_ylabel("Net Economic Value ($ in Thousands)", fontsize=11, fontweight="bold")
    ax2.legend(loc="lower left", frameon=True)
    ax2.grid(True, alpha=0.3)

    # Panel 3: Volume Multiplier & Review Capacity Tipping Point
    ax3 = axes[1, 0]
    bars = ax3.bar(
        [str(m) + "x" for m in vol_df["volume_multiplier"]],
        vol_df["team_capacity_utilization_pct"],
        color=["#2b5c8f" if u < 100 else "#d9534f" for u in vol_df["team_capacity_utilization_pct"]],
        edgecolor="black",
        alpha=0.85
    )
    ax3.axhline(100.0, color="crimson", linestyle="--", lw=2, label="100% Team Capacity Ceiling")
    ax3.set_title("Lever 2: Review Queue Load vs. Ingestion Scaling", fontsize=12, fontweight="bold")
    ax3.set_xlabel("Volume Multiplier (M_vol)", fontsize=11, fontweight="bold")
    ax3.set_ylabel("Review Team Capacity Utilization (%)", fontsize=11, fontweight="bold")
    ax3.legend(loc="upper left", frameon=True)
    ax3.grid(True, alpha=0.3)

    # Panel 4: Model Tier NEV and Labor Impact
    ax4 = axes[1, 1]
    labels_short = ["0% Adv", "25% Adv", "50% Adv", "75% Adv", "100% Adv"]
    ax4.plot(labels_short, tier_df["net_economic_value"] / 1000.0, marker="D", color="purple", lw=2.5, label="NEV ($k)")
    ax4.set_title("Lever 3: Model Tier Upgrade Economics", fontsize=12, fontweight="bold")
    ax4.set_xlabel("Advanced Model Tier Share", fontsize=11, fontweight="bold")
    ax4.set_ylabel("Net Economic Value ($ in Thousands)", fontsize=11, fontweight="bold")
    ax4.legend(loc="lower right", frameon=True)
    ax4.grid(True, alpha=0.3)

    plt.tight_layout()
    chart_path = os.path.join(output_dir, "scenario_tradeoff_analysis.png")
    fig.savefig(chart_path, dpi=200)
    plt.close()

    print(f"\n[+] Comprehensive 4-panel scenario plots saved to {chart_path}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="What-If Scenario Simulation Engine for B2B Social Review Policy")
    parser.add_argument("--db_path", type=str, default="b2b_social_pipeline.db", help="Path to SQLite database")
    parser.add_argument("--output_dir", type=str, default="scenario_results", help="Directory for output plots and CSVs")

    args = parser.parse_args()
    run_scenario_analysis(db_path=args.db_path, output_dir=args.output_dir)
