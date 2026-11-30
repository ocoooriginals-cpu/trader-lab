"""Журнал: отчёт по стратегиям и правилам пропа.

    python examples/journal_demo.py                       # на демо-сделках
    python examples/journal_demo.py deals.csv             # свой CSV: time, symbol, profit, strategy
    python examples/journal_demo.py --mt5 2026-11-01      # прямо из терминала MT5 с даты (только чтение)
Отчёт: journal_report.html
"""
import datetime as dt
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from traderlab import journal  # noqa: E402
from examples.sample_data import demo_trades  # noqa: E402

if __name__ == "__main__":
    if len(sys.argv) > 2 and sys.argv[1] == "--mt5":
        d = journal.load_mt5(dt.datetime.fromisoformat(sys.argv[2]))
    elif len(sys.argv) > 1:
        d = journal.load_csv(sys.argv[1])
    else:
        d = demo_trades()
    rules = journal.Prop(start_balance=100_000, daily_loss_pct=5, total_loss_pct=10, target_pct=10)
    print(journal.by_strategy(d).to_string())
    for k, v in journal.prop_status(d, rules).items():
        print(f"  {k}: {v}")
    print("Отчёт:", journal.html_report(d, rules, "journal_report.html"))
