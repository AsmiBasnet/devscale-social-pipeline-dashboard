"""
==============================================================================
SPS Corps Analytics Initiative: B2B SaaS Social Media Content Pipeline
Interactive Decision-Support Dashboard (Streamlit)

Entry point: sets up the page, the shared look (ui.py) and navigation.
The main page lives in views/review_policy.py; the others in pages/.

All data shown is SIMULATED. Every what-if number comes from policy_model.py,
the same engine run_scenarios.py uses, so the dashboard matches the exports.
==============================================================================
"""

import streamlit as st

import ui

st.set_page_config(page_title="DevScale review policy", layout="wide", initial_sidebar_state="expanded")
ui.style()

navigation = st.navigation([
    st.Page("views/review_policy.py", title="Review policy", default=True),
    st.Page("pages/1_Sensitivity_Lab.py", title="Sensitivity"),
    st.Page("pages/2_Review_Queue.py", title="Review queue"),
    st.Page("pages/3_About.py", title="About"),
])
navigation.run()
