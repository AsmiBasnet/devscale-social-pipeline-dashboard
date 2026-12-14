"""
Review policy: the main decision page.

Which AI-drafted posts can publish without a human reviewer? The reader sets a
threshold, a volume and a model mix; the page states the consequences in one
sentence, checks them against the three limits, and suggests a threshold.
Simulated data; numbers come from policy_model.py.
"""

import json
import sqlite3
from dataclasses import asdict
from pathlib import Path

import numpy as np
import pandas as pd
import plotly.graph_objects as go
import streamlit as st

import policy_model as pm
import ui

ROOT = Path(__file__).resolve().parents[1]
DB_PATH = ROOT / "b2b_social_pipeline.db"
METRICS_PATH = ROOT / "model_evaluation" / "prediction_metrics.json"
CURVES_PATH = ROOT / "model_evaluation" / "calibration_and_discrimination_curves.png"

ui.style()


# ------------------------------------------------------------------------------
# Data
# ------------------------------------------------------------------------------
def ensure_database() -> None:
    """Use the committed database chunks if present (data/db_chunks/), otherwise generate the data."""
    if DB_PATH.exists():
        return
    from tools.pack_database import ensure_database as _ensure

    with st.spinner("Preparing the simulated three-year database..."):
        _ensure(DB_PATH)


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
# Settings
# ------------------------------------------------------------------------------
with st.sidebar:
    st.subheader("Policy settings")
    tau = st.slider("Publish without review when the brand score is at least", 0.50, 0.95, 0.80, 0.05,
                    help="This is the threshold τ. Drafts scoring 0.50 up to τ go to a reviewer; below 0.50 they are discarded.")
    volume = st.select_slider("Draft volume, compared with today", options=pm.DEFAULT_VOLUMES, value=1.0,
                              format_func=lambda v: f"{v:g}×",
                              help="The review team's time stays fixed at 15 hours a week.")
    default_adv_pct = int(round(params.baseline_adv_share * 100 / 5) * 5)
    adv_pct = st.slider("Drafts written by the advanced model (%)", 0, 100, default_adv_pct, 5,
                        help=f"In the simulated data, advanced-model drafts are {params.adv_quality_uplift:.3f} higher in quality on average.")
    # At the default position use the exact simulated mix, so numbers match run_scenarios.py
    adv_share = None if adv_pct == default_adv_pct else adv_pct / 100.0
    st.divider()
    st.markdown(
        f"<div class='note'>Limits: at most {params.max_incidents_per_1000:.0f} brand incidents per 1,000 posts, "
        f"{params.max_weekly_hours:.0f} hours of review a week, and a {params.max_queue_wait_hours:.0f}-hour queue.<br><br>"
        "All data is simulated.</div>",
        unsafe_allow_html=True,
    )

# ------------------------------------------------------------------------------
# Simulation
# ------------------------------------------------------------------------------
res = pm.simulate_policy(drafts, tau, volume, adv_share, params)
sweep_df = tau_sweep(volume, adv_share)
rec = pm.recommend(sweep_df)
growth_rec = pm.recommend(tau_sweep(round(volume * 1.5, 4), adv_share))["recommended"]


def mark(text: str, ok: bool) -> str:
    return f"<b>{text}</b>" if ok else f"<b class='over'>{text}</b>"


# ------------------------------------------------------------------------------
# Verdict
# ------------------------------------------------------------------------------
st.title("Which AI drafts can skip review?")
st.markdown("<p class='dek'>DevScale's content desk drafts LinkedIn and X posts with an LLM and scores each one for brand "
            "safety. Choose a threshold on the left to see what it does. The company and its history are simulated.</p>",
            unsafe_allow_html=True)

volume_phrase = "" if volume == 1.0 else f" at {volume:g}× today's volume"
hours_txt = mark("{:.1f} hours a week".format(res["weekly_reviewer_hours"]), res["meets_hours_cap"])
wait_txt = mark("about {:.1f} hours".format(res["queue_wait_hours"]), res["meets_wait_cap"])
incident_txt = mark("{:.2f} incidents per 1,000 posts".format(res["incidents_per_1000"]), res["meets_incident_cap"])
st.markdown(
    f"<p class='verdict'>At a threshold of <b>{tau:.2f}</b>{volume_phrase}, <b>{res['auto_approved_pct']:.0f}%</b> of drafts "
    f"publish without review and {res['routed_to_review_pct']:.0f}% go to a reviewer. Reviewers need {hours_txt}, "
    f"drafts wait {wait_txt} in the queue, and {incident_txt} reach the feed. "
    f"Over three years that comes to <b>{ui.fmt_money(res['net_economic_value'])}</b> in net value.</p>",
    unsafe_allow_html=True,
)


