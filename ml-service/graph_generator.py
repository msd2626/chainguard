"""
ChainGuard - Synthetic Wallet Transaction Graph Generator
------------------------------------------------------------
Generates a directed transaction graph (wallets = nodes, transfers = edges)
with the same structural shape as real on-chain AML datasets (e.g. the
Elliptic Bitcoin dataset used in published AML research):

  - Most wallets are "licit": normal transaction patterns, moderate degree
  - A minority are "illicit": organized into layering chains — funds
    hop through several wallets in quick succession to obscure origin
    (a classic money-laundering pattern)
  - A large fraction are "unknown" (unlabeled), matching real datasets
    where most addresses have no ground-truth label

Swap this generator for a real loader (e.g. the Elliptic dataset from
Kaggle: https://www.kaggle.com/datasets/ellipticco/elliptic-data-set) to
train on real labeled on-chain data once you have internet access.
"""

import random
import numpy as np
import networkx as nx

RANDOM_STATE = 42
random.seed(RANDOM_STATE)
np.random.seed(RANDOM_STATE)


def generate_wallet_graph(n_wallets: int = 4000, illicit_rate: float = 0.06,
                           unknown_rate: float = 0.55) -> nx.DiGraph:
    G = nx.DiGraph()

    n_illicit = int(n_wallets * illicit_rate)
    n_licit_known = int(n_wallets * (1 - illicit_rate - unknown_rate))
    n_unknown = n_wallets - n_illicit - n_licit_known

    wallet_ids = [f"0x{i:08x}" for i in range(n_wallets)]
    labels = (["illicit"] * n_illicit) + (["licit"] * n_licit_known) + (["unknown"] * n_unknown)
    random.shuffle(labels)

    for wid, label in zip(wallet_ids, labels):
        G.add_node(wid, label=label)

    illicit_wallets = [w for w, d in G.nodes(data=True) if d["label"] == "illicit"]
    licit_wallets = [w for w, d in G.nodes(data=True) if d["label"] != "illicit"]

    # --- Normal (licit-looking) transaction traffic: random sparse edges ---
    n_normal_edges = n_wallets * 3
    for _ in range(n_normal_edges):
        src, dst = random.sample(wallet_ids, 2)
        amount = float(np.random.lognormal(mean=2.0, sigma=1.2))
        G.add_edge(src, dst, amount=round(amount, 4), hop=0)

    # --- Layering chains among illicit wallets: A -> B -> C -> D quickly,
    # each hop forwarding most of the funds onward (classic laundering) ---
    chain_length_choices = [3, 4, 5, 6]
    i = 0
    while i < len(illicit_wallets) - 1:
        chain_len = random.choice(chain_length_choices)
        chain = illicit_wallets[i:i + chain_len]
        if len(chain) < 2:
            break
        base_amount = float(np.random.lognormal(mean=4.0, sigma=0.6))
        for hop, (a, b) in enumerate(zip(chain, chain[1:])):
            forwarded = base_amount * (0.97 ** hop)  # slight fee/skim each hop
            G.add_edge(a, b, amount=round(forwarded, 4), hop=hop + 1)
        i += chain_len

    # A few illicit wallets also fan-out to unrelated licit wallets to
    # simulate "cash-out" points
    for w in illicit_wallets:
        if random.random() < 0.3:
            cashout_targets = random.sample(licit_wallets, k=min(2, len(licit_wallets)))
            for t in cashout_targets:
                amount = float(np.random.lognormal(mean=3.0, sigma=0.8))
                G.add_edge(w, t, amount=round(amount, 4), hop=99)

    # --- Legitimate multi-hop traffic (e.g. DEX routing/aggregators
    # legitimately bounce funds through several contracts) — this overlaps
    # with the layering signal on purpose, since in real on-chain data
    # "money passed through several hops quickly" is NOT a clean tell by
    # itself; it's genuinely ambiguous, which is why AML systems can't
    # rely on hop-count alone. ---
    for _ in range(int(n_wallets * 0.4)):
        src, dst = random.sample(licit_wallets, 2)
        amount = float(np.random.lognormal(mean=2.5, sigma=1.0))
        G.add_edge(src, dst, amount=round(amount, 4), hop=random.choice([1, 2, 3]))

    # --- A fraction of illicit wallets don't launder via obvious chains —
    # they just transact normally-looking amounts through single hops,
    # which is closer to how unsophisticated bad actors actually behave
    # and keeps the task from being trivially separable. ---
    stealthy_illicit = random.sample(illicit_wallets, k=int(len(illicit_wallets) * 0.35))
    for w in stealthy_illicit:
        counterpart = random.choice(licit_wallets)
        amount = float(np.random.lognormal(mean=2.2, sigma=1.1))
        G.add_edge(w, counterpart, amount=round(amount, 4), hop=random.choice([0, 1]))

    return G


if __name__ == "__main__":
    g = generate_wallet_graph()
    print(f"Nodes: {g.number_of_nodes()}, Edges: {g.number_of_edges()}")
    labels = [d["label"] for _, d in g.nodes(data=True)]
    from collections import Counter
    print(Counter(labels))
