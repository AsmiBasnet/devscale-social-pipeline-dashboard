"""
Build and execute notebooks/walkthrough.ipynb.

    pip install nbformat nbclient ipykernel
    python notebooks/build_walkthrough.py

The notebook is generated from this script so its code stays reviewable in
plain Python, and it is executed so GitHub shows the outputs and charts.
"""

from pathlib import Path

import nbformat
from nbclient import NotebookClient

HERE = Path(__file__).resolve().parent
md = nbformat.v4.new_markdown_cell
code = nbformat.v4.new_code_cell

cells = [
    md("""# Walkthrough: when should AI-drafted posts skip human review?

> **All data here is simulated.** *DevScale* is a fictional B2B developer-tools startup. Its drafts, reviewers, posts and finances come from the seeded simulator in this repo. The notebook demonstrates the analysis method, not results from a real company.

A three-person marketing team uses an LLM to draft LinkedIn and X posts. Each draft gets an automatic **brand-safety score**. The team picks a threshold **τ**:

- score ≥ τ → publish automatically
- 0.50 ≤ score < τ → a human reviews it
- score < 0.50 → discard

**Goal:** maximise 3-year Net Economic Value (NEV) while keeping brand incidents ≤ 5 per 1,000 posts, reviewer time ≤ 15 h/week and queue wait ≤ 4 h.

This notebook walks through the evidence in six steps. Every number comes from the same code the dashboard uses."""),
    code("""%matplotlib inline
import sys
from pathlib import Path

ROOT = Path.cwd().parent if Path.cwd().name == "notebooks" else Path.cwd()
sys.path.insert(0, str(ROOT))

import sqlite3
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt

import policy_model as pm
import sensitivity_analysis as sa
import queue_prioritizer as qp
from tools.pack_database import ensure_database

%matplotlib inline

DB = ROOT / "b2b_social_pipeline.db"
print("Database:", ensure_database(DB))
pd.set_option("display.float_format", "{:,.2f}".format)
plt.rcParams.update({"figure.figsize": (9, 4.5), "figure.dpi": 90, "savefig.dpi": 90,
                     "axes.grid": True, "grid.alpha": 0.3})"""),

    md("## 1. The simulated operating history\nThree years of activity across 11 related tables."),
    code("""with sqlite3.connect(DB) as conn:
    tables = [r[0] for r in conn.execute("SELECT name FROM sqlite_master WHERE type='table' ORDER BY name")]
    counts = pd.Series({t: conn.execute(f'SELECT COUNT(*) FROM "{t}"').fetchone()[0] for t in tables}, name="rows")
counts.sort_values(ascending=False).to_frame().style.format("{:,}")"""),

    md("""## 2. How good is the brand scorer?
The simulator keeps each draft's hidden **true quality** in an oracle table (a real team would never see it). Comparing it with the observed score shows how noisy the automatic scorer is, and why some threshold is needed at all."""),
    code("""drafts = pm.load_drafts(DB)
params = pm.calibrate_params(DB)
err = drafts["observed_brand_score"] - drafts["true_latent_quality"]
print(f"{len(drafts):,} drafts | correlation(score, true quality) = "
      f"{drafts[['observed_brand_score', 'true_latent_quality']].corr().iloc[0, 1]:.2f} | scorer error SD = {err.std():.3f}")

fig, ax = plt.subplots()
sample = drafts.sample(3000, random_state=0)
ax.scatter(sample["true_latent_quality"], sample["observed_brand_score"], s=6, alpha=0.35)
ax.plot([0, 1], [0, 1], "k--", lw=1, label="perfect scorer")
for y, label in [(0.50, "reject floor"), (0.80, "τ = 0.80")]:
    ax.axhline(y, ls=":", lw=1.5, color="tab:red" if y == 0.5 else "tab:green", label=label)
ax.set(xlabel="True quality (hidden)", ylabel="Observed brand score", title="Observed score vs. true quality")
ax.legend();"""),

    md("""## 3. Sweeping the threshold
Each τ is evaluated with expected-value counterfactuals: for every draft we know what would happen if it were auto-published or reviewed."""),
    code("""sweep = pm.sweep(drafts, params, taus=[1.01] + pm.DEFAULT_TAUS)
sweep.insert(0, "policy", ["Review all"] + [f"τ={t:.2f}" for t in pm.DEFAULT_TAUS])
cols = ["policy", "auto_approved_pct", "weekly_reviewer_hours", "queue_wait_hours",
        "incidents_per_1000", "net_economic_value", "feasible"]
sweep[cols]"""),
    code("""s = sweep[sweep["threshold_tau"] <= 1]
fig, ax1 = plt.subplots()
ax1.plot(s["threshold_tau"], s["weekly_reviewer_hours"], "o-", color="tab:blue", label="Reviewer h/week")
ax1.set(xlabel="Threshold τ", ylabel="Reviewer hours / week")
ax2 = ax1.twinx()
ax2.plot(s["threshold_tau"], s["incidents_per_1000"], "s--", color="tab:red", label="Incidents / 1k")
ax2.axhline(5, color="tab:red", ls=":", lw=1)
ax2.set_ylabel("Incidents per 1,000 posts")
ax2.grid(False)
h1, l1 = ax1.get_legend_handles_labels()
h2, l2 = ax2.get_legend_handles_labels()
ax1.legend(h1 + h2, l1 + l2, loc="center right")
ax1.set_title("Lower τ saves review time but lets more bad posts through");"""),

    md("""## 4. The decision rule, and why τ = 0.80
1. Keep thresholds that meet all three limits.
2. Pick the lowest τ whose NEV is within 1% of the best feasible NEV.

The interesting part is **growth**: re-running the rule at 1.5× volume shows which thresholds still hold up."""),
    code("""rows = []
for v in [1.0, 1.5, 2.0]:
    sv = pm.sweep(drafts, params, taus=pm.DEFAULT_TAUS, volume=v)
    r = pm.recommend(sv)
    rows.append({"volume": f"{v}x", "feasible τ": ", ".join(f"{t:.2f}" for t in r["feasible_taus"]) or "none",
                 "recommended τ": r["recommended"]})
pd.DataFrame(rows)"""),
    md("""At today's volume many thresholds work, and NEV barely differs between them. At **1.5×**, only 0.75 and 0.80 remain, and 0.80 has the higher NEV. At 2× nothing works, so the team would need more reviewers. That's why **τ = 0.80** is the default: near-optimal now, and still safe after 50% growth."""),

    md("""## 5. What if the assumptions are wrong?
Economic assumptions (lead value, incident cost, reviewer pay) don't move the growth-ready threshold. **Scorer accuracy does.**"""),
    code("""noise = sa.scorer_noise_analysis(drafts, params)
noise.pivot(index="noise_factor", columns="volume_multiplier", values="recommended_tau").rename_axis(
    index="scorer error ×", columns="volume")"""),
    code("""base = noise[noise["volume_multiplier"] == 1.0]
fig, ax = plt.subplots()
ax.plot(base["noise_factor"], base["tau080_incidents_per_1000"], "o-", lw=2)
ax.axhline(5, color="tab:red", ls=":", label="incident cap")
ax.set(xlabel="Scorer error multiplier (1.0 = as simulated)", ylabel="Incidents / 1k at τ = 0.80",
       title="If the scorer is 50% noisier, τ = 0.80 breaks the incident cap")
ax.legend();"""),

    md("""## 6. Does review order matter?
Drafts that do go to review can be ordered by the acceptance model's predicted chance of approval. Replaying every 2025 week (model trained on 2023–24 only):"""),
    code("""scored = qp.train_and_score(qp.load_reviewed(str(DB)))
summary = qp.summarize(qp.replay(scored))
summary"""),
    code("""fifo, ranked, oracle = summary["avg_wait_publishable_min"]
print(f"Ranking cuts the wait for publishable drafts by {100 * (1 - ranked / fifo):.0f}% "
      f"and captures {100 * (fifo - ranked) / (fifo - oracle):.0f}% of the gain perfect foresight would give.")"""),

    md("""## Conclusions (simulated)
1. **Use τ = 0.80**: reviewer time drops 23% today, incidents stay at ~2.8 per 1,000, and the policy survives 50% growth.
2. **Plan reviewer capacity before ~1.5× volume**, because no threshold works at 2×.
3. **Validate the brand scorer on real drafts first.** It's the one assumption that can flip the decision.
4. **Rank the review queue by predicted acceptance**: about 15% faster turnaround for publishable posts at no extra cost.

More: [decision memo](../docs/decision_memo.md) · [full report](../docs/Final_Decision_Support_Report.md) · dashboard: `streamlit run app.py`"""),
]

nb = nbformat.v4.new_notebook(cells=cells, metadata={
    "kernelspec": {"name": "python3", "display_name": "Python 3", "language": "python"},
    "language_info": {"name": "python"},
})
NotebookClient(nb, timeout=300, kernel_name="python3", resources={"metadata": {"path": str(HERE)}}).execute()
out = HERE / "walkthrough.ipynb"
nbformat.write(nb, out)
print(f"[+] Wrote and executed {out}")
