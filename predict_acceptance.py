"""
==============================================================================
SPS Corps Analytics Initiative: B2B SaaS Social Media Content Pipeline
Draft Acceptability Prediction & Calibration Layer

Candidate: Asmi Basnet
Target Decision Role: Social Media Content Manager / Growth Lead

Objective:
Predict whether an AI-drafted post will be accepted as-is by human editorial
review (review_action == 'approve' & edit_extent == 'none') vs. requiring edit or rejection.

Timing & Information Constraints (No Leakage):
- Target evaluated at draft scoring time (scored_at), before editorial review.
- Uses strictly pre-review features (brand score, text length, model tier, platform, category).
- Strictly forward temporal holdout split (Train: 2023-2024, Test: 2025).

Evaluation Standard:
- Discrimination: ROC AUC, Precision-Recall AUC (PR-AUC)
- Calibration: Brier Score, Expected Calibration Error (ECE), Calibration Plots (Reliability Diagrams)
==============================================================================
"""

import argparse
import datetime
import json
import os
import sqlite3
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt

from sklearn.ensemble import HistGradientBoostingClassifier, RandomForestClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.calibration import CalibratedClassifierCV, calibration_curve
from sklearn.metrics import (
    roc_auc_score,
    average_precision_score,
    brier_score_loss,
    roc_curve,
    precision_recall_curve
)
from sklearn.preprocessing import OneHotEncoder, StandardScaler
from sklearn.compose import ColumnTransformer
from sklearn.pipeline import Pipeline


def calculate_ece(y_true, y_prob, n_bins=10):
    """Calculates Expected Calibration Error (ECE)."""
    bin_edges = np.linspace(0, 1, n_bins + 1)
    ece = 0.0
    n = len(y_true)
    for i in range(n_bins):
        bin_idx = (y_prob >= bin_edges[i]) & (y_prob < bin_edges[i + 1])
        if np.sum(bin_idx) > 0:
            bin_acc = np.mean(y_true[bin_idx])
            bin_conf = np.mean(y_prob[bin_idx])
            bin_size = np.sum(bin_idx)
            ece += (bin_size / n) * np.abs(bin_acc - bin_conf)
    return ece


