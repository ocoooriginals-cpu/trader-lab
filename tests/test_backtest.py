"""Проверки движка: вход по следующей свече, стоп раньше тейка в одной свече, гэп через стоп, фильтры не пропускают случайность."""
import os
import sys

import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from traderlab import backtest, validate  # noqa: E402
from examples.sample_data import random_walk  # noqa: E402
from examples.sma_cross import sma_cross  # noqa: E402


def bars(rows):
    t = pd.date_range("2024-01-01", periods=len(rows), freq="1h")
    return pd.DataFrame([dict(time=x, open=o, high=h, low=l, close=c) for x, (o, h, l, c) in zip(t, rows)])


def test_entry_next_open_and_tp():
    df = bars([(100, 101, 99, 100), (100.5, 101, 100, 100.8), (100.8, 103, 100.6, 102.5)])
    tr = backtest.run(df, [{"time": df.time[0], "dir": 1, "sl": 1.0, "tp": 2.0}])
    assert tr.entry[0] == 100.5 and tr.reason[0] == "tp" and abs(tr.R[0] - 2.0) < 1e-9


def test_stop_first_when_both_hit():
    df = bars([(100, 100, 100, 100), (100, 103, 98, 100)])
    tr = backtest.run(df, [{"time": df.time[0], "dir": 1, "sl": 1.0, "tp": 2.0}])
    assert tr.reason[0] == "sl" and abs(tr.R[0] + 1.0) < 1e-9


def test_gap_through_stop():
    df = bars([(100, 100, 100, 100), (100, 100.2, 99.8, 100), (97, 97.5, 96, 97)])
    tr = backtest.run(df, [{"time": df.time[0], "dir": 1, "sl": 1.0}])
    assert tr.reason[0] == "sl" and abs(tr.R[0] + 3.0) < 1e-9


def test_random_walk_fails_validation():
    df = random_walk(years=6, seed=7)
    v = validate.validate(df, sma_cross, neighbours=[dict(fast=15), dict(slow=60)], cost_r=0.02)
    assert not v.passed


if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_"):
            fn(); print("ok", name)
