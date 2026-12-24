"""News desk for the bot. Plain code, no AI calls, so it costs nothing to run.
It never predicts direction. It answers one question: is now a bad time to send orders?"""
import datetime as dt
import re
import urllib.request
from zoneinfo import ZoneInfo

ET = ZoneInfo("America/New_York")
# Official schedules checked 2026-12-24 (federalreserve.gov, bls.gov, bea.gov, nyse.com). Extend before VALID_TO.
VALID_TO = dt.date(2027, 2, 28)
EVENTS = {  # date: (time ET, what)
    "2026-12-30": ("14:00", "Fed minutes"), "2027-01-05": ("10:00", "JOLTS"), "2027-01-08": ("08:30", "Jobs report"),
    "2027-01-13": ("08:30", "CPI inflation"), "2027-01-14": ("08:30", "PPI"), "2027-01-27": ("14:00", "Fed decision"),
    "2027-01-28": ("08:30", "GDP + PCE"), "2027-01-29": ("08:30", "Employment costs"), "2027-02-02": ("10:00", "JOLTS"),
    "2027-02-05": ("08:30", "Jobs report"), "2027-02-11": ("08:30", "CPI inflation"), "2027-02-12": ("08:30", "PPI"),
    "2027-02-25": ("08:30", "GDP + PCE")}
FEEDS = {"halts": "http://www.nasdaqtrader.com/rss.aspx?feed=tradehalts", "fed": "https://www.federalreserve.gov/feeds/press_monetary.xml"}


def _get(url):
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (compatible; market-guard/1.0)"})
    with urllib.request.urlopen(req, timeout=15) as r:
        return r.read().decode("utf-8", "replace")


def halted(symbols, fetch=_get):
    """Symbols on today's halt list with no resumption time yet."""
    out = set()
    for item in re.findall(r"<item>(.*?)</item>", fetch(FEEDS["halts"]), re.S):
        sym = re.search(r"<ndaq:IssueSymbol>\s*(.*?)\s*</ndaq:IssueSymbol>", item)
        resumed = re.search(r"<ndaq:ResumptionTradeTime>\s*(\d[\d:]*)\s*</ndaq:ResumptionTradeTime>", item)
        if sym and sym.group(1) in symbols and not resumed:
            out.add(sym.group(1))
    return out


def check(now=None, symbols=(), overnight_gap=0.0, fetch=_get):
    """Returns (ok_to_trade, wait_until, notes). wait_until is None unless a later start is advised."""
    now = now or dt.datetime.now(ET)
    notes, ok, wait = [], True, None
    at = lambda hhmm: now.replace(hour=int(hhmm[:2]), minute=int(hhmm[3:]), second=0, microsecond=0)
    if now.date() > VALID_TO:
        return False, None, [f"Event calendar ran out on {VALID_TO}. Update EVENTS in news_guard.py before trading."]
    ev = EVENTS.get(now.date().isoformat())
    if ev:
        notes.append(f"Scheduled today: {ev[1]} at {ev[0]} ET")
        t = at(ev[0])
        if ev[0] < "09:30":
            wait = at("10:00")                                            # let the opening reaction settle
        elif t - dt.timedelta(minutes=15) <= now <= t + dt.timedelta(minutes=15):
            wait = t + dt.timedelta(minutes=15)
    if abs(overnight_gap) >= 0.03:
        notes.append(f"Shock: SPY opened {overnight_gap:+.1%} from yesterday's close. Waiting until 10:30 for spreads to calm.")
        wait = max(filter(None, [wait, at("10:30")]))
    if wait and now >= wait:
        wait = None
    try:
        h = halted(set(symbols), fetch)
        if h:
            ok = False
            notes.append("Trading halted in " + ", ".join(sorted(h)))
    except Exception as e:                                                 # a dead feed is a warning, not a green light we hide
        notes.append(f"WARNING: could not read the halt feed ({type(e).__name__})")
    return ok, wait, notes


def fed_headlines(n=3, fetch=_get):
    items = re.findall(r"<item>.*?<title>(.*?)</title>.*?<pubDate>(.*?)</pubDate>", fetch(FEEDS["fed"]), re.S)
    clean = lambda s: re.sub(r"<!\[CDATA\[|\]\]>", "", s).strip()
    return [f"{clean(d)[:16]}: {clean(t)}" for t, d in items[:n]]