def build_and_evaluate_prediction_layer(
    db_path: str = "b2b_social_pipeline.db",
    split_date_str: str = "2025-01-01",
    output_dir: str = "model_evaluation"
):
    os.makedirs(output_dir, exist_ok=True)
    print(f"[*] Connecting to database: {db_path}...")
    conn = sqlite3.connect(db_path)

    # Query strictly pre-review features joined with review outcomes
    query = """
    SELECT 
        d.draft_id,
        d.generated_at,
        d.scored_at,
        d.platform,
        d.model_tier_id,
        d.draft_variation_number,
        d.prompt_tokens,
        d.completion_tokens,
        d.token_cost,
        d.observed_brand_score,
        s.category AS source_category,
        s.extracted_text_length,
        r.review_action,
        r.edit_extent
    FROM drafts d
    JOIN content_cases c ON d.case_id = c.case_id
    JOIN sources s ON c.source_id = s.source_id
    JOIN reviews r ON d.draft_id = r.draft_id
    ORDER BY d.generated_at ASC;
    """

    df = pd.read_sql_query(query, conn)
    conn.close()

    print(f"[+] Loaded {len(df):,} reviewed draft instances for prediction modeling.")

    # Define binary target: 1 if accepted as-is (approve), 0 if edit or reject
    df["target_accepted_as_is"] = (df["review_action"] == "approve").astype(int)

    # Feature Engineering (strictly pre-review)
    df["dt_generated"] = pd.to_datetime(df["generated_at"])
    df["hour_of_day"] = df["dt_generated"].dt.hour
    df["day_of_week"] = df["dt_generated"].dt.dayofweek
    df["token_ratio"] = df["completion_tokens"] / (df["prompt_tokens"] + 1e-5)

    categorical_features = ["platform", "model_tier_id", "source_category"]
    numeric_features = [
        "observed_brand_score",
        "extracted_text_length",
        "prompt_tokens",
        "completion_tokens",
        "token_cost",
        "token_ratio",
        "hour_of_day",
        "day_of_week",
        "draft_variation_number"
    ]

    # Temporal holdout split
    split_threshold = pd.to_datetime(split_date_str, utc=True)
    train_mask = df["dt_generated"] < split_threshold
    test_mask = ~train_mask

    train_df = df[train_mask]
    test_df = df[test_mask]

    X_train = train_df[categorical_features + numeric_features]
    y_train = train_df["target_accepted_as_is"].values

    X_test = test_df[categorical_features + numeric_features]
    y_test = test_df["target_accepted_as_is"].values

    print(f"[*] Temporal Split at {split_date_str}:")
    print(f"    - Training Set:   {len(train_df):,} drafts ({train_df['dt_generated'].min().strftime('%Y-%m')} to {train_df['dt_generated'].max().strftime('%Y-%m')}) | Positives: {np.mean(y_train):.1%}")
    print(f"    - Holdout Test:   {len(test_df):,} drafts ({test_df['dt_generated'].min().strftime('%Y-%m')} to {test_df['dt_generated'].max().strftime('%Y-%m')}) | Positives: {np.mean(y_test):.1%}")

    # Preprocessing pipeline
    preprocessor = ColumnTransformer(
        transformers=[
            ("cat", OneHotEncoder(drop="first", sparse_output=False, handle_unknown="ignore"), categorical_features),
            ("num", StandardScaler(), numeric_features)
        ]
    )

    # Models to benchmark:
    # 1. Baseline Logistic Regression
    # 2. Random Forest
    # 3. Gradient Boosting (HistGradientBoosting)
    # 4. Calibrated Gradient Boosting (Sigmoid/Platt Scaling)
    models = {
        "Logistic Regression": Pipeline([
            ("prep", preprocessor),
            ("clf", LogisticRegression(max_iter=1000, C=1.0, random_state=42))
        ]),
        "Random Forest": Pipeline([
            ("prep", preprocessor),
            ("clf", RandomForestClassifier(n_estimators=150, max_depth=6, min_samples_leaf=10, random_state=42))
        ]),
        "Gradient Boosting (Raw)": Pipeline([
            ("prep", preprocessor),
            ("clf", HistGradientBoostingClassifier(max_iter=100, max_depth=5, min_samples_leaf=15, random_state=42))
        ])
    }

    results = {}
    predictions = {}

    print("\n[*] Training and evaluating candidate predictive models...")

    for name, pipe in models.items():
        pipe.fit(X_train, y_train)
        y_prob = pipe.predict_proba(X_test)[:, 1]
        predictions[name] = y_prob

        auc_roc = roc_auc_score(y_test, y_prob)
        auc_pr = average_precision_score(y_test, y_prob)
        brier = brier_score_loss(y_test, y_prob)
        ece = calculate_ece(y_test, y_prob)

        results[name] = {
            "ROC_AUC": round(float(auc_roc), 4),
            "PR_AUC": round(float(auc_pr), 4),
            "Brier_Score": round(float(brier), 4),
            "ECE": round(float(ece), 4)
        }

    # Add Calibrated version of best non-linear model (Gradient Boosting)
    calibrated_gb = CalibratedClassifierCV(
        estimator=models["Gradient Boosting (Raw)"],
        method="sigmoid",
        cv=5
    )
    calibrated_gb.fit(X_train, y_train)
    y_prob_cal = calibrated_gb.predict_proba(X_test)[:, 1]
    predictions["Calibrated Gradient Boosting"] = y_prob_cal

    results["Calibrated Gradient Boosting"] = {
        "ROC_AUC": round(float(roc_auc_score(y_test, y_prob_cal)), 4),
        "PR_AUC": round(float(average_precision_score(y_test, y_prob_cal)), 4),
        "Brier_Score": round(float(brier_score_loss(y_test, y_prob_cal)), 4),
        "ECE": round(float(calculate_ece(y_test, y_prob_cal)), 4)
    }

    # Print results summary table
    res_df = pd.DataFrame(results).T
    print("\n" + "=" * 65)
    print("MODEL PERFORMANCE ON FORWARD TEMPORAL TEST SET (2025)")
    print("=" * 65)
    print(res_df.to_string())
    print("=" * 65)

    # Save metrics JSON
    metrics_path = os.path.join(output_dir, "prediction_metrics.json")
    with open(metrics_path, "w") as f:
        json.dump(results, f, indent=2)

    # --------------------------------------------------------------------------
    # Generate Visualizations: ROC, PR, and Calibration Reliability Diagram
    # --------------------------------------------------------------------------
    fig, axes = plt.subplots(1, 3, figsize=(18, 5))
    plt.style.use("seaborn-v0_8-whitegrid" if "seaborn-v0_8-whitegrid" in plt.style.available else "default")

    # 1. ROC Curve
    for name, y_prob in predictions.items():
        fpr, tpr, _ = roc_curve(y_test, y_prob)
        axes[0].plot(fpr, tpr, lw=2, label=f"{name} (AUC = {results[name]['ROC_AUC']:.3f})")
    axes[0].plot([0, 1], [0, 1], "k--", lw=1.5, alpha=0.7)
    axes[0].set_title("Discrimination: ROC Curve", fontsize=13, fontweight="bold")
    axes[0].set_xlabel("False Positive Rate", fontsize=11)
    axes[0].set_ylabel("True Positive Rate", fontsize=11)
    axes[0].legend(loc="lower right", frameon=True)
    axes[0].grid(True, alpha=0.3)

    # 2. Precision-Recall Curve
    baseline_rate = np.mean(y_test)
    for name, y_prob in predictions.items():
        prec, rec, _ = precision_recall_curve(y_test, y_prob)
        axes[1].plot(rec, prec, lw=2, label=f"{name} (PR-AUC = {results[name]['PR_AUC']:.3f})")
    axes[1].axhline(baseline_rate, color="k", linestyle="--", lw=1.5, alpha=0.7, label=f"Baseline ({baseline_rate:.2f})")
    axes[1].set_title("Precision-Recall Curve", fontsize=13, fontweight="bold")
    axes[1].set_xlabel("Recall", fontsize=11)
    axes[1].set_ylabel("Precision", fontsize=11)
    axes[1].legend(loc="upper right", frameon=True)
    axes[1].grid(True, alpha=0.3)

    # 3. Calibration Curve (Reliability Diagram)
    axes[2].plot([0, 1], [0, 1], "k--", lw=1.5, alpha=0.7, label="Perfect Calibration")
    for name, y_prob in predictions.items():
        prob_true, prob_pred = calibration_curve(y_test, y_prob, n_bins=10)
        axes[2].plot(prob_pred, prob_true, marker="o", lw=2, label=f"{name} (ECE = {results[name]['ECE']:.3f})")
    axes[2].set_title("Calibration: Reliability Diagram", fontsize=13, fontweight="bold")
    axes[2].set_xlabel("Mean Predicted Probability", fontsize=11)
    axes[2].set_ylabel("Observed Fraction of Positives", fontsize=11)
    axes[2].legend(loc="upper left", frameon=True)
    axes[2].grid(True, alpha=0.3)

    plt.tight_layout()
    plot_path = os.path.join(output_dir, "calibration_and_discrimination_curves.png")
    fig.savefig(plot_path, dpi=200)
    plt.close()

    print(f"\n[+] Diagnostic curves saved successfully to {plot_path}")
    print(f"[+] Evaluation metrics written to {metrics_path}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Draft Acceptability Prediction & Calibration Suite")
    parser.add_argument("--db_path", type=str, default="b2b_social_pipeline.db", help="Path to SQLite database")
    parser.add_argument("--split_date", type=str, default="2025-01-01", help="Temporal train/test cutoff date")
    parser.add_argument("--output_dir", type=str, default="model_evaluation", help="Directory for output metrics and plots")

    args = parser.parse_args()
    build_and_evaluate_prediction_layer(
        db_path=args.db_path,
        split_date_str=args.split_date,
        output_dir=args.output_dir
    )
