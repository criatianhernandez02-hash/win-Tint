# Trading desk

A rules-based strategy, its backtest, and a bot that runs it with **pretend money** in an Alpaca paper account. The bot has no code path to a real-money account.

This is research, not financial advice. It can lose money.

## The strategy
| Half of the account | Rule |
|---|---|
| **Trend** | Hold SPY, EFA, IEF and GLD (US stocks, foreign stocks, Treasuries, gold). Hold more of whatever is above its price 3, 6 and 12 months ago, and less or none of what is below. |
| **Dips** | Buy SPY or QQQ after a day that closes in the bottom 20% of its range. Sell after a day that closes in the top 20%. |

Idle money sits in SGOV (Treasury bills). Decisions use finished days only; orders go in the next morning. No borrowing, shorting or options.

## What the test showed (Jan 2007 to Dec 2026, 0.03% cost per trade, before tax)
| | Strategy | Hold SPY |
|---|---|---|
| Return per year | 8.0% | 10.6% |
| Worst drop | -15% | -55% |
| Worst calendar year | -5.5% | -38% |
| Years up | 19 of 20 | 17 of 20 |
| Return per unit of risk (Sharpe) | 0.79 | 0.54 |
| Longest wait to get back to a high | 1.5 years | 4.9 years |

An independent rebuild from the written rules got 8.02% a year and found no use of future information.

## What to plan on
- **4-5% a year before tax**, not 8%. Published edges usually shrink by about half.
- Roughly a **1-in-4 chance of losing money in any given year**, and a possible 20% drop.
- It beat SPY in only 6 of 20 years and has trailed it since 2013. You are paying for a smoother ride.
- The return beyond plain market exposure (about 2% a year) is not statistically certain.
- It trades a lot. At 0.10% cost per trade the return falls to 5.8%, at 0.20% to 2.7%.
- Gains are taxed as short-term income in a normal account. A rough 24% bracket sketch leaves about 6% of the 8%. An IRA avoids that.

## Day trading: tested and rejected
Published day-trading rules, run on real 1-minute prices. This table covers only the period **after** the best-known one was published (May 2024 to Sep 2026), at a low cost of 0.01% per trade, unlevered. Treasury bills paid roughly 4% a year over that time with no risk.

| Rule | SPY, per year | QQQ, per year |
|---|---|---|
| "Noise area" momentum | -4.7% | +5.2% (2.5% if filled one minute late) |
| Last half-hour momentum | -4.2% | -3.7% |
| 5-minute opening range breakout | -5.5% | -2.3% |
| Above/below VWAP | -57% | -55% |

**Breakouts on "stocks in play"** (published at 41.6% a year): with identical trades from 2016 to 2023 and no slippage, the result is +187% or -44% a year depending only on whether the stop is assumed to be hit in the same minute as the entry. One-minute data cannot settle that. At 0.10% slippage it loses either way.

## Running it
```
pip install -r requirements.txt
python backtest.py          # reproduce the table above
python bot.py               # today's plan, sends nothing, no account needed
python bot.py --paper       # place pretend-money orders (needs ALPACA_KEY_ID and ALPACA_SECRET_KEY for a PAPER account)
python -m pytest            # safety tests
```
Run it once each trading day, a few minutes after 9:30 ET.

## Safety rules in the bot
- Refuses any plan that needs borrowing or shorting.
- Refuses to trade on old prices, with orders already open, or when the market is closed.
- Sells first and buys only once the sells have filled.
- Stops buying if the account falls 18% from its peak, until a person reviews it. (Withdrawals also count as a fall.)
- **News guard:** waits until 10:00 on mornings with an 8:30 report (jobs, inflation, GDP), waits until 10:30 if SPY opens 3% or more away from the prior close, and stands aside if a fund is halted. It does not predict from headlines.
- The event calendar in `news_guard.py` ends **Feb 28, 2027**. After that the bot refuses to trade until it is updated.

## Before real money
Run on paper for at least 60 trading days. That proves the plumbing works and that fills cost what the test assumed. It cannot prove the edge is real; 60 days is far too short for that.
