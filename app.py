"""
==============================================================================
SPS Corps Analytics Initiative: B2B SaaS Social Media Content Pipeline
Interactive Decision-Support Dashboard (Streamlit)

Target Decision Role: Social Media Content Manager / Growth Lead
Domain: DevScale (simulated B2B developer-software startup)

All data shown is SIMULATED. Every what-if number comes from policy_model.py,
the same engine run_scenarios.py uses, so the dashboard matches the exports.
==============================================================================
"""

import json
import sqlite3
import tempfile
from dataclasses import asdict
from pathlib import Path

import numpy as np
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

import policy_model as pm

ROOT = Path(__file__).resolve().parent
DB_PATH = ROOT / "b2b_social_pipeline.db"
METRICS_PATH = ROOT / "model_evaluation" / "prediction_metrics.json"
CURVES_PATH = ROOT / "model_evaluation" / "calibration_and_discrimination_curves.png"

st.set_page_config(
    page_title="Human-in-the-Loop Review Policy | Decision Support",
    page_icon="⚖️",
    layout="wide",
    initial_sidebar_state="expanded",
)

st.markdown(
    """
<style>
    .metric-card {background: linear-gradient(135deg, #1e293b, #0f172a); border: 1px solid #334155;
                  border-radius: 10px; padding: 14px 18px; color: white; margin-bottom: 12px; min-height: 104px;}
    .metric-val {font-size: 24px; font-weight: 700; margin-top: 4px;}
    .metric-label {font-size: 12px; color: #94a3b8; text-transform: uppercase; letter-spacing: 0.5px;}
    .metric-sub {font-size: 12px; color: #94a3b8; margin-top: 4px;}
    .ok {color: #6ee7b7;} .bad {color: #fca5a5;}
</style>
""",
    unsafe_allow_html=True,
)

GREEN, RED, BLUE, AMBER, GRAY = "#10b981", "#ef4444", "#3b82f6", "#f59e0b", "#94a3b8"


# ------------------------------------------------------------------------------
# Data loading (builds the simulated database on first run if it is missing)
# ------------------------------------------------------------------------------
def ensure_database() -> None:
    if DB_PATH.exists():
        return
    from generate_data import generate_pipeline_dataset

    with st.spinner("First run: generating the simulated 3-year database (about 10 seconds)..."):
        generate_pipeline_dataset(export_dir=tempfile.mkdtemp(), sqlite_db_path=str(DB_PATH))


@st.cache_data(show_spinner=False)
def load_data():
    drafts = pm.load_drafts(DB_PATH)
    params = pm.calibrate_params(DB_PATH)
    with sqlite3.connect(DB_PATH) as conn:
        reviewers = pd.read_sql_query("SELECT * FROM vw_review_performance", conn)
        tp = pd.read_sql_query("SELECT * FROM vw_content_throughput", conn)
    ingest = pd.to_datetime(tp["ingestion_time"], format="ISO8601", utc=True)
    published = pd.to_datetime(tp["published_at"], format="ISO8601", utc=True)
    tp["total_cycle_time_hours"] = (published - ingest).dt.total_seconds() / 3600.0
    return drafts, params, reviewers, tp


@st.cache_data(show_spinner=False)
def tau_sweep(volume: float, adv_share) -> pd.DataFrame:
    drafts, params, _, _ = load_data()
    return pm.sweep(drafts, params, taus=pm.DEFAULT_TAUS, volume=volume, adv_share=adv_share)


@st.cache_data(show_spinner=False)
def robustness_grid(adv_share) -> pd.DataFrame:
    drafts, params, _, _ = load_data()
    rows = []
    for v in pm.DEFAULT_VOLUMES:
        s = pm.sweep(drafts, params, taus=pm.DEFAULT_TAUS, volume=v, adv_share=adv_share)
        rec = pm.recommend(s)["recommended"]
        s["recommended"] = np.isclose(s["threshold_tau"], rec) if rec is not None else False
        rows.append(s)
    return pd.concat(rows, ignore_index=True)


ensure_database()
drafts, params, reviewers, throughput = load_data()

