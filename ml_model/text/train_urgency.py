"""F2-4 Step 1 — Urgency classifier (3-class: low/medium/high) on TF-IDF features.

TF-IDF sudah di-fit di F2-2 (models/tfidf_vectorizer.pkl) — TIDAK di-retrain.
Output: models/text_urgency_cls.pkl
"""
from __future__ import annotations

import sys
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (
    accuracy_score,
    classification_report,
    confusion_matrix,
    f1_score,
)

PROJECT_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(PROJECT_ROOT))

from ml_model.text.pipeline import transform_texts

SPLIT_DIR = PROJECT_ROOT / "data" / "processed" / "splits"
MODELS_DIR = PROJECT_ROOT / "models"
ERRORS_PATH = PROJECT_ROOT / "data" / "processed" / "text_errors.txt"
LABELS = ["low", "medium", "high"]


def _error_lines(texts, y_true, y_pred, proba, k: int = 5):
    """5 misclassified samples: true -> pred + confidence + snippet (100 chars)."""
    y_true = np.asarray(y_true)
    y_pred = np.asarray(y_pred)
    idx = np.where(y_true != y_pred)[0]
    lines = []
    for i in idx[:k]:
        snippet = " ".join(str(texts[i]).split())[:100]
        conf = float(np.max(proba[i]))
        lines.append(f"  true={y_true[i]} -> pred={y_pred[i]} (conf={conf:.2f}) | {snippet}")
    return lines


def main() -> None:
    MODELS_DIR.mkdir(parents=True, exist_ok=True)
    vec = joblib.load(MODELS_DIR / "tfidf_vectorizer.pkl")

    train_df = pd.read_csv(SPLIT_DIR / "text_train.csv")
    test_df = pd.read_csv(SPLIT_DIR / "text_test.csv")

    X_train = transform_texts(vec, train_df["text"].tolist())
    X_test = transform_texts(vec, test_df["text"].tolist())
    y_train = train_df["urgency_label"].values
    y_test = test_df["urgency_label"].values

    # Baseline: majority class.
    majority = pd.Series(y_train).mode()[0]
    base_pred = np.full(len(y_test), majority)
    base_acc = accuracy_score(y_test, base_pred)
    base_f1 = f1_score(y_test, base_pred, average="macro", zero_division=0)

    clf = LogisticRegression(max_iter=1000, solver="lbfgs", C=1.0)
    clf.fit(X_train, y_train)
    y_pred = clf.predict(X_test)
    proba = clf.predict_proba(X_test)

    acc = accuracy_score(y_test, y_pred)
    macro = f1_score(y_test, y_pred, average="macro", zero_division=0)
    per_class = f1_score(y_test, y_pred, average=None, labels=LABELS, zero_division=0)
    cm = confusion_matrix(y_test, y_pred, labels=LABELS)

    out_path = MODELS_DIR / "text_urgency_cls.pkl"
    joblib.dump(clf, out_path)

    print("=== URGENCY CLASSIFIER ===")
    print(f"TF-IDF features: {X_train.shape[1]} | train={X_train.shape[0]} test={X_test.shape[0]}")
    print(f"Baseline (majority='{majority}'): acc={base_acc:.2f}, macro-F1={base_f1:.2f}")
    print(f"Test: acc={acc:.2f}, macro-F1={macro:.2f}")
    print("Per-class F1: " + ", ".join(f"{l}={v:.2f}" for l, v in zip(LABELS, per_class)))
    print("Confusion matrix (rows=true, cols=pred; order low,medium,high):")
    print(cm)
    print("\nClassification report:")
    print(classification_report(y_test, y_pred, labels=LABELS, zero_division=0))
    print(f"Improvement: +{macro - base_f1:.2f} macro-F1")
    print(f"Saved: models/text_urgency_cls.pkl ({out_path.stat().st_size / 1024:.1f} KB)")

    print("\n--- Error analysis (5 misclassified) ---")
    errs = _error_lines(test_df["text"].tolist(), y_test, y_pred, proba)
    for e in errs:
        print(e)

    with open(ERRORS_PATH, "w", encoding="utf-8") as f:
        f.write("TEXT MODEL ERROR ANALYSIS (F2-4)\n")
        f.write("=" * 60 + "\n\n")
        f.write("[URGENCY CLASSIFIER] 5 misclassified test samples\n")
        f.write("\n".join(errs) + "\n")


if __name__ == "__main__":
    main()
