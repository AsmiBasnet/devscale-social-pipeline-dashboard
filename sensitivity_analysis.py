"""
==============================================================================
SPS Corps Analytics Initiative: B2B SaaS Social Media Content Pipeline
Sensitivity Analysis: how robust is the tau recommendation?

The scenario engine (run_scenarios.py) answers "what happens under each policy"
with the assumptions held fixed. This script stress-tests those assumptions:

1. Scorer noise: what if the automatic brand scorer is more (or less) accurate
   than simulated? The scorer's error on each draft is scaled by a factor k
   (k = 0 is a perfect scorer, k = 2 doubles the error).
2. Economic assumptions: incident cost, lead value and reviewer pay rate are
   varied one at a time (tornado-style) from 0.5x to 2x their base values.

For every variant it re-runs the same decision rule (policy_model.recommend)
at today's volume and at 1.5x growth, and records which tau wins.

All data is SIMULATED. Uses policy_model.py unchanged.

Outputs (sensitivity_results/):
- scorer_noise_sensitivity.csv
- economic_sensitivity.csv
- sensitivity_summary.png
==============================================================================
"""

import argparse
import os
from dataclasses import replace

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

import policy_model as pm

NOISE_FACTORS = [0.0, 0.5, 1.0, 1.5, 2.0]
ECON_FACTORS = [0.5, 0.75, 1.0, 1.5, 2.0]
ECON_PARAMS = {
    "incident_cost": "Incident remediation cost",
    "lead_value": "Value per qualified lead",
    "hourly_rate": "Reviewer loaded hourly rate",
}
VOLUMES = [1.0, 1.5]


def with_scorer_noise(drafts: pd.DataFrame, factor: float) -> pd.DataFrame:
    """Scale each draft's scoring error (observed score - true quality) by `factor`."""
    error = drafts["observed_brand_score"] - drafts["true_latent_quality"]
    noisy = (drafts["true_latent_quality"] + factor * error).clip(0.0, 1.0)
    return drafts.assign(observed_brand_score=noisy)


def _decide(drafts, params, volume):
    sweep = pm.sweep(drafts, params, taus=pm.DEFAULT_TAUS, volume=volume)
    rec = pm.recommend(sweep)
    row = sweep[np.isclose(sweep["threshold_tau"], 0.80)].iloc[0]
    return rec, row


def scorer_noise_analysis(drafts, params):
    rows = []
    for k in NOISE_FACTORS:
        noisy = with_scorer_noise(drafts, k)
        error_sd = float((noisy["observed_brand_score"] - noisy["true_latent_quality"]).std())
        for v in VOLUMES:
            rec, at80 = _decide(noisy, params, v)
            rows.append({
                "noise_factor": k,
                "scorer_error_sd": round(error_sd, 4),
                "volume_multiplier": v,
                "recommended_tau": rec["recommended"],
                "feasible_taus": " ".join(f"{t:.2f}" for t in rec["feasible_taus"]),
                "tau080_feasible": bool(at80["feasible"]),
                "tau080_incidents_per_1000": round(at80["incidents_per_1000"], 3),
                "tau080_weekly_reviewer_hours": round(at80["weekly_reviewer_hours"], 2),
                "tau080_nev": round(at80["net_economic_value"], 0),
            })
    return pd.DataFrame(rows)


def economic_analysis(drafts, params):
    rows = []
    base_nev = pm.simulate_policy(drafts, 0.80, params=params)["net_economic_value"]
    for field, label in ECON_PARAMS.items():
        for f in ECON_FACTORS:
            p = replace(params, **{field: getattr(params, field) * f})
            for v in VOLUMES:
                rec, at80 = _decide(drafts, p, v)
                rows.append({
                    "parameter": field,
                    "label": label,
                    "factor": f,
                    "value": round(getattr(p, field), 2),
                    "volume_multiplier": v,
                    "recommended_tau": rec["recommended"],
                    "tau080_feasible": bool(at80["feasible"]),
                    "tau080_nev": round(at80["net_economic_value"], 0),
                    "tau080_nev_change_vs_base": round(at80["net_economic_value"] - base_nev, 0) if v == 1.0 else np.nan,
                })
    return pd.DataFrame(rows)


