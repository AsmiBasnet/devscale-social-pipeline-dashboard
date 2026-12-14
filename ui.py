"""
Shared look for the dashboard: an editorial review desk.

White paper, dark ink, and two marks with fixed meanings:
- blue pencil  = the reader's current choice (slider value, chart guide, table row)
- correction red = a limit that is broken, and nothing else
"""

import plotly.graph_objects as go
import plotly.io as pio
import streamlit as st

INK = "#1B2433"
GRAPHITE = "#5E6672"
RULE = "#DADDE2"
TINT = "#F3F5F7"
BLUE = "#2F6690"
BLUE_TINT = "#DCE7F1"
RED = "#B3261E"
FONT = "IBM Plex Sans, system-ui, sans-serif"

pio.templates["desk"] = go.layout.Template(
    layout=dict(
        font=dict(family=FONT, size=13, color=INK),
        title=dict(font=dict(size=15, color=INK), x=0, xanchor="left", pad=dict(l=2)),
        paper_bgcolor="#FFFFFF",
        plot_bgcolor="#FFFFFF",
        colorway=[INK, GRAPHITE, BLUE, "#9AA3AE"],
        xaxis=dict(showgrid=False, linecolor=RULE, ticks="outside", tickcolor=RULE, zeroline=False,
                   title=dict(font=dict(size=12, color=GRAPHITE))),
        yaxis=dict(gridcolor="#ECEEF1", linecolor=RULE, zeroline=False, title=dict(font=dict(size=12, color=GRAPHITE))),
        legend=dict(orientation="h", x=0, xanchor="left", y=-0.2, yanchor="top", title=None, font=dict(size=12)),
        hoverlabel=dict(bgcolor="#FFFFFF", bordercolor=RULE, font=dict(family=FONT, color=INK)),
        margin=dict(l=8, r=8, t=56, b=8),
    )
)
pio.templates.default = "desk"

CSS = f"""
<style>
  html, body, [class*="st-"] {{ font-feature-settings: "tnum" 1, "lnum" 1; }}
  .block-container {{ max-width: 1180px; padding-top: 2.2rem; }}
  [data-testid="stMarkdownContainer"] p.verdict {{ font-size: 1.32rem; line-height: 1.55; max-width: 46rem; color: {INK}; margin: 0.4rem 0 1.4rem; }}
  .verdict b {{ font-weight: 600; }}
  .verdict .over, .limits .over {{ color: {RED}; text-decoration: underline; text-decoration-thickness: 2px;
                                   text-underline-offset: 3px; }}
  [data-testid="stMarkdownContainer"] p.dek {{ color: {GRAPHITE}; font-size: 1rem; margin-top: -0.4rem; max-width: 46rem; }}
  [data-testid="stMarkdownContainer"] table.limits th, [data-testid="stMarkdownContainer"] table.limits td {{
      border-left: none; border-right: none; border-top: none; background: transparent; }}
  table.limits {{ border: none; border-collapse: collapse; width: 100%; max-width: 40rem; font-size: 0.95rem; margin-bottom: 1.2rem; }}
  table.limits th {{ text-align: left; font-weight: 500; color: {GRAPHITE}; border-bottom: 1px solid {RULE};
                    padding: 0.35rem 0.8rem 0.35rem 0; }}
  table.limits td {{ border-bottom: 1px solid {RULE}; padding: 0.45rem 0.8rem 0.45rem 0; }}
  table.limits td.num {{ text-align: right; white-space: nowrap; }}
  table.limits td.ok {{ color: {GRAPHITE}; }}
  [data-testid="stMarkdownContainer"] table:not(.limits) th, [data-testid="stMarkdownContainer"] table:not(.limits) td {{
      border-left: none; border-right: none; border-top: none; border-bottom: 1px solid {RULE}; background: transparent; }}
  [data-testid="stMarkdownContainer"] table:not(.limits) {{ border: none; }}
  [data-testid="stMarkdownContainer"] table:not(.limits) td:first-child {{ white-space: nowrap; color: {GRAPHITE}; }}
  .suggestion {{ border-left: 3px solid {BLUE}; padding: 0.2rem 0 0.2rem 0.9rem; max-width: 46rem; margin: 0.2rem 0 1.6rem; }}
  .suggestion.none {{ border-left-color: {RED}; }}
  [data-testid="stMarkdownContainer"] .note, [data-testid="stMarkdownContainer"] p.note {{
      color: {GRAPHITE}; font-size: 0.9rem; max-width: 46rem; }}
</style>
"""


def style() -> None:
    st.markdown(CSS, unsafe_allow_html=True)


def selected_line(fig, x, text="your setting"):
    """Blue-pencil guide marking the reader's current threshold."""
    fig.add_vline(x=x, line_color=BLUE, line_width=1.5, annotation_text=text, annotation_font_color=BLUE,
                  annotation_position="top")


def limit_line(fig, y, text, yref="y"):
    fig.add_hline(y=y, yref=yref, line_color=RED, line_dash="dot", line_width=1.2, annotation_text=text,
                  annotation_font_color=RED, annotation_position="top left")


def fmt_money(v: float) -> str:
    return f"${v / 1e6:,.2f}M" if abs(v) >= 1e6 else f"${v / 1e3:,.0f}k"
