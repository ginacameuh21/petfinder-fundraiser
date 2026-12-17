"""Text preprocessing + TF-IDF pipeline."""
from __future__ import annotations

import re
from pathlib import Path


def clean_text(text: str) -> str:
    """Lowercase + remove non-alphanumeric (keep spaces)."""
    if not isinstance(text, str):
        return ""
    text = text.lower()
    text = re.sub(r"[^a-z0-9\s]", " ", text)
    text = re.sub(r"\s+", " ", text).strip()
    return text


def fit_tfidf(texts_train, save_path="models/tfidf_vectorizer.pkl"):
    """Fit TF-IDF on training texts, save vectorizer."""
    from sklearn.feature_extraction.text import TfidfVectorizer
    import joblib

    cleaned = [clean_text(t) for t in texts_train]
    vec = TfidfVectorizer(
        max_features=10000,
        ngram_range=(1, 2),
        min_df=2,
        max_df=0.95,
        stop_words="english",
    )
    X = vec.fit_transform(cleaned)
    save_path = Path(save_path)
    save_path.parent.mkdir(parents=True, exist_ok=True)
    joblib.dump(vec, save_path)
    print(f"TF-IDF fitted: shape={X.shape}, saved to {save_path}")
    return vec, X


def transform_texts(vec, texts):
    """Transform texts using fitted vectorizer."""
    cleaned = [clean_text(t) for t in texts]
    return vec.transform(cleaned)