# ------------------------------------------------------------------------------
# Sidebar levers
# ------------------------------------------------------------------------------
with st.sidebar:
    st.title("⚖️ Policy Control Panel")
    st.caption("DevScale B2B Marketing · Social Media Content Manager")
    st.markdown("---")
    st.subheader("Lever 1: Triage policy")
    tau = st.slider("Auto-approval threshold (τ)", 0.50, 0.95, 0.80, 0.05,
                    help="Drafts with brand score ≥ τ publish without human review. Below 0.50 they are auto-rejected.")
    st.subheader("Lever 2: Ingestion scaling")
    volume = st.select_slider("Volume multiplier", options=pm.DEFAULT_VOLUMES, value=1.0,
                              help="Scales draft volume against the fixed 15 h/week review capacity.")
    st.subheader("Lever 3: Model-tier mix")
    default_adv_pct = int(round(params.baseline_adv_share * 100 / 5) * 5)
    adv_pct = st.slider("Advanced model share (%)", 0, 100, default_adv_pct, 5,
                        help=f"Advanced-tier drafts score +{params.adv_quality_uplift:.3f} higher quality on average in the data.")
    # At the default position use the exact simulated mix, so numbers match run_scenarios.py
    adv_share = None if adv_pct == default_adv_pct else adv_pct / 100.0
    st.markdown("---")
    st.info(
        f"**Decision objective:** maximise Net Economic Value (NEV) while keeping brand incidents ≤ "
        f"{params.max_incidents_per_1000:.0f} per 1,000 posts, reviewer time ≤ {params.max_weekly_hours:.0f} h/week "
        f"and queue wait ≤ {params.max_queue_wait_hours:.0f} h."
    )
    st.caption("All data is simulated for an SPS Corps analytics project.")

# ------------------------------------------------------------------------------
# Simulation
# ------------------------------------------------------------------------------
res = pm.simulate_policy(drafts, tau, volume, adv_share, params)
sweep_df = tau_sweep(volume, adv_share)
rec = pm.recommend(sweep_df)
growth_rec = pm.recommend(tau_sweep(round(volume * 1.5, 4), adv_share))["recommended"]
growth_note = (f" Planning for 50% growth? τ = {growth_rec:.2f} is the best threshold that stays feasible at {volume * 1.5:g}x."
               if growth_rec is not None else f" No threshold stays feasible at {volume * 1.5:g}x, so growth needs more reviewer capacity.")

# ------------------------------------------------------------------------------
# Header & KPIs
# ------------------------------------------------------------------------------
st.title("🎯 AI-Drafted Social Content: Human-in-the-Loop Review Policy")
st.caption("Simulated decision-support tool · synthetic 3-year operating history for a fictional B2B developer-tools startup")


def card(col, label, value, ok=None, sub=""):
    cls = "" if ok is None else ("ok" if ok else "bad")
    col.markdown(
        f'<div class="metric-card"><div class="metric-label">{label}</div>'
        f'<div class="metric-val {cls}">{value}</div><div class="metric-sub">{sub}</div></div>',
        unsafe_allow_html=True,
    )


c = st.columns(6)
card(c[0], "Auto-approved", f"{res['auto_approved_pct']:.1f}%", sub=f"{res['routed_to_review_pct']:.1f}% to review")
card(c[1], "Reviewer hours / wk", f"{res['weekly_reviewer_hours']:.1f} h", res["meets_hours_cap"],
     f"{res['capacity_utilization_pct']:.0f}% of capacity")
card(c[2], "Queue wait", f"{res['queue_wait_hours']:.1f} h", res["meets_wait_cap"], f"limit {params.max_queue_wait_hours:.0f} h")
card(c[3], "Incidents / 1k posts", f"{res['incidents_per_1000']:.2f}", res["meets_incident_cap"],
     f"cap {params.max_incidents_per_1000:.0f}")
card(c[4], "3-yr NEV", f"${res['net_economic_value'] / 1e6:,.2f}M", sub="lead value − costs")
card(c[5], "Policy status", "Feasible" if res["feasible"] else "Breaks a limit", res["feasible"],
     f"τ={tau:.2f} · {volume}x · {adv_pct}% adv")

if rec["recommended"] is None:
    st.error(f"At {volume}x volume no threshold satisfies all three limits. The review team needs more capacity "
             "(or a higher-quality model mix) before scaling this far.")
elif np.isclose(tau, rec["recommended"]):
    st.success(f"τ = {tau:.2f} is the recommended threshold for these settings." + growth_note)
else:
    best = sweep_df[np.isclose(sweep_df["threshold_tau"], rec["recommended"])].iloc[0]
    delta = best["net_economic_value"] - res["net_economic_value"]
    st.info(f"**Recommended for these settings: τ = {rec['recommended']:.2f}** "
            f"(NEV {'+' if delta >= 0 else '−'}${abs(delta) / 1000:,.0f}k vs. your selection). "
            f"Feasible thresholds: {', '.join(f'{t:.2f}' for t in rec['feasible_taus'])}. "
            "Rule: lowest feasible τ within 1% of the best feasible NEV." + growth_note)

