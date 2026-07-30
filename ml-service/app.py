"""
ChainGuard ML Microservice
------------------------------
Two things this serves:
  1. Wallet risk scoring — tries the GNN first, falls back to the graph-
     feature RandomForest if PyTorch Geometric isn't available. This
     mirrors the same "AI can degrade gracefully" design from the fraud
     project, applied here at the model-selection level instead of a
     network circuit breaker.
  2. Price anomaly detection — cross-exchange BTC/USD spread monitoring.

Endpoints:
    GET  /health
    POST /wallet-risk        { "wallet_id": "0x..." } -> risk score
    GET  /price-anomaly      -> current spread + anomaly flag
"""

import os
import joblib
import numpy as np
from flask import Flask, request, jsonify

from graph_generator import generate_wallet_graph
from graph_features import compute_wallet_features, FEATURE_NAMES
from price_anomaly import compute_anomaly

app = Flask(__name__)

INTERNAL_API_KEY = os.environ.get("INTERNAL_API_KEY", "CHANGE_ME_LOCAL_DEV_KEY")

# --- Build (or load) the demo graph once at startup and precompute features.
# In a production system this would be a periodically-refreshed graph
# snapshot pulled from an indexer, not regenerated synthetically. ---
_GRAPH = generate_wallet_graph()
_FEATURES_DF = compute_wallet_features(_GRAPH)
_FEATURES_DF.set_index("wallet_id", inplace=True)

MODEL_MODE = None  # "GNN" or "FALLBACK", set at startup below

# --- Try to load the real GNN. Falls back to the RandomForest if PyTorch
# Geometric isn't installed, or if a trained gnn_model.pt isn't present. ---
try:
    import torch
    import torch.nn.functional as F
    from gnn_model import WalletGCN, build_pyg_data

    _checkpoint = torch.load("gnn_model.pt", map_location="cpu")
    _gnn = WalletGCN(in_channels=_checkpoint["in_channels"])
    _gnn.load_state_dict(_checkpoint["model_state"])
    _gnn.eval()

    _data, _ = build_pyg_data(_GRAPH, _FEATURES_DF.reset_index())
    MODEL_MODE = "GNN"
except Exception as e:  # torch/PyG missing, or no trained checkpoint yet
    app.logger.warning(f"GNN unavailable ({e}); using fallback RandomForest model.")
    _fallback_model = joblib.load("fallback_model.pkl")
    MODEL_MODE = "FALLBACK"


def _require_api_key():
    return request.headers.get("X-Internal-Api-Key") == INTERNAL_API_KEY


@app.route("/health", methods=["GET"])
def health():
    return jsonify({"status": "UP", "model_mode": MODEL_MODE}), 200


@app.route("/wallet-risk", methods=["POST"])
def wallet_risk():
    if not _require_api_key():
        return jsonify({"error": "Unauthorized"}), 401

    payload = request.get_json(silent=True) or {}
    wallet_id = payload.get("wallet_id")

    if wallet_id not in _FEATURES_DF.index:
        return jsonify({"error": f"Unknown wallet_id: {wallet_id}"}), 404

    row = _FEATURES_DF.loc[wallet_id]

    if MODEL_MODE == "GNN":
        node_list = list(_FEATURES_DF.index)
        idx = node_list.index(wallet_id)
        with torch.no_grad():
            out = _gnn(_data.x, _data.edge_index)
            proba = F.softmax(out, dim=1)[idx, 1].item()
    else:
        X = row[FEATURE_NAMES].to_frame().T
        proba = float(_fallback_model.predict_proba(X)[0, 1])

    risk_level = "HIGH" if proba >= 0.7 else "MEDIUM" if proba >= 0.3 else "LOW"

    return jsonify({
        "wallet_id": wallet_id,
        "risk_probability": round(proba, 4),
        "risk_level": risk_level,
        "model_used": MODEL_MODE,
        "signals": {
            "in_degree": int(row["in_degree"]),
            "out_degree": int(row["out_degree"]),
            "pass_through_ratio": round(float(row["pass_through_ratio"]), 3),
            "max_hop_label": int(row["max_hop_label"]),
        },
    }), 200


@app.route("/sample-wallets", methods=["GET"])
def sample_wallets():
    """Convenience endpoint for the demo dashboard: returns a few wallet IDs
    of each label so you don't need a block explorer to test the API."""
    if not _require_api_key():
        return jsonify({"error": "Unauthorized"}), 401

    sample = {}
    for label in ["illicit", "licit", "unknown"]:
        wallets = _FEATURES_DF[_FEATURES_DF["label"] == label].index[:5].tolist()
        sample[label] = wallets
    return jsonify(sample), 200


@app.route("/price-anomaly", methods=["GET"])
def price_anomaly():
    if not _require_api_key():
        return jsonify({"error": "Unauthorized"}), 401
    return jsonify(compute_anomaly()), 200


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000)
