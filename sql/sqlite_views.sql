-- Analytical views for the SQLite build (same definitions generate_data.py creates).
-- Loaded by build_database.py after the tables.

DROP VIEW IF EXISTS vw_content_throughput;
CREATE VIEW vw_content_throughput AS
    SELECT 
        c.case_id,
        s.category AS source_category,
        c.lifecycle_status,
        c.created_at AS ingestion_time,
        p.published_at,
        p.approval_route
    FROM content_cases c
    JOIN sources s ON c.source_id = s.source_id
    LEFT JOIN publications p ON c.case_id = p.case_id;

DROP VIEW IF EXISTS vw_policy_nev;
CREATE VIEW vw_policy_nev AS
    WITH pub_summary AS (
        SELECT 
            COALESCE(c.applied_threshold_tau, 0.80) AS auto_approval_threshold_tau,
            COUNT(DISTINCT c.case_id) AS total_cases,
            COUNT(DISTINCT d.draft_id) AS total_drafts,
            COUNT(DISTINCT p.publication_id) AS total_publications,
            COUNT(DISTINCT CASE WHEN p.approval_route = 'auto_approved' THEN p.publication_id END) AS auto_approved_count,
            COUNT(DISTINCT CASE WHEN p.approval_route = 'human_approved' THEN p.publication_id END) AS human_reviewed_count,
            COUNT(DISTINCT CASE WHEN p.is_brand_incident = 1 THEN p.publication_id END) AS total_brand_incidents
        FROM content_cases c
        LEFT JOIN drafts d ON c.case_id = d.case_id
        LEFT JOIN publications p ON c.case_id = p.case_id
        GROUP BY COALESCE(c.applied_threshold_tau, 0.80)
    ),
    ledger_summary AS (
        SELECT 
            COALESCE(c.applied_threshold_tau, 0.80) AS auto_approval_threshold_tau,
            ROUND(SUM(CASE WHEN fl.cost_revenue_type = 'lead_conversion_revenue' THEN fl.amount ELSE 0 END), 2) AS total_lead_revenue,
            ROUND(SUM(CASE WHEN fl.cost_revenue_type = 'labor_avoided_value' THEN fl.amount ELSE 0 END), 2) AS total_labor_avoided_value,
            ROUND(SUM(CASE WHEN fl.cost_revenue_type = 'llm_token_expense' THEN fl.amount ELSE 0 END), 2) AS total_token_expense,
            ROUND(SUM(CASE WHEN fl.cost_revenue_type = 'reviewer_labor_expense' THEN fl.amount ELSE 0 END), 2) AS total_reviewer_expense,
            ROUND(SUM(CASE WHEN fl.cost_revenue_type = 'brand_incident_cleanup_cost' THEN fl.amount ELSE 0 END), 2) AS total_incident_costs
        FROM content_cases c
        JOIN financial_ledger fl ON c.case_id = fl.case_id
        GROUP BY COALESCE(c.applied_threshold_tau, 0.80)
    )
    SELECT 
        p.auto_approval_threshold_tau,
        p.total_cases,
        p.total_drafts,
        p.total_publications,
        p.auto_approved_count,
        p.human_reviewed_count,
        p.total_brand_incidents,
        ROUND(1000.0 * p.total_brand_incidents / NULLIF(p.total_publications, 0), 2) AS incidents_per_1000_posts,
        l.total_lead_revenue,
        l.total_labor_avoided_value,
        l.total_token_expense,
        l.total_reviewer_expense,
        l.total_incident_costs,
        ROUND(
            l.total_lead_revenue + l.total_labor_avoided_value - l.total_token_expense - l.total_reviewer_expense - l.total_incident_costs,
            2
        ) AS net_economic_value
    FROM pub_summary p
    LEFT JOIN ledger_summary l ON p.auto_approval_threshold_tau = l.auto_approval_threshold_tau;

DROP VIEW IF EXISTS vw_review_performance;
CREATE VIEW vw_review_performance AS
    SELECT 
        r.reviewer_id,
        rv.full_name AS reviewer_name,
        COUNT(r.review_id) AS total_reviews_handled,
        SUM(CASE WHEN r.review_action = 'approve' THEN 1 ELSE 0 END) AS approved_as_is,
        SUM(CASE WHEN r.review_action = 'edit' THEN 1 ELSE 0 END) AS edited,
        SUM(CASE WHEN r.review_action = 'reject' THEN 1 ELSE 0 END) AS rejected,
        ROUND(AVG(r.duration_minutes), 2) AS avg_duration_minutes,
        ROUND(SUM(r.duration_minutes) / 60.0, 2) AS total_hours_spent,
        ROUND(SUM(r.labor_cost), 2) AS total_labor_expense
    FROM reviews r
    JOIN reviewers rv ON r.reviewer_id = rv.reviewer_id
    GROUP BY r.reviewer_id, rv.full_name;