tabs = st.tabs([
    "📈 Policy trade-off", "📦 Scaling & robustness", "🧠 Model tier",
    "⏱️ Operations history", "🎯 Prediction model", "💰 Financials", "📋 Assumptions",
])


def mark_selected(fig, x):
    fig.add_vline(x=x, line_dash="dot", line_color=AMBER, annotation_text=f"selected τ={x:.2f}")


# --- Tab 1: policy trade-off ---------------------------------------------------
with tabs[0]:
    st.subheader("How the threshold trades reviewer time against brand risk")
    st.caption(f"Live sweep at {volume}x volume and {adv_pct}% advanced-model share.")
    l, r = st.columns(2)
    with l:
        fig = go.Figure()
        fig.add_trace(go.Scatter(x=sweep_df["threshold_tau"], y=sweep_df["weekly_reviewer_hours"], name="Reviewer h/week",
                                 mode="lines+markers", line=dict(color=BLUE, width=3)))
        fig.add_trace(go.Scatter(x=sweep_df["threshold_tau"], y=sweep_df["incidents_per_1000"], name="Incidents / 1k posts",
                                 mode="lines+markers", yaxis="y2", line=dict(color=RED, width=3, dash="dash")))
        fig.add_hline(y=params.max_incidents_per_1000, yref="y2", line_dash="dot", line_color=RED,
                      annotation_text="incident cap", annotation_position="top left")
        fig.update_layout(title="Reviewer hours vs. incident rate", xaxis_title="Threshold τ",
                          yaxis=dict(title="Weekly reviewer hours"),
                          yaxis2=dict(title="Incidents per 1,000 posts", overlaying="y", side="right", showgrid=False),
                          hovermode="x unified", legend=dict(orientation="h", y=1.12))
        mark_selected(fig, tau)
        st.plotly_chart(fig, width="stretch")
    with r:
        status = np.where(sweep_df["feasible"], "Feasible", "Breaks a limit")
        fig = px.scatter(sweep_df.assign(status=status, nev_m=sweep_df["net_economic_value"] / 1e6),
                         x="threshold_tau", y="nev_m", color="status",
                         color_discrete_map={"Feasible": GREEN, "Breaks a limit": GRAY},
                         labels={"threshold_tau": "Threshold τ", "nev_m": "3-year NEV ($M)", "status": ""},
                         title="Net Economic Value by threshold")
        fig.add_trace(go.Scatter(x=sweep_df["threshold_tau"], y=sweep_df["net_economic_value"] / 1e6, mode="lines",
                                 line=dict(color=GREEN, width=2), showlegend=False, hoverinfo="skip"))
        fig.update_traces(marker=dict(size=11, line=dict(width=1, color="black")), selector=dict(mode="markers"))
        if rec["recommended"] is not None:
            rr = sweep_df[np.isclose(sweep_df["threshold_tau"], rec["recommended"])].iloc[0]
            fig.add_trace(go.Scatter(x=[rr["threshold_tau"]], y=[rr["net_economic_value"] / 1e6], mode="markers",
                                     name="Recommended", marker=dict(symbol="star", size=20, color=AMBER, line=dict(width=1, color="black"))))
        mark_selected(fig, tau)
        fig.update_layout(legend=dict(orientation="h", y=1.12))
        st.plotly_chart(fig, width="stretch")

    with st.expander("Full sweep table"):
        st.dataframe(sweep_df[["threshold_tau", "auto_approved_pct", "routed_to_review_pct", "weekly_reviewer_hours",
                               "queue_wait_hours", "incidents_per_1000", "net_economic_value", "feasible"]].round(2),
                     hide_index=True, width="stretch")

