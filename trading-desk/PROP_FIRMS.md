# Prop firms: can this make $1,000 a month?

Checked Dec 24, 2026. Firms change rules and prices often, so re-read them before paying. Research, not financial advice.

**Short answer: not on evidence I can find.** The best bot-friendly account averages about $40 a month after fees if half the tested edge survives, with roughly a 50% chance of losing money over the year.

## Who allows a bot
| Firm (50K account) | Bot allowed? | Cloud server? | Flat by (ET) |
|---|---|---|---|
| Apex | **No**, on any account. Penalty: closure and forfeiture | No | 4:59 pm |
| Take Profit Trader | **No** on funded accounts | No | - |
| Topstep | Yes, through its $29/month API | **No**: must run on your own device, and not on Live accounts | 4:10 pm |
| Lucid (Flex) | Yes | Not stated: ask | 4:45 pm |
| MyFundedFutures (Builder) | Yes, if set up as your own strategy; no high-frequency trading | Not stated: ask | 4:10 pm |
| Tradeify | Only if you can prove sole ownership and use it nowhere else | Not verified | - |
| Trade The Pool (stocks, overnight allowed) | Its own pages contradict each other | - | - |

Apex, Take Profit Trader and Tradeify pages blocked direct reading, so those rows come from search extracts of their pages.
The main strategy in this folder holds overnight, so it cannot be used at any of the futures firms above.

## What the simulator says
Rule used: "noise area" momentum on micro Nasdaq futures (2015 to Jul 2025, filled one minute late, about $2 cost per side per contract). This rule is on the **watch list, not approved**: the S&P 500 version has lost money since 2024. 4,000 simulated years per row, up to 12 tests bought per year, one account.

| Firm | Avg per month, edge as tested | Avg per month, half the edge | Lose money over the year (half edge) |
|---|---|---|---|
| Apex (by hand only) | $200 | $68 | 50% |
| MyFundedFutures Builder | $159 | $42 | 51% |
| Topstep | $160 | $25 | 57% |
| Lucid Flex | $68 | $8 | 77% |
| MyFundedFutures Rapid EOD | $64 | $0 | 87% |

Contract sizes were picked to look best on the half-edge case, so these lean optimistic. They are before tax and assume every payout is honoured.

Five linked Topstep accounts: about $916 a month as tested, $243 at half the edge, 57% chance of a losing year, and a bad year costs about $6,300 in fees.

Checks on the simulator: 23.3% pass rate for random trading against 22.3% in theory. Traders with no edge pass 11-20% of tests here; Topstep reports 16.8% for 2025.

## Why it is so hard
A "$50,000 account" is really **$2,000 of allowed loss**. One micro Nasdaq contract swings about $290 on a typical day and lost $1,641 on its worst. Trading big enough to earn $1,000 a month breaks the limit first.

## Real-world odds
- Topstep, 2025: 16.8% of tests passed; 33.3% of funded traders ever got a payout; 0.71% reached a live account. https://www.topstep.com/risk-disclosure/
- Funded accounts are mostly simulated. Apex's agreement, as indexed, says unpaid rewards are not an enforceable debt.
- Payouts are contractor income in the US: self-employment tax plus income tax.

## Ask support in writing before paying
> I'd like to run my own automated strategy on evaluation and funded accounts. It trades micro Nasdaq futures a few times a day at most and is not high-frequency. (1) May it run unattended on a cloud server I control? (2) Is it acceptable that I built it with an AI coding tool? (3) Which platform or API may it use to place orders?

## Sources
Apex https://support.apextraderfunding.com/hc/en-us/articles/31519788944411-Performance-Account-PA-and-Compliance | Topstep https://help.topstep.com/en/articles/11187768-topstepx-api-access.md | Lucid https://support.lucidtrading.com/en/articles/11404728-other-trading-activities | MyFundedFutures https://help.myfundedfutures.com/en/articles/8444599-fair-play-and-prohibited-trading-practices and https://help.myfundedfutures.com/en/articles/14290805-builder-plan-50k-a-comprehensive-guide

Code: `research/prop.py` (account rules engine), `research/firms.py` (each firm's numbers), `research/paths.py` and `research/intraday.py` (the trading rules), `research/extract.py` and `research/sip.py` (minute data and the breakout test). They expect price files that are not stored here.
