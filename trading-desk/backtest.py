"""Full-account simulation: signal after day t's close, trade at day t+1's open, weights drift, costs on every trade.
    python backtest.py [--cost-bps 3] [--no-cash-yield] [--start 2007-01-03]"""
import argparse
import numpy as np
import pandas as pd
import strategy as st

MIN_TRADE = 0.01  # ignore changes smaller than 1% of the account
PARK_FEE, PARK_COST_BPS = 0.0009 / 252, 1.0  # T-bill fund: yearly fee, and cost of moving in and out of it


def load(start="2003-01-01"):
    import yfinance as yf
    d = yf.download(st.SYMBOLS + ["^IRX"], start=start, auto_adjust=True, progress=False)
    idx = d["Close"][st.SYMBOLS].dropna().index
    d = d.loc[idx]
    return d["Open"], d["High"], d["Low"], d["Close"], d["Close"]["^IRX"].ffill() / 100 / 252


def simulate(o, h, l, c, cash_rate, cost_bps=3.0, start="2007-01-03", cash_yield=True, W=None):
    W = st.targets(h, l, c) if W is None else W
    O, T = o[st.SYMBOLS].values, W[st.SYMBOLS].values
    rf = cash_rate.values - PARK_FEE if cash_yield else np.zeros(len(o))
    eq, held, curve, turn = 1.0, np.zeros(len(st.SYMBOLS)), {}, 0.0
    for t in range(o.index.searchsorted(pd.Timestamp(start)), len(o)):
        cash = eq - held.sum()
        held = held * O[t] / O[t - 1]
        eq = held.sum() + cash * (1 + rf[t - 1])
        want = T[t - 1] * eq                         # decided on yesterday's completed bar
        d = np.where((np.abs(want - held) >= MIN_TRADE * eq) | ((want == 0) & (held > 0)), want - held, 0.0)
        fee = np.abs(d).sum() * cost_bps / 1e4 + (abs(d.sum()) * PARK_COST_BPS / 1e4 if cash_yield else 0)
        turn += np.abs(d).sum() / eq
        held, eq = held + d, eq - fee
        curve[o.index[t]] = eq
    return pd.Series(curve), turn


def stats(eq, cash_rate):
    r = eq.pct_change().dropna()
    x = r - cash_rate.reindex(r.index)
    yr = (1 + r).groupby(r.index.year).prod() - 1
    mo = (1 + r).groupby([r.index.year, r.index.month]).prod() - 1
    return {"CAGR %": 100 * ((eq.iloc[-1] / eq.iloc[0]) ** (252 / len(r)) - 1), "Sharpe (excess)": x.mean() / x.std() * 252**0.5,
            "Max drop %": 100 * (eq / eq.cummax() - 1).min(), "Worst year %": 100 * yr.min(), "Years up %": 100 * (yr > 0).mean(),
            "Months up %": 100 * (mo > 0).mean(), "Days up %": 100 * (r > 0).mean()}


if __name__ == "__main__":
    a = argparse.ArgumentParser()
    a.add_argument("--cost-bps", type=float, default=3.0); a.add_argument("--no-cash-yield", action="store_true"); a.add_argument("--start", default="2007-01-03")
    a = a.parse_args()
    o, h, l, c, rf = load()
    eq, turn = simulate(o, h, l, c, rf, a.cost_bps, a.start, not a.no_cash_yield)
    spy = (o["SPY"] / o["SPY"].loc[eq.index[0]]).loc[eq.index]
    T = pd.DataFrame({"Strategy": stats(eq, rf), "SPY buy & hold": stats(spy, rf)}).T
    print(T.round(2).to_string()); print(f"\nTurnover: {turn / (len(eq) / 252):.0f}x the account per year")
    y = pd.DataFrame({"Strategy": eq, "SPY": spy}).groupby(eq.index.year).last(); y.loc[eq.index[0].year - 1] = [1.0, 1.0]
    print((100 * y.sort_index().pct_change().dropna()).round(1).T.to_string())
