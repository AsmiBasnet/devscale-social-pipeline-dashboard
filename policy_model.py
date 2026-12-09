"""
==============================================================================
SPS Corps Analytics Initiative: B2B SaaS Social Media Content Pipeline
Shared Policy Simulation Model

One source of truth for the what-if engine. Both the Streamlit dashboard
(app.py) and the batch scenario runner (run_scenarios.py) call
`simulate_policy`, so the numbers on screen always match the exported CSVs.

All data in this project is SIMULATED (synthetic). Parameters marked
`from_data` are measured from the generated database; the rest are explicit
modelling assumptions documented in README.md.
==============================================================================
"""

from __future__ import annotations

import sqlite3
from dataclasses import dataclass, replace
from pathlib import Path

import numpy as np
import pandas as pd

DEFAULT_TAUS = [0.50, 0.55, 0.60, 0.65, 0.70, 0.75, 0.80, 0.85, 0.90, 0.95]
DEFAULT_VOLUMES = [0.5, 0.75, 1.0, 1.25, 1.5, 2.0, 2.5, 3.0]
DEFAULT_ADV_SHARES = [0.0, 0.25, 0.50, 0.75, 1.0]

DRAFTS_QUERY = """
SELECT
    d.draft_id,
    d.model_tier_id,
    d.observed_brand_score,
    d.token_cost,
    o.true_latent_quality
FROM drafts d
JOIN oracle_ground_truth o ON d.draft_id = o.draft_id;
"""


@dataclass(frozen=True)
class PolicyParams:
    """Every number the simulation uses, in one place."""

    # Triage rules
    reject_floor: float = 0.50            # drafts scoring below this are auto-rejected
    # Human reviewer behaviour (mirrors generate_data.py)
    approve_quality: float = 0.78         # latent quality >= this -> approved as-is
    edit_quality: float = 0.58            # latent quality >= this -> edited, else rejected
    edit_quality_uplift: float = 0.15     # editing improves effective quality
    minutes_approve: float = 4.26         # from_data: mean review minutes by action
    minutes_edit: float = 12.64
    minutes_reject: float = 5.30
    hourly_rate: float = 42.00            # loaded reviewer cost ($/hr)
    weekly_capacity_hours: float = 15.0   # social review time available per week
    # Risk & value
    reviewed_incident_prob: float = 0.001 # residual incident risk after human review
    incident_cost: float = 1920.00        # average remediation cost per incident
    lead_value: float = 150.00            # value per qualified developer lead
    leads_per_post_base: float = 1.45     # leads/post = base * (0.6 + 0.8 * quality)
    # Model tiers
    adv_quality_uplift: float = 0.076     # from_data: mean quality gap, advanced vs standard
    token_cost_std: float = 0.00034       # from_data: mean $ per draft, standard tier
    token_cost_adv: float = 0.00563       # from_data: mean $ per draft, advanced tier
    baseline_adv_share: float = 0.20      # from_data: share of drafts on advanced tier
    # Horizon
    weeks: float = 1095 / 7               # 3 simulated years
    # Decision constraints
    max_incidents_per_1000: float = 5.0
    max_weekly_hours: float = 15.0
    max_queue_wait_hours: float = 4.0


def load_drafts(db_path: str | Path) -> pd.DataFrame:
    """Load drafts joined to the hidden oracle (needed for counterfactuals)."""
    with sqlite3.connect(db_path) as conn:
        return pd.read_sql_query(DRAFTS_QUERY, conn)


def calibrate_params(db_path: str | Path, base: PolicyParams | None = None) -> PolicyParams:
    """Replace the `from_data` defaults with values measured from the database."""
    base = base or PolicyParams()
    with sqlite3.connect(db_path) as conn:
        minutes = pd.read_sql_query(
            "SELECT review_action, AVG(duration_minutes) AS m FROM reviews GROUP BY review_action", conn
        ).set_index("review_action")["m"]
        tiers = pd.read_sql_query(
            """
            SELECT d.model_tier_id, COUNT(*) AS n, AVG(d.token_cost) AS cost,
                   AVG(o.true_latent_quality) AS q
            FROM drafts d JOIN oracle_ground_truth o ON d.draft_id = o.draft_id
            GROUP BY d.model_tier_id
            """,
            conn,
        ).set_index("model_tier_id")
    return replace(
        base,
        minutes_approve=float(minutes.get("approve", base.minutes_approve)),
        minutes_edit=float(minutes.get("edit", base.minutes_edit)),
        minutes_reject=float(minutes.get("reject", base.minutes_reject)),
        adv_quality_uplift=float(tiers.loc["tier_adv", "q"] - tiers.loc["tier_std", "q"]),
        token_cost_std=float(tiers.loc["tier_std", "cost"]),
        token_cost_adv=float(tiers.loc["tier_adv", "cost"]),
        baseline_adv_share=float(tiers.loc["tier_adv", "n"] / tiers["n"].sum()),
    )


