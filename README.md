# ChainGuard — Crypto Market Integrity Platform

A hybrid Java + Python system for two related market-integrity problems in
crypto: **on-chain wallet risk** (is this wallet part of a money-laundering
pattern?) and **cross-exchange price integrity** (is the price gap between
exchanges unusual enough to suggest manipulation or a broken feed?).

## What's actually novel here (read this before an interview)

Being upfront: fraud/AML detection with ML is not a new idea, and neither
is anomaly detection on price spreads. What's worth talking about is the
**engineering design**, not the ML idea itself:

1. **Graph-aware risk scoring, not just per-wallet stats.** A wallet that
   looks unremarkable on its own — normal transaction count, normal
   amounts — can still be a laundering conduit if it sits one hop away
   from several flagged wallets. A plain classifier can't see that; a
   Graph Neural Network can, because its message-passing layers let each
   wallet's score be shaped by its neighbors, not just itself. That's the
   real reason to reach for a GNN instead of a RandomForest here.

2. **The system degrades gracefully at two different layers.** If the
   GNN's dependencies aren't available, it falls back to a graph-feature
   RandomForest automatically (model-level fallback). If the whole ML
   service is unreachable, the backend's circuit breaker returns a
   conservative "needs manual review" result instead of an error
   (network-level fallback). Two independent layers of "don't let an AI
   outage stop the pipeline" — this is the same reliability principle
   real financial infrastructure needs, applied twice.

Be honest about the rest: the price-anomaly detector is a standard
rolling z-score, and the GNN itself is a standard 2-layer GCN. Nothing
about the *modeling technique* is new — the defensible story is the
systems design around it.

## Architecture

```
Browser dashboard (frontend/index.html)
        |
        v (JWT-authenticated)
 Spring Boot Backend (Java, port 8080)
   - Auth (JWT), rate limiting, wallet-address encryption at rest
   - Persists risk-check history to MySQL/H2
   - Circuit breaker + retry + timeout around every ML call
        |
        v (internal API key)
 ML Microservice (Python/Flask, port 5000)
   - Wallet risk: GNN (PyTorch Geometric) if available,
     else RandomForest on hand-engineered graph features
   - Price anomaly: rolling z-score across Binance/Coinbase feeds,
     falls back to a synthetic price walk if live calls fail
     (so the demo never breaks on bad wifi)
```

## Tech stack

- **Backend:** Java 17, Spring Boot 3, Spring Data JPA, Spring Security (JWT), Resilience4j, MySQL/H2
- **ML service:** Python, Flask, scikit-learn, networkx, (optionally) PyTorch + PyTorch Geometric
- **Frontend:** single-file HTML/JS dashboard (no build step needed)
- **Infra:** Docker, Docker Compose, AWS ECS Fargate configs

## Data note

The wallet graph is **synthetically generated** with the same structural
shape as real on-chain AML data (a small illicit minority organized into
layering chains, a large unlabeled majority — matching the well-known
[Elliptic Bitcoin dataset](https://www.kaggle.com/datasets/ellipticco/elliptic-data-set)
used in published AML research). Swap `graph_generator.py`'s output for a
loader that reads the real Elliptic CSVs (or live on-chain data from an
indexer like Etherscan/Covalent) to run this on real data.

## Running locally

### With Docker Compose (recommended)
```bash
docker compose up --build
```
Starts MySQL, the ML service (fallback model by default), and the backend.
Then open `frontend/index.html` directly in a browser.

### Manually

**ML service**
```bash
cd ml-service
pip install -r requirements.txt
python fallback_model.py     # trains the guaranteed-working fallback model
python app.py                 # serves on :5000, auto-detects GNN vs fallback
```

To use the real GNN instead of the fallback:
```bash
pip install -r requirements-gnn.txt
python gnn_model.py           # trains gnn_model.pt
python app.py                 # restart — auto-detects the checkpoint
```

**Backend**
```bash
cd java-backend
mvn spring-boot:run           # dev profile uses in-memory H2
```

**Frontend**
Just open `frontend/index.html` in a browser. Demo login:
`analyst` / `changeit123`.

## API

**Login**
```
POST /api/v1/auth/login
{ "username": "analyst", "password": "changeit123" }
```

**Check a wallet**
```
POST /api/v1/wallets/risk-check
Authorization: Bearer <jwt>
{ "walletId": "0x00000001" }
```

**Price anomaly**
```
GET /api/v1/market/price-anomaly
Authorization: Bearer <jwt>
```

(Use `GET /sample-wallets` on the ML service directly, or the sample chips
in the dashboard, to get real wallet IDs to test with — there's no block
explorer lookup in this demo.)

## Model performance (synthetic evaluation set, fallback model)

| Metric | Score |
|---|---|
| Accuracy | 88.9% |
| Illicit recall | 66.7% |
| Illicit precision | 57.1% |
| ROC-AUC | 0.918 |

These numbers are intentionally imperfect — I added noise to the synthetic
data generator (legitimate multi-hop DeFi routing that looks similar to
layering, and some illicit wallets that don't use obvious chains) so the
task isn't trivially easy. Real on-chain AML detection is genuinely hard
for the same reason: legitimate multi-hop activity and laundering can look
structurally similar, which is exactly why this is an active research area
and not a solved problem.

## Cloud deployment (AWS)

See [`infra/aws/`](infra/aws/) — ECS Fargate task definitions for both
services and a least-privilege IAM policy, following the same
private-subnet-for-internal-services pattern as the FraudShield project
(see that repo's `infra/aws/README-AWS.md` for the full walkthrough; the
architecture here is identical, just different service names).

## Honest limitations (know these before you're asked)

- Trained on synthetic data, not the real Elliptic dataset — swap-in path
  is documented above but not done here due to no internet access at
  build time.
- The GNN code is written against the standard PyTorch Geometric API but
  wasn't executable in the environment it was built in (no internet to
  install torch) — the fallback model was tested end-to-end and is what
  actually runs unless you install the GNN stack yourself.
- The "feature contribution" shown per wallet is the raw feature values,
  not a rigorous per-prediction explanation (like SHAP) — a real
  explainability layer would be a natural next step.
