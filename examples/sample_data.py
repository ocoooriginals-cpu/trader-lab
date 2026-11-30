"""Синтетические данные для примеров: случайное блуждание (у него НЕТ преимущества — хорошая проверка,
что фильтры не пропускают случайность) и CSV-журнал сделок для демонстрации журнала."""
import numpy as np
import pandas as pd


def random_walk(years=8, freq="1h", start=1.1000, vol=0.0012, seed=1):
    rng = np.random.default_rng(seed)
    t = pd.date_range("2018-01-01", periods=int(years * 365 * 24), freq=freq)
    t = t[t.dayofweek < 5]
    ret = rng.normal(0, vol, len(t))
    c = start * np.exp(np.cumsum(ret))
    o = np.r_[start, c[:-1]]
    spread = np.abs(rng.normal(0, vol * 0.6, len(t))) * c
    return pd.DataFrame({"time": t, "open": o, "high": np.maximum(o, c) + spread, "low": np.minimum(o, c) - spread, "close": c})


def demo_trades(n=180, seed=3):
    rng = np.random.default_rng(seed)
    t = pd.Timestamp("2026-09-01") + pd.to_timedelta(np.sort(rng.uniform(0, 85, n)), unit="D")
    strat = rng.choice(["breakout_A", "meanrev_B", "session_C"], n, p=[0.4, 0.35, 0.25])
    edge = {"breakout_A": 40, "meanrev_B": 5, "session_C": -15}
    profit = [round(rng.normal(edge[s], 250), 2) for s in strat]
    sym = {"breakout_A": "XAUUSD", "meanrev_B": "NAS100", "session_C": "EURJPY"}
    return pd.DataFrame({"time": t, "symbol": [sym[s] for s in strat], "profit": profit, "strategy": strat})
