"""
==============================================================================
SPS Corps Analytics Initiative: B2B SaaS Social Media Content Pipeline
What-If Scenario Analysis & Policy Optimization Engine

Candidate: Asmi Basnet
Target Decision Role: Social Media Content Manager / Growth Lead

All results come from the shared model in policy_model.py (the same code the
dashboard runs), applied to the SIMULATED database built by generate_data.py.

Levers:
1. Auto-approval threshold tau in [0.50, 0.95] (+ a "review everything" baseline)
2. Ingestion volume multiplier in [0.5x, 3.0x] against fixed reviewer capacity
3. Advanced model-tier share in [0%, 100%]
4. Robustness grid: which tau stays feasible as volume grows

Outputs (scenario_results/):
- lever1_threshold_sweep.csv, lever2_volume_stress_test.csv,
  lever3_model_tier_analysis.csv, robustness_tau_by_volume.csv
- scenario_tradeoff_analysis.png (4-panel summary)
==============================================================================
"""

import argparse
import os

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

import policy_model as pm

REVIEW_ALL_TAU = 1.01  # above any possible score -> every draft goes to review


def run_scenario_analysis(db_path: str = "b2b_social_pipeline.db", output_dir: str = "scenario_results"):
    os.makedirs(output_dir, exist_ok=True)
    print(f"[*] Loading simulated drafts from {db_path}...")
    drafts = pm.load_drafts(db_path)
    params = pm.calibrate_params(db_path)
    print(f"[+] {len(drafts):,} drafts | calibrated review minutes "
          f"(approve/edit/reject) = {params.minutes_approve:.1f}/{params.minutes_edit:.1f}/{params.minutes_reject:.1f} | "
          f"advanced-tier quality gap = +{params.adv_quality_uplift:.3f}")

    # ---------------- Lever 1: threshold sweep ----------------
    lever1 = pm.sweep(drafts, params, taus=[REVIEW_ALL_TAU] + pm.DEFAULT_TAUS)
    lever1.insert(0, "policy", ["Review all"] + [f"tau={t:.2f}" for t in pm.DEFAULT_TAUS])
    rec = pm.recommend(lever1[lever1["threshold_tau"] <= 1.0])

    # ---------------- Lever 2: volume stress test at tau = 0.80 ----------------
    lever2 = pm.sweep(drafts, params, volumes=pm.DEFAULT_VOLUMES, tau=0.80)

    # ---------------- Lever 3: model tier mix at tau = 0.80 ----------------
    lever3 = pm.sweep(drafts, params, adv_shares=pm.DEFAULT_ADV_SHARES, tau=0.80)

    # ---------------- Robustness: feasible tau by volume ----------------
    robust_rows = []
    for v in pm.DEFAULT_VOLUMES:
        s = pm.sweep(drafts, params, taus=pm.DEFAULT_TAUS, volume=v)
        r = pm.recommend(s)
        for _, row in s.iterrows():
            robust_rows.append({
                "volume_multiplier": v,
                "threshold_tau": row["threshold_tau"],
                "feasible": bool(row["feasible"]),
                "net_economic_value": row["net_economic_value"],
                "is_recommended": r["recommended"] is not None and np.isclose(row["threshold_tau"], r["recommended"]),
            })
    robust = pd.DataFrame(robust_rows)

    # ---------------- Print & export ----------------
    show = ["policy", "auto_approved_pct", "weekly_reviewer_hours", "queue_wait_hours",
            "incidents_per_1000", "net_economic_value", "feasible"]
    _print_table("LEVER 1: AUTO-APPROVAL THRESHOLD (volume 1.0x, tier mix as simulated)", lever1[show])
    print(f"    Feasible thresholds: {rec['feasible_taus']}")
    print(f"    Highest-NEV feasible tau: {rec['nev_max']} | Recommended (lowest tau within 1% of best NEV): {rec['recommended']}")
    _print_table("LEVER 2: VOLUME STRESS TEST (tau = 0.80)", lever2[[
        "volume_multiplier", "weekly_drafts", "weekly_reviewer_hours", "capacity_utilization_pct",
        "queue_wait_hours", "incidents_per_1000", "net_economic_value", "feasible"]])
    _print_table("LEVER 3: MODEL TIER MIX (tau = 0.80)", lever3[[
        "advanced_tier_share", "auto_approved_pct", "weekly_reviewer_hours", "incidents_per_1000",
        "token_cost", "net_economic_value"]])
    pivot = robust.pivot(index="threshold_tau", columns="volume_multiplier", values="feasible")
    _print_table("ROBUSTNESS: IS EACH TAU FEASIBLE AT EACH VOLUME?", pivot.map(lambda x: "yes" if x else "-").reset_index())

    lever1.round(4).to_csv(os.path.join(output_dir, "lever1_threshold_sweep.csv"), index=False)
    lever2.round(4).to_csv(os.path.join(output_dir, "lever2_volume_stress_test.csv"), index=False)
    lever3.round(4).to_csv(os.path.join(output_dir, "lever3_model_tier_analysis.csv"), index=False)
    robust.round(4).to_csv(os.path.join(output_dir, "robustness_tau_by_volume.csv"), index=False)

    _plot(lever1, lever2, lever3, robust, params, rec, os.path.join(output_dir, "scenario_tradeoff_analysis.png"))
    print(f"\n[+] CSVs and scenario_tradeoff_analysis.png written to {output_dir}/")
    return {"lever1": lever1, "lever2": lever2, "lever3": lever3, "robustness": robust, "recommendation": rec}


def _print_table(title, df):
    print("\n" + "=" * 100 + f"\n{title}\n" + "=" * 100)
    print(df.round(2).to_string(index=False))


