"""Простой и честный движок бэктеста по свечам OHLC.

Стратегия — это функция strategy(df, **params) -> list[dict]. Каждый сигнал:
    {"time": метка закрытой свечи-сигнала, "dir": 1 (лонг) / -1 (шорт),
     "sl": расстояние до стопа в цене (> 0),
     "tp": тейк в R (необязательно), "max_bars": выход по времени через N свечей (необязательно)}

Правила исполнения (без заглядывания в будущее):
  * вход — по ОТКРЫТИЮ следующей свечи после сигнала;
  * если в одной свече задеты и стоп, и тейк — считаем, что сначала сработал стоп (консервативно);
  * гэп через стоп — выход по цене открытия (убыток может быть больше 1R);
  * издержки (спред/комиссия/проскальзывание) задаются в R на сделку: cost_r;
  * одна позиция за раз: новые сигналы, пока позиция открыта, пропускаются.
Результат — DataFrame сделок с колонкой R (результат в риск-единицах).
"""
from __future__ import annotations

import numpy as np
import pandas as pd


def run(df: pd.DataFrame, signals: list[dict], cost_r: float = 0.0) -> pd.DataFrame:
    """df: колонки time, open, high, low, close (time — по возрастанию)."""
    t = pd.to_datetime(df["time"]).values
    o, h, l, c = (df[k].to_numpy(float) for k in ("open", "high", "low", "close"))
    pos_of = {v: i for i, v in enumerate(t)}
    out, busy_until = [], -1
    for s in sorted(signals, key=lambda x: pd.Timestamp(x["time"])):
        i = pos_of.get(np.datetime64(pd.Timestamp(s["time"]), "ns"))
        if i is None or i + 1 >= len(t) or i + 1 <= busy_until:
            continue
        d, sd = int(s["dir"]), float(s["sl"])
        if d not in (1, -1) or not sd > 0:
            continue
        e = i + 1
        entry = o[e]
        stop = entry - d * sd
        tp = entry + d * sd * float(s["tp"]) if s.get("tp") else None
        last = min(len(t) - 1, e + int(s["max_bars"]) - 1) if s.get("max_bars") else len(t) - 1
        exit_px, exit_i, why = c[last], last, "time"
        for k in range(e, last + 1):
            sl_hit = (l[k] <= stop) if d == 1 else (h[k] >= stop)
            tp_hit = tp is not None and ((h[k] >= tp) if d == 1 else (l[k] <= tp))
            if sl_hit:
                gap = (o[k] < stop) if d == 1 else (o[k] > stop)
                exit_px, exit_i, why = (o[k] if gap else stop), k, "sl"
                break
            if tp_hit:
                exit_px, exit_i, why = tp, k, "tp"
                break
        r = d * (exit_px - entry) / sd - cost_r
        out.append({"time": t[i], "entry_time": t[e], "exit_time": t[exit_i], "dir": d,
                    "entry": entry, "exit": exit_px, "reason": why, "R": r})
        busy_until = exit_i
    return pd.DataFrame(out, columns=["time", "entry_time", "exit_time", "dir", "entry", "exit", "reason", "R"])


def atr(df: pd.DataFrame, n: int = 14) -> pd.Series:
    """Средний истинный диапазон (простое среднее), только по прошлым свечам."""
    pc = df["close"].shift()
    tr = pd.concat([df["high"] - df["low"], (df["high"] - pc).abs(), (df["low"] - pc).abs()], axis=1).max(axis=1)
    return tr.rolling(n).mean()


def load_csv(path: str) -> pd.DataFrame:
    """CSV с колонками time/open/high/low/close (регистр любой). Подходит экспорт истории из MT5 (Ctrl+U → Бары → Экспорт)."""
    df = pd.read_csv(path, sep=None, engine="python")
    df.columns = [str(x).strip("<>").lower() for x in df.columns]
    if "date" in df:                                   # экспорт MT5: <DATE> и <TIME> отдельными колонками
        df["time"] = df["date"].astype(str) + (" " + df["time"].astype(str) if "time" in df else "")
    df["time"] = pd.to_datetime(df["time"])
    return df[["time", "open", "high", "low", "close"]].sort_values("time").reset_index(drop=True)
