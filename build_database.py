"""
==============================================================================
SPS Corps Analytics Initiative: B2B SaaS Social Media Content Pipeline
Chunked SQLite Builder

Streams the CSV exports (data_exports/) into a fully constrained SQLite
database in fixed-size chunks, so memory use stays flat however large the
simulated run is.

Compared with the quick database generate_data.py writes, this build adds:
- column types derived from schema.sql (TEXT / INTEGER / REAL)
- PRIMARY KEY and FOREIGN KEY constraints, enforced during the load
- indexes on every foreign key and the columns the analyses filter on
- the analytical views (sql/sqlite_views.sql)
- post-load integrity_check, foreign_key_check and row-count verification

Usage:
    python generate_data.py                        # writes data_exports/*.csv
    python build_database.py                       # -> b2b_social_pipeline.db
    python build_database.py --chunk-size 5000 --db-path /tmp/test.db

All data is SIMULATED.
==============================================================================
"""

import argparse
import csv
import os
import sqlite3
import sys
import time
from itertools import islice
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "tools"))
from build_data_dictionary import parse_schema  # noqa: E402

csv.field_size_limit(10_000_000)

# Load order respects foreign keys (parents before children)
LOAD_ORDER = [
    "model_tiers", "reviewers", "sources", "content_cases", "drafts", "reviews",
    "publications", "analytics", "case_events", "financial_ledger", "oracle.ground_truth_evaluations",
]
SQLITE_NAME = {"oracle.ground_truth_evaluations": "oracle_ground_truth"}

# Extra (non-foreign-key) indexes for the queries the analyses run most
EXTRA_INDEXES = {
    "drafts": ["observed_brand_score", "generated_at"],
    "reviews": ["review_action", "review_started_at"],
    "publications": ["approval_route", "published_at"],
    "case_events": ["activity_name", "event_timestamp"],
    "financial_ledger": ["cost_revenue_type"],
    "content_cases": ["created_at"],
}


def sqlite_type(pg_type: str) -> str:
    t = pg_type.upper()
    if t.startswith(("INT", "BIGINT", "BIGSERIAL", "SERIAL", "BOOLEAN", "SMALLINT")):
        return "INTEGER"
    if t.startswith(("NUMERIC", "DECIMAL", "REAL", "DOUBLE", "FLOAT")):
        return "REAL"
    return "TEXT"


def table_specs():
    """[(sqlite_table, csv_name, [(col, sqlite_type, is_bool)], pk, [(col, ref_table, ref_col)])]"""
    parsed = {name: cols for name, _, cols in parse_schema((ROOT / "schema.sql").read_text(encoding="utf-8"))}
    specs = []
    for name in LOAD_ORDER:
        cols, pk, fks = [], None, []
        for col, pg_type, notes in parsed[name]:
            cols.append((col, sqlite_type(pg_type), pg_type.upper() == "BOOLEAN"))
            if "PK" in notes.split("; "):
                pk = col
            if "FK →" in notes:
                ref = notes.split("FK → `")[1].split("`")[0]
                ref_table, ref_col = ref.split(".")
                fks.append((col, SQLITE_NAME.get(ref_table, ref_table), ref_col))
        sql_name = SQLITE_NAME.get(name, name)
        specs.append((sql_name, sql_name, cols, pk, fks))
    return specs


def create_table_sql(table, cols, pk, fks):
    lines = [f'    "{c}" {t}' + (" PRIMARY KEY" if c == pk else "") for c, t, _ in cols]
    lines += [f'    FOREIGN KEY ("{c}") REFERENCES "{rt}"("{rc}")' for c, rt, rc in fks]
    return f'CREATE TABLE "{table}" (\n' + ",\n".join(lines) + "\n);"


def _convert(value: str, sql_type: str, is_bool: bool):
    if value == "":
        return None
    if is_bool:
        return 1 if value.lower() in ("true", "1", "t", "yes") else 0
    return value  # SQLite column affinity turns numeric text into INTEGER / REAL


