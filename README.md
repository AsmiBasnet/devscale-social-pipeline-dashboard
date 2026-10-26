# ⚖️ B2B SaaS Social Media Content Pipeline — Decision Support Dashboard

> **SPS Corps Analytics Initiative** | Domain: DevScale (B2B Developer Software Startup)

An interactive **Human-in-the-Loop Review Policy** decision-support dashboard built with Streamlit. Helps Social Media Content Managers optimize AI-generated content pipelines by balancing automation, reviewer capacity, brand safety, and Net Economic Value.

---

## 🎯 What This Does

DevScale uses LLMs to auto-generate social media drafts. This tool lets you interactively explore the trade-off question:

> *"Which AI-written posts should publish automatically, and which need a human reviewer?"*

---

## 📊 Dashboard Features

| Tab | Description |
|-----|-------------|
| **Policy Optimization** | Trade-off curves: reviewer labor vs. brand incident risk across threshold τ |
| **Throughput & Queue** | Ingestion-to-publication latency, reviewer productivity breakdown |
| **Model Calibration** | ROC curve, precision-recall, and calibration (reliability diagram) |
| **Financial Ledger** | Waterfall chart: revenue, labor savings, costs → Net Economic Value |

### 3 Interactive Policy Levers
- **τ (Auto-Approval Threshold)** — Brand score cutoff for skipping human review
- **Volume Multiplier** — Simulate scaling content production vs. fixed team capacity
- **Frontier Model Share** — Mix of advanced vs. standard LLM tier

---

## 🚀 Getting Started

### 1. Install dependencies
```bash
pip install streamlit pandas numpy plotly scikit-learn
```

### 2. Generate the database
```bash
python generate_data.py
```

### 3. (Optional) Run scenario analysis & model evaluation
```bash
python run_scenarios.py
python predict_acceptance.py
```

### 4. Launch the dashboard
```bash
streamlit run app.py
```

Opens at `http://localhost:8501`

---

## 📁 Project Structure

```
├── app.py                  # Main Streamlit dashboard
├── generate_data.py        # Synthetic database generator
├── run_scenarios.py        # Policy scenario sweep (Tab 1 charts)
├── predict_acceptance.py   # ML model evaluation (Tab 3 charts)
├── validate_database.py    # Database integrity checks
├── schema.sql              # Database schema
├── scenario_results/       # CSV outputs from scenario sweep
├── model_evaluation/       # Model metrics and calibration plots
└── data_exports/           # Additional data exports
```

> **Note:** The `.db` file is excluded from this repo (too large). Run `generate_data.py` to recreate it locally.

---

## 📐 Key Metrics Tracked

- **Auto-Approval Share (%)** — Fraction of drafts bypassing human review
- **Reviewer Hours/Week** — Editorial labor burden on the 3-person team
- **Queue Load** — Capacity utilization with bottleneck detection
- **Incident Rate** — Brand-damaging posts per 1,000 published
- **Net Economic Value ($)** — Bottom-line ROI of the entire pipeline

---

## 🏗️ Built With

- [Streamlit](https://streamlit.io/) — Dashboard framework
- [Plotly](https://plotly.com/python/) — Interactive charts
- [Pandas](https://pandas.pydata.org/) — Data manipulation
- [SQLite](https://www.sqlite.org/) — Embedded database
- [scikit-learn](https://scikit-learn.org/) — Model evaluation metrics
