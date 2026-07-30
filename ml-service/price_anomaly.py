"""
ChainGuard - Cross-Exchange Price Anomaly Module (secondary module)
------------------------------------------------------------------------
Watches BTC/USD price across two exchanges and flags unusual spreads
using a rolling z-score — a sudden, statistically unusual gap between
exchanges can indicate one venue is being manipulated, or a stale/broken
price feed, both of which matter for market-integrity monitoring.

Live data: hits Binance's and Coinbase's public REST endpoints directly
(no API key needed for spot price):
  - https://api.binance.com/api/v3/ticker/price?symbol=BTCUSDT
  - https://api.coinbase.com/v2/prices/BTC-USD/spot

Offline fallback: if those calls fail (no internet, rate-limited, or
during an interview demo on bad wifi), falls back to a synthetic price
walk so the endpoint always returns something demonstrable — same
reliability principle as the ML fallback.
"""

import time
import random
import requests
import numpy as np
from collections import deque

SPREAD_HISTORY = deque(maxlen=50)
RANDOM_STATE = 7
_rng = random.Random(RANDOM_STATE)

# --- synthetic fallback price walk state (used only if live calls fail) ---
_synthetic_price_binance = 65000.0
_synthetic_price_coinbase = 65005.0


def _fetch_live_prices():
    binance = requests.get(
        "https://api.binance.com/api/v3/ticker/price",
        params={"symbol": "BTCUSDT"}, timeout=2
    ).json()
    coinbase = requests.get(
        "https://api.coinbase.com/v2/prices/BTC-USD/spot", timeout=2
    ).json()

    binance_price = float(binance["price"])
    coinbase_price = float(coinbase["data"]["amount"])
    return binance_price, coinbase_price, "LIVE"


def _fetch_synthetic_prices():
    global _synthetic_price_binance, _synthetic_price_coinbase
    _synthetic_price_binance += _rng.gauss(0, 15)
    _synthetic_price_coinbase += _rng.gauss(0, 15)

    # occasionally inject a bigger, anomaly-worthy gap (~8% of ticks)
    if _rng.random() < 0.08:
        _synthetic_price_coinbase += _rng.choice([-1, 1]) * _rng.uniform(80, 250)

    return _synthetic_price_binance, _synthetic_price_coinbase, "SYNTHETIC_FALLBACK"


def get_current_spread():
    try:
        binance_price, coinbase_price, source = _fetch_live_prices()
    except Exception:
        binance_price, coinbase_price, source = _fetch_synthetic_prices()

    spread = coinbase_price - binance_price
    spread_pct = (spread / binance_price) * 100 if binance_price else 0.0
    SPREAD_HISTORY.append(spread_pct)

    return {
        "binance_price": round(binance_price, 2),
        "coinbase_price": round(coinbase_price, 2),
        "spread_pct": round(spread_pct, 4),
        "source": source,
    }


def compute_anomaly():
    result = get_current_spread()

    if len(SPREAD_HISTORY) < 10:
        result.update({"is_anomaly": False, "z_score": 0.0, "reason": "insufficient_history"})
        return result

    history = np.array(SPREAD_HISTORY)
    mean, std = history.mean(), history.std() or 1e-6
    z = (result["spread_pct"] - mean) / std

    is_anomaly = abs(z) > 2.5  # >2.5 std devs from the rolling mean

    result.update({
        "is_anomaly": bool(is_anomaly),
        "z_score": round(float(z), 3),
        "reason": "spread_deviation" if is_anomaly else "normal",
    })
    return result
