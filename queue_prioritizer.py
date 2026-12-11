"""
==============================================================================
SPS Corps Analytics Initiative: B2B SaaS Social Media Content Pipeline
Review-Queue Prioritizer

Question: once drafts are routed to human review, does the ORDER in which a
reviewer works through them matter?

Approach
- Train the acceptance model (same pre-review features and forward split as
  predict_acceptance.py: train 2023-2024, apply to 2025).
- Replay each 2025 week's review queue three ways:
    FIFO       oldest draft first (today's practice)
    Ranked     highest predicted P(accepted as-is) first
    Oracle     true outcome known in advance (upper bound, not achievable)
- Use the actual simulated review minutes per draft, and measure how long each
  publishable draft (approved or edited) waits in reviewer-minutes before it
  is cleared.

All data is SIMULATED. The weekly-batch replay is a simplification: it assumes
the week's routed drafts are all waiting when the reviewer starts.
==============================================================================
"""

import argparse
import sqlite3

import numpy as np
import pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler

CATEGORICAL = ["platform", "model_tier_id", "source_category"]
NUMERIC = [
    "observed_brand_score", "extracted_text_length", "prompt_tokens", "completion_tokens",
    "token_cost", "token_ratio", "hour_of_day", "day_of_week", "draft_variation_number",
]
ORDERS = ["FIFO", "Ranked", "Oracle"]

QUERY = """
SELECT d.draft_id, d.generated_at, d.platform, d.model_tier_id, d.draft_variation_number,
       d.prompt_tokens, d.completion_tokens, d.token_cost, d.observed_brand_score,
       s.category AS source_category, s.extracted_text_length,
       r.review_action, r.duration_minutes
FROM drafts d
JOIN content_cases c ON d.case_id = c.case_id
JOIN sources s ON c.source_id = s.source_id
JOIN reviews r ON d.draft_id = r.draft_id
ORDER BY d.generated_at;
"""


def load_reviewed(db_path: str) -> pd.DataFrame:
    with sqlite3.connect(db_path) as conn:
        df = pd.read_sql_query(QUERY, conn)
    dt = pd.to_datetime(df["generated_at"], format="ISO8601", utc=True)
    df["dt_generated"] = dt
    df["hour_of_day"] = dt.dt.hour
    df["day_of_week"] = dt.dt.dayofweek
    df["token_ratio"] = df["completion_tokens"] / (df["prompt_tokens"] + 1e-5)
    df["accepted_as_is"] = (df["review_action"] == "approve").astype(int)
    df["publishable"] = df["review_action"].isin(["approve", "edit"]).astype(int)
    df["week"] = dt.dt.tz_localize(None).dt.to_period("W-SUN").dt.start_time
    return df


def train_and_score(df: pd.DataFrame, split_date: str = "2025-01-01") -> pd.DataFrame:
    """Fit on drafts before split_date; return the later drafts with p_accept added."""
    cutoff = pd.Timestamp(split_date, tz="UTC")
    train, test = df[df["dt_generated"] < cutoff], df[df["dt_generated"] >= cutoff].copy()
    model = Pipeline([
        ("prep", ColumnTransformer([
            ("cat", OneHotEncoder(drop="first", sparse_output=False, handle_unknown="ignore"), CATEGORICAL),
            ("num", StandardScaler(), NUMERIC),
        ])),
        ("clf", LogisticRegression(max_iter=1000, random_state=42)),
    ])
    model.fit(train[CATEGORICAL + NUMERIC], train["accepted_as_is"])
    test["p_accept"] = model.predict_proba(test[CATEGORICAL + NUMERIC])[:, 1]
    return test


def order_queue(week_df: pd.DataFrame, order: str) -> pd.DataFrame:
    if order == "FIFO":
        q = week_df.sort_values("dt_generated")
    elif order == "Ranked":
        q = week_df.sort_values(["p_accept", "dt_generated"], ascending=[False, True])
    elif order == "Oracle":
        # Quick approvals first, then edits, then rejects; shortest job first within each group
        rank = week_df["review_action"].map({"approve": 0, "edit": 1, "reject": 2})
        q = week_df.assign(_r=rank).sort_values(["_r", "duration_minutes"]).drop(columns="_r")
    else:
        raise ValueError(order)
    q = q.copy()
    q["position"] = np.arange(1, len(q) + 1)
    q["cleared_after_min"] = q["duration_minutes"].cumsum()
    return q


def replay(scored: pd.DataFrame) -> pd.DataFrame:
    """Per-week metrics for each queue order."""
    rows = []
    for week, wk in scored.groupby("week"):
        total = wk["duration_minutes"].sum()
        for order in ORDERS:
            q = order_queue(wk, order)
            pub = q[q["publishable"] == 1]
            first_hour = q[q["cleared_after_min"] <= 60]
            rows.append({
                "week": week.date(),
                "order": order,
                "queue_size": len(q),
                "queue_minutes": round(total, 1),
                "publishable": len(pub),
                "avg_wait_publishable_min": pub["cleared_after_min"].mean() if len(pub) else np.nan,
                "publishable_in_first_hour": int(first_hour["publishable"].sum()),
            })
    return pd.DataFrame(rows)


def summarize(weekly: pd.DataFrame) -> pd.DataFrame:
    s = weekly.groupby("order").agg(
        weeks=("week", "nunique"),
        avg_wait_publishable_min=("avg_wait_publishable_min", "mean"),
        publishable_in_first_hour=("publishable_in_first_hour", "mean"),
    ).reindex(ORDERS)
    fifo = s.loc["FIFO", "avg_wait_publishable_min"]
    s["wait_reduction_vs_fifo_pct"] = 100 * (1 - s["avg_wait_publishable_min"] / fifo)
    return s.round(2)


def run(db_path="b2b_social_pipeline.db", out_csv="model_evaluation/queue_prioritization_weekly.csv"):
    scored = train_and_score(load_reviewed(db_path))
    weekly = replay(scored)
    summary = summarize(weekly)
    print("=" * 90 + "\nREVIEW-QUEUE ORDERING: 2025 forward replay (simulated)\n" + "=" * 90)
    print(summary.to_string())
    weekly.round(3).to_csv(out_csv, index=False)
    print(f"\n[+] Weekly results written to {out_csv}")
    return summary


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Compare review-queue orderings (simulated data)")
    parser.add_argument("--db_path", default="b2b_social_pipeline.db")
    parser.add_argument("--out_csv", default="model_evaluation/queue_prioritization_weekly.csv")
    args = parser.parse_args()
    run(args.db_path, args.out_csv)