def _plot(lever1, lever2, lever3, robust, params, rec, path):
    plt.style.use("seaborn-v0_8-whitegrid" if "seaborn-v0_8-whitegrid" in plt.style.available else "default")
    fig, axes = plt.subplots(2, 2, figsize=(16, 11))
    sweep = lever1[lever1["threshold_tau"] <= 1.0]

    # Panel 1: hours vs incidents
    ax = axes[0, 0]
    ax.plot(sweep["threshold_tau"], sweep["weekly_reviewer_hours"], "o-", color="tab:blue", lw=2.5, label="Reviewer hours / week")
    ax.axhline(params.max_weekly_hours, color="tab:blue", ls=":", lw=1.5, label=f"Capacity ({params.max_weekly_hours:.0f} h/wk)")
    ax.set_xlabel("Auto-approval threshold τ", fontweight="bold")
    ax.set_ylabel("Weekly reviewer hours", color="tab:blue", fontweight="bold")
    twin = ax.twinx()
    twin.plot(sweep["threshold_tau"], sweep["incidents_per_1000"], "s--", color="tab:red", lw=2.5, label="Incidents / 1k posts")
    twin.axhline(params.max_incidents_per_1000, color="tab:red", ls=":", lw=1.5, label=f"Incident cap ({params.max_incidents_per_1000:.0f}/1k)")
    twin.set_ylabel("Expected incidents per 1,000 posts", color="tab:red", fontweight="bold")
    twin.grid(False)
    h1, l1 = ax.get_legend_handles_labels()
    h2, l2 = twin.get_legend_handles_labels()
    ax.legend(h1 + h2, l1 + l2, loc="upper right", frameon=True)
    ax.set_title("Lever 1: Reviewer workload vs. brand-incident risk", fontweight="bold")

    # Panel 2: NEV with feasibility
    ax = axes[0, 1]
    colors = np.where(sweep["feasible"], "forestgreen", "lightgray")
    ax.plot(sweep["threshold_tau"], sweep["net_economic_value"] / 1e6, color="forestgreen", lw=2)
    ax.scatter(sweep["threshold_tau"], sweep["net_economic_value"] / 1e6, c=colors, s=70, edgecolors="black", zorder=3)
    if rec["recommended"] is not None:
        r = sweep[np.isclose(sweep["threshold_tau"], rec["recommended"])].iloc[0]
        ax.scatter([r["threshold_tau"]], [r["net_economic_value"] / 1e6], s=260, color="gold", edgecolors="black", zorder=4,
                   label=f"Recommended at 1.0x: τ={r['threshold_tau']:.2f}")
    ax.set_xlabel("Auto-approval threshold τ", fontweight="bold")
    ax.set_ylabel("3-year Net Economic Value ($M)", fontweight="bold")
    ax.set_title("Lever 1: NEV by threshold (gray = breaks a constraint)", fontweight="bold")
    ax.legend(loc="lower right", frameon=True)

    # Panel 3: robustness heatmap
    ax = axes[1, 0]
    piv = robust.pivot(index="threshold_tau", columns="volume_multiplier", values="feasible").astype(int)
    ax.imshow(piv.values, cmap="Greens", vmin=-0.3, vmax=1.2, aspect="auto", origin="lower")
    ax.set_xticks(range(len(piv.columns)), [f"{c}x" for c in piv.columns])
    ax.set_yticks(range(len(piv.index)), [f"{t:.2f}" for t in piv.index])
    for _, row in robust[robust["is_recommended"]].iterrows():
        ax.scatter(list(piv.columns).index(row["volume_multiplier"]), list(piv.index).index(row["threshold_tau"]),
                   marker="*", s=320, color="gold", edgecolors="black", zorder=3)
    ax.set_xlabel("Ingestion volume multiplier", fontweight="bold")
    ax.set_ylabel("Threshold τ", fontweight="bold")
    ax.set_title("Robustness: feasible policies (green) and recommended τ (gold star) by volume", fontweight="bold")
    ax.grid(False)

    # Panel 4: tier mix
    ax = axes[1, 1]
    ax.plot(lever3["advanced_tier_share"] * 100, lever3["net_economic_value"] / 1e6, "D-", color="purple", lw=2.5, label="NEV ($M)")
    ax.set_xlabel("Advanced model-tier share (%)", fontweight="bold")
    ax.set_ylabel("3-year Net Economic Value ($M)", fontweight="bold")
    twin = ax.twinx()
    twin.bar(lever3["advanced_tier_share"] * 100, lever3["token_cost"], width=8, alpha=0.3, color="gray", label="Token cost ($)")
    twin.set_ylabel("3-year LLM token cost ($)", fontweight="bold")
    twin.grid(False)
    h1, l1 = ax.get_legend_handles_labels()
    h2, l2 = twin.get_legend_handles_labels()
    ax.legend(h1 + h2, l1 + l2, loc="upper left", frameon=True)
    ax.set_title("Lever 3: Model-tier upgrade economics (τ = 0.80)", fontweight="bold")

    fig.suptitle("Simulated scenario analysis — DevScale AI-drafted social content review policy", fontsize=14, fontweight="bold")
    fig.tight_layout()
    fig.savefig(path, dpi=150)
    plt.close(fig)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="What-if scenario engine for the B2B social review policy (simulated data)")
    parser.add_argument("--db_path", default="b2b_social_pipeline.db", help="Path to SQLite database")
    parser.add_argument("--output_dir", default="scenario_results", help="Directory for CSVs and plots")
    args = parser.parse_args()
    run_scenario_analysis(db_path=args.db_path, output_dir=args.output_dir)
