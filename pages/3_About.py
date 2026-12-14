"""
About (dashboard page): what this project is, how it was built, and its timeline.
"""

from pathlib import Path

import streamlit as st

import ui

ROOT = Path(__file__).resolve().parents[1]

ui.style()

st.title("About this project")
st.markdown(
    "<p class='dek'>Everything here is simulated. DevScale is a fictional developer-tools startup; its drafts, reviewers, "
    "posts and money come from a seeded simulator. The project shows a way to make the decision, not results from a "
    "real company.</p>",
    unsafe_allow_html=True,
)

left, right = st.columns([3, 2], gap="large")
with left:
    st.markdown(
        """
#### The decision
A small marketing team uses an LLM to draft LinkedIn and X posts, and an automatic scorer rates each draft for brand safety. The question is which drafts can go out without an editor. The dashboard looks for the threshold that earns the most over three years while keeping incidents, review time and queue wait within limits.

#### The pages
- **Review policy** sets the threshold and shows what it costs and earns.
- **Sensitivity** asks whether the answer survives different assumptions.
- **Review queue** asks whether the order reviewers work in matters.

#### How it was built
1. A seeded simulator writes three years of activity into 11 related tables, including a hidden record of each draft's true quality.
2. 31 checks confirm the keys, dates and money all reconcile.
3. An acceptance model is trained on 2023–2024 and tested on 2025.
4. One policy model drives both this dashboard and the batch analysis.
5. The suggested threshold is the lowest one that meets every limit and comes within 1% of the best value.
"""
    )
with right:
    st.markdown(
        """
#### Timeline
| When | What happened |
|---|---|
| Oct 12, 2026 | Course brief and data specification |
| Oct 15, 2026 | Project proposal |
| Oct 25–26, 2026 | Simulator, schema and first dashboard; repository published |
| Dec 9, 2026 | Version 1.1: shared policy model, corrected net value, rebuilt dashboard, tests |
| Dec 2026 | Version 1.2: sensitivity analysis, queue ranking, database build, notebook |

#### Author
Asmi Basnet, M.S. Analytics, Saint Louis University (SPS Corps Analytics Initiative)

#### Built with
Python, SQLite, pandas, NumPy, scikit-learn, Streamlit, Plotly, pytest and GitHub Actions.
"""
    )
    st.link_button("Source code on GitHub", "https://github.com/AsmiBasnet/devscale-social-pipeline-dashboard")

with st.expander("Further reading in the repository"):
    for label, path in [("Full decision-support report", "docs/Final_Decision_Support_Report.md"),
                        ("One-page decision memo", "docs/decision_memo.md"),
                        ("Model card", "docs/model_card.md"),
                        ("Data dictionary", "docs/data_dictionary.md"),
                        ("Notebook walkthrough", "notebooks/walkthrough.ipynb")]:
        st.markdown(f"- {label}: `{path}`" + ("" if (ROOT / path).exists() else " (not found)"))
