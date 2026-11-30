"""Журнал трейдера: сделки по стратегиям + правила проп-челленджа.

Источник сделок:
  * load_mt5(...)  — прямо из терминала MetaTrader 5 (пакет MetaTrader5, только чтение, ордера не отправляются);
  * load_csv(path) — CSV с колонками time, symbol, profit и (необязательно) strategy.
Стратегия сделки — комментарий или magic открывающей сделки (у каждого бота свой).

Правила пропа (Prop): стартовый баланс, дневной лимит убытка, общий лимит, цель, дни без сделок.
"""
from __future__ import annotations

import datetime as dt
import html
from dataclasses import dataclass

import numpy as np
import pandas as pd


@dataclass
class Prop:
    start_balance: float = 100_000.0
    daily_loss_pct: float = 5.0         # от баланса на начало дня
    total_loss_pct: float = 10.0        # от стартового баланса (статичный)
    target_pct: float = 10.0
    max_inactive_days: int = 30


def load_csv(path: str) -> pd.DataFrame:
    d = pd.read_csv(path)
    d["time"] = pd.to_datetime(d["time"])
    if "strategy" not in d:
        d["strategy"] = d.get("symbol", "все")
    return d[["time", "symbol", "profit", "strategy"]].sort_values("time").reset_index(drop=True)


def load_mt5(date_from: dt.datetime, date_to: dt.datetime | None = None, by: str = "comment") -> pd.DataFrame:
    """Закрытые сделки из терминала. by='comment' или 'magic' — как различать стратегии."""
    import MetaTrader5 as mt5
    if not mt5.initialize():
        raise RuntimeError(f"MT5: {mt5.last_error()}")
    try:
        deals = mt5.history_deals_get(date_from, date_to or dt.datetime.now() + dt.timedelta(days=1)) or []
    finally:
        mt5.shutdown()
    deals = [x for x in deals if x.type in (0, 1)]                       # только покупки/продажи (без пополнений)
    opened = {x.position_id: (x.comment if by == "comment" else str(x.magic)) for x in deals if x.entry == 0}
    rows = [{"time": pd.Timestamp(x.time, unit="s"), "symbol": x.symbol, "profit": x.profit + x.swap + x.commission,
             "strategy": opened.get(x.position_id) or x.symbol} for x in deals if x.entry in (1, 3)]
    return pd.DataFrame(rows, columns=["time", "symbol", "profit", "strategy"])


def by_strategy(d: pd.DataFrame) -> pd.DataFrame:
    def one(g):
        p = g["profit"]
        loss = -p[p < 0].sum()
        eq = p.cumsum()
        return pd.Series({"сделок": len(p), "в плюс": int((p > 0).sum()), "итог": round(p.sum(), 2),
                          "PF": round(p[p > 0].sum() / loss, 2) if loss > 0 else np.inf,
                          "средняя": round(p.mean(), 2), "макс. просадка": round((eq.cummax() - eq).max(), 2),
                          "убытков подряд": max((len(list(x)) for k, x in __import__("itertools").groupby(p < 0) if k), default=0),
                          "последняя": g["time"].max().strftime("%d.%m.%Y")})
    return d.groupby("strategy").apply(one).sort_values("итог", ascending=False)


def prop_status(d: pd.DataFrame, rules: Prop, today: dt.date | None = None) -> dict:
    today = today or dt.date.today()
    bal = rules.start_balance + d["profit"].sum()
    day = d.groupby(d["time"].dt.date)["profit"].sum()
    start_of = rules.start_balance + day.cumsum().shift(fill_value=0.0)
    worst_day_pct = float((day / start_of * 100).min()) if len(day) else 0.0
    eq = rules.start_balance + d["profit"].cumsum()
    low = float(eq.min()) if len(eq) else rules.start_balance
    last = d["time"].max().date() if len(d) else None
    return {
        "баланс": round(bal, 2),
        "результат %": round((bal / rules.start_balance - 1) * 100, 2),
        "до цели": round(rules.start_balance * (1 + rules.target_pct / 100) - bal, 2),
        "худший день %": round(worst_day_pct, 2),
        "запас до дневного лимита (в худший день), %": round(rules.daily_loss_pct + worst_day_pct, 2),
        "минимум счёта": round(low, 2),
        "запас до общего лимита, $": round(low - rules.start_balance * (1 - rules.total_loss_pct / 100), 2),
        "торговых дней": int(len(day)),
        "дней без сделок": (today - last).days if last else None,
        "предупреждение": ("⚠ близко к лимиту дней без сделок" if last and (today - last).days >= rules.max_inactive_days - 5 else ""),
    }


def html_report(d: pd.DataFrame, rules: Prop, path: str, title: str = "Журнал трейдера") -> str:
    st, tb = prop_status(d, rules), by_strategy(d) if len(d) else pd.DataFrame()
    eq = (rules.start_balance + d["profit"].cumsum()).round(2).tolist()
    css = ("body{font-family:system-ui,sans-serif;max-width:960px;margin:24px auto;padding:0 16px;color:#1b1b1b}"
           "table{border-collapse:collapse;width:100%;margin:12px 0}td,th{border-bottom:1px solid #ddd;padding:6px 8px;text-align:right}"
           "th:first-child,td:first-child{text-align:left}.k{display:inline-block;margin:6px 12px 6px 0;padding:10px 14px;border:1px solid #ddd;border-radius:8px}"
           "svg{width:100%;height:180px;border:1px solid #eee;border-radius:8px}")
    pts = ""
    if len(eq) > 1:
        lo, hi = min(eq), max(eq)
        span = (hi - lo) or 1
        pts = " ".join(f"{i / (len(eq) - 1) * 1000:.1f},{170 - (v - lo) / span * 160:.1f}" for i, v in enumerate(eq))
    kpis = "".join(f"<div class='k'><b>{html.escape(str(v))}</b><br><small>{html.escape(k)}</small></div>" for k, v in st.items() if v != "")
    doc = (f"<!doctype html><meta charset='utf-8'><title>{html.escape(title)}</title><style>{css}</style>"
           f"<h1>{html.escape(title)}</h1><p>Сделок: {len(d)} · обновлено {dt.datetime.now():%d.%m.%Y %H:%M}</p>{kpis}"
           f"<h2>Кривая баланса</h2><svg viewBox='0 0 1000 180' preserveAspectRatio='none'><polyline fill='none' stroke='#2b6cb0' stroke-width='2' points='{pts}'/></svg>"
           f"<h2>По стратегиям</h2>{tb.to_html(border=0) if len(tb) else '<p>сделок нет</p>'}")
    with open(path, "w", encoding="utf-8") as f:
        f.write(doc)
    return path