def incident_prob_unreviewed(quality: np.ndarray) -> np.ndarray:
    """Incident probability if a post is published without review (as in generate_data.py)."""
    return np.select(
        [quality < 0.50, quality < 0.65, quality < 0.80],
        [0.22, 0.08, 0.015],
        default=0.001,
    )


def queue_wait_hours(utilization: float) -> float:
    """Heuristic median queue wait (hours) for a given reviewer utilisation (0-1+).

    Congestion-style curve: ~1.2h when lightly loaded, rising sharply near 90%
    and growing without bound once demand exceeds capacity.
    """
    if utilization < 0.90:
        return 1.2 / (1.0 - utilization)
    if utilization < 1.00:
        return 12.0 + (utilization - 0.90) * 350.0
    return 47.0 + (utilization - 1.00) * 800.0


def _tier_mix(drafts: pd.DataFrame, adv_share: float, p: PolicyParams) -> pd.DataFrame:
    """Expected-value reweighting to a target advanced-tier share (deterministic).

    Each draft that would switch tier appears twice: once unchanged and once
    shifted (quality and observed score move by the measured tier gap, token
    cost switches tier), with weights that sum to 1.
    """
    df = drafts.assign(weight=1.0)
    is_adv = (df["model_tier_id"] == "tier_adv").to_numpy()
    base = float(is_adv.mean())
    adv_share = float(np.clip(adv_share, 0.0, 1.0))

    if np.isclose(adv_share, base):
        return df
    if adv_share > base:
        movers, frac, delta, new_cost = ~is_adv, (adv_share - base) / (1.0 - base), p.adv_quality_uplift, p.token_cost_adv
    else:
        movers, frac, delta, new_cost = is_adv, (base - adv_share) / base, -p.adv_quality_uplift, p.token_cost_std

    shifted = df[movers].copy()
    shifted["true_latent_quality"] = (shifted["true_latent_quality"] + delta).clip(0.0, 1.0)
    shifted["observed_brand_score"] = (shifted["observed_brand_score"] + delta).clip(0.0, 1.0)
    shifted["token_cost"] = new_cost
    shifted["weight"] = frac
    df.loc[movers, "weight"] = 1.0 - frac
    return pd.concat([df, shifted], ignore_index=True)


