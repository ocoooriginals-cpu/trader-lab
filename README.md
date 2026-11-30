# trader-lab

**От урока к проверенной стратегии.** Набор инструментов для трейдера-алгоритмиста:
разобрать урок по шаблону → запрограммировать правила → проверить на истории без самообмана →
вести журнал живых сделок с правилами проп-челленджа.

> 🇬🇧 **English below.**

## Зачем
Большинство стратегий из курсов и роликов «работают» только на красивом участке истории.
trader-lab отсеивает такие идеи до того, как они попадут на реальный счёт:

| Фильтр | По умолчанию | Что ловит |
|---|---|---|
| Длина истории и число сделок | ≥ 5 лет, ≥ 100 сделок | «3 удачные сделки на скриншоте» |
| PF in-sample и out-of-sample | ≥ 1.1 на обеих частях | подгонку под прошлое |
| Лет в плюсе | ≥ 70 % | прибыль из одного удачного года |
| Соседние параметры | ≥ 80 % с PF > 1 | «работает только при SMA ровно 21» |
| t-статистика | ≥ 2 | случайный результат |
| Издержки | PF при +0.02 / 0.05 / 0.10 R на сделку | стратегии, которые съедает спред |

Пример: на случайном блуждании (у которого заведомо нет преимущества) пересечение средних
**не проходит** — так и должно быть (`python examples/sma_cross.py`).

## Состав
- `traderlab/backtest.py` — движок по свечам OHLC: вход по открытию следующей свечи, стоп раньше тейка
  в одной свече, гэп через стоп по открытию, издержки в R, одна позиция за раз.
- `traderlab/validate.py` — фильтры выше и вердикт.
- `traderlab/journal.py` — журнал: сделки из MetaTrader 5 (только чтение) или CSV, статистика по каждой
  стратегии (PF, просадка, серии убытков), правила пропа (дневной и общий лимит, цель, дни без сделок), HTML-отчёт.
- `templates/lesson_card.md` — шаблон разбора урока: превращаем слова в числа, которые можно проверить.

## Быстрый старт
```bash
pip install -r requirements.txt
python examples/sma_cross.py                    # пример проверки на синтетике
python examples/sma_cross.py EURUSD_H1.csv      # на своих данных (MT5: Ctrl+U → Бары → Экспорт)
python examples/journal_demo.py                 # журнал на демо-сделках → journal_report.html
python examples/journal_demo.py --mt5 2026-11-01  # журнал из своего терминала MT5
python tests/test_backtest.py                   # проверки движка
```

Своя стратегия — это функция `strategy(df, **params) -> list[dict]`, где сигнал:
`{"time": свеча-сигнал, "dir": 1 | -1, "sl": расстояние до стопа, "tp": тейк в R, "max_bars": выход по времени}`.

## Важно
Это инструмент проверки, а не торговый совет и не готовая прибыльная стратегия.
Прохождение фильтров не гарантирует прибыль в будущем — после проверки стратегию стоит
1–3 месяца вести на демо и сравнивать живые сделки с историей.

---

## English
**From a trading lesson to a validated strategy.** A small toolkit: a lesson-breakdown template, an honest OHLC
backtester (next-bar entry, stop-before-target, gap-through-stop, costs in R), a validator that filters out
curve-fitted ideas (in/out-of-sample PF, profitable years, parameter neighbours, t-stat, cost sensitivity),
and a trade journal for MetaTrader 5 / CSV with prop-firm rules (daily/total loss limits, target, inactivity).

Not financial advice. Passing the filters does not guarantee future profit.

## Лицензия / License
MIT