def limit_row(name, value, limit, unit, ok):
    status = "within the limit" if ok else f"over by {value - limit:,.1f}"
    cls = "ok" if ok else "over"
    return (f"<tr><td>{name}</td><td class='num'>{value:,.2f} {unit}</td><td class='num'>{limit:,.0f} {unit}</td>"
            f"<td class='{cls}'>{status}</td></tr>")


st.markdown(
    "<table class='limits'><tr><th>Limit</th><th style='text-align:right'>This policy</th>"
    "<th style='text-align:right'>Allowed</th><th></th></tr>"
    + limit_row("Brand incidents", res["incidents_per_1000"], params.max_incidents_per_1000, "per 1,000", res["meets_incident_cap"])
    + limit_row("Reviewer time", res["weekly_reviewer_hours"], params.max_weekly_hours, "h a week", res["meets_hours_cap"])
    + limit_row("Queue wait", res["queue_wait_hours"], params.max_queue_wait_hours, "h", res["meets_wait_cap"])
    + "</table>",
    unsafe_allow_html=True,
)

if rec["recommended"] is None:
    suggestion = (f"No threshold meets all three limits at {volume:g}× volume. The team needs more review time, "
                  "or better drafts, before content grows this much.")
    css = "suggestion none"
else:
    r = rec["recommended"]
    lead = (f"{tau:.2f} is the suggested threshold for these settings." if np.isclose(tau, r)
            else f"Suggested threshold for these settings: <b>{r:.2f}</b>.")
    growth = (f" If volume grows by half, {growth_rec:.2f} is the best threshold that still meets every limit."
              if growth_rec is not None else " If volume grows by half, no threshold meets every limit.")
    suggestion = (lead + " It's the lowest threshold whose value is within 1% of the best option that meets every limit."
                  + growth)
    css = "suggestion"
st.markdown(f"<div class='{css}'>{suggestion}</div>", unsafe_allow_html=True)

tabs = st.tabs(["Trade-off", "Growth", "Model mix", "History", "Prediction", "Money", "Assumptions"])

# --- Trade-off --------------------------------------------------------------------
with tabs[0]:
    left, right = st.columns(2, gap="large")
    with left:
        fig = go.Figure()
        fig.add_trace(go.Scatter(x=sweep_df["threshold_tau"], y=sweep_df["weekly_reviewer_hours"],
                                 name="Reviewer hours a week", mode="lines+markers", line=dict(color=ui.INK, width=2)))
        fig.add_trace(go.Scatter(x=sweep_df["threshold_tau"], y=sweep_df["incidents_per_1000"],
                                 name="Incidents per 1,000 posts", mode="lines+markers", yaxis="y2",
                                 line=dict(color=ui.GRAPHITE, width=2, dash="dash"), marker=dict(symbol="square")))
        ui.limit_line(fig, params.max_incidents_per_1000, "incident limit", yref="y2")
        fig.update_layout(title="Raising the threshold buys safety with review time", xaxis_title="Threshold",
                          yaxis=dict(title="Reviewer hours a week"),
                          yaxis2=dict(title="Incidents per 1,000 posts", overlaying="y", side="right", showgrid=False,
                                      tickformat=".0f", rangemode="tozero"),
                          hovermode="x unified")
        ui.selected_line(fig, tau)
        st.plotly_chart(fig, width="stretch")
    with right:
        feas = sweep_df["feasible"].to_numpy()
        fig = go.Figure()
        fig.add_trace(go.Scatter(x=sweep_df["threshold_tau"], y=sweep_df["net_economic_value"] / 1e6, mode="lines",
                                 line=dict(color="#B9C0C9", width=1.5),
                                 showlegend=False, hoverinfo="skip"))
        fig.add_trace(go.Scatter(x=sweep_df["threshold_tau"][feas], y=sweep_df["net_economic_value"][feas] / 1e6,
                                 mode="markers", name="Meets every limit", marker=dict(color=ui.INK, size=9)))
        fig.add_trace(go.Scatter(x=sweep_df["threshold_tau"][~feas], y=sweep_df["net_economic_value"][~feas] / 1e6,
                                 mode="markers", name="Breaks a limit",
                                 marker=dict(color="#FFFFFF", size=9, line=dict(color=ui.RED, width=1.5))))
        if rec["recommended"] is not None:
            rr = sweep_df[np.isclose(sweep_df["threshold_tau"], rec["recommended"])].iloc[0]
            fig.add_annotation(x=rr["threshold_tau"], y=rr["net_economic_value"] / 1e6, text="suggested",
                               showarrow=True, arrowhead=0, arrowcolor=ui.INK, ax=0, ay=-34, font=dict(color=ui.INK))
        fig.update_layout(title="Three-year net value by threshold", xaxis_title="Threshold",
                          yaxis_title="Net value ($M)")
        ui.selected_line(fig, tau)
        st.plotly_chart(fig, width="stretch")

    with st.expander("All thresholds as a table"):
        table = sweep_df[["threshold_tau", "auto_approved_pct", "routed_to_review_pct", "weekly_reviewer_hours",
                          "queue_wait_hours", "incidents_per_1000", "net_economic_value", "feasible"]].rename(columns={
            "threshold_tau": "Threshold", "auto_approved_pct": "Published unreviewed (%)",
            "routed_to_review_pct": "Sent to review (%)", "weekly_reviewer_hours": "Review hours a week",
            "queue_wait_hours": "Queue wait (h)", "incidents_per_1000": "Incidents per 1,000",
            "net_economic_value": "Net value ($)", "feasible": "Meets every limit"})
        st.dataframe(table.round(2), hide_index=True, width="stretch")
        d1, d2 = st.columns(2)
        d1.download_button("Download these thresholds (CSV)", sweep_df.round(4).to_csv(index=False).encode("utf-8"),
                           file_name=f"thresholds_volume{volume:g}_advanced{adv_pct}.csv", mime="text/csv")
        d2.download_button("Download your current policy (JSON)",
                           json.dumps({k: (bool(v) if isinstance(v, (bool, np.bool_)) else float(v)) for k, v in res.items()},
                                      indent=2).encode("utf-8"),
                           file_name=f"policy_threshold{tau:.2f}.json", mime="application/json")

