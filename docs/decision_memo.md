# Decision Memo: Auto-Approval Policy for AI-Drafted Social Posts

**To:** Head of Marketing, DevScale  **From:** Asmi Basnet, SPS Corps Analytics  **Re:** Which AI drafts can skip human review

> One-page summary for a non-technical decision-maker. **All figures come from a simulated 3-year operating history**; they illustrate the decision method, not results from a real company.

## Recommendation

**Auto-publish AI drafts whose brand-safety score is 0.80 or higher. Send drafts scoring 0.50–0.80 to a reviewer, and discard anything below 0.50.**

## Why

| | Review everything | **Auto-approve at 0.80** |
|---|---|---|
| Posts published without review | 0% | **27%** |
| Reviewer time per week | 8.4 h | **6.4 h** (23% less) |
| Brand incidents per 1,000 posts | 1.0 | **2.8** (limit: 5) |
| 3-year net economic value | $2.11M | **$2.08M** (−1.5%) |
| Still works if volume grows 50%? | **No**, queue wait hits 7.3 h | **Yes**, 3.3 h wait |

- **Today**, reviewing everything is affordable, and every threshold from 0.75 to 0.95 stays within our limits.
- **The 0.80 threshold buys headroom.** If content volume grows 50%, full review breaks the 4-hour turnaround limit (timely posts go stale). The 0.80 policy keeps the team within all limits for about 1.5% of projected value.
- **Beyond 1.5× volume no threshold works** with the current team. That's the point to add reviewer capacity.

## What would change this recommendation

| If... | Then... |
|---|---|
| Our brand scorer turns out **less accurate** than assumed (errors 50% larger) | 0.80 lets through too many bad posts. Raise the threshold to **0.85–0.90** |
| Our scorer is **more accurate** than assumed | 0.80 stays best today; at 1.5× volume lower it to **0.75** to keep the queue under 4 hours |
| Lead value, incident cost or reviewer pay are **half or double** our estimates | No change. The growth-ready threshold (0.80 at 1.5× volume) is the same in every case tested |
| We switch fully to the **advanced drafting model** | More drafts clear 0.80, saving review time and adding value for ~$60 in extra tokens over three years |

## Next steps

1. **Measure the scorer on real drafts first.** Score accuracy is the one assumption that can flip the decision. Have reviewers grade a sample of ~300 real drafts and compare against the scorer.
2. **Pilot 0.80 for four weeks**, tracking incidents, reviewer hours and queue wait against the limits above.
3. **Run a small A/B test of the advanced model** to confirm the quality gain before switching.
4. **Revisit at 1.5× volume**: plan reviewer capacity before reaching that level.

---
*Details: [full report](Final_Decision_Support_Report.md) · [sensitivity analysis](../sensitivity_analysis.py) · interactive dashboard: `streamlit run app.py`*
