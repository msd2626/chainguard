"""
ChainGuard - Graph Neural Network Wallet Risk Model
--------------------------------------------------------
A 2-layer Graph Convolutional Network (GCN) for node classification on the
wallet transaction graph: given a wallet's engineered features AND its
position in the transaction graph, predict licit vs illicit.

This is the actual point of using a GNN instead of a plain classifier: a
RandomForest only sees a wallet's own stats (its degree, its volume). A
GNN's message-passing layers let each wallet's representation be shaped by
its NEIGHBORS' features too — so a wallet that looks unremarkable on its
own, but is one hop away from several flagged wallets, gets pulled toward
a higher risk score. That neighborhood-aware signal is exactly what
"detect layering chains" needs and a feature-only model structurally can't
capture as directly.

Requires: torch, torch_geometric (see requirements.txt). Not runnable in
this development sandbox (no internet to install torch here) — written
against the stable, standard PyG API and meant to be run locally where
you have internet, e.g.:

    pip install -r requirements.txt
    python gnn_model.py
"""

import numpy as np
import pandas as pd
import torch
import torch.nn.functional as F
from torch_geometric.nn import GCNConv
from torch_geometric.data import Data
from sklearn.model_selection import train_test_split
from sklearn.metrics import classification_report, roc_auc_score
from sklearn.preprocessing import StandardScaler

from graph_generator import generate_wallet_graph
from graph_features import compute_wallet_features, FEATURE_NAMES

RANDOM_STATE = 42
torch.manual_seed(RANDOM_STATE)


class WalletGCN(torch.nn.Module):
    def __init__(self, in_channels, hidden_channels=32):
        super().__init__()
        self.conv1 = GCNConv(in_channels, hidden_channels)
        self.conv2 = GCNConv(hidden_channels, hidden_channels)
        self.classifier = torch.nn.Linear(hidden_channels, 2)

    def forward(self, x, edge_index):
        x = self.conv1(x, edge_index)
        x = F.relu(x)
        x = F.dropout(x, p=0.3, training=self.training)
        x = self.conv2(x, edge_index)
        x = F.relu(x)
        return self.classifier(x)


def build_pyg_data(G, df: pd.DataFrame):
    node_index = {wallet: i for i, wallet in enumerate(df["wallet_id"])}

    scaler = StandardScaler()
    X = scaler.fit_transform(df[FEATURE_NAMES].values)
    x = torch.tensor(X, dtype=torch.float)

    edge_list = [[node_index[u], node_index[v]] for u, v in G.edges() if u in node_index and v in node_index]
    edge_index = torch.tensor(edge_list, dtype=torch.long).t().contiguous()

    label_map = {"licit": 0, "illicit": 1, "unknown": -1}
    y = torch.tensor(df["label"].map(label_map).values, dtype=torch.long)

    data = Data(x=x, edge_index=edge_index, y=y)
    return data, scaler


def train():
    G = generate_wallet_graph()
    df = compute_wallet_features(G)
    data, scaler = build_pyg_data(G, df)

    labeled_idx = (data.y != -1).nonzero(as_tuple=True)[0].numpy()
    train_idx, test_idx = train_test_split(
        labeled_idx, test_size=0.25, stratify=data.y[labeled_idx].numpy(), random_state=RANDOM_STATE
    )
    train_mask = torch.zeros(data.num_nodes, dtype=torch.bool)
    test_mask = torch.zeros(data.num_nodes, dtype=torch.bool)
    train_mask[train_idx] = True
    test_mask[test_idx] = True

    model = WalletGCN(in_channels=len(FEATURE_NAMES))
    optimizer = torch.optim.Adam(model.parameters(), lr=0.01, weight_decay=5e-4)

    # class-weighted loss since illicit wallets are a small minority
    class_counts = torch.bincount(data.y[train_mask])
    weights = 1.0 / class_counts.float()
    weights = weights / weights.sum()

    model.train()
    for epoch in range(1, 101):
        optimizer.zero_grad()
        out = model(data.x, data.edge_index)
        loss = F.cross_entropy(out[train_mask], data.y[train_mask], weight=weights)
        loss.backward()
        optimizer.step()
        if epoch % 20 == 0:
            print(f"Epoch {epoch:03d} | loss {loss.item():.4f}")

    model.eval()
    with torch.no_grad():
        out = model(data.x, data.edge_index)
        proba = F.softmax(out, dim=1)[:, 1]
        pred = out.argmax(dim=1)

    y_true = data.y[test_mask].numpy()
    y_pred = pred[test_mask].numpy()
    y_proba = proba[test_mask].numpy()

    print("\n=== ChainGuard GCN Evaluation ===")
    print(classification_report(y_true, y_pred, digits=4))
    print("ROC-AUC:", round(roc_auc_score(y_true, y_proba), 4))

    torch.save({
        "model_state": model.state_dict(),
        "in_channels": len(FEATURE_NAMES),
        "scaler_mean": scaler.mean_,
        "scaler_scale": scaler.scale_,
    }, "gnn_model.pt")
    print("\nSaved to gnn_model.pt")


if __name__ == "__main__":
    train()