# --- Tab 2: scaling & robustness ----------------------------------------------
with tabs[1]:
    st.subheader("When does the review team become the bottleneck?")
    vol_df = pm.sweep(drafts, params, volumes=pm.DEFAULT_VOLUMES, tau=tau, adv_share=adv_share)
    l, r = st.columns(2)
    with l:
        fig = px.bar(vol_df.assign(label=[f"{v}x" for v in vol_df["volume_multiplier"]],
                                   ok=np.where(vol_df["feasible"], "Feasible", "Breaks a limit")),
                     x="label", y="capacity_utilization_pct", color="ok",
                     color_discrete_map={"Feasible": BLUE, "Breaks a limit": RED},
                     labels={"label": "Volume multiplier", "capacity_utilization_pct": "Reviewer capacity used (%)", "ok": ""},
                     title=f"Capacity used at τ = {tau:.2f}", hover_data={"queue_wait_hours": ":.1f"})
        fig.add_hline(y=100, line_dash="dash", line_color=RED, annotation_text="15 h/week limit")
        st.plotly_chart(fig, width="stretch")
    with r:
        grid = robustness_grid(adv_share)
        piv = grid.pivot(index="threshold_tau", columns="volume_multiplier", values="feasible").astype(int)
        fig = go.Figure(go.Heatmap(z=piv.values, x=[f"{v}x" for v in piv.columns], y=[f"{t:.2f}" for t in piv.index],
                                   colorscale=[[0, "#e5e7eb"], [1, GREEN]], showscale=False,
                                   hovertemplate="τ=%{y}, volume %{x}<extra></extra>"))
        stars = grid[grid["recommended"]]
        fig.add_trace(go.Scatter(x=[f"{v}x" for v in stars["volume_multiplier"]], y=[f"{t:.2f}" for t in stars["threshold_tau"]],
                                 mode="markers", name="Recommended",
                                 marker=dict(symbol="star", size=18, color=AMBER, line=dict(width=1, color="black"))))
        fig.update_layout(title="Feasible thresholds (green) by volume", xaxis_title="Volume multiplier",
                          yaxis_title="Threshold τ", legend=dict(orientation="h", y=1.12),
                          xaxis=dict(type="category"), yaxis=dict(type="category"))
        st.plotly_chart(fig, width="stretch")
    st.caption("Higher thresholds send more drafts to review, so they hit the queue-wait limit first as volume grows. "
               "Lower thresholds break the incident cap. The green band shows the policies that stay safe as the pipeline scales.")

# --- Tab 3: model tier ---------------------------------------------------------
with tabs[2]:
    st.subheader("Does a stronger drafting model pay for itself?")
    tier_df = pm.sweep(drafts, params, adv_shares=pm.DEFAULT_ADV_SHARES, tau=tau, volume=volume)
    l, r = st.columns(2)
    with l:
        fig = go.Figure()
        fig.add_trace(go.Scatter(x=tier_df["advanced_tier_share"] * 100, y=tier_df["net_economic_value"] / 1e6,
                                 name="NEV ($M)", mode="lines+markers", line=dict(color="#8b5cf6", width=3)))
        fig.add_trace(go.Bar(x=tier_df["advanced_tier_share"] * 100, y=tier_df["token_cost"], name="Token cost ($)",
                             yaxis="y2", marker_color=GRAY, opacity=0.4))
        fig.update_layout(title=f"NEV and token spend by model mix (τ = {tau:.2f})", xaxis_title="Advanced model share (%)",
                          yaxis=dict(title="3-year NEV ($M)"),
                          yaxis2=dict(title="3-year token cost ($)", overlaying="y", side="right", showgrid=False),
                          legend=dict(orientation="h", y=1.12))
        st.plotly_chart(fig, width="stretch")
    with r:
        st.dataframe(tier_df[["advanced_tier_share", "auto_approved_pct", "weekly_reviewer_hours", "incidents_per_1000",
                              "token_cost", "net_economic_value"]].round(2), hide_index=True, width="stretch")
        gain = tier_df["net_economic_value"].iloc[-1] - tier_df["net_economic_value"].iloc[0]
        extra = tier_df["token_cost"].iloc[-1] - tier_df["token_cost"].iloc[0]
        st.metric("100% vs 0% advanced model", f"+${gain / 1000:,.0f}k NEV", f"+${extra:,.0f} in tokens over 3 years",
                  delta_color="off")
        st.caption("Token spend is tiny next to lead value, so draft quality dominates the economics. "
                   "This depends on the simulated quality gap; it is worth testing with real drafts before committing.")

