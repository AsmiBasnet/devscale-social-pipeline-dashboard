"""Sanity tests for the shared policy model. Run with: pytest -q (after generate_data.py)."""

from pathlib import Path

import numpy as np
import pytest

import policy_model as pm

DB = Path(__file__).resolve().parents[1] / "b2b_social_pipeline.db"
pytestmark = pytest.mark.skipif(not DB.exists(), reason="run generate_data.py first")


@pytest.fixture(scope="module")
def data():
    return pm.load_drafts(DB), pm.calibrate_params(DB)


def test_triage_shares_sum_to_100(data):
    drafts, params = data
    r = pm.simulate_policy(drafts, 0.80, params=params)
    total = r["auto_approved_pct"] + r["routed_to_review_pct"] + r["auto_rejected_pct"]
    assert total == pytest.approx(100.0)


def test_matches_simulated_history_at_baseline(data):
    """At tau=0.80 and the simulated tier mix, triage counts equal what the generator recorded."""
    drafts, params = data
    r = pm.simulate_policy(drafts, 0.80, params=params)
    expected_auto = 100 * (drafts["observed_brand_score"] >= 0.80).mean()
    assert r["auto_approved_pct"] == pytest.approx(expected_auto)


def test_higher_tau_means_more_review_and_fewer_incidents(data):
    drafts, params = data
    s = pm.sweep(drafts, params, taus=pm.DEFAULT_TAUS)
    assert np.all(np.diff(s["weekly_reviewer_hours"]) >= -1e-9)
    assert np.all(np.diff(s["incidents_per_1000"]) <= 1e-9)


def test_volume_scales_workload_linearly(data):
    drafts, params = data
    one = pm.simulate_policy(drafts, 0.80, volume=1.0, params=params)
    two = pm.simulate_policy(drafts, 0.80, volume=2.0, params=params)
    assert two["weekly_reviewer_hours"] == pytest.approx(2 * one["weekly_reviewer_hours"])
    assert two["incidents_per_1000"] == pytest.approx(one["incidents_per_1000"])


def test_tier_mix_weights_preserve_volume(data):
    drafts, params = data
    for share in (0.0, 0.5, 1.0):
        r = pm.simulate_policy(drafts, 0.80, adv_share=share, params=params)
        assert r["weekly_drafts"] * params.weeks == pytest.approx(len(drafts))


def test_advanced_tier_raises_quality_and_cost(data):
    drafts, params = data
    s = pm.sweep(drafts, params, adv_shares=[0.0, 1.0])
    assert s["auto_approved_pct"].iloc[1] > s["auto_approved_pct"].iloc[0]
    assert s["token_cost"].iloc[1] > s["token_cost"].iloc[0]


def test_nev_has_no_double_counted_labor(data):
    drafts, params = data
    r = pm.simulate_policy(drafts, 0.80, params=params)
    rebuilt = r["lead_revenue"] - r["reviewer_labor_cost"] - r["incident_cost"] - r["token_cost"]
    assert r["net_economic_value"] == pytest.approx(rebuilt)


def test_recommendation_is_feasible(data):
    drafts, params = data
    s = pm.sweep(drafts, params, taus=pm.DEFAULT_TAUS)
    rec = pm.recommend(s)
    row = s[np.isclose(s["threshold_tau"], rec["recommended"])].iloc[0]
    assert row["feasible"]


def test_no_feasible_policy_at_extreme_volume(data):
    drafts, params = data
    s = pm.sweep(drafts, params, taus=pm.DEFAULT_TAUS, volume=3.0)
    assert pm.recommend(s)["recommended"] is None


def test_queue_wait_is_monotonic():
    waits = [pm.queue_wait_hours(u) for u in np.linspace(0, 1.5, 151)]
    assert np.all(np.diff(waits) > 0)