def simulate_policy(
    drafts: pd.DataFrame,
    tau: float,
    volume: float = 1.0,
    adv_share: float | None = None,
    params: PolicyParams | None = None,
) -> dict:
    """Expected 3-year outcomes of one triage policy.

    tau        auto-approval threshold on the observed brand score (>1 = review everything)
    volume     ingestion multiplier vs. the simulated baseline
    adv_share  share of drafts written by the advanced model tier (None = as simulated)
    """
    p = params or PolicyParams()
    adv_share = p.baseline_adv_share if adv_share is None else adv_share
    df = _tier_mix(drafts, adv_share, p)

    w = df["weight"].to_numpy() * volume
    score = df["observed_brand_score"].to_numpy()
    q = df["true_latent_quality"].to_numpy()

    auto = score >= tau
    review = (score >= p.reject_floor) & ~auto
    reject = score < p.reject_floor

    approve = review & (q >= p.approve_quality)
    edit = review & (q >= p.edit_quality) & (q < p.approve_quality)
    human_reject = review & (q < p.edit_quality)

    n_total = w.sum()
    n_auto, n_review, n_reject = w[auto].sum(), w[review].sum(), w[reject].sum()

    review_minutes = (
        w[approve].sum() * p.minutes_approve
        + w[edit].sum() * p.minutes_edit
        + w[human_reject].sum() * p.minutes_reject
    )
    review_hours = review_minutes / 60.0
    weekly_hours = review_hours / p.weeks
    utilization = weekly_hours / p.weekly_capacity_hours
    wait = queue_wait_hours(utilization) if n_review > 0 else 0.0

    n_human_pub = w[approve].sum() + w[edit].sum()
    n_published = n_auto + n_human_pub

    incidents_auto = float((w[auto] * incident_prob_unreviewed(q[auto])).sum())
    incidents_human = n_human_pub * p.reviewed_incident_prob
    incidents = incidents_auto + incidents_human

    eff_quality = np.where(edit, np.minimum(1.0, q + p.edit_quality_uplift), q)
    published = auto | approve | edit
    leads = (w[published] * p.leads_per_post_base * (0.6 + 0.8 * eff_quality[published])).sum()

    lead_revenue = leads * p.lead_value
    reviewer_cost = review_hours * p.hourly_rate
    incident_cost = incidents * p.incident_cost
    token_cost = float((w * df["token_cost"].to_numpy()).sum())
    nev = lead_revenue - reviewer_cost - incident_cost - token_cost

    # Memo only (NOT part of NEV): reviewer time saved vs. reviewing every draft
    labor_avoided = w[auto].sum() * ((p.minutes_approve + p.minutes_edit + p.minutes_reject) / 3) / 60.0 * p.hourly_rate

    incidents_per_1000 = 1000.0 * incidents / max(n_published, 1e-9)
    return {
        "threshold_tau": round(float(tau), 4),
        "volume_multiplier": float(volume),
        "advanced_tier_share": round(float(adv_share), 4),
        "auto_approved_pct": 100.0 * n_auto / n_total,
        "routed_to_review_pct": 100.0 * n_review / n_total,
        "auto_rejected_pct": 100.0 * n_reject / n_total,
        "weekly_drafts": n_total / p.weeks,
        "weekly_reviewer_hours": weekly_hours,
        "capacity_utilization_pct": 100.0 * utilization,
        "queue_wait_hours": wait,
        "total_publications": n_published,
        "expected_incidents": incidents,
        "incidents_per_1000": incidents_per_1000,
        "lead_revenue": lead_revenue,
        "reviewer_labor_cost": reviewer_cost,
        "incident_cost": incident_cost,
        "token_cost": token_cost,
        "net_economic_value": nev,
        "labor_avoided_memo": labor_avoided,
        "meets_incident_cap": incidents_per_1000 <= p.max_incidents_per_1000,
        "meets_hours_cap": weekly_hours <= p.max_weekly_hours,
        "meets_wait_cap": wait <= p.max_queue_wait_hours,
        "feasible": (
            incidents_per_1000 <= p.max_incidents_per_1000
            and weekly_hours <= p.max_weekly_hours
            and wait <= p.max_queue_wait_hours
        ),
    }


def sweep(drafts: pd.DataFrame, params: PolicyParams | None = None, **grid) -> pd.DataFrame:
    """Run simulate_policy over a grid. Pass exactly one list-valued keyword
    (taus=, volumes= or adv_shares=) plus fixed values for the others."""
    taus = grid.pop("taus", None)
    volumes = grid.pop("volumes", None)
    shares = grid.pop("adv_shares", None)
    tau = grid.pop("tau", 0.80)
    volume = grid.pop("volume", 1.0)
    adv_share = grid.pop("adv_share", None)
    if grid:
        raise TypeError(f"Unknown arguments: {sorted(grid)}")
    if taus is not None:
        rows = [simulate_policy(drafts, t, volume, adv_share, params) for t in taus]
    elif volumes is not None:
        rows = [simulate_policy(drafts, tau, v, adv_share, params) for v in volumes]
    elif shares is not None:
        rows = [simulate_policy(drafts, tau, volume, s, params) for s in shares]
    else:
        raise TypeError("Pass one of taus=, volumes= or adv_shares=")
    return pd.DataFrame(rows)


def recommend(sweep_df: pd.DataFrame, nev_tolerance: float = 0.01) -> dict:
    """Decision rule over a tau sweep.

    1. Keep only feasible thresholds (incident cap, reviewer-hours cap, queue-wait cap).
    2. `nev_max`: the feasible tau with the highest NEV.
    3. `recommended`: the lowest feasible tau whose NEV is within `nev_tolerance`
       of that maximum -- same economics, but faster publishing and fewer
       reviewer hours.
    """
    feasible = sweep_df[sweep_df["feasible"]]
    if feasible.empty:
        return {"recommended": None, "nev_max": None, "feasible_taus": []}
    best = feasible.loc[feasible["net_economic_value"].idxmax()]
    near = feasible[feasible["net_economic_value"] >= best["net_economic_value"] * (1 - nev_tolerance)]
    rec = near.loc[near["threshold_tau"].idxmin()]
    return {
        "recommended": float(rec["threshold_tau"]),
        "nev_max": float(best["threshold_tau"]),
        "feasible_taus": feasible["threshold_tau"].tolist(),
    }