# --- Growth ------------------------------------------------------------------------
with tabs[1]:
    vol_df = pm.sweep(drafts, params, volumes=pm.DEFAULT_VOLUMES, tau=tau, adv_share=adv_share)
    left, right = st.columns(2, gap="large")
    with left:
        ok = vol_df["feasible"].to_numpy()
        fig = go.Figure(go.Bar(
            x=[f"{v:g}×" for v in vol_df["volume_multiplier"]], y=vol_df["capacity_utilization_pct"],
            marker=dict(color=np.where(ok, ui.INK, "#FFFFFF"), line=dict(color=np.where(ok, ui.INK, ui.RED), width=1.5)),
            customdata=vol_df["queue_wait_hours"], hovertemplate="%{x}: %{y:.0f}% of review time, %{customdata:.1f} h wait<extra></extra>",
        ))
        ui.limit_line(fig, 100, "all 15 review hours")
        fig.update_layout(title=f"Review time used at threshold {tau:.2f}", xaxis_title="Draft volume",
                          yaxis_title="Share of weekly review time (%)", showlegend=False)
        st.plotly_chart(fig, width="stretch")
    with right:
        grid = robustness_grid(adv_share)
        piv = grid.pivot(index="threshold_tau", columns="volume_multiplier", values="feasible").astype(int)
        xs, ys = [f"{v:g}×" for v in piv.columns], [f"{t:.2f}" for t in piv.index]
        fig = go.Figure(go.Heatmap(z=piv.values, x=xs, y=ys, colorscale=[[0, "#FFFFFF"], [1, ui.BLUE_TINT]],
                                   showscale=False, xgap=2, ygap=2,
                                   hovertemplate="threshold %{y} at %{x}<extra></extra>"))
        sugg = grid[grid["recommended"]]
        fig.add_trace(go.Scatter(x=[f"{v:g}×" for v in sugg["volume_multiplier"]], y=[f"{t:.2f}" for t in sugg["threshold_tau"]],
                                 mode="markers", name="Suggested", marker=dict(color=ui.INK, size=9)))
        fig.add_trace(go.Scatter(x=xs, y=[f"{tau:.2f}"] * len(xs), mode="lines", name="Your threshold",
                                 line=dict(color=ui.BLUE, width=2), hoverinfo="skip"))
        fig.update_layout(title="Thresholds that meet every limit (shaded)", xaxis_title="Draft volume",
                          yaxis_title="Threshold", xaxis=dict(type="category"), yaxis=dict(type="category"))
        st.plotly_chart(fig, width="stretch")
    st.markdown("<p class='note'>High thresholds send more drafts to review, so they run out of review time first as volume "
                "grows. Low thresholds break the incident limit. The blue line is your threshold.</p>", unsafe_allow_html=True)

