"""
Review queue (dashboard page)

Does the order in which a reviewer works through routed drafts matter?
Replays each 2025 week's queue in arrival order, ranked by the acceptance
model, and with perfect foresight. Uses queue_prioritizer.py. Simulated data.
"""

from pathlib import Path

import plotly.graph_objects as go
import streamlit as st

import queue_prioritizer as qp
import ui

ROOT = Path(__file__).resolve().parents[1]
DB_PATH = ROOT / "b2b_social_pipeline.db"
LABELS = {"FIFO": "Arrival order", "Ranked": "Ranked by the model", "Oracle": "Perfect foresight"}
COLORS = {"FIFO": "#9AA3AE", "Ranked": ui.INK, "Oracle": "#FFFFFF"}

ui.style()

if not DB_PATH.exists():
    from tools.pack_database import ensure_database

    with st.spinner("Preparing the simulated database..."):
        ensure_database(DB_PATH)


@st.cache_data(show_spinner="Training the model and replaying 2025...")
def load():
    scored = qp.train_and_score(qp.load_reviewed(str(DB_PATH)))
    weekly = qp.replay(scored)
    return scored, weekly, qp.summarize(weekly)


scored, weekly, summary = load()
fifo, ranked, oracle = (summary.loc[o, "avg_wait_publishable_min"] for o in qp.ORDERS)
cut = summary.loc["Ranked", "wait_reduction_vs_fifo_pct"]
share = 100 * (fifo - ranked) / (fifo - oracle)

st.title("Does the order of review matter?")
st.markdown("<p class='dek'>Reviewers clear drafts one at a time. Seeing the likely approvals first gets publishable posts "
            "out sooner. This replays every week of 2025 with a model trained only on 2023–2024. The data is simulated.</p>",
            unsafe_allow_html=True)
st.markdown(
    f"<p class='verdict'>Working in arrival order, a publishable draft waits <b>{fifo:.0f} reviewer-minutes</b> on average. "
    f"Ranking the queue by the model's prediction cuts that to <b>{ranked:.0f}</b>, about {cut:.0f}% sooner. Perfect "
    f"foresight would reach {oracle:.0f}, so the model captures {share:.0f}% of what's possible.</p>",
    unsafe_allow_html=True,
)

left, right = st.columns(2, gap="large")
with left:
    fig = go.Figure(go.Bar(
        x=[summary.loc[o, "avg_wait_publishable_min"] for o in qp.ORDERS], y=[LABELS[o] for o in qp.ORDERS], orientation="h",
        marker=dict(color=[COLORS[o] for o in qp.ORDERS], line=dict(color=ui.INK, width=1.2)),
        text=[f"{summary.loc[o, 'avg_wait_publishable_min']:.0f} min" for o in qp.ORDERS], textposition="outside",
        cliponaxis=False,
    ))
    fig.update_layout(title="Average wait for a publishable draft", xaxis_title="Reviewer-minutes",
                      xaxis=dict(range=[0, fifo * 1.2]), yaxis=dict(autorange="reversed"), showlegend=False)
    st.plotly_chart(fig, width="stretch")
with right:
    fig = go.Figure()
    for o in qp.ORDERS:
        fig.add_trace(go.Box(y=weekly.loc[weekly["order"] == o, "publishable_in_first_hour"], name=LABELS[o],
                             marker_color=ui.INK if o != "FIFO" else "#9AA3AE", line=dict(width=1.2),
                             fillcolor="#FFFFFF" if o != "Ranked" else ui.BLUE_TINT, boxpoints=False))
    fig.update_layout(title="Publishable drafts cleared in the first hour, per week", yaxis_title="Drafts", showlegend=False)
    st.plotly_chart(fig, width="stretch")

st.subheader("Look at one week")
weeks = sorted(scored["week"].dt.date.unique())
c1, c2 = st.columns([3, 2])
week = c1.select_slider("Week starting", options=weeks, value=weeks[len(weeks) // 2],
                        format_func=lambda d: f"{d:%b} {d.day}, {d.year}")
order = c2.radio("Order", qp.ORDERS, index=1, horizontal=True, format_func=LABELS.get)
q = qp.order_queue(scored[scored["week"].dt.date == week], order)
st.dataframe(
    q[["position", "draft_id", "platform", "model_tier_id", "observed_brand_score", "p_accept", "review_action",
       "duration_minutes", "cleared_after_min"]].round(3).rename(columns={
        "position": "Order", "draft_id": "Draft", "platform": "Platform", "model_tier_id": "Model",
        "observed_brand_score": "Brand score", "review_action": "Reviewer decision", "duration_minutes": "Minutes",
        "cleared_after_min": "Cleared after (min)"}),
    hide_index=True, width="stretch",
    column_config={"p_accept": st.column_config.ProgressColumn("Chance of approval", min_value=0.0, max_value=1.0, format="%.2f")},
)
st.markdown("<p class='note'>This assumes the week's drafts are all waiting when the reviewer starts, which simplifies a "
            "real queue. Minutes per draft are the simulated actuals.</p>", unsafe_allow_html=True)
