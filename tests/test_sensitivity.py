"""Tests for sensitivity_analysis.py. Run with: pytest -q (after generate_data.py)."""

from pathlib import Path

import numpy as np
import pytest

import policy_model as pm
import sensitivity_analysis as sa

DB = Path(__file__).resolve().parents[1] / "b2b_social_pipeline.db"
pytestmark = pytest.mark.skipif(not DB.exists(), reason="run generate_data.py first")


@pytest.fixture(scope="module")
def data():
    return pm.load_drafts(DB), pm.calibrate_params(DB)


def test_noise_factor_one_leaves_scores_unchanged(data):
    drafts, _ = data
    same = sa.with_scorer_noise(drafts, 1.0)
    assert np.allclose(same["observed_brand_score"], drafts["observed_brand_score"].clip(0, 1))


def test_noise_factor_zero_gives_perfect_scorer(data):
    drafts, _ = data
    perfect = sa.with_scorer_noise(drafts, 0.0)
    assert np.allclose(perfect["observed_brand_score"], perfect["true_latent_quality"])


def test_noisier_scorer_means_more_incidents(data):
    drafts, params = data
    df = sa.scorer_noise_analysis(drafts, params)
    rates = df[df["volume_multiplier"] == 1.0]["tau080_incidents_per_1000"].to_numpy()
    assert np.all(np.diff(rates) > 0)


def test_economic_baseline_row_matches_policy_model(data):
    drafts, params = data
    df = sa.economic_analysis(drafts, params)
    base = df[(df["factor"] == 1.0) & (df["volume_multiplier"] == 1.0)]
    expected = pm.simulate_policy(drafts, 0.80, params=params)["net_economic_value"]
    assert np.allclose(base["tau080_nev"], round(expected, 0))
    assert np.allclose(base["tau080_nev_change_vs_base"], 0)


def test_higher_lead_value_raises_nev(data):
    drafts, params = data
    df = sa.economic_analysis(drafts, params)
    d = df[(df["parameter"] == "lead_value") & (df["volume_multiplier"] == 1.0)].sort_values("factor")
    assert np.all(np.diff(d["tau080_nev"].to_numpy()) > 0)
