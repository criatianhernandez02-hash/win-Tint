import datetime as dt, pathlib, sys
import numpy as np, pandas as pd, pytest
sys.path.insert(0, str(pathlib.Path(__file__).parents[1]))
import bot, news_guard as ng, strategy as st


@pytest.fixture(scope="module")
def bars():
    rng = np.random.default_rng(7); idx = pd.bdate_range("2014-01-02", periods=1500)
    c = pd.DataFrame(100 * np.exp(np.cumsum(rng.normal(3e-4, .01, (1500, 5)), 0)), idx, st.SYMBOLS)
    return c * (1 + rng.uniform(0, .01, c.shape)), c * (1 - rng.uniform(0, .01, c.shape)), c


def test_no_lookahead(bars):
    h, l, c = bars; full = st.targets(h, l, c)
    for t in (700, 901, 1100, 1333, 1499):
        pd.testing.assert_series_equal(st.targets(h[:t], l[:t], c[:t]).iloc[-1], full.iloc[t - 1])


def test_never_levered_or_short(bars):
    w = st.targets(*bars).iloc[st.WARMUP + 21:]
    assert (w >= 0).all().all() and w.sum(axis=1).max() <= 1 + 1e-9


def test_dip_rule():
    i = pd.bdate_range("2024-01-01", periods=4); hi, lo = [pd.DataFrame({s: v for s in st.DIPS}, i, dtype=float) for v in (10, 0)]
    c = pd.DataFrame({s: [5, 1, 5, 9] for s in st.DIPS}, i, dtype=float)
    assert st.dip_positions(hi, lo, c)["SPY"].tolist() == [0, 1, 1, 0]


def test_plan_sells_first_and_skips_crumbs():
    w = pd.Series({"SPY": .5, "QQQ": 0, "EFA": .1, "IEF": .1, "GLD": 0}, dtype=float)
    o = bot.plan(w, 10_000, {"QQQ": 2_500, "EFA": 1_000})
    assert o[0] == ("QQQ", "close", 2_500) and [x[0] for x in o] == ["QQQ", "SPY", "IEF"]


@pytest.mark.parametrize("w", [{"SPY": 1.2}, {"SPY": -.1}])
def test_plan_refuses_leverage_and_shorts(w):
    with pytest.raises(ValueError): bot.plan(pd.Series(w).reindex(st.SYMBOLS).fillna(0), 1000, {})


def test_bot_has_no_live_url():
    assert "https://api.alpaca.markets" not in pathlib.Path(bot.__file__).read_text()


at = lambda s: dt.datetime.fromisoformat(s).replace(tzinfo=ng.ET)
quiet = lambda url: "<rss></rss>"


def test_guard_waits_on_cpi_day():
    ok, wait, notes = ng.check(at("2027-01-13T09:35"), fetch=quiet)
    assert ok and wait.hour == 10 and "CPI" in notes[0]
    assert ng.check(at("2027-01-12T09:35"), fetch=quiet) == (True, None, [])


def test_guard_shock_halt_stale_calendar_and_dead_feed():
    assert ng.check(at("2027-01-12T09:35"), overnight_gap=-.05, fetch=quiet)[1].strftime("%H:%M") == "10:30"
    halt = lambda u: "<item><ndaq:IssueSymbol>SPY</ndaq:IssueSymbol><ndaq:ResumptionTradeTime></ndaq:ResumptionTradeTime></item>"
    assert ng.check(at("2027-01-12T09:35"), ["SPY"], fetch=halt)[0] is False
    assert ng.check(at("2027-03-01T09:35"), fetch=quiet)[0] is False
    def dead(u): raise OSError
    assert "WARNING" in ng.check(at("2027-01-12T09:35"), fetch=dead)[2][0]


def test_idle_money_is_parked_and_total_is_one():
    w = bot.with_parking(pd.Series({"SPY": .3, "QQQ": .25, "EFA": 0, "IEF": .1, "GLD": 0}, dtype=float))
    assert w.sum() == pytest.approx(1) and w["SGOV"] == pytest.approx(.35)
    assert bot.plan(w, 10_000, {})[-1][0] == "SGOV"


class FakeBroker:
    """Drives bot.main() end to end without a network."""
    def __init__(self, equity, peak, price): self.e, self.p, self.px, self.sent = equity, peak, price, []
    def call(self, m, path, **k): return {"/account": {"equity": self.e}, "/clock": {"is_open": True}, "/orders": [], "/positions": [{"symbol": "GLD", "market_value": 3000}]}[path]
    def peak(self, e): return self.p
    def last_price(self, s): return self.px
    def send(self, s, side, usd, day): self.sent.append((s, side)); return s
    def wait_filled(self, ids, secs=90): return True


def _run(monkeypatch, tmp_path, bars, broker, halted=False):
    h, l, c = bars; d = pd.concat({"High": h, "Low": l, "Close": c}, axis=1); slept = []
    monkeypatch.setattr(bot, "history", lambda t: d); monkeypatch.setattr(bot, "fresh", lambda *a: True); monkeypatch.setattr(bot, "Alpaca", lambda: broker)
    monkeypatch.setattr(bot, "HERE", tmp_path); monkeypatch.setattr(bot.time, "sleep", slept.append); monkeypatch.setattr(sys, "argv", ["bot.py", "--paper"])
    monkeypatch.setattr(ng, "halted", lambda s, f=None: {"SPY"} if halted else set())
    try: bot.main()
    except SystemExit: pass
    return slept


def test_main_sells_before_buys(monkeypatch, tmp_path, bars):
    b = FakeBroker(10_000, 10_000, float(bars[2]["SPY"].iloc[-1])); _run(monkeypatch, tmp_path, bars, b)
    sides = [x[1] for x in b.sent]; assert b.sent and sides == sorted(sides, key=lambda s: s == "buy")


def test_main_drawdown_halt_never_buys(monkeypatch, tmp_path, bars):
    b = FakeBroker(8_000, 10_000, float(bars[2]["SPY"].iloc[-1])); _run(monkeypatch, tmp_path, bars, b)
    assert all(side != "buy" for _, side in b.sent)


def test_main_sends_nothing_when_halted(monkeypatch, tmp_path, bars):
    b = FakeBroker(10_000, 10_000, float(bars[2]["SPY"].iloc[-1])); _run(monkeypatch, tmp_path, bars, b, halted=True)
    assert b.sent == []
