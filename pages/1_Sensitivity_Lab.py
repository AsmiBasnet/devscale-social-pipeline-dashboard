"""
Sensitivity (dashboard page)

What would have to be true for the suggested threshold to change? Adjust the
scorer's accuracy and the economic assumptions and watch the decision rule
respond. Uses policy_model.py and sensitivity_analysis.py unchanged. Simulated data.
"""

from dataclasses import replace
from pathlib import Path

import numpy as np
import plotly.graph_objects as go
import streamlit as st

import policy_model as pm
import sensitivity_analysis as sa
import ui

ROOT = Path(__file__).resolve().parents[1]
DB_PATH = ROOT / "b2b_social_pipeline.db"

ui.style()

if not DB_PATH.exists():
    from tools.pack_database import ensure_database

    with st.spinner("Preparing the simulated database..."):
        ensure_database(DB_PATH)


@st.cache_data(show_spinner=False)
def base_data():
    return pm.load_drafts(DB_PATH), pm.calibrate_params(DB_PATH)


@st.cache_data(show_spinner=False)
def run_case(noise, incident_mult, lead_mult, rate_mult, volume):
    drafts, params = base_data()
    p = replace(params,
                incident_cost=params.incident_cost * incident_mult,
                lead_value=params.lead_value * lead_mult,
                hourly_rate=params.hourly_rate * rate_mult)
    d = sa.with_scorer_noise(drafts, noise)
    sweep = pm.sweep(d, p, taus=pm.DEFAULT_TAUS, volume=volume)
    return sweep, pm.recommend(sweep)


with st.sidebar:
    st.subheader("Assumptions")
    noise = st.slider("Scorer error, compared with the simulation", 0.0, 2.0, 1.0, 0.25, format="%.2f×",
                      help="1× is the simulated scorer. 0× would be a perfect scorer; 2× doubles its mistakes.")
    incident_mult = st.slider("Cost of each incident", 0.5, 2.0, 1.0, 0.25, format="%.2f×")
    lead_mult = st.slider("Value of each lead", 0.5, 2.0, 1.0, 0.25, format="%.2f×")
    rate_mult = st.slider("Reviewer pay", 0.5, 2.0, 1.0, 0.25, format="%.2f×")
    volume = st.select_slider("Draft volume, compared with today", options=pm.DEFAULT_VOLUMES, value=1.0,
                              format_func=lambda v: f"{v:g}×")

sweep, rec = run_case(noise, incident_mult, lead_mult, rate_mult, volume)
_, rec_growth = run_case(noise, incident_mult, lead_mult, rate_mult, round(volume * 1.5, 4))
at80 = sweep[np.isclose(sweep["threshold_tau"], 0.80)].iloc[0]

st.title("What would change the answer?")
st.markdown("<p class='dek'>The suggested threshold of 0.80 rests on assumptions about the brand scorer and the money "
            "involved. Change them on the left. The data is simulated.</p>", unsafe_allow_html=True)


def fmt_tau(t):
    return "none" if t is None else f"{t:.2f}"


if at80["feasible"]:
    verdict = (f"Under these assumptions a threshold of 0.80 still meets every limit, with "
               f"<b>{at80['incidents_per_1000']:.2f} incidents per 1,000 posts</b>.")
else:
    broken = [n for n, ok in [("the incident limit", at80["meets_incident_cap"]), ("the review-time limit", at80["meets_hours_cap"]),
                              ("the queue limit", at80["meets_wait_cap"])] if not ok]
    verdict = (f"Under these assumptions a threshold of 0.80 <b class='over'>breaks {' and '.join(broken)}</b> "
               f"({at80['incidents_per_1000']:.2f} incidents per 1,000 posts).")
verdict += (f" The suggested threshold is <b>{fmt_tau(rec['recommended'])}</b> today and "
            f"<b>{fmt_tau(rec_growth['recommended'])}</b> if volume grows by half.")
st.markdown(f"<p class='verdict'>{verdict}</p>", unsafe_allow_html=True)

left, right = st.columns(2, gap="large")
with left:
    fig = go.Figure(go.Scatter(x=sweep["threshold_tau"], y=sweep["incidents_per_1000"], mode="lines+markers",
                               line=dict(color=ui.INK, width=2), name="Incidents per 1,000 posts"))
    ui.limit_line(fig, 5, "incident limit")
    ui.selected_line(fig, 0.80, "0.80")
    fig.update_layout(title="Incidents at each threshold", xaxis_title="Threshold",
                      yaxis_title="Incidents per 1,000 posts", showlegend=False)
    st.plotly_chart(fig, width="stretch")
with right:
    ok = sweep["feasible"].to_numpy()
    fig = go.Figure(go.Bar(x=[f"{t:.2f}" for t in sweep["threshold_tau"]], y=sweep["net_economic_value"] / 1e6,
                           marker=dict(color=np.where(ok, ui.INK, "#FFFFFF"), line=dict(color=np.where(ok, ui.INK, ui.RED), width=1.5))))
    fig.update_layout(title="Three-year net value (outlined in red: breaks a limit)", xaxis_title="Threshold",
                      yaxis_title="Net value ($M)", showlegend=False, xaxis=dict(type="category"))
    st.plotly_chart(fig, width="stretch")

with st.expander("What the full sensitivity run found"):
    st.markdown(
        "Halving or doubling lead value, incident cost or reviewer pay never changes the threshold that holds up "
        "at 1.5× volume. Scorer accuracy is the assumption that matters: if the scorer's errors are half again as "
        "large as simulated, 0.80 crosses the incident limit. Full tables are in `sensitivity_results/`, produced by "
        "`python sensitivity_analysis.py`."
    )
    img = ROOT / "sensitivity_results" / "sensitivity_summary.png"
    if img.exists():
        st.image(str(img))