# --- Tab 4: operations history --------------------------------------------------
with tabs[3]:
    st.subheader("Simulated operating history at τ = 0.80 (what the data generator recorded)")
    l, r = st.columns(2)
    with l:
        st.markdown("#### Reviewer productivity")
        st.dataframe(reviewers[["reviewer_name", "total_reviews_handled", "avg_duration_minutes", "total_hours_spent",
                                "total_labor_expense"]], hide_index=True, width="stretch")
        fig = px.pie(values=[reviewers["approved_as_is"].sum(), reviewers["edited"].sum(), reviewers["rejected"].sum()],
                     names=["Approved as-is", "Edited", "Rejected"], hole=0.4, title="Human review outcomes",
                     color_discrete_sequence=[GREEN, BLUE, RED])
        st.plotly_chart(fig, width="stretch")
    with r:
        st.markdown("#### Ingestion-to-publication time")
        tp = throughput[throughput["total_cycle_time_hours"].between(0, 72)]
        fig = px.histogram(tp, x="total_cycle_time_hours", color="approval_route", nbins=36, barmode="overlay",
                           labels={"total_cycle_time_hours": "Cycle time (hours)", "approval_route": "Route"},
                           color_discrete_map={"auto_approved": GREEN, "human_approved": BLUE},
                           title="Cycle time by approval route")
        st.plotly_chart(fig, width="stretch")
        med = tp.groupby("approval_route")["total_cycle_time_hours"].median()
        st.caption("Median cycle time: " + " · ".join(f"{k.replace('_', ' ')} {v:.1f} h" for k, v in med.items()))

# --- Tab 5: prediction model ----------------------------------------------------
with tabs[4]:
    st.subheader("Predicting whether a draft will be accepted as-is (forward holdout: 2025)")
    st.write("Trained on 2023–2024 reviewed drafts using only information available before review, "
             "then tested on 2025. Useful for routing the most promising drafts to reviewers first.")
    if METRICS_PATH.exists():
        m_df = pd.DataFrame(json.loads(METRICS_PATH.read_text())).T
        st.dataframe(m_df.style.format("{:.3f}"), width="stretch")
    if CURVES_PATH.exists():
        st.image(str(CURVES_PATH), caption="ROC, precision-recall and calibration curves")
    else:
        st.info("Run `python predict_acceptance.py` to generate the evaluation charts.")

# --- Tab 6: financials ------------------------------------------------------------
with tabs[5]:
    st.subheader("3-year economics of the selected policy")
    items = [("Lead value", res["lead_revenue"]), ("Reviewer labor", -res["reviewer_labor_cost"]),
             ("Incident remediation", -res["incident_cost"]), ("LLM tokens", -res["token_cost"])]
    l, r = st.columns([3, 2])
    with l:
        fig = go.Figure(go.Waterfall(
            orientation="v", measure=["relative"] * len(items) + ["total"],
            x=[k for k, _ in items] + ["Net Economic Value"], y=[v for _, v in items] + [0],
            connector={"line": {"color": "rgb(100,100,100)"}},
            increasing={"marker": {"color": GREEN}}, decreasing={"marker": {"color": RED}}, totals={"marker": {"color": BLUE}},
        ))
        fig.update_layout(title="NEV waterfall ($)", showlegend=False)
        st.plotly_chart(fig, width="stretch")
    with r:
        st.dataframe(pd.DataFrame(items + [("Net Economic Value", res["net_economic_value"])],
                                  columns=["Component", "Amount ($)"]).style.format({"Amount ($)": "{:,.0f}"}),
                     hide_index=True, width="stretch")
        st.caption(f"Memo (not added to NEV): reviewer time saved by auto-approval ≈ ${res['labor_avoided_memo']:,.0f}. "
                   "It's already reflected in the lower reviewer-labor line, so adding it again would double-count.")

# --- Tab 7: assumptions -------------------------------------------------------------
with tabs[6]:
    st.subheader("Method, assumptions and limits")
    st.markdown(
        """
- **Simulated data.** The organisation (DevScale), reviewers, drafts and outcomes are synthetic, produced by
  `generate_data.py` (seed 42). Results show how the decision logic behaves; they are not evidence about any real company.
- **Counterfactuals.** Each draft's hidden *true quality* (oracle table) lets the model ask "what if this draft had
  been auto-approved / reviewed / written by the other model?" without rerunning the generator.
- **Reviewer behaviour.** Quality ≥ 0.78 is approved, 0.58–0.78 is edited (+0.15 quality), below 0.58 is rejected.
  Review minutes per action are measured from the simulated review log.
- **Queue wait** is a congestion heuristic (≈1.2 h when lightly loaded, rising steeply past 90% utilisation), not a fitted queueing model.
- **Decision rule.** Keep thresholds that meet all three limits, then pick the lowest τ whose NEV is within 1% of the
  best: same economics, faster publishing, fewer reviewer hours.
"""
    )
    p = pd.DataFrame([(k, v) for k, v in asdict(params).items()], columns=["Parameter", "Value"])
    p["Value"] = p["Value"].map(lambda x: f"{x:,.4f}" if isinstance(x, float) else x)
    st.dataframe(p, hide_index=True, width="stretch")