def plot(noise_df, econ_df, path):
    fig, axes = plt.subplots(1, 2, figsize=(16, 6.5))

    ax = axes[0]
    base = noise_df[noise_df["volume_multiplier"] == 1.0]
    ax.plot(base["noise_factor"], base["tau080_incidents_per_1000"], "o-", lw=2.5, color="tab:blue",
            label="τ = 0.80 incident rate (same at any volume)")
    ax.axhline(5.0, color="tab:red", ls=":", lw=1.5, label="Incident cap (5 / 1k)")
    for _, r in base.iterrows():
        recs = []
        for v in VOLUMES:
            t = noise_df[(noise_df["noise_factor"] == r["noise_factor"]) & (noise_df["volume_multiplier"] == v)]["recommended_tau"].iloc[0]
            recs.append(f"{v:g}x: " + ("none" if pd.isna(t) else f"{t:.2f}"))
        ax.annotate("rec τ\n" + "\n".join(recs), (r["noise_factor"], r["tau080_incidents_per_1000"]),
                    textcoords="offset points", xytext=(0, 12), ha="center", fontsize=8.5)
    ax.set_ylim(0, base["tau080_incidents_per_1000"].max() * 1.35)
    ax.set_xlabel("Scorer error multiplier k (1.0 = as simulated, 0 = perfect scorer)", fontweight="bold")
    ax.set_ylabel("Incidents per 1,000 posts at τ = 0.80", fontweight="bold")
    ax.set_title("Scorer noise: how accurate must the brand scorer be?", fontweight="bold")
    ax.legend(frameon=True, loc="upper left")

    ax = axes[1]
    base = econ_df[(econ_df["volume_multiplier"] == 1.0)]
    labels, lows, highs = [], [], []
    for field, label in ECON_PARAMS.items():
        d = base[base["parameter"] == field].set_index("factor")["tau080_nev_change_vs_base"]
        labels.append(label)
        lows.append(d.loc[0.5] / 1e3)
        highs.append(d.loc[2.0] / 1e3)
    y = np.arange(len(labels))
    ax.barh(y, lows, color="tab:orange", alpha=0.8, label="Parameter × 0.5")
    ax.barh(y, highs, color="tab:blue", alpha=0.8, label="Parameter × 2.0")
    ax.axvline(0, color="black", lw=1)
    ax.set_yticks(y, labels)
    ax.set_xlabel("Change in 3-year NEV at τ = 0.80 ($k)", fontweight="bold")
    ax.set_title("Economic assumptions: which matter most?", fontweight="bold")
    ax.legend(frameon=True, loc="lower right")

    fig.suptitle("Simulated sensitivity analysis — robustness of the τ = 0.80 recommendation", fontsize=14, fontweight="bold")
    fig.tight_layout()
    fig.savefig(path, dpi=150)
    plt.close(fig)


def run(db_path="b2b_social_pipeline.db", output_dir="sensitivity_results"):
    os.makedirs(output_dir, exist_ok=True)
    drafts = pm.load_drafts(db_path)
    params = pm.calibrate_params(db_path)

    noise_df = scorer_noise_analysis(drafts, params)
    econ_df = economic_analysis(drafts, params)

    pd.set_option("display.width", 200)
    print("=" * 100 + "\nSCORER NOISE SENSITIVITY\n" + "=" * 100)
    print(noise_df.drop(columns=["feasible_taus"]).to_string(index=False))
    print("\n" + "=" * 100 + "\nECONOMIC SENSITIVITY (recommended tau by scenario)\n" + "=" * 100)
    print(econ_df.pivot_table(index=["label", "factor"], columns="volume_multiplier",
                              values="recommended_tau", aggfunc="first").to_string())

    noise_df.to_csv(os.path.join(output_dir, "scorer_noise_sensitivity.csv"), index=False)
    econ_df.to_csv(os.path.join(output_dir, "economic_sensitivity.csv"), index=False)
    plot(noise_df, econ_df, os.path.join(output_dir, "sensitivity_summary.png"))
    print(f"\n[+] Results written to {output_dir}/")
    return noise_df, econ_df


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Sensitivity analysis of the review-policy recommendation (simulated data)")
    parser.add_argument("--db_path", default="b2b_social_pipeline.db")
    parser.add_argument("--output_dir", default="sensitivity_results")
    args = parser.parse_args()
    run(args.db_path, args.output_dir)
