"""Проверка стратегии: отсеять «красивые на истории» идеи до того, как они попадут на реальный счёт.

Фильтры (все должны пройти):
  1. Истории ≥ min_years лет и сделок ≥ min_trades.
  2. PF ≥ pf_gate и на первой части истории (in-sample), и на последней (out-of-sample, по умолчанию 30%).
  3. Лет в плюсе ≥ years_gate (например, 70%) — прибыль не из одного удачного года.
  4. Соседи: ≥ neigh_gate вариантов с чуть изменёнными параметрами тоже с PF > 1 — нет подгонки под одну точку.
  5. t-статистика средней сделки ≥ t_gate — результат не похож на случайность.
Плюс проверка на издержки: что будет с PF, если каждая сделка дороже на 0.02 / 0.05 / 0.10 R.
"""
from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np
import pandas as pd

from . import backtest


@dataclass
class Gates:
    min_years: float = 5.0
    min_trades: int = 100
    pf_gate: float = 1.1
    years_gate: float = 0.70
    neigh_gate: float = 0.80
    t_gate: float = 2.0
    oos_share: float = 0.30


def pf(r: pd.Series) -> float:
    loss = -r[r < 0].sum()
    return float(r[r > 0].sum() / loss) if loss > 0 else float("inf")


def tstat(r: pd.Series) -> float:
    return float(r.mean() / r.std(ddof=1) * np.sqrt(len(r))) if len(r) > 2 and r.std(ddof=1) > 0 else 0.0


def stats(tr: pd.DataFrame) -> dict:
    r = tr["R"]
    eq = r.cumsum()
    t = pd.to_datetime(tr["time"])
    years = (t.max() - t.min()).days / 365.25 if len(tr) else 0.0
    by_year = r.groupby(t.dt.year).sum()
    return {"trades": len(r), "years": round(years, 1), "per_month": round(len(r) / max(years * 12, 1e-9), 1),
            "pf": round(pf(r), 2), "avg_r": round(float(r.mean()), 3) if len(r) else 0.0, "win": round(float((r > 0).mean()), 2) if len(r) else 0.0,
            "t": round(tstat(r), 2), "max_dd_r": round(float((eq.cummax() - eq).max()), 1) if len(r) else 0.0,
            "years_pos": round(float((by_year > 0).mean()), 2) if len(by_year) else 0.0, "by_year": by_year.round(1).to_dict()}


@dataclass
class Verdict:
    passed: bool
    checks: dict = field(default_factory=dict)
    stats: dict = field(default_factory=dict)
    costs: dict = field(default_factory=dict)
    neighbours: list = field(default_factory=list)


def validate(df: pd.DataFrame, strategy, params: dict | None = None, neighbours: list[dict] | None = None,
             gates: Gates = Gates(), cost_r: float = 0.0) -> Verdict:
    """strategy(df, **params) -> сигналы. neighbours — список вариантов параметров «рядом» с основным."""
    params = params or {}
    tr = backtest.run(df, strategy(df, **params), cost_r=cost_r)
    st = stats(tr)
    v = Verdict(False, stats=st)
    if len(tr) < 3:
        v.checks = {"мало сделок": False}
        return v
    cut = pd.to_datetime(tr["time"]).quantile(1 - gates.oos_share)
    ins, oos = tr[pd.to_datetime(tr["time"]) < cut]["R"], tr[pd.to_datetime(tr["time"]) >= cut]["R"]
    nb = []
    for p in neighbours or []:
        tn = backtest.run(df, strategy(df, **{**params, **p}), cost_r=cost_r)
        nb.append({"params": p, "trades": len(tn), "pf": round(pf(tn["R"]), 2) if len(tn) else 0.0})
    v.neighbours = nb
    neigh_ok = np.mean([x["pf"] > 1 for x in nb]) if nb else 1.0
    v.checks = {
        f"истории ≥ {gates.min_years} лет": st["years"] >= gates.min_years,
        f"сделок ≥ {gates.min_trades}": st["trades"] >= gates.min_trades,
        f"PF in-sample ≥ {gates.pf_gate} ({pf(ins):.2f})": pf(ins) >= gates.pf_gate,
        f"PF out-of-sample ≥ {gates.pf_gate} ({pf(oos):.2f})": pf(oos) >= gates.pf_gate,
        f"лет в плюсе ≥ {gates.years_gate:.0%} ({st['years_pos']:.0%})": st["years_pos"] >= gates.years_gate,
        f"соседи с PF>1 ≥ {gates.neigh_gate:.0%} ({neigh_ok:.0%})": neigh_ok >= gates.neigh_gate,
        f"t ≥ {gates.t_gate} ({st['t']:.2f})": st["t"] >= gates.t_gate,
    }
    v.passed = all(v.checks.values())
    v.costs = {c: round(pf(tr["R"] - c), 2) for c in (0.02, 0.05, 0.10)}
    return v


def print_verdict(v: Verdict, name: str = "стратегия") -> str:
    s = v.stats
    lines = [f"=== {name}",
             f"сделок {s['trades']} за {s['years']} лет ({s['per_month']}/мес) | PF {s['pf']} | средняя {s['avg_r']:+}R | "
             f"в плюс {s['win']:.0%} | t {s['t']} | макс. просадка {s['max_dd_r']}R"]
    for k, ok in v.checks.items():
        lines.append(f"  {'✔' if ok else '✘'} {k}")
    if v.costs:
        lines.append("  издержки на сделку → PF: " + ", ".join(f"+{c}R → {p}" for c, p in v.costs.items()))
    if v.neighbours:
        lines.append("  соседи: " + "; ".join(f"{n['params']} PF {n['pf']}" for n in v.neighbours))
    lines.append("ИТОГ: " + ("ПРОШЛА — можно на бумагу (демо) для проверки вживую" if v.passed else "НЕ ПРОШЛА — на реальный счёт не ставить"))
    txt = "\n".join(lines)
    print(txt)
    return txt
