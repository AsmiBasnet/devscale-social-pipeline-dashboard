"""End-to-end checks on the data generator and validator (simulated data).

Builds a short 60-day database in a temp folder, so it runs in a few seconds
and never touches the main b2b_social_pipeline.db.
"""

import sqlite3

import pytest

from generate_data import generate_pipeline_dataset
from validate_database import run_validation

TABLES = ["sources", "content_cases", "drafts", "reviews", "publications", "analytics",
          "case_events", "financial_ledger", "oracle_ground_truth"]


def _build(tmp_path, name, seed=42):
    db = tmp_path / f"{name}.db"
    generate_pipeline_dataset(num_days=60, seed=seed, export_dir=str(tmp_path / f"{name}_csv"), sqlite_db_path=str(db))
    return db


def _counts(db):
    with sqlite3.connect(db) as conn:
        return {t: conn.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0] for t in TABLES}


@pytest.fixture(scope="module")
def small_db(tmp_path_factory):
    return _build(tmp_path_factory.mktemp("pipeline"), "a")


def test_generator_fills_every_table(small_db):
    assert all(n > 0 for n in _counts(small_db).values())


def test_same_seed_is_reproducible(small_db, tmp_path):
    again = _build(tmp_path, "b", seed=42)
    assert _counts(again) == _counts(small_db)
    with sqlite3.connect(small_db) as a, sqlite3.connect(again) as b:
        q = "SELECT draft_id, observed_brand_score FROM drafts ORDER BY draft_id"
        assert a.execute(q).fetchall() == b.execute(q).fetchall()


def test_different_seed_changes_data(small_db, tmp_path):
    other = _build(tmp_path, "c", seed=7)
    with sqlite3.connect(small_db) as a, sqlite3.connect(other) as b:
        q = "SELECT observed_brand_score FROM drafts ORDER BY draft_id LIMIT 50"
        assert a.execute(q).fetchall() != b.execute(q).fetchall()


def test_validator_passes_on_fresh_database(small_db, capsys):
    run_validation(str(small_db))  # exits non-zero (SystemExit) if any check fails
    assert "0 FAILED" in capsys.readouterr().out


def test_validator_refuses_missing_database(tmp_path):
    with pytest.raises(SystemExit) as exc:
        run_validation(str(tmp_path / "missing.db"))
    assert exc.value.code == 2