def load_table(conn, table, csv_path, cols, chunk_size):
    with open(csv_path, newline="", encoding="utf-8") as f:
        reader = csv.reader(f)
        header = next(reader)
        expected = [c for c, _, _ in cols]
        if header != expected:
            raise ValueError(f"{csv_path.name}: columns {header} don't match schema {expected}")
        placeholders = ",".join("?" * len(cols))
        sql = f'INSERT INTO "{table}" VALUES ({placeholders})'
        total = chunks = 0
        while True:
            chunk = list(islice(reader, chunk_size))
            if not chunk:
                break
            rows = [tuple(_convert(v, t, b) for v, (_, t, b) in zip(row, cols)) for row in chunk]
            with conn:  # one transaction per chunk
                conn.executemany(sql, rows)
            total += len(rows)
            chunks += 1
    return total, chunks


def build(csv_dir="data_exports", db_path="b2b_social_pipeline.db", chunk_size=20_000, quiet=False):
    csv_dir, db_path = Path(csv_dir), Path(db_path)
    log = (lambda *a: None) if quiet else print
    tmp_path = db_path.with_suffix(db_path.suffix + ".building")
    if tmp_path.exists():
        tmp_path.unlink()

    started = time.time()
    conn = sqlite3.connect(tmp_path)
    conn.execute("PRAGMA foreign_keys = ON")
    conn.execute("PRAGMA journal_mode = MEMORY")
    conn.execute("PRAGMA synchronous = OFF")

    specs = table_specs()
    for table, _, cols, pk, fks in specs:
        conn.execute(create_table_sql(table, cols, pk, fks))

    summary = []
    for table, csv_name, cols, _, _ in specs:
        path = csv_dir / f"{csv_name}.csv"
        if not path.exists():
            raise FileNotFoundError(f"{path} not found. Run `python generate_data.py` first.")
        t0 = time.time()
        rows, chunks = load_table(conn, table, path, cols, chunk_size)
        summary.append((table, rows, chunks, time.time() - t0))
        log(f"  [+] {table:<22} {rows:>8,} rows in {chunks:>3} chunk(s)  ({time.time() - t0:.1f}s)")

    log("[*] Creating indexes...")
    n_idx = 0
    for table, _, _, _, fks in specs:
        for col in [c for c, _, _ in fks] + EXTRA_INDEXES.get(table, []):
            conn.execute(f'CREATE INDEX IF NOT EXISTS "idx_{table}_{col}" ON "{table}"("{col}")')
            n_idx += 1
    conn.executescript((ROOT / "sql" / "sqlite_views.sql").read_text(encoding="utf-8"))
    conn.execute("ANALYZE")

    log("[*] Verifying...")
    problems = []
    if conn.execute("PRAGMA integrity_check").fetchone()[0] != "ok":
        problems.append("integrity_check failed")
    fk_errors = conn.execute("PRAGMA foreign_key_check").fetchall()
    if fk_errors:
        problems.append(f"{len(fk_errors)} foreign-key violations")
    for table, rows, _, _ in summary:
        if conn.execute(f'SELECT COUNT(*) FROM "{table}"').fetchone()[0] != rows:
            problems.append(f"row count mismatch in {table}")
    conn.commit()
    conn.execute("PRAGMA journal_mode = DELETE")
    conn.execute("VACUUM")
    conn.close()

    if problems:
        tmp_path.unlink()
        raise RuntimeError("Build failed: " + "; ".join(problems))
    os.replace(tmp_path, db_path)
    total_rows = sum(r for _, r, _, _ in summary)
    log(f"[+] Built {db_path} : {len(specs)} tables, {total_rows:,} rows, {n_idx} indexes, 3 views, "
        f"{db_path.stat().st_size / 1e6:.1f} MB in {time.time() - started:.1f}s (chunk size {chunk_size:,})")
    return summary


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Stream CSV exports into a constrained, indexed SQLite database in chunks")
    parser.add_argument("--csv-dir", default="data_exports", help="folder of CSV exports from generate_data.py")
    parser.add_argument("--db-path", default="b2b_social_pipeline.db", help="SQLite file to write (replaced atomically)")
    parser.add_argument("--chunk-size", type=int, default=20_000, help="rows per insert transaction")
    args = parser.parse_args()
    build(args.csv_dir, args.db_path, args.chunk_size)