# --- Model mix -----------------------------------------------------------------------
with tabs[2]:
    tier_df = pm.sweep(drafts, params, adv_shares=pm.DEFAULT_ADV_SHARES, tau=tau, volume=volume)
    gain = tier_df["net_economic_value"].iloc[-1] - tier_df["net_economic_value"].iloc[0]
    extra = tier_df["token_cost"].iloc[-1] - tier_df["token_cost"].iloc[0]
    left, right = st.columns([3, 2], gap="large")
    with left:
        fig = go.Figure()
        fig.add_trace(go.Bar(x=tier_df["advanced_tier_share"] * 100, y=tier_df["token_cost"], name="Token spend ($)",
                             yaxis="y2", marker_color="#E4E7EB", width=12))
        fig.add_trace(go.Scatter(x=tier_df["advanced_tier_share"] * 100, y=tier_df["net_economic_value"] / 1e6,
                                 name="Net value ($M)", mode="lines+markers", line=dict(color=ui.INK, width=2)))
        fig.update_layout(title="Better drafts are worth far more than they cost", xaxis_title="Drafts by the advanced model (%)",
                          yaxis=dict(title="Net value ($M)"),
                          yaxis2=dict(title="Token spend over 3 years ($)", overlaying="y", side="right", showgrid=False))
        st.plotly_chart(fig, width="stretch")
    with right:
        st.markdown(f"<p class='verdict' style='font-size:1.1rem'>Moving every draft to the advanced model adds about "
                    f"<b>{ui.fmt_money(gain)}</b> in net value over three years, for <b>${extra:,.0f}</b> more in tokens.</p>"
                    "<p class='note'>The gain comes from higher-quality drafts: more of them clear the threshold and fewer "
                    "need editing. It rests on the simulated quality gap, so it's worth a small real-world test first.</p>",
                    unsafe_allow_html=True)
        st.dataframe(tier_df[["advanced_tier_share", "auto_approved_pct", "weekly_reviewer_hours", "incidents_per_1000",
                              "token_cost", "net_economic_value"]].rename(columns={
            "advanced_tier_share": "Advanced share", "auto_approved_pct": "Published unreviewed (%)",
            "weekly_reviewer_hours": "Review hours a week", "incidents_per_1000": "Incidents per 1,000",
            "token_cost": "Token spend ($)", "net_economic_value": "Net value ($)"}).round(2),
            hide_index=True, width="stretch")

# --- History -------------------------------------------------------------------------
with tabs[3]:
    st.markdown("<p class='note'>What the simulator recorded over three years at a threshold of 0.80.</p>", unsafe_allow_html=True)
    left, right = st.columns(2, gap="large")
    with left:
        outcomes = pd.Series({"Approved as written": reviewers["approved_as_is"].sum(),
                              "Edited, then published": reviewers["edited"].sum(),
                              "Rejected": reviewers["rejected"].sum()})
        fig = go.Figure(go.Bar(x=outcomes.values, y=outcomes.index, orientation="h", marker_color=ui.INK,
                               text=[f"{v:,}" for v in outcomes.values], textposition="outside", cliponaxis=False))
        fig.update_layout(title="What reviewers did with the drafts they saw", xaxis_title="Drafts",
                          xaxis=dict(range=[0, outcomes.max() * 1.18]), yaxis=dict(autorange="reversed"), showlegend=False)
        st.plotly_chart(fig, width="stretch")
        st.dataframe(reviewers[["reviewer_name", "total_reviews_handled", "avg_duration_minutes", "total_hours_spent",
                                "total_labor_expense"]].rename(columns={
            "reviewer_name": "Reviewer", "total_reviews_handled": "Reviews", "avg_duration_minutes": "Minutes each",
            "total_hours_spent": "Hours", "total_labor_expense": "Cost ($)"}), hide_index=True, width="stretch")
    with right:
        tp = throughput[throughput["total_cycle_time_hours"].between(0, 72)]
        fig = go.Figure()
        for route, color, label in [("auto_approved", ui.BLUE, "Published unreviewed"), ("human_approved", ui.INK, "Reviewed first")]:
            fig.add_trace(go.Histogram(x=tp.loc[tp["approval_route"] == route, "total_cycle_time_hours"],
                                       xbins=dict(start=0, end=12, size=0.5), name=label, marker_color=color, opacity=0.75))
        fig.update_layout(barmode="overlay", title="Hours from article to published post",
                          xaxis_title="Hours", yaxis_title="Posts", xaxis=dict(range=[0, 12]))
        st.plotly_chart(fig, width="stretch")
        med = tp.groupby("approval_route")["total_cycle_time_hours"].median()
        st.markdown(f"<p class='note'>Median: {med.get('auto_approved', float('nan')):.1f} hours when published unreviewed, "
                    f"{med.get('human_approved', float('nan')):.1f} hours when reviewed first.</p>", unsafe_allow_html=True)

