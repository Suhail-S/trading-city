# Practitioner backtests and tracked records: intraday LONG 0DTE/1DTE option strategies on SPY / QQQ / IWM (ORB, VWAP, EMA, trend-confirmation entries)

Research date: 2026-10-08. Scope: long-option (debit) intraday strategies only; short-premium results are noted only as contrast. Source-type labels used throughout: **[VENDOR]** = platform/marketing content, **[BLOG]** = hobbyist/individual blog or Substack, **[CODE]** = public code the result can in principle be reproduced from, **[PAPER]** = working paper / preprint, **[FORUM]** = community/forum post.

---

## Key question 1: Which ORB / VWAP / EMA long-option backtests on SPY/QQQ report results, and what are the numbers?

### Takeaway
Only a handful of published backtests actually use *option prices* (not underlying prices) for an intraday long-option entry rule, and almost all of them are opening-range-breakout tests. The only fully-specified, numbers-complete long-option ORB backtest found is Options Cafe's SPY 5-minute ORB (303 trades, 41.3% win rate, PF 1.40, +59% over ~2 years, mid-price fills, no slippage). No published backtest with full statistics was found for VWAP-cross/reclaim or EMA-cross (9/21, 9/50, 50) entries on 0DTE options; the only code implementing those rules (PCnslt, zdte-bots, Trading City, stewchains) either reports no results or reports a *losing* result.

### Cited Findings

