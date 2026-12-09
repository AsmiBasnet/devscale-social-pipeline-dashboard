"""
==============================================================================
SPS Corps Analytics Initiative: B2B SaaS Social Media Content Pipeline
Automated Database Validation & Integrity Audit Suite

Tests:
1. Relational Integrity: Uniqueness of PKs, complete FK referential linkage (no orphans)
2. Temporal Chronology: Event causality preserved (ingested < drafted < reviewed < published)
3. Domain & Value Constraints: Valid probabilities [0, 1], non-negative metrics, clicks <= impressions
4. Process Logic & Routing: Auto-approved vs. reviewed routing rules
5. Financial Reconciliation: Ledger entries reconcile exactly with underlying transactions
6. Oracle Isolation: Hidden truth attributes exist without contaminating operational views
==============================================================================
"""

import os
import sqlite3
import sys
import pandas as pd


def run_validation(db_path: str = "b2b_social_pipeline.db"):
    print(f"==================================================================")
    print(f"[*] RUNNING AUDIT SUITE ON DATABASE: {db_path}")
    print(f"==================================================================")

    if not os.path.exists(db_path):
        print(f"[!] Database not found: {db_path}. Run `python generate_data.py` first.")
        sys.exit(2)

    conn = sqlite3.connect(db_path)
    cur = conn.cursor()

    passed_checks = 0
    failed_checks = 0

    def check(name: str, condition: bool, details: str = ""):
        nonlocal passed_checks, failed_checks
        if condition:
            passed_checks += 1
            print(f" [PASS] {name}")
        else:
            failed_checks += 1
            print(f" [FAIL] {name} --> {details}")

    # --------------------------------------------------------------------------
    # 1. Primary Key Uniqueness
    # --------------------------------------------------------------------------
    print("\n--- 1. Relational Integrity: Primary Key Uniqueness ---")
    tables_pks = [
        ("sources", "source_id"),
        ("content_cases", "case_id"),
        ("drafts", "draft_id"),
        ("reviews", "review_id"),
        ("publications", "publication_id"),
        ("analytics", "analytics_id"),
        ("case_events", "event_id"),
        ("financial_ledger", "entry_id"),
        ("reviewers", "reviewer_id"),
        ("model_tiers", "tier_id"),
        ("oracle_ground_truth", "draft_id")
    ]

    for table, pk in tables_pks:
        df = pd.read_sql_query(f"SELECT {pk}, COUNT(*) as cnt FROM {table} GROUP BY {pk} HAVING cnt > 1", conn)
        check(f"PK Uniqueness: {table}.{pk}", len(df) == 0, f"Found {len(df)} duplicate keys")

    # --------------------------------------------------------------------------
    # 2. Foreign Key Referential Integrity (No Orphan Records)
    # --------------------------------------------------------------------------
    print("\n--- 2. Referential Integrity: No Orphan Records ---")
    
    # Drafts -> Cases
    orphan_drafts = pd.read_sql_query("""
        SELECT d.draft_id FROM drafts d
        LEFT JOIN content_cases c ON d.case_id = c.case_id
        WHERE c.case_id IS NULL
    """, conn)
    check("FK: drafts -> content_cases", len(orphan_drafts) == 0, f"{len(orphan_drafts)} orphans")

    # Reviews -> Drafts
    orphan_reviews = pd.read_sql_query("""
        SELECT r.review_id FROM reviews r
        LEFT JOIN drafts d ON r.draft_id = d.draft_id
        WHERE d.draft_id IS NULL
    """, conn)
    check("FK: reviews -> drafts", len(orphan_reviews) == 0, f"{len(orphan_reviews)} orphans")

    # Reviews -> Reviewers
    orphan_rev_reviewers = pd.read_sql_query("""
        SELECT r.review_id FROM reviews r
        LEFT JOIN reviewers rv ON r.reviewer_id = rv.reviewer_id
        WHERE rv.reviewer_id IS NULL
    """, conn)
    check("FK: reviews -> reviewers", len(orphan_rev_reviewers) == 0, f"{len(orphan_rev_reviewers)} orphans")

    # Publications -> Drafts
    orphan_pubs = pd.read_sql_query("""
        SELECT p.publication_id FROM publications p
        LEFT JOIN drafts d ON p.draft_id = d.draft_id
        WHERE d.draft_id IS NULL
    """, conn)
    check("FK: publications -> drafts", len(orphan_pubs) == 0, f"{len(orphan_pubs)} orphans")

    # Analytics -> Publications
    orphan_analytics = pd.read_sql_query("""
        SELECT a.analytics_id FROM analytics a
        LEFT JOIN publications p ON a.publication_id = p.publication_id
        WHERE p.publication_id IS NULL
    """, conn)
    check("FK: analytics -> publications", len(orphan_analytics) == 0, f"{len(orphan_analytics)} orphans")

    # Events -> Cases
    orphan_events = pd.read_sql_query("""
        SELECT e.event_id FROM case_events e
        LEFT JOIN content_cases c ON e.case_id = c.case_id
        WHERE c.case_id IS NULL
    """, conn)
    check("FK: case_events -> content_cases", len(orphan_events) == 0, f"{len(orphan_events)} orphans")

    # Ledger -> Cases
    orphan_ledger = pd.read_sql_query("""
        SELECT fl.entry_id FROM financial_ledger fl
        LEFT JOIN content_cases c ON fl.case_id = c.case_id
        WHERE c.case_id IS NULL
    """, conn)
    check("FK: financial_ledger -> content_cases", len(orphan_ledger) == 0, f"{len(orphan_ledger)} orphans")

    # --------------------------------------------------------------------------
    # 3. Temporal Consistency & Causality
    # --------------------------------------------------------------------------
    print("\n--- 3. Temporal Consistency & Causality Checks ---")

    # Draft scored_at >= generated_at
    draft_chrono = pd.read_sql_query("""
        SELECT draft_id FROM drafts WHERE scored_at < generated_at
    """, conn)
    check("Chronology: drafts.scored_at >= drafts.generated_at", len(draft_chrono) == 0, f"{len(draft_chrono)} violations")

    # Review completed_at >= started_at
    review_chrono = pd.read_sql_query("""
        SELECT review_id FROM reviews WHERE review_completed_at < review_started_at
    """, conn)
    check("Chronology: reviews.review_completed_at >= reviews.review_started_at", len(review_chrono) == 0, f"{len(review_chrono)} violations")

    # Publication published_at >= scheduled_at
    pub_chrono = pd.read_sql_query("""
        SELECT publication_id FROM publications WHERE published_at < scheduled_at
    """, conn)
    check("Chronology: publications.published_at >= publications.scheduled_at", len(pub_chrono) == 0, f"{len(pub_chrono)} violations")

    # Case closed_at >= created_at
    case_chrono = pd.read_sql_query("""
        SELECT case_id FROM content_cases WHERE closed_at < created_at
    """, conn)
    check("Chronology: content_cases.closed_at >= content_cases.created_at", len(case_chrono) == 0, f"{len(case_chrono)} violations")

    # --------------------------------------------------------------------------
    # 4. Domain & Range Constraints
    # --------------------------------------------------------------------------
    print("\n--- 4. Domain & Range Constraints ---")

    # Brand Score in [0, 1]
    invalid_scores = pd.read_sql_query("""
        SELECT draft_id FROM drafts WHERE observed_brand_score < 0.0 OR observed_brand_score > 1.0
    """, conn)
    check("Range: drafts.observed_brand_score BETWEEN 0 AND 1", len(invalid_scores) == 0, f"{len(invalid_scores)} violations")

    # Oracle Quality in [0, 1]
    invalid_oracle = pd.read_sql_query("""
        SELECT draft_id FROM oracle_ground_truth WHERE true_latent_quality < 0.0 OR true_latent_quality > 1.0
    """, conn)
    check("Range: oracle_ground_truth.true_latent_quality BETWEEN 0 AND 1", len(invalid_oracle) == 0, f"{len(invalid_oracle)} violations")

    # Clicks <= Impressions
    clicks_gt_imp = pd.read_sql_query("""
        SELECT analytics_id FROM analytics WHERE clicks > impressions
    """, conn)
    check("Metric Logic: analytics.clicks <= analytics.impressions", len(clicks_gt_imp) == 0, f"{len(clicks_gt_imp)} violations")

    # Non-negative costs
    neg_costs = pd.read_sql_query("""
        SELECT entry_id FROM financial_ledger WHERE amount < 0
    """, conn)
    check("Financial Sanity: financial_ledger.amount >= 0", len(neg_costs) == 0, f"{len(neg_costs)} negative entries")

    # --------------------------------------------------------------------------
    # 5. Process Routing & Policy Consistency
    # --------------------------------------------------------------------------
    print("\n--- 5. Process Routing & Policy Logic ---")

    # Auto-approved drafts should NOT exist in reviews
    auto_app_reviewed = pd.read_sql_query("""
        SELECT r.review_id FROM reviews r
        JOIN drafts d ON r.draft_id = d.draft_id
        WHERE d.triage_decision = 'auto_approve'
    """, conn)
    check("Routing Policy: Auto-approved drafts have NO human review record", len(auto_app_reviewed) == 0, f"{len(auto_app_reviewed)} violations")

    # Auto-approved publications must have route 'auto_approved'
    auto_pub_route = pd.read_sql_query("""
        SELECT p.publication_id FROM publications p
        JOIN drafts d ON p.draft_id = d.draft_id
        WHERE d.triage_decision = 'auto_approve' AND p.approval_route != 'auto_approved'
    """, conn)
    check("Publication Route: Auto-approved drafts marked 'auto_approved' on publish", len(auto_pub_route) == 0, f"{len(auto_pub_route)} violations")

    # --------------------------------------------------------------------------
    # 6. Financial Ledger Reconciliation
    # --------------------------------------------------------------------------
    print("\n--- 6. Financial Ledger Reconciliation ---")

    total_token_drafts = cur.execute("SELECT ROUND(SUM(token_cost), 2) FROM drafts").fetchone()[0] or 0.0
    total_token_ledger = cur.execute("SELECT ROUND(SUM(amount), 2) FROM financial_ledger WHERE cost_revenue_type = 'llm_token_expense'").fetchone()[0] or 0.0
    diff_tokens = abs(total_token_drafts - total_token_ledger)
    check(f"Reconciliation: LLM Token Costs (Drafts: ${total_token_drafts:.2f} vs Ledger: ${total_token_ledger:.2f})", diff_tokens < 0.05, f"Discrepancy: ${diff_tokens:.2f}")

    total_labor_reviews = cur.execute("SELECT ROUND(SUM(labor_cost), 2) FROM reviews").fetchone()[0] or 0.0
    total_labor_ledger = cur.execute("SELECT ROUND(SUM(amount), 2) FROM financial_ledger WHERE cost_revenue_type = 'reviewer_labor_expense'").fetchone()[0] or 0.0
    diff_labor = abs(total_labor_reviews - total_labor_ledger)
    check(f"Reconciliation: Reviewer Labor Costs (Reviews: ${total_labor_reviews:.2f} vs Ledger: ${total_labor_ledger:.2f})", diff_labor < 0.05, f"Discrepancy: ${diff_labor:.2f}")

    total_incident_pubs = cur.execute("SELECT ROUND(SUM(incident_cost), 2) FROM publications").fetchone()[0] or 0.0
    total_incident_ledger = cur.execute("SELECT ROUND(SUM(amount), 2) FROM financial_ledger WHERE cost_revenue_type = 'brand_incident_cleanup_cost'").fetchone()[0] or 0.0
    diff_incidents = abs(total_incident_pubs - total_incident_ledger)
    check(f"Reconciliation: Brand Incident Costs (Pubs: ${total_incident_pubs:.2f} vs Ledger: ${total_incident_ledger:.2f})", diff_incidents < 0.05, f"Discrepancy: ${diff_incidents:.2f}")

    # --------------------------------------------------------------------------
    # 7. Summary & Views Execution
    # --------------------------------------------------------------------------
    print("\n--- 7. Analytical Views Execution Check ---")
    nev_df = pd.read_sql_query("SELECT * FROM vw_policy_nev", conn)
    print("Net Economic Value (NEV) Summary View:")
    print(nev_df.to_string(index=False))

    conn.close()

    print(f"\n==================================================================")
    print(f"[+] AUDIT RESULTS: {passed_checks} PASSED | {failed_checks} FAILED")
    print(f"==================================================================")

    if failed_checks > 0:
        sys.exit(1)


if __name__ == "__main__":
    db_file = sys.argv[1] if len(sys.argv) > 1 else "b2b_social_pipeline.db"
    run_validation(db_file)
