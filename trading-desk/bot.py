"""Run once each trading morning, a few minutes after 9:30 ET.
    python bot.py                show today's plan, send nothing (works without any account)
    python bot.py --paper        place the orders in an Alpaca PAPER account (pretend money)
Paper keys come from ALPACA_KEY_ID and ALPACA_SECRET_KEY. This file cannot reach a real-money account: only the paper URL is in it."""
import argparse
import csv
import datetime as dt
import os
import pathlib
import sys
import time

import pandas as pd
import requests

import news_guard as ng
import strategy as st

PAPER = "https://paper-api.alpaca.markets/v2"
HERE = pathlib.Path(__file__).parent
MIN_TRADE = 0.01       # skip changes under 1% of the account
MAX_GROSS = 1.00       # never more than the account holds: no borrowing
CASH_BUFFER = 0.01
HALT_DRAWDOWN = 0.18   # worse than the 2007-2026 test (15%): stop buying, get a human. Withdrawals also look like losses here.


def history(today):
    """Completed daily bars only, adjusted for splits and dividends."""
    import yfinance as yf
    d = yf.download(st.SYMBOLS, start="2014-01-01", auto_adjust=True, progress=False)
    d = d.loc[d["Close"][st.SYMBOLS].dropna().index]
    return d[d.index.date < today]


def fresh(last_bar, today):
    """The newest completed bar must be the previous exchange session."""
    import pandas_market_calendars as mcal
    s = mcal.get_calendar("NYSE").schedule(str(today - dt.timedelta(days=10)), str(today - dt.timedelta(days=1)))
    return s.index[-1].date() == last_bar


def with_parking(weights):
    """Add the T-bill fund as the home for idle money, leaving a small cash buffer."""
    w = weights.reindex(st.SYMBOLS).copy()
    w[st.PARK] = max(0.0, 1 - w.sum())
    return w


def plan(weights, equity, held):
    """Orders as (symbol, side, dollars), sells first. held = {symbol: market value}."""
    if weights.sum() > MAX_GROSS + 1e-9 or (weights < 0).any():
        raise ValueError(f"Refusing weights that need borrowing or shorting: {weights.to_dict()}")
    out = []
    for s in weights.index:
        want, have = float(weights[s]) * equity * (1 - CASH_BUFFER), held.get(s, 0.0)
        if want == 0 and have > 0:
            out.append((s, "close", have))
        elif abs(want - have) >= max(MIN_TRADE * equity, 1.0):
            out.append((s, "buy" if want > have else "sell", round(abs(want - have), 2)))
    return sorted(out, key=lambda x: x[1] == "buy")


class Alpaca:
    def __init__(self):
        k, s = os.environ.get("ALPACA_KEY_ID"), os.environ.get("ALPACA_SECRET_KEY")
        if not (k and s):
            sys.exit("No paper keys found. Set ALPACA_KEY_ID and ALPACA_SECRET_KEY, or run without --paper to just see the plan.")
        self.s = requests.Session(); self.s.headers.update({"APCA-API-KEY-ID": k, "APCA-API-SECRET-KEY": s})

    def call(self, method, path, **kw):
        r = self.s.request(method, PAPER + path, timeout=20, **kw)
        if r.status_code >= 400:
            raise RuntimeError(f"Alpaca {method} {path}: {r.status_code} {r.text[:200]}")
        return r.json() if r.text else {}

    def peak(self, equity):
        h = self.call("GET", "/account/portfolio/history", params={"period": "all", "timeframe": "1D"})
        return max([equity] + [e for e in h.get("equity", []) if e])

    def send(self, sym, side, dollars, day):
        """The order id is fixed per day, symbol and side, so a re-run cannot double an order."""
        if side == "close":
            return self.call("DELETE", f"/positions/{sym}")["id"]
        return self.call("POST", "/orders", json={"symbol": sym, "side": side, "type": "market", "time_in_force": "day",
                         "notional": str(dollars), "client_order_id": f"desk-{day}-{sym}-{side}"})["id"]

    def last_price(self, sym):
        r = self.s.get(f"https://data.alpaca.markets/v2/stocks/{sym}/trades/latest", params={"feed": "iex"}, timeout=20); r.raise_for_status()
        return float(r.json()["trade"]["p"])

    def wait_filled(self, ids, secs=90):
        end = time.time() + secs
        while ids and time.time() < end:
            ids = [i for i in ids if self.call("GET", f"/orders/{i}")["status"] not in ("filled", "canceled", "expired", "rejected")]
            if ids: time.sleep(2)
        return not ids


