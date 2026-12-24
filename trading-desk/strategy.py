"""The trading rules. The backtest and the bot both import this file, so what is traded is what was tested.

Half the account - TREND: SPY, EFA, IEF, GLD. Hold more of what is above its level 3, 6 and 12 months ago,
    sized by risk, capped at a 10% volatility target, never levered. Five staggered tranches (each re-set every 21
    trading days) so the result does not hinge on one lucky rebalance date.
Half the account - DIPS: SPY and QQQ. Buy when a day closes in the bottom 20% of its range; sell when a day
    closes in the top 20%. Decided after the close, traded the next morning.
Whatever is not invested is parked in SGOV (0-3 month US Treasury bills). No shorting, no leverage, no options.
"""
import numpy as np
import pandas as pd

TREND = ["SPY", "EFA", "IEF", "GLD"]
DIPS = ["SPY", "QQQ"]
SYMBOLS = ["SPY", "QQQ", "EFA", "IEF", "GLD"]
PARK = "SGOV"
TREND_SHARE, DIP_SHARE = 0.5, 0.5
LOOKBACKS, VOL_DAYS, VOL_TARGET = (63, 126, 252), 63, 0.10
CYCLE, OFFSETS = 21, (0, 5, 10, 15, 20)
BUY_BELOW, SELL_ABOVE = 0.20, 0.80
ANCHOR = "2016-01-04"  # tranche calendar counts trading days from here
WARMUP = max(LOOKBACKS) + 2 * VOL_DAYS


def _day_number(index):
    return np.arange(len(index)) - index.searchsorted(pd.Timestamp(ANCHOR))


def trend_weights(close):
    c = close[TREND]
    ret = c.pct_change(fill_method=None)
    score = sum((c / c.shift(k) - 1 > 0).astype(float) for k in LOOKBACKS) / len(LOOKBACKS)
    inv = 1 / ret.rolling(VOL_DAYS).std()
    raw = inv.div(inv.sum(axis=1), axis=0) * score
    vol = (raw.shift(1) * ret).sum(axis=1, min_count=1).rolling(VOL_DAYS).std() * 252**0.5
    raw = raw.mul((VOL_TARGET / vol).clip(upper=1), axis=0)
    day = _day_number(close.index) % CYCLE
    return sum(raw.where(pd.Series(day == o, index=close.index), axis=0).ffill() for o in OFFSETS) / len(OFFSETS)


def dip_positions(high, low, close):
    out = {}
    for s in DIPS:
        ibs = ((close[s] - low[s]) / (high[s] - low[s]).replace(0, np.nan)).fillna(0.5)
        state = pd.Series(np.nan, index=close.index)
        state[ibs < BUY_BELOW], state[ibs > SELL_ABOVE] = 1.0, 0.0
        out[s] = state.ffill().fillna(0.0)
    return pd.DataFrame(out)


def targets(high, low, close):
    """Fraction of the account wanted in each symbol, known once that day's bar is complete."""
    w = (TREND_SHARE * trend_weights(close)).reindex(columns=SYMBOLS).fillna(0.0)
    return w.add(DIP_SHARE / len(DIPS) * dip_positions(high, low, close), fill_value=0.0)[SYMBOLS]
