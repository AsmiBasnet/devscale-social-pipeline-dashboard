"""Tests for queue_prioritizer.py. Run with: pytest -q (after generate_data.py)."""

from pathlib import Path

import pytest

import queue_prioritizer as qp

DB = Path(__file__).resolve().parents[1] / "b2b_social_pipeline.db"
pytestmark = pytest.mark.skipif(not DB.exists(), reason="run generate_data.py first")


@pytest.fixture(scope="module")
def scored():
    return qp.train_and_score(qp.load_reviewed(str(DB)))


def test_model_only_scores_holdout_period(scored):
    assert scored["dt_generated"].min().year == 2025
    assert scored["p_accept"].between(0, 1).all()


def test_every_order_clears_the_same_total_work(scored):
    week = scored[scored["week"] == scored["week"].iloc[0]]
    totals = {o: qp.order_queue(week, o)["cleared_after_min"].iloc[-1] for o in qp.ORDERS}
    assert len({round(v, 6) for v in totals.values()}) == 1


def test_ranked_beats_fifo_and_oracle_beats_ranked(scored):
    s = qp.summarize(qp.replay(scored))
    assert s.loc["Ranked", "avg_wait_publishable_min"] < s.loc["FIFO", "avg_wait_publishable_min"]
    assert s.loc["Oracle", "avg_wait_publishable_min"] < s.loc["Ranked", "avg_wait_publishable_min"]
