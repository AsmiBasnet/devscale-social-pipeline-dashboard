"""Tests for the chunked SQLite builder and the database chunk packer (simulated data)."""

import sqlite3

import pytest

import build_database as bd
from generate_data import generate_pipeline_dataset
from tools import pack_database as pk


@pytest.fixture(scope="module")
def csv_dir(tmp_path_factory):
    base = tmp_path_factory.mktemp("build")
    generate_pipeline_dataset(num_days=45, export_dir=str(base / "csv"), sqlite_db_path=str(base / "quick.db"))
    return base / "csv"


@pytest.fixture(scope="module")
def built(csv_dir, tmp_path_factory):
    db = tmp_path_factory.mktemp("db") / "built.db"
    bd.build(csv_dir, db, chunk_size=500, quiet=True)
    return db


def _dump(db):
    with sqlite3.connect(db) as conn:
        return list(conn.iterdump())


def test_chunk_size_does_not_change_the_data(csv_dir, built, tmp_path):
    other = tmp_path / "big_chunks.db"
    bd.build(csv_dir, other, chunk_size=100_000, quiet=True)
    assert _dump(other) == _dump(built)  # same rows and schema; page layout may differ


def test_same_chunk_size_is_byte_identical(csv_dir, built, tmp_path):
    again = tmp_path / "again.db"
    bd.build(csv_dir, again, chunk_size=500, quiet=True)
    assert again.read_bytes() == built.read_bytes()


def test_small_chunks_actually_split_the_load(csv_dir, tmp_path):
    summary = bd.build(csv_dir, tmp_path / "x.db", chunk_size=500, quiet=True)
    chunks = {table: n for table, _, n, _ in summary}
    assert chunks["case_events"] > 1


def test_keys_indexes_and_views_exist(built):
    with sqlite3.connect(built) as conn:
        pk_cols = [r[1] for r in conn.execute("PRAGMA table_info(drafts)") if r[5]]
        fks = conn.execute("PRAGMA foreign_key_list(drafts)").fetchall()
        n_idx = conn.execute("SELECT COUNT(*) FROM sqlite_master WHERE type='index' AND name LIKE 'idx_%'").fetchone()[0]
        views = {r[0] for r in conn.execute("SELECT name FROM sqlite_master WHERE type='view'")}
    assert pk_cols == ["draft_id"]
    assert {f[2] for f in fks} == {"content_cases", "model_tiers"}
    assert n_idx >= 20
    assert {"vw_content_throughput", "vw_review_performance", "vw_policy_nev"} <= views


def test_foreign_keys_are_enforced(built, tmp_path):
    copy = tmp_path / "fk.db"
    copy.write_bytes(built.read_bytes())
    with sqlite3.connect(copy) as conn:
        conn.execute("PRAGMA foreign_keys = ON")
        cols = len(conn.execute("PRAGMA table_info(reviews)").fetchall())
        with pytest.raises(sqlite3.IntegrityError):
            conn.execute(f"INSERT INTO reviews VALUES ('rev_x', 'no_such_draft'{', NULL' * (cols - 2)})")


def test_booleans_are_stored_as_integers(built):
    with sqlite3.connect(built) as conn:
        values = {r[0] for r in conn.execute("SELECT DISTINCT is_brand_incident FROM publications")}
    assert values <= {0, 1}


def test_pack_unpack_round_trip_in_several_chunks(built, tmp_path):
    chunk_dir = tmp_path / "chunks"
    manifest = pk.pack(built, chunk_dir, chunk_mb=0.25)
    assert len(manifest["parts"]) > 1
    rebuilt = tmp_path / "rebuilt.db"
    pk.unpack(chunk_dir, rebuilt)
    assert rebuilt.read_bytes() == built.read_bytes()


def test_tampered_chunk_is_detected(built, tmp_path):
    chunk_dir = tmp_path / "chunks"
    manifest = pk.pack(built, chunk_dir, chunk_mb=0.25)
    part = chunk_dir / manifest["parts"][0]["file"]
    data = bytearray(part.read_bytes())
    data[100] ^= 0xFF
    part.write_bytes(bytes(data))
    with pytest.raises(ValueError, match="Checksum mismatch"):
        pk.verify(chunk_dir)


def test_ensure_database_prefers_committed_chunks(built, tmp_path):
    chunk_dir = tmp_path / "chunks"
    pk.pack(built, chunk_dir)
    target = tmp_path / "fresh.db"
    assert pk.ensure_database(target, chunk_dir) == "unpacked"
    assert target.read_bytes() == built.read_bytes()
    assert pk.ensure_database(target, chunk_dir) == "existing"