def journal(row):
    f = HERE / "journal.csv"; new = not f.exists()
    with f.open("a", newline="") as fh:
        w = csv.writer(fh)
        if new: w.writerow(["time_et", "mode", "equity", "targets", "orders", "notes"])
        w.writerow(row)


def main():
    a = argparse.ArgumentParser(); a.add_argument("--paper", action="store_true"); a.add_argument("--equity", type=float, default=10_000, help="pretend size for the plan view")
    a = a.parse_args()
    now = dt.datetime.now(ng.ET); bars = history(now.date()); last = bars.index[-1].date()
    W = with_parking(st.targets(bars["High"], bars["Low"], bars["Close"]).iloc[-1]); owned = set(W.index); gap = 0.0
    notes, broker, held, equity, can_buy = [], None, {}, a.equity, True
    if not fresh(last, now.date()):
        sys.exit(f"STOP: newest price bar is {last}, which is not the previous session. No orders on stale data.")
    if a.paper:
        broker = Alpaca(); acct = broker.call("GET", "/account"); equity = float(acct["equity"])
        if not broker.call("GET", "/clock")["is_open"]: sys.exit("Market is closed. Nothing sent.")
        if acct.get("trading_blocked") or acct.get("account_blocked"): sys.exit("STOP: the broker has blocked this account.")
        if broker.call("GET", "/orders", params={"status": "open"}): sys.exit("STOP: orders are already open. Not adding more.")
        held = {p["symbol"]: float(p["market_value"]) for p in broker.call("GET", "/positions")}
        extra = set(held) - owned
        if extra: notes.append(f"Ignoring positions the bot does not own: {sorted(extra)}"); held = {k: v for k, v in held.items() if k in owned}
        gap = broker.last_price("SPY") / float(bars["Close"]["SPY"].iloc[-1]) - 1
        drop = 1 - equity / broker.peak(equity)
        if drop >= HALT_DRAWDOWN: can_buy = False; notes.append(f"HALT: account is {drop:.0%} below its peak. Selling only until a person reviews it.")
    ok, wait, n = ng.check(now, owned, gap); notes += n
    orders = plan(W, equity, held)
    if not can_buy: orders = [x for x in orders if x[1] != "buy"]
    print(f"{now:%a %b %d %Y %H:%M} ET | prices through {last} | account ${equity:,.0f}")
    print("Target mix: " + ", ".join(f"{s} {W[s]:.1%}" for s in W.index if W[s] > 0))
    for s, side, usd in orders: print(f"  {side.upper():5s} {s}  ${usd:,.2f}")
    if not orders: print("  No trades needed today.")
    for x in notes: print("  note:", x)
    if broker and orders:
        if not ok: sys.exit("News guard says stand aside. Nothing sent.")
        if wait: print(f"  News guard: waiting until {wait:%H:%M} ET"); time.sleep(max(0, (wait - dt.datetime.now(ng.ET)).total_seconds()))
        sells = [broker.send(*o, now.date()) for o in orders if o[1] != "buy"]
        if not broker.wait_filled(sells): sys.exit("STOP: sells did not fill in time, so no buys were sent. Check the account.")
        buys = [broker.send(*o, now.date()) for o in orders if o[1] == "buy"]
        print("  Orders filled." if broker.wait_filled(buys) else "  WARNING: some buys are still open. Check the account.")
    journal([now.isoformat(timespec="seconds"), "paper" if broker else "plan", round(equity, 2), {k: round(float(v), 4) for k, v in W.items()}, orders, " | ".join(notes)])


if __name__ == "__main__":
    main()
