"""
ChainGuard - Fallback Wallet Risk Classifier
-----------------------------------------------
A RandomForest trained on the hand-engineered graph features from
graph_features.py. This is the model that actually runs if PyTorch
Geometric isn't installed (or fails to import) — see app.py's model
selection logic.

It only trains on wallets with a known label (licit/illicit), matching
how the real Elliptic dataset is used in published research — the
"unknown" wallets are what you'd score at inference time.
"""

import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestClassifier
from sklearn.model_selection import train_test_split
from sklearn.metrics import classification_report, roc_auc_score
import joblib

from graph_generator import generate_wallet_graph
from graph_features import compute_wallet_features, FEATURE_NAMES

RANDOM_STATE = 42


def train():
    G = generate_wallet_graph()
    df = compute_wallet_features(G)

    labeled = df[df["label"].isin(["licit", "illicit"])].copy()
    labeled["y"] = (labeled["label"] == "illicit").astype(int)

    X = labeled[FEATURE_NAMES]
    y = labeled["y"]

    X_train, X_test, y_train, y_test = train_test_split(
        X, y, test_size=0.25, stratify=y, random_state=RANDOM_STATE
    )

    model = RandomForestClassifier(
        n_estimators=300, max_depth=10, min_samples_leaf=3,
        class_weight="balanced", random_state=RANDOM_STATE, n_jobs=-1,
    )
    model.fit(X_train, y_train)

    y_pred = model.predict(X_test)
    y_proba = model.predict_proba(X_test)[:, 1]

    print("=== ChainGuard Fallback Model Evaluation ===")
    print(classification_report(y_test, y_pred, digits=4))
    print("ROC-AUC:", round(roc_auc_score(y_test, y_proba), 4))

    importances = pd.Series(model.feature_importances_, index=FEATURE_NAMES).sort_values(ascending=False)
    print("\nTop feature importances:\n", importances)

    joblib.dump(model, "fallback_model.pkl")
    print("\nSaved to fallback_model.pkl")
    return model


if __name__ == "__main__":
    train()
