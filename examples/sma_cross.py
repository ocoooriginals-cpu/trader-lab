"""Пример: классическое пересечение скользящих средних (общеизвестная стратегия из любого учебника).

Запуск:
    python examples/sma_cross.py                 # на синтетических данных (случайное блуждание — проходить НЕ должна)
    python examples/sma_cross.py путь/к/EURUSD_H1.csv   # на своих данных (экспорт из MT5: Ctrl+U → Бары → Экспорт)
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from traderlab import backtest, validate  # noqa: E402
from examples.sample_data import random_walk  # noqa: E402


def sma_cross(df, fast=20, slow=50, sl_atr=2.0, tp=2.0):
    """Лонг, когда быстрая средняя пересекла медленную снизу вверх; шорт — наоборот. Стоп = sl_atr × ATR, тейк = tp R."""
    f, s, a = df["close"].rolling(fast).mean(), df["close"].rolling(slow).mean(), backtest.atr(df)
    up = (f > s) & (f.shift() <= s.shift())
    dn = (f < s) & (f.shift() >= s.shift())
    sig = []
    for i in df.index[up | dn]:
        if a[i] > 0:
            sig.append({"time": df.at[i, "time"], "dir": 1 if up[i] else -1, "sl": sl_atr * a[i], "tp": tp})
    return sig


if __name__ == "__main__":
    df = backtest.load_csv(sys.argv[1]) if len(sys.argv) > 1 else random_walk(years=8)
    v = validate.validate(df, sma_cross, params=dict(fast=20, slow=50),
                          neighbours=[dict(fast=15), dict(fast=25), dict(slow=40), dict(slow=60), dict(sl_atr=1.5), dict(tp=1.5)],
                          cost_r=0.02)
    validate.print_verdict(v, "SMA 20/50, стоп 2 ATR, тейк 2R" + (" (синтетика)" if len(sys.argv) < 2 else ""))