# --- Prediction ----------------------------------------------------------------------
with tabs[4]:
    st.markdown("<p class='note' style='font-size:1rem;color:inherit'>A model trained on 2023–2024 predicts whether a "
                "reviewer will approve a draft as written, using only what's known before review. It was tested on 2025. "
                "The Review queue page uses it to decide which drafts reviewers should see first.</p>", unsafe_allow_html=True)
    if METRICS_PATH.exists():
        m_df = pd.DataFrame(json.loads(METRICS_PATH.read_text())).T
        st.dataframe(m_df.style.format("{:.3f}"), width="stretch")
    if CURVES_PATH.exists():
        st.image(str(CURVES_PATH), caption="ROC, precision-recall and calibration curves on the 2025 holdout")
    else:
        st.markdown("<p class='note'>Run <code>python predict_acceptance.py</code> to create the evaluation charts.</p>",
                    unsafe_allow_html=True)

# --- Money ---------------------------------------------------------------------------
with tabs[5]:
    items = [("Value of leads", res["lead_revenue"]), ("Reviewer time", -res["reviewer_labor_cost"]),
             ("Fixing incidents", -res["incident_cost"]), ("LLM tokens", -res["token_cost"])]
    left, right = st.columns([3, 2], gap="large")
    with left:
        fig = go.Figure(go.Waterfall(
            orientation="v", measure=["relative"] * len(items) + ["total"],
            x=[k for k, _ in items] + ["Net value"], y=[v for _, v in items] + [0],
            connector={"line": {"color": ui.RULE}},
            increasing={"marker": {"color": ui.INK}}, decreasing={"marker": {"color": "#9AA3AE"}},
            totals={"marker": {"color": ui.BLUE}},
        ))
        fig.update_layout(title=f"Where the three-year value comes from at threshold {tau:.2f}", yaxis_title="Dollars",
                          showlegend=False)
        st.plotly_chart(fig, width="stretch")
    with right:
        st.dataframe(pd.DataFrame(items + [("Net value", res["net_economic_value"])], columns=["Item", "Amount ($)"])
                     .style.format({"Amount ($)": "{:,.0f}"}), hide_index=True, width="stretch")
        st.markdown(f"<p class='note'>Review time saved by publishing drafts unreviewed is worth about "
                    f"${res['labor_avoided_memo']:,.0f}. It isn't added again: it already shows up as a smaller "
                    "reviewer-time cost.</p>", unsafe_allow_html=True)

# --- Assumptions -----------------------------------------------------------------------
with tabs[6]:
    st.markdown(
        """
**Simulated data.** DevScale, its reviewers, drafts and outcomes are synthetic, produced by `generate_data.py` with a fixed seed. The results show how the decision method behaves, not what any real company would see.

**What-if answers.** Each draft has a hidden true quality, so the model can ask what would have happened if it had been published unreviewed, reviewed, or written by the other model, without re-running the simulation.

**Reviewers.** Drafts with true quality of 0.78 or more are approved as written; 0.58 to 0.78 are edited, which improves them; below 0.58 are rejected. Minutes per review come from the simulated review log.

**Queue wait** comes from a simple congestion curve: about 1.2 hours when reviewers are lightly loaded, rising steeply past 90% of their time. It isn't a fitted queueing model.

**Suggested threshold.** Keep the thresholds that meet all three limits, then take the lowest one whose net value is within 1% of the best. That keeps the economics and publishes faster with less review.
"""
    )
    p = pd.DataFrame([(k.replace("_", " "), v) for k, v in asdict(params).items()], columns=["Parameter", "Value"])
    p["Value"] = p["Value"].map(lambda x: f"{x:,.4f}" if isinstance(x, float) else x)
    st.dataframe(p, hide_index=True, width="stretch")
