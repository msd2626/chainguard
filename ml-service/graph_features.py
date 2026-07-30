"""
ChainGuard - Graph Feature Engineering
----------------------------------------
Turns raw wallet-graph structure into per-wallet numeric features. Used two
ways:
  1. As node features fed INTO the GNN (graph_generator produces the graph,
     this produces the feature matrix the GNN's message passing refines).
  2. Standalone, as input to the fallback RandomForest classifier
     (fallback_model.py) when PyTorch Geometric isn't available — these
     hand-engineered features alone already capture a lot of the layering
     signal (e.g. a wallet with unusually high "money passed straight
     through" ratio and short average hold time is a laundering red flag).
"""

import networkx as nx
import numpy as np
import pandas as pd

FEATURE_NAMES = [
    "in_degree",
    "out_degree",
    "total_in_amount",
    "total_out_amount",
    "avg_txn_amount",
    "num_unique_counterparties",
    "pass_through_ratio",     # out_amount / in_amount — near 1.0 is a laundering red flag
    "clustering_coefficient",
    "pagerank",
    "max_hop_label",          # highest "hop" value seen on incident edges (layering depth signal)
]


def compute_wallet_features(G: nx.DiGraph) -> pd.DataFrame:
    pagerank = nx.pagerank(G, alpha=0.85)
    undirected = G.to_undirected()
    clustering = nx.clustering(undirected)

    rows = []
    for node in G.nodes():
        in_edges = list(G.in_edges(node, data=True))
        out_edges = list(G.out_edges(node, data=True))

        in_amount = sum(d.get("amount", 0.0) for _, _, d in in_edges)
        out_amount = sum(d.get("amount", 0.0) for _, _, d in out_edges)
        all_amounts = [d.get("amount", 0.0) for _, _, d in in_edges + out_edges]
        counterparties = {u for u, _, _ in in_edges} | {v for _, v, _ in out_edges}
        max_hop = max([d.get("hop", 0) for _, _, d in in_edges + out_edges], default=0)

        rows.append({
            "wallet_id": node,
            "in_degree": len(in_edges),
            "out_degree": len(out_edges),
            "total_in_amount": in_amount,
            "total_out_amount": out_amount,
            "avg_txn_amount": float(np.mean(all_amounts)) if all_amounts else 0.0,
            "num_unique_counterparties": len(counterparties),
            "pass_through_ratio": (out_amount / in_amount) if in_amount > 0 else 0.0,
            "clustering_coefficient": clustering.get(node, 0.0),
            "pagerank": pagerank.get(node, 0.0),
            "max_hop_label": max_hop,
            "label": G.nodes[node].get("label", "unknown"),
        })

    return pd.DataFrame(rows)