**Options Cafe — SPY 0DTE 5-minute ORB, long ATM call/put [BLOG, partly CODE (AI-generated Python, not published as a repo)]**
- Sample: Feb 2024 to early Mar 2026, $25K start; 303 trades (Mon/Wed/Fri only); 125 wins / 178 losses; win rate 41.25%; avg win $417.66; avg loss $209.82; payoff ratio 1.99x; profit factor 1.40; net P&L +$14,860 (+59.4%); max drawdown $2,611 (7.60%); avg hold 92 minutes; avg breakout 7.4 minutes after the open — [Options Cafe ORB backtest](https://options.cafe/blog/0dte-opening-range-breakout-strategy-spy-backtested-results/)
- Rules: opening range = 9:30–9:35 ET high/low of SPY; first breakout only, $0.00 buffer; above high buys ATM 0DTE call, below low buys ATM 0DTE put; ATM = nearest $1 strike; flat $500 per trade (contracts = $500 / option price, ~2% of account); profit target +100% of entry premium; stop −50% of entry premium; time stop 3:30 PM ET; Mon/Wed/Fri only; max one trade per day — [Options Cafe ORB backtest](https://options.cafe/blog/0dte-opening-range-breakout-strategy-spy-backtested-results/)
- Exit breakdown: profit-target exits 120 (all wins, +$51,599); stop-loss exits 174 (all losses, −$37,185); time-stop exits 9 (5 wins / 4 losses, +$446) — [Options Cafe ORB backtest](https://options.cafe/blog/0dte-opening-range-breakout-strategy-spy-backtested-results/)
- Calls vs puts: calls 175 trades, 71 wins (40.57%), +$7,454; puts 128 trades, 54 wins (42.19%), +$7,406 — [Options Cafe ORB backtest](https://options.cafe/blog/0dte-opening-range-breakout-strategy-spy-backtested-results/)
- Day of week: Mon 97 trades / 42.27% / +$5,348; Wed 103 / 41.75% / +$5,155; Fri 103 / 39.81% / +$4,356. Tue+Thu added 200+ trades but only ~$1,300 combined — [Options Cafe ORB backtest](https://options.cafe/blog/0dte-opening-range-breakout-strategy-spy-backtested-results/)
- Yearly: 2024: 130 trades / 55 wins / +$7,389; 2025: 149 / 57 / +$4,444; 2026 YTD (to early Mar): 24 / 13 / +$3,027. Six losing months out of ~25 — [Options Cafe ORB backtest](https://options.cafe/blog/0dte-opening-range-breakout-strategy-spy-backtested-results/)
- Opening-range-length sweep (other params fixed): 5 min $13,792 / +55.2% / 7.6% DD; 10 min $9,415 / 37.7% / 9.2%; 15 min $7,312 / 29.2% / 10.8%; 20 min $6,105 / 24.4% / 11.5%; 30 min $4,221 / 16.9% / 12.1%; 45 min $2,847 / 11.4% / 13.0% — [Options Cafe ORB backtest](https://options.cafe/blog/0dte-opening-range-breakout-strategy-spy-backtested-results/)
- Parameter-stacking result (105 configurations over 8 dimensions): 5m ORB + MWF (simple) $13,792 / 55.2% / 7.6% DD; 5m + tighter stop + MWF $11,419 / 45.7% / 10.7%; 5m + tighter stop + buffer + MWF $7,593 / 30.4% / 11.7%; all "best" params combined $5,710 / 22.8% / 12.1%. A 40% stop, a $0.20 breakout buffer and a 2:00 PM time stop each looked better *in isolation* but worse when stacked — [Options Cafe ORB backtest](https://options.cafe/blog/0dte-opening-range-breakout-strategy-spy-backtested-results/)
- Fill model: real 1-minute option bars from Massive (formerly Polygon.io); fills at the 1-minute bar close as a mid-price proxy; if stop and target could both be hit in the same bar the loss is recorded; no commissions, no slippage, no bid/ask modelled; author estimates 0DTE SPY spreads of $0.02–0.05 and that spreads could cut returns 10–20% — [Options Cafe ORB backtest](https://options.cafe/blog/0dte-opening-range-breakout-strategy-spy-backtested-results/)
- Companion write-up (earlier version): prototype ORB result 299 trades, 42.5% win rate, +62.78%; the "optimized" final was +55.2%; 5-min range "nearly doubled the returns" vs 15/30-min; the same author's prototype of "pre-holiday drift 0DTE calls" lost (20 trades, 35% win rate, −4.63%) — [Options Cafe AI backtest write-up](https://options.cafe/blog/how-i-used-ai-to-build-and-backtest-a-0dte-options-strategy/)
- Status: not traded live; author in paper/forward test, first weeks "roughly 40% win rate" — [Options Cafe ORB backtest](https://options.cafe/blog/0dte-opening-range-breakout-strategy-spy-backtested-results/)

**Lay Quant (Substack) — 0DTE ORB long options via Option Alpha backtester, later own Python backtest [BLOG, backtests run on VENDOR tool; the revised version has code described but not published]**
- Original rules: opening range = first 5 minutes; entry on first break above high (call) / below low (put) **and VIX below its prior close** at the breakout; 0DTE option closest to 0.70 delta; entry window 9:36 AM–3:50 PM ET; stop 25% (no profit target); close 3:55 PM ET; one entry per day, one contract; no FOMC days — [Lay Quant ORB post](https://layquant.substack.com/p/orbs-day-trading-and-trying-to-make)
- Results by underlying (3+ years, "since 2022"): QQQ best and most consistent, ~$19K profit on single contracts; SPY/SPX/XSP "similar, but lower"; IWM "barely profitable"; TLT per-trade profitability near SPY but fewer expirations; GLD "barely profitable". Exact trade counts, win rates and drawdowns were only in screenshots — [Lay Quant ORB post](https://layquant.substack.com/p/orbs-day-trading-and-trying-to-make)
- Correction ("emergency update"): a reader found the linked Option Alpha backtests no longer matched; the author traced it to a data-leakage problem in Option Alpha's then-new ORB backtester; corrected returns were "cut by more than half", roughly $5K/yr to $2.5K/yr; the original had been described as profit factor above 2 — [Lay Quant emergency QQQ ORB update](https://layquant.substack.com/p/emergency-qqq-orb-strategy-update)
- Revised QQQ ORB (own backtest, Polygon + Financial Modeling Prep data, ~2022-01-01 to 2025-07-10): opening range 9:30–9:45 ET (author says 5-min range was "too small for options"); 1-minute close above OR high → call, below OR low → put, VIX down from prior close; strike at least $2 ITM beyond QQQ price; **50% trailing stop** replacing the 25% fixed stop; close 3:55 PM; **$0.02 slippage on entry and on exit**. Author's conclusion: "no data edge" found in the corrected backtest, but put into production 15 Jul 2025 anyway because the trailing stop reduces mental strain and risk-adjusted metrics were slightly better — [Lay Quant emergency QQQ ORB update](https://layquant.substack.com/p/emergency-qqq-orb-strategy-update)
- Live: Feb 2026 QQQ long-option ORB made $1,070 across 10 trades, most of it on 2/11–2/12, then losses eroded it ("a bunch of small losses, and a couple of big wins"); a separate Tue+Fri SPY long-call idea went −$20 over 3 trades — [Lay Quant March 2026 update](https://layquant.substack.com/p/march-2026-update-and-some-orb-alternates)

**Option Alpha — ORB backtests [VENDOR]; published numbers are SHORT premium (contrast only)**
- SPX 0DTE $15-wide credit spreads sold in the breakout direction, held to expiry, no stop/target, one trade/day, no entries after 12:00 PM, min range width 0.2%: 60-min range P/L $23,387, win rate 89.4%, avg $39/trade, PF 1.44, max DD −$3,453; 30-min $19,555 / 82.6% / $31 / 1.19 / −$8,306; 15-min $19,053 / 78.1% / $35 / 1.17 / −$7,602. Period and trade counts not stated — [Option Alpha ORB blog](https://optionalpha.com/blog/opening-range-breakout-0dte-options-trading-strategy-explained)
- Option Alpha's backtester supports long calls/puts on SPX, SPY, QQQ, IWM, XSP (and GLD, TLT for ORB) using 1-minute historical option data, with 5/10/15/30/60-minute ranges, min-range-width and no-entry-cutoff filters — [Option Alpha ORB blog](https://optionalpha.com/blog/opening-range-breakout-0dte-options-trading-strategy-explained); [Option Alpha backtester](https://optionalpha.com/backtester)
- Option Alpha's only published long-call-spread result found: SPY long call spread, 1-market-day expiry, 0.81/0.76 delta legs, 3 years: total P/L −$7,600 on $20,100 capital at risk, win rate 73.9%, profit factor 0.92, max DD ~$15,190, fees ~$630 — [Option Alpha SPY long call spread backtest](https://app.optionalpha.com/zdte/backtester/test/ZT31747693757129686177) (page is JS-rendered; figures from search snippet)
- Option Alpha's 230k-trade 0DTE performance study covers only iron condors/butterflies/credit spreads; no long-option statistics; short call spreads on an SMA5 buy signal / short put spreads on an SMA5 sell signal had PF > 2.0 and win rate > 75% (~17% of trades); Monday most profitable, Tue/Thu/Fri negative; SPY = 81% of trades, SPY+QQQ+IWM = 98% — [Option Alpha 0DTE performance](https://optionalpha.com/blog/0dte-options-strategy-performance)

**Quantish — SPX 60-min ORB [BLOG + CODE on QuantConnect LEAN]; credit spreads (contrast only)**
- $15-wide SPX 0DTE credit spreads sold in breakout direction, 60-min range on 5-min candles, min 0.2% range, breakout 10:30–12:00 only, hold to expiry, skip FOMC: May 2022–Aug 2025, 661 trades, win rate 86.99%, PF 1.3, 17x on $50K with 10 spreads; pre-2022 (2015–Apr 2022) "inconsistent performance and deep drawdowns" — [Quantish ORB](https://blog.quantish.io/2025/09/09/0dte-spx-opening-range-breakouts/)
- Refinement: excluding Wednesday and Friday cut trades 603 → 363, raised Sharpe 1.254 → 2.258, cut max DD 46.0% → 23.7% (20% of $10K risked per trade); Wednesday losses concentrated in high-VIX, Friday losses in low-VIX — [Quantish refinement](https://blog.quantish.io/2025/09/24/refining-the-0dte-spx-breakout-strategy/)

**Justin Chuk — SSRN "Regime-Conditional Alpha in SPY 0DTE Opening Range Breakout Strategies" [PAPER, Monte Carlo simulation, not a price-history backtest]**
- SPY 0DTE *debit vertical spreads* on a 5-minute ORB; Monte Carlo calibrated to "empirically documented parameters" over 756 potential trading days (2022–2025), 214 filtered trades; unfiltered simulated win rate 46.8%; three-factor filter (Mon/Wed/Fri, VIX 15–25, exclude macro-event days) → 65.4% (95% Wilson CI 58.8–71.5%); breakeven win rate 66.7% under fixed +25%/−50% exits, i.e. the filtered edge is at the margin of viability; long strike 0.96–2.00 dollars from the breakout level gave best simulated EV ($1.61–$4.40/trade) vs −$11.11 for nearest-strike entry; EV stays within $2 of zero across practical slippage levels — [SSRN abstract via search](https://papers.ssrn.com/sol3/papers.cfm?abstract_id=6355218) (PDF returned HTTP 403; numbers come from the abstract as surfaced in search)
- Author's trading-site rules: 5-min OR; enter after a clean break on above-average volume that holds; bull call debit spread 1–2 strikes above breakout; +25% target, −50% stop (or close back inside range); 3:30 PM time stop — [justinchuktrading.com](https://justinchuktrading.com/)

**Concretum Group / Zarattini & Aziz — ORB on QQQ shares [PAPER + CODE]; NOT options (contrast / methodology only)**
- 5-minute "ORB" on QQQ 2016–2023: 33% annualized alpha net of commissions; the entry is at the open of the second 5-min candle in the direction of the first candle with an opening-range stop (not a later breakout); returns depend heavily on leverage (TQQQ variant +1,484%) — [Concretum ORB research](https://concretumgroup.com/can-day-trading-really-be-profitable/); Python/Polygon implementation is share-based with per-share commission and 1% equity risk per trade, no options — [Concretum ORB Python](https://concretumgroup.com/backtesting-the-opening-range-breakout-orb-strategy-using-polygon-io/)

**Vilkov — "0DTE Trading Rules: Tail Risk, Implementation, and Tactical Timing" [PAPER + CODE replication package]; SPXW, hold-to-close, not intraday-timed**
- Sample Sept 2016–Jan 2026, SPXW 0DTE; main entry 10:00 ET held to 16:00 ET close, with appendix entries at 13:00, 15:00 and prior-day 16:00 — qualitative findings unchanged across entry times; no intraday exit rules tested — [vilkovgr annotated paper](https://github.com/vilkovgr/0dte-strategies/blob/main/docs/paper/paper-annotated.md)
- Long single options: "ATM-to-OTM calls and most puts lose on average"; mean returns often not statistically distinct from zero; "for ATM-long directional spreads, median PNL is typically negative"; ITM long legs give symmetric distributions with means near zero — [vilkovgr annotated paper](https://github.com/vilkovgr/0dte-strategies/blob/main/docs/paper/paper-annotated.md)
- Cost model: half the observed bid-ask spread per leg at entry plus 0.5 bp; a unit-scale error (half-spread charged at 0.022 bp instead of 2.2 bp) was corrected and after correction "no strategy or basket retains a positive net Sharpe ratio" — [vilkovgr repo README](https://github.com/vilkovgr/0dte-strategies)

**PCnslt/odte-spy-bot — directional 0DTE SPY long premium with ML + regime signals [CODE, results published, negative]**
- Fills against real Polygon.io historical 0DTE option bars ("no Black–Scholes"), slippage + $0.65/leg commission, walk-forward 20/5 train/test over 180 days: selective breakout-required variant 18 trades, 38.9% win rate, PF 0.77, ~−3%; higher-frequency long-premium variant 292 trades, 33.9% win rate, PF 0.58, −$9,621 on $10K (−$32.95/trade), Sharpe −4.07, 20 of 21 folds negative. Author's verdict: "the strategy has NO EDGE, and we proved it … Do not trade it." Max DD not reported — [PCnslt/odte-spy-bot](https://github.com/PCnslt/odte-spy-bot)

**TrueLiesBot (UshopWell) — SPY/QQQ 0DTE scalper [BLOG, unverified]**
- Entry when Boom Hunter + Hull Suite + Volatility Oscillator agree; delta 0.12–0.44, premium $0.05–0.30; stop −14.5%; tiered targets 28.5% / 22.4% / 16.5%; max hold 4 minutes; entries 9:31–11:44 ET; 1 trade/symbol/day; "2024" results: 184 trades, 57.07% win rate, PF 1.97, avg hold 2.96 min, QQQ 65.5% win / $6,722, SPY 50.0% / $2,119, claimed +8,840% total return; no drawdown, no starting capital, no statement of backtest vs live, no fill model — [UshopWell TrueLiesBot](https://ushopwell.com/ublog/i-built-a-spy-qqq-0dte-options-bot/)

**VWAP / EMA entries specifically**
- No published backtest of a VWAP-cross or VWAP-reclaim entry on 0DTE SPY/QQQ options with trade counts was found; nearest results are share-based (SPY hourly VWAP pullback 2017–2025: 254 trades, 45.67% win, PF 1.69, +5.10% total) — [tradinginvestingstrategies Substack](https://tradinginvestingstrategies.substack.com/p/the-simple-vwap-strategy-pine-script-tradingview)
- No published backtest of 9/21, 9/50 or 50 EMA cross on 0DTE options was found; nearest is Backtestx's 9/21 EMA cross on SPY shares: 15-min chart PF ~1.26, 5-min PF ~1.21, daily PF ~0.95 — [Backtestx](https://backtestx.com/9-21-ema-crossover/)
- stewchains/spy-qqq-bot implements a 9/21 EMA cross or VWAP reclaim/loss trigger (within last 3 candles, 5-min bars) with a 0–7 confirmation score (≥4 required: VWAP side, 9>21 EMA, MACD, RSI band, ADX ≥ 18, daily trend, above-average volume), skip if > 1.5 ATR from the 21 EMA; entries 9:45–3:00 ET; 1–7 DTE (not 0DTE by default), ~0.45 delta, spread < 6%, OI 500+; exits: +60% target, −35% stop, trailing stop armed at +30% exiting on a 20% drop from the high, 2-hour time stop, flat by 3:40 PM. **No results reported** — [stewchains/spy-qqq-bot](https://github.com/stewchains/spy-qqq-bot)
- A TradingView Pine "SPY 0DTE scalper" uses VWAP side/cross + EMA 8/21 + RSI(14) 30–70 + candle pattern + ADX > 15 + within 1.5 ATR of VWAP, 9:35–15:45; it is an indicator, cannot be backtested, no results — [chrd Pine doc](https://github.com/chris-c-thomas/chrd-tradingview-pine-scripts/blob/main/docs/spy-0dte-scalper/spy-0dte-scalper-1min.md)

**Platforms without published long-option results**
- ORATS intraday backtester: 1-minute data from Aug 2020 (weeklies ~Oct 2020), LONG_CALL/LONG_PUT supported, stops/targets checked each minute bar, slippage as a percentage of bid-ask width per side plus a wide-spread filter, default entry 9:34, step-out 15:55; documentation example for a long call is −50% stop / +200% target, but no results are published — [ORATS intraday backtester](https://orats.com/intraday-backtester); [ORATS API](https://orats.com/docs/intraday-backtester-api)
- Option Omega supports trailing stops that start immediately or after a minimum profit, recalculated on current premium or fixed on initial premium, and "intra-minute stop-loss" for SPX/SPY 0DTE; no published long-option 0DTE results — [Option Omega backtest setup](https://docs.optionomega.com/backtesting/backtest-setup)
- Quantpedia: no 0DTE long-option strategy page found; its 0DTE article summarises research that 0DTE hedging flow *mutes* intraday momentum — [Quantpedia](https://quantpedia.com/do-sp500-0dtes-options-increase-market-volatility/)
- QuantConnect: no 0DTE long-option ORB algorithm found; closest are a share-based ORB (2016, Sharpe 2.396 vs SPY 0.836) and a 0DTE SPY straddle help thread — [QuantConnect ORB research](https://www.quantconnect.com/research/18444/opening-range-breakout-for-stocks-in-play/); [QuantConnect 0DTE thread](https://www.quantconnect.com/forum/discussion/16780/help-with-0dte-strategy/)

### Inferences
- Across the three independent ORB tests that used real option prices (Options Cafe SPY, Lay Quant QQQ corrected, Chuk simulation), the unfiltered win rate of long-option ORB sits in the ~41–47% band, so any profitability comes from the payoff ratio (≈2:1) rather than hit rate; a ~2:1 payoff with 41% win rate yields PF ≈ 1.4 before costs, which is thin once $0.02–0.05 spreads and commissions are removed.
- The 5-minute range wins on SPY in Options Cafe's sweep (monotonic decay to 45 min), but Lay Quant abandoned 5 minutes for 15 on QQQ because the range was "too small for options"; the two are not directly comparable (different stops, deltas, VIX filter).
- The only VWAP/EMA long-option implementations with published numbers lost money (PCnslt), and every other VWAP/EMA bot found declines to publish results; absence of evidence is itself informative here.

### Gaps
- Option Alpha result pages (app.optionalpha.com) are JS-rendered and could not be fetched; the IWM Long Call and SPY Long Call Spread parameter sets could only be partially read from search snippets.
- The SSRN PDF for Chuk's paper returned 403; trade-level statistics beyond the abstract are not captured.
- Lay Quant's original and corrected trade counts, win rates and drawdowns exist only in screenshots and were not recoverable.
- No Reddit r/options or r/algotrading thread with a posted equity curve for an ORB/VWAP/EMA long-0DTE strategy surfaced in any of four searches.

---

## Key question 2: Which stop/target structures do the profitable variants use? Trailing stops armed after a gain vs fixed targets?

### Takeaway
The best-documented profitable variant uses a fixed −50% stop / +100% target on premium with a 3:30 PM time exit; a tighter 40% stop looked better alone but degraded when stacked. The only head-to-head trailing-vs-fixed test on long 0DTE options (Lay Quant, QQQ) found a 50% trailing stop gave slightly better Sharpe/Sortino than a fixed 50% stop but returns comparable to or slightly below using no stop at all; no test of a trailing stop that arms only after a gain was published with numbers.

### Cited Findings
- Fixed −50% stop / +100% target / 3:30 PM time stop on ATM SPY 0DTE: 120 target exits, 174 stop exits, 9 time exits; author argues the 2:1 payoff is what makes a sub-50% win rate profitable; 40% stop "better individually" but stacking it with a buffer and MWF filter reduced P&L from $13,792 to $7,593 — [Options Cafe ORB backtest](https://options.cafe/blog/0dte-opening-range-breakout-strategy-spy-backtested-results/)
- Lay Quant original: 25% fixed stop, no target, 0.70-delta, 3:55 PM close; author called the 25% stop "the most shaky aspect" because Option Alpha checks positions once per minute and a stop is not guaranteed at that level — [Lay Quant ORB post](https://layquant.substack.com/p/orbs-day-trading-and-trying-to-make)
- Lay Quant revision: observed live that the first 1–2 hours after a breakout were often +50–100% before price reverted and hit the 25% stop; tested fixed 50% stop vs 50% trailing stop vs no stop; trailing (with VIX filter) had slightly better Sharpe and Sortino, returns comparable to or slightly below no-stop; chose trailing for production primarily for psychological reasons; motivation was locking a baseline once ~25% gain was reached but the stated rule is a plain 50% trail from the high — [Lay Quant emergency QQQ ORB update](https://layquant.substack.com/p/emergency-qqq-orb-strategy-update)
- Chuk: +25% target / −50% stop on debit spreads implies a 66.7% breakeven win rate, which the filtered 65.4% barely misses — [SSRN abstract via search](https://papers.ssrn.com/sol3/papers.cfm?abstract_id=6355218)
- PCnslt (losing): a 10-minute time stop on spreads was labelled "wrong exit"; a 240-minute hold improved PF from 0.54 to 0.94 (still < 1) — [PCnslt/odte-spy-bot](https://github.com/PCnslt/odte-spy-bot)
- optionbots.com (vendor, no numbers): suggests ~50% stop, ~100–150% target, time exit around 2:30 PM, one signal/day — [optionbots ORB](https://optionbots.com/blog/0dte-opening-range-breakout-strategy-automation/)
- stewchains bot (no results): +60% target, −35% stop, trailing armed at +30% with 20% give-back from high, 2-hour time stop, flat by 3:40 PM — [stewchains/spy-qqq-bot](https://github.com/stewchains/spy-qqq-bot)
- zdte-bots defaults: +50% target / −35% stop, 30-minute auto-exit per position, flatten 10 min before close; no trailing stop — [eugenejkhoo/Python zdte-bots](https://github.com/eugenejkhoo/Python)
- Trading City (omega-core PR #253): ATR-based exits on the underlying (multipliers not stated), 40% premium backstop, flatten 15:50; no trailing stop — [omega-core PR #253](https://github.com/clearskyenergy/omega-core/pull/253)
- GreeksLab claims trailing stops give "10–30% improvement" in average daily PnL for 0DTE but publishes no data or methodology — [GreeksLab trailing stop guide](https://greekslab.com/blog/how-to-backtest-a-trailing-stop-for-0dte-options-complete-guide-no-coding-required)
- Option Alpha staff: a 0DTE backtest position stays open if a valid mid cannot be computed (no bid, inverted spread) and retries each minute; otherwise it expires — relevant to time-stop and trailing-exit accuracy — [Option Alpha community, exit accuracy](https://app.optionalpha.com/community/posts/backtest-exit-accuracy-2025051410545)
- Option Omega: trailing stop follows only on profitable movement and uses current premium to compute SL; can trail immediately or after a minimum profit — [Option Omega FAQ](https://docs.optionomega.com/backtesting-faq)

### Inferences
- The structures that produced positive backtests all share: stop ≤ 50% of premium, target ≥ 2× the stop (or no target with a trail), and a hard time exit between 2:00 and 3:55 PM. Tighter stops (25%) were abandoned by the one author who traded them live because minute-level stop evaluation and intraday reversals made the stop unreliable.
- Evidence on trailing stops is one test with no published numbers; the honest reading is "roughly neutral on return, mildly positive on risk-adjusted metrics, positive on trader psychology".

### Gaps
- No published test of an ATR-of-underlying stop on a long 0DTE option with numbers (Trading City implements one but reports nothing).
- No published test of a trailing stop that arms only after a defined gain (e.g. +30%) versus a fixed target on 0DTE options; Option Omega and Option Alpha both support it but no results were found.

---

## Key question 3: What time windows were traded, and what trade frequency per day?

### Takeaway
Profitable variants trade one breakout per day, triggered within minutes of the open (avg 7.4 min after open on SPY 5-min ORB) and exit by 3:30–3:55 PM; nobody excluded the first 15 minutes for a 5-min ORB, but Option Alpha/Quantish short-premium ORB variants require entries before noon. Afternoon-only long-option variants and high-frequency long-premium scalping variants were either untested or lost.

### Cited Findings
- Options Cafe: range 9:30–9:35, entry on first breakout (avg 7.4 min after open), max 1 trade/day, time stop 3:30 PM, avg hold 92 min; a 2:00 PM time stop "captured more profit" individually — [Options Cafe ORB backtest](https://options.cafe/blog/0dte-opening-range-breakout-strategy-spy-backtested-results/)
- Lay Quant: entry window 9:36 AM–3:50 PM, one entry/day, exit 3:55 PM; revised: 9:45 range, 3:55 PM exit; observed most of the move in the first 1–2 hours after breakout — [Lay Quant ORB post](https://layquant.substack.com/p/orbs-day-trading-and-trying-to-make); [Lay Quant emergency update](https://layquant.substack.com/p/emergency-qqq-orb-strategy-update)
- Option Alpha / Quantish short-premium ORB: no entries after 12:00 PM; Quantish entry window 10:30–12:00 after a 60-min range — [Option Alpha ORB blog](https://optionalpha.com/blog/opening-range-breakout-0dte-options-trading-strategy-explained); [Quantish ORB](https://blog.quantish.io/2025/09/09/0dte-spx-opening-range-breakouts/)
- Option Alpha community: an SPX 0DTE long call bought at exactly 9:45 AM (3 years, with filters) lost 50–70% of its profitability and had much deeper drawdowns when the entry moved by 1–2 minutes; only ~50–150 trades after filters — [Option Alpha community, GEX long call](https://app.optionalpha.com/community/posts/fascinating-claude-ai-discussion-about-202601078455) (JS page; from search snippet)
- Option Alpha: morning (10:30) vs afternoon (2:30) 0DTE SPX iron condor entries differed by $15,000 in P/L but the page does not state which won — [Option Alpha morning vs afternoon](https://optionalpha.com/videos/morning-vs-afternoon-0dte-backtested-options-strategies)
- Vilkov: hold-to-close 0DTE entries at 10:00, 13:00, 15:00 ET give the same qualitative (negative for long ATM/OTM) result — [vilkovgr annotated paper](https://github.com/vilkovgr/0dte-strategies/blob/main/docs/paper/paper-annotated.md)
- TrueLiesBot (unverified): 9:31–11:44 entry window, 4-minute max hold, 1 trade/symbol/day — [UshopWell TrueLiesBot](https://ushopwell.com/ublog/i-built-a-spy-qqq-0dte-options-bot/)
- PCnslt high-frequency long premium: 292 trades in 180 days (≈1.6/day) lost; selective breakout-required variant 18 trades in 180 days also lost — [PCnslt/odte-spy-bot](https://github.com/PCnslt/odte-spy-bot)
- zdte-bots defaults: max 6 trades/day, 3-minute cooldown, no entries in last 45 minutes, flatten 10 minutes before close — [eugenejkhoo/Python zdte-bots](https://github.com/eugenejkhoo/Python)
- Option Alpha short-premium population: profitable traders entered ~10:15 AM and exited shortly after 12:00 PM (~2-hour hold) — [Option Alpha 0DTE performance](https://optionalpha.com/blog/0dte-options-strategy-performance)
- Day-of-week: Mon/Wed/Fri best for SPY long ORB (Options Cafe), Chuk's filter uses Mon/Wed/Fri; Quantish's *short-premium* variant improved by excluding Wed/Fri — the two findings point opposite ways for different instruments — [Options Cafe ORB backtest](https://options.cafe/blog/0dte-opening-range-breakout-strategy-spy-backtested-results/); [Quantish refinement](https://blog.quantish.io/2025/09/24/refining-the-0dte-spx-breakout-strategy/)

### Inferences
- One-trade-per-day, first-breakout-only is the common denominator of every variant that showed a positive backtest; every multi-trade-per-day long-premium design found either lost (PCnslt) or is unverified (TrueLiesBot).
- Mon/Wed/Fri outperformance for long options overlaps with the historical SPX/SPY expiry days that carried the heaviest 0DTE volume pre-2022 and may be a regime artefact; Options Cafe's own Tue/Thu numbers (+$1,300 on 200+ trades) are roughly breakeven rather than negative.

### Gaps
- No afternoon-only long-option variant with published numbers was found.
- No test that explicitly excludes the first 15 minutes for a VWAP/EMA entry on 0DTE options was found.

---

## Key question 4: Are there documented results for IWM, or evidence that IWM 0DTE options are too illiquid?

### Takeaway
IWM is supported by every major 0DTE backtester and has daily expirations, and the only practitioner who ran the same long-option ORB across SPY/QQQ/IWM reported IWM as "barely profitable" (no numbers). No source presents IWM 0DTE spread statistics; general liquidity lists place IWM among the five most liquid daily-expiry products, so under-performance is more plausibly a signal/volatility-profile issue than an illiquidity issue.

### Cited Findings
- Lay Quant: identical 5-min ORB, 0.70-delta, 25% stop rules across underlyings — IWM "barely profitable"; author attributes it to IWM being "unpopular and full of junk stocks" — [Lay Quant ORB post](https://layquant.substack.com/p/orbs-day-trading-and-trying-to-make)
- Lay Quant March 2026: trades 1-hour-breakout *credit spreads* live only on QQQ and IWM — [Lay Quant March 2026 update](https://layquant.substack.com/p/march-2026-update-and-some-orb-alternates)
- Option Alpha "IWM Long Call" backtest page: −$23,376 total P/L on $24,651 capital at risk, 55.9% win rate; parameters not recoverable (JS page) — [Option Alpha IWM long call](https://app.optionalpha.com/zdte/backtester/test/ZT617503553541318401)
- IWM, QQQ, SPY, SPX, XSP listed among the most liquid daily-expiring products; IWM ~1.6M option contracts/day — [my0dteoptions list](https://my0dteoptions.com/blog/stocks-with-0dte-options/); [apexvol ETF guide](https://apexvol.com/best/etfs-for-options-trading)
- Option Alpha's 0DTE trade population: SPY 81%, QQQ second, SPY+QQQ+IWM = 98% — [Option Alpha 0DTE performance](https://optionalpha.com/blog/0dte-options-strategy-performance)
- FlashAlpha monthly (not intraday) long call across SPY/QQQ/IWM 2020–2025 at ask/bid fills + $0.65/contract: 212 trades, 53.8% win, PF 1.54, max DD −19.17%; long put 214 trades, 29.4% win, PF 0.72; IWM not broken out for long options (only the wheel: SPY 22.4%, QQQ 21.9%, IWM 4.8%); quote filter required spreads ≤ max($0.10, 30% of mid) — [FlashAlpha ranked strategies](https://flashalpha.com/articles/options-strategies-ranked-light-backtest-spy-qqq-iwm)
- EliteTrader anecdote: IWM ATR higher than SPY's and its options have "good volume and good spreads" — [EliteTrader IWM thread](https://www.elitetrader.com/et/threads/iwm-vs-qqq-and-spy.382052/)
- No source found that measures IWM 0DTE bid-ask spreads directly; generic 0DTE guidance says ATM spreads of a few cents and that spreads widen at the open/close and away from the money — [apexvol ETF guide](https://apexvol.com/best/etfs-for-options-trading)

### Inferences
- IWM's weaker long-ORB result alongside SPY/QQQ (same rules, same backtester, same period) is the only IWM-specific evidence; the author's own explanation is about the index, not fills. With IWM's lower price (~1/3 of SPY) the same $0.02–0.05 spread is a larger percentage of premium, which would mechanically hurt a ±% stop/target design more than on SPY — this is my inference, not a cited finding.

### Gaps
- No IWM 0DTE long-option backtest with trade count, win rate or drawdown was found anywhere.
- No measured IWM 0DTE intraday spread or depth statistics were found.

---

## Key question 5: What do people who tracked social-media "0DTE/1DTE bot" claims find? Any audited or broker-verified records?

### Takeaway
No independent audit, broker-verified record, or third-party tracking of any social-media 0DTE/1DTE long-option bot was found. Every "bot" result found is self-reported (TrueLiesBot +8,840%), a vendor's own account (Option Alpha), a two-day backtest (Lumibot), or an open-source project that explicitly reports no edge (PCnslt). The only live-vs-backtest reconciliation found is Lay Quant's, which showed the backtest had to be halved after a data-leak was found and live results were "no data edge".

### Cited Findings
- TrueLiesBot claims 184 trades, 57.07% win, +8,840% in 2024 with no drawdown, no starting capital, no backtest/live statement and no fill model — [UshopWell TrueLiesBot](https://ushopwell.com/ublog/i-built-a-spy-qqq-0dte-options-bot/)
- Lumibot's 0DTE example bot's only published result is a two-day backtest (5–6 Jan 2026) in which both days hit the loss limit — [Lumibot 0DTE example](https://lumibot.lumiwealth.com/agents_example_0dte_options_ai_trading_bot.html)
- YouTube "AI bot that trades 0DTE SPX, up 100% since October" offers no broker records; it is a pitch for naked puts on index futures, not long options — [YouTube](https://www.youtube.com/watch?v=unOIpD9ndbc&vl=en)
- Option Alpha's "1Y 0DTE and bot trading results" video is the vendor's own account promoting its platform — [YouTube](https://m.youtube.com/watch?v=1SHx5FoVXCo)
- Lay Quant: reader found published Option Alpha results no longer matched; traced to a data-leakage bug in the ORB backtester; corrected returns halved; the author's own corrected backtest found "no data edge" — [Lay Quant emergency update](https://layquant.substack.com/p/emergency-qqq-orb-strategy-update)
- Option Alpha community: a user replicating a tastytrade 0DTE iron-fly got a very different win rate; staff attributed it to 10-minute vs 1-minute data; another commenter noted backtests excluded slippage — [Option Alpha community](https://app.optionalpha.com/community/posts/0-dte-backtest-tasty-gives-completely--202508077174)
- Option Alpha community: 15-min ORB backtest criticised because 1-minute resolution over-states take-profit fills versus a real $0.40 target — [Option Alpha community 15-min ORB](https://app.optionalpha.com/community/posts/opening-range-breakout-15min-2025062219115)
- Option Alpha community: 3 years of 0DTE data = at most ~740 data points; filters shrink it; their convergence work suggests ~500–1,000 trades for stable statistics — [Option Alpha community](https://optionalpha.com/community/posts/0-dte-backtester-questions-and-comment-2025040920334)
- Stonks Capital (short-premium, SPX): modelled slippage $0.15–0.25 per spread became ~$10 per spread on a tariff-news day, turning a $300 planned max loss into $1,200 — [Stonks Capital](https://stonkscapital.substack.com/p/0dte-basics-how-tariff-news-broke)
- PCnslt: open-source, real option bars, publishes a negative out-of-sample result and says "Do not trade it" — [PCnslt/odte-spy-bot](https://github.com/PCnslt/odte-spy-bot)
- Cleanbot (0DTE/1DTE directional flow bot): "There are no performance claims here"; pre-registered forward tests "still substantially unrun"; warns "A limit price is not the price you get" — [levijon2623/Cleanbot](https://github.com/levijon2623/Cleanbot)
- Options Cafe is explicitly not live; forward test first weeks ~40% win rate — [Options Cafe ORB backtest](https://options.cafe/blog/0dte-opening-range-breakout-strategy-spy-backtested-results/)

### Inferences
- The pattern across every source is: results that are reproducible (PCnslt, Vilkov after cost correction) are negative; results that are positive are either mid-price/no-slippage (Options Cafe), vendor-tool with a known leak (Lay Quant original), simulation (Chuk), or unverified (TrueLiesBot).

### Gaps
- No specific YouTube/TikTok "1DTE Python bot" or "Bot City" trading video could be identified by search; the only "Bot City" hit is an unrelated bot-status dashboard. If the caller has specific video URLs they should be checked directly.
- No audited (e.g. broker-API-verified, third-party-tracked) record of any long-0DTE bot was found.

---

## Key question 6: GitHub repos eugenejkhoo/Python (zdte-bots) and clearskyenergy/jarvis / omega-core "trading-bot": rules, stops, chop filters, results?

### Takeaway
Both are paper-trading frameworks that implement VWAP-cross, 50-EMA-cross and 15-minute ORB entries on SPY/QQQ/IWM with Black-Scholes option marks (not recorded quotes); both publish exact risk defaults and a chop/squeeze filter; neither publishes any backtest or paper-trading performance.

### Cited Findings

**eugenejkhoo/Python — zdte-bots [CODE, no results]**
- 0DTE on QQQ, SPY, IWM; rules evaluated once per completed 1-minute candle; "This is not AI or machine learning"; 3 symbols × 2 strategies = 6 bots — [eugenejkhoo/Python](https://github.com/eugenejkhoo/Python)
- Signals: VWAP (trigger = close crosses session VWAP; bias = side of VWAP); 50 EMA (trigger = close crosses 50-period EMA; bias = side); ORB (trigger = close breaks first-15-minute high/low; bias = above/inside/below) — [eugenejkhoo/Python](https://github.com/eugenejkhoo/Python)
- Strategies: "OG" = any single trigger fires a call (bullish) or put (bearish); "Trending" = a trigger plus all three biases agreeing — [eugenejkhoo/Python](https://github.com/eugenejkhoo/Python)
- Chop filter: block entries if price crossed VWAP ≥ 3 times in the last 20 bars OR close within 0.25 × ATR of VWAP; re-evaluated each minute (ATR period not stated) — [eugenejkhoo/Python](https://github.com/eugenejkhoo/Python)
- Risk defaults: profit_lock +$500/day; daily_max_loss −$500/day; take_profit_pct +50% / stop_loss_pct −35% of premium; auto_exit_minutes 30; flatten 10 min before close; no entries in last 45 min; max_trades_per_day 6; cooldown 3 min; ATM strikes by default with a strike_offset option; no trailing stop — [eugenejkhoo/Python](https://github.com/eugenejkhoo/Python)
- Pricing/data: paper broker marks with Black-Scholes, not real quotes; simulated feed is a random walk; yfinance delayed 1-min bars; CSV feed; Alpaca adapter "untested"; README: "Nothing produced by this code is a prediction of real returns"; no backtest or paper results published — [eugenejkhoo/Python](https://github.com/eugenejkhoo/Python)

**clearskyenergy/omega-core PR #253 "Trading City" → moved to clearskyenergy/jarvis trading-bot/ [CODE, no results]**
- Nine bots: VWAP cross, 50 EMA cross, 15-minute ORB × SPY/QQQ/IWM; each buys an ATM **1DTE** call or put on a 1-minute close — [omega-core PR #253](https://github.com/clearskyenergy/omega-core/pull/253)
- Squeeze/chop filter: VWAP crosses skipped when the 9/21 EMA gap is under 0.15 × ATR — [omega-core PR #253](https://github.com/clearskyenergy/omega-core/pull/253)
- Exits: ATR-based exits on the underlying (multipliers not stated), 40% premium backstop, flatten 15:50; target exit referenced in tests without values; no trailing stop — [omega-core PR #253](https://github.com/clearskyenergy/omega-core/pull/253)
- Shared risk controller (tradebot/risk.py): emergency stop; loss brake closes all positions; profit lock; trade limit; per-bot cooldown; one position at a time and one per symbol; cost cap; settled cash only (T+1); cash reserved for working orders — thresholds not stated in the PR — [omega-core PR #253](https://github.com/clearskyenergy/omega-core/pull/253)
- Modes: demo (random walk, $350 default), backtest (synthetic or fetched 1-min bars), record, paper (Alpaca paper only); option prices are Black-Scholes estimates; explicitly not built: live trading, backtests on recorded option quotes, streaming, alerts; 41 unit tests; no performance figures; PR closed 6 Oct 2026 with work moved to clearskyenergy/jarvis — [omega-core PR #253](https://github.com/clearskyenergy/omega-core/pull/253); [omega-core PR #256](https://github.com/clearskyenergy/omega-core/pull/256)
- github.com/clearskyenergy/jarvis returned HTTP 404 (private or non-existent) — [clearskyenergy/jarvis](https://github.com/clearskyenergy/jarvis)

### Inferences
- Both repos share the same unverified-pricing weakness that the published literature identifies as decisive (Vilkov: cost correction flips sign; PCnslt: real option bars show no edge), so any P&L their dashboards show should be treated as a UI demo, not evidence.
- The two chop filters are different: zdte-bots uses VWAP-crossing frequency plus distance-to-VWAP; Trading City uses 9/21 EMA compression; neither has been validated against results.

### Gaps
- Neither repo publishes a trade log, equity curve, or any statistic; the jarvis repo could not be accessed.
- Trading City's ATR multipliers, risk-controller thresholds and target values were not visible in the PR description.

---

## Synthesis: what the stronger variants have in common / what the losing variants have in common

### Takeaway
Stronger variants (Options Cafe SPY, Lay Quant QQQ pre-correction, Chuk filtered simulation) share one trade per day on the first breakout of a short opening range, a hard time exit, a ≥2:1 target-to-stop ratio or trail, a regime filter (VIX down on the day / VIX 15–25 / Mon-Wed-Fri), and mid-price or near-mid fills. Losing variants (PCnslt long premium, Vilkov hold-to-close long ATM/OTM, Option Alpha SPY long call spread, Options Cafe pre-holiday calls) share high frequency or fixed-time entries with no breakout confirmation, realistic bid/ask costs, and hold-to-expiry or very tight stops.

### Cited Findings
- Stronger: 5-min range, first breakout, ATM, −50%/+100%, 3:30 PM, MWF, mid fills → PF 1.40, 7.6% DD — [Options Cafe ORB backtest](https://options.cafe/blog/0dte-opening-range-breakout-strategy-spy-backtested-results/)
- Stronger (before correction): 5-min range + VIX-down-on-day filter + 0.70 delta + 25% stop, 1 trade/day → ~$19K QQQ single-contract, PF > 2; after leak fix halved; author's own corrected test "no data edge" — [Lay Quant ORB post](https://layquant.substack.com/p/orbs-day-trading-and-trying-to-make); [Lay Quant emergency update](https://layquant.substack.com/p/emergency-qqq-orb-strategy-update)
- Stronger (simulated): MWF + VIX 15–25 + no macro days raised win rate 46.8% → 65.4% but still below the 66.7% breakeven for +25%/−50% — [SSRN abstract via search](https://papers.ssrn.com/sol3/papers.cfm?abstract_id=6355218)
- Losing: 292 long-premium trades at real option bars with slippage + $0.65/leg → PF 0.58, Sharpe −4.07 — [PCnslt/odte-spy-bot](https://github.com/PCnslt/odte-spy-bot)
- Losing: ATM-to-OTM long calls/puts and ATM long directional spreads held 10:00→close have negative median PNL; after correct half-spread costs no strategy keeps a positive net Sharpe — [vilkovgr annotated paper](https://github.com/vilkovgr/0dte-strategies/blob/main/docs/paper/paper-annotated.md); [vilkovgr README](https://github.com/vilkovgr/0dte-strategies)
- Losing: deep-ITM (0.81/0.76 delta) SPY 1DTE long call spread, 3 years → PF 0.92, −$7,600 — [Option Alpha SPY long call spread](https://app.optionalpha.com/zdte/backtester/test/ZT31747693757129686177)
- Losing: pre-holiday-drift 0DTE calls, 20 trades, 35% win, −4.63% — [Options Cafe AI write-up](https://options.cafe/blog/how-i-used-ai-to-build-and-backtest-a-0dte-options-strategy/)
- Degrading: stacking individually-good parameters (40% stop, $0.20 buffer, extra filters) cut P&L 59% — [Options Cafe ORB backtest](https://options.cafe/blog/0dte-opening-range-breakout-strategy-spy-backtested-results/)
- Cost sensitivity: no-slippage mid fills vs $0.02–0.05 spreads estimated to cost 10–20% of return — [Options Cafe ORB backtest](https://options.cafe/blog/0dte-opening-range-breakout-strategy-spy-backtested-results/); modelled $0.15–0.25 became $10 per spread on a news day (short premium, SPX) — [Stonks Capital](https://stonkscapital.substack.com/p/0dte-basics-how-tariff-news-broke)

### Inferences
- The common thread in positive results is a *breakout confirmation plus a same-day volatility regime filter plus asymmetric exits*, and the common thread in negative results is *realistic transaction costs*. No published long-option intraday backtest found survives both a leak-free backtester and bid/ask fills with a comfortably positive expectancy; the best candidate (Options Cafe) is untested against spreads and has one 2-year regime.
- VWAP and EMA entries have no positive published evidence at all for 0DTE options; all evidence for them is either share-based or unreported.

### Gaps
- No out-of-sample or multi-regime validation (e.g. 2022 bear market) of the Options Cafe SPY ORB was found; its sample begins Feb 2024.
- No published long-option intraday result on any ETF uses bid/ask fills and reports a positive profit factor.
