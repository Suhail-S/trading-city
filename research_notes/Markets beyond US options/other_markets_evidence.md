# Markets beyond US options: evidence quality, accessibility and cost for a Dubai-based solo bot trader

Scope: index futures/micros, US shares, crypto, FX, daily-bar ETF strategies, with SPX/SPY premium selling as the contrast case. Research date 2026-10-16. Constraints kept in view: $1,000–$10,000 account, Python bot, GMT+4, day job.

Time-zone arithmetic used throughout (researcher's own computation from standard offsets; Dubai has no DST, US/UK/EU do):
- US regular session 09:30–16:00 ET = 17:30–00:00 Dubai (Mar–Nov, EDT) / 18:30–01:00 Dubai (Nov–Mar, EST).
- US first half-hour 09:30–10:00 ET = 17:30–18:00 / 18:30–19:00 Dubai. Last half-hour 15:30–16:00 ET = 23:30–00:00 / 00:30–01:00 Dubai.
- Overnight-drift window 02:00–03:00 ET = 10:00–11:00 / 11:00–12:00 Dubai (during the Dubai working day).
- London open 08:00 UK = 11:00 Dubai (BST) / 12:00 Dubai (GMT). London–NY overlap ~13:00–17:00 UTC = 17:00–21:00 Dubai.
- Xetra/FDAX cash hours 09:00–17:30 CET = 12:00–20:30 Dubai (winter) / 11:00–19:30 (summer).
- Crypto: 24/7; daily-bar bots can run at any fixed Dubai hour.

Conventions: [post-2020] / [pre-2020] tags on evidence; "vendor" = broker/blog/aggregator claim; "classic, not fetched" = canonical paper known to the researcher but not re-read in this session (verify before quoting).

---

## Key question 1: Which market has the best ratio of evidence to complexity for a solo trader with $1,000–$10,000?

### Takeaway
On published evidence, the three candidates with the best evidence-to-complexity ratio are (a) daily-bar trend/momentum on ETFs (decades of evidence, one-run-per-day, but modest Sharpe and multi-year underperformance stretches), (b) the SPY overnight-hold effect (simple, persisted through 2024 per Robot Wealth, but cost-sensitive and never shown net-of-costs in a recent primary study), and (c) the Concretum/Zarattini intraday SPY momentum and ORB "stocks in play" day-trading papers (very high reported Sharpe, 2007–2024 and 2016–2023 samples, net of costs per the authors, but working papers from a trading-education-affiliated group that require intraday execution during Dubai evening hours). Micro futures add leverage and 23-hour access but no strategy with better evidence than the ETF/share equivalents; FX and crypto intraday have the weakest published retail-exploitable evidence.

### Cited Findings

ORB / stocks in play (US shares, intraday)
- Zarattini, Barbon & Aziz, "A Profitable Day Trading Strategy for the U.S. Equity Market" (SFI Research Paper 24-98, 2024): >7,000 US stocks, 2016–2023, 5-minute ORB restricted to "Stocks in Play" (unusually high trading activity on the day, mostly news-driven); top-20 portfolio reported >1,600% total net return, Sharpe 2.81, annualized alpha 36%, vs S&P 500 total return of ~198% over the same period; authors state results hold after transaction costs but the abstract page gives no cost assumptions. [post-2020 sample, working paper] — [IDEAS/RePEc abstract](https://ideas.repec.org/p/chf/rpseri/rp2498.html); [Concretum summary page](https://concretumgroup.com/a-profitable-day-trading-strategy-for-the-u-s-equity-market/)
- Independent QuantConnect replication reported Sharpe ~2.4 with beta near zero, but on a 1,000-stock universe rather than the paper's top-20, so not like-for-like. [vendor/community replication] — [QuantConnect forum](https://quantconnect.com/forum/discussion/18444)
- An aggregator write-up attributes 1,637% total return and 41.6% annualized IRR to the top-20 relative-volume version. [aggregator; unverified against paper] — [letsdatascience](https://www.letsdatascience.com/news/traders-adopt-orb-strategy-for-stocks-in-play-19394da2)

Intraday momentum on SPY (Concretum)
- Zarattini, Aziz & Barbon, "Beat the Market: An Effective Intraday Momentum Strategy for S&P500 ETF (SPY)" (SFI 24-97, SSRN 4824172): 2007–early 2024, trend-following entries on intraday supply/demand imbalance with dynamic trailing stops; reported 1,985% total return net of costs, 19.6% annualized, Sharpe 1.33; authors say commissions and slippage are included; placed 4th in Quantpedia Awards 2025. Max drawdown, hit rate, sizing and per-year results are not on the summary pages. [post-2020 sample, working paper] — [SFI listing](https://www.sfi.ch/fr/publications/n-24-97-beat-the-market-an-effective-intraday-momentum-strategy-for-s-p500-etf-spy); [Concretum page](https://concretumgroup.com/beat-the-market-an-effective-intraday-momentum-strategy-for-sp500-etf-spy/); [Quantpedia award note](https://fsi.unisg.ch/de/newsdetail/news/quantpedia-awards-2025-fsis-barbon-and-team-secure-4th-place-with-intraday-momentum-strategy/)

Academic intraday momentum (older, cheaper to run)
- Gao, Han, Li & Zhou, "Market Intraday Momentum" (JFE 2018): SPY first half-hour return (from prior close) predicts last half-hour return; stronger on volatile, high-volume, recession and macro-news days; also present in ten other liquid ETFs; attributed to infrequent rebalancing and late-informed trading. Samples 1993–2013 (published) / 1999–2012 (early draft). CXO summary reports out-of-sample R-squared of 0.018 for a hold-SPY-if-first-half-hour-positive rule, 1999–2012. [pre-2020] — [Alpha Architect summary](https://alphaarchitect.com/2014/08/attention-prop-traders-the-first-half-hour-of-trading-predicts-the-last-half-hour/); [CXO summary](https://cxoadvisory.com/calendar-effects/first-and-last-half-hours-of-trading-linked); [QuantConnect replication](https://www.quantconnect.com/learning/articles/investment-strategy-library/intraday-etf-momentum)
- Baltussen, Da, Lammers & Martens, "Hedging Demand and Market Intraday Momentum" (JFE 2021, vol 142): >60 futures across equities, bonds, commodities, currencies, 1974–2020; last-30-minute return is positively predicted by the rest-of-day return, economically and statistically significant, reverts over following days; attributed to gamma hedging by option market makers and leveraged ETFs. [sample ends 2020] — [IDEAS/JFE record](https://ideas.repec.org/a/eee/jfinec/v142y2021i1p377-403.html); [Alpha Architect discussion](https://alphaarchitect.com/hot-topic-does-gamma-hedging-actually-affect-stock-prices/)

Overnight effect (daily-bar compatible, two orders a day)
- Robot Wealth (May 2024, SPY from 2000): the overnight (close-to-open) effect "persisted" since the author's 2020 check; most cumulative return and most large negative returns come overnight; adjusted prices make it more pronounced; no Sharpe, no post-2020 split, no transaction-cost test. [post-2020, blog] — [Robot Wealth 2024](https://robotwealth.com/revisiting-overnight-vs-intraday-equity-returns/); [Robot Wealth 2020](https://robotwealth.com/overnight-and-intraday-spx-returns/)
- STOXX (Euro STOXX 50 ETF EUE, Jan 2016–Oct 2025): overnight 12.9% p.a., intraday -4.3% p.a.; after trading costs the overnight-only strategy falls to 7.3% p.a., less than the ETF itself. [post-2020; index-provider research] — [STOXX](https://stoxx.com/when-do-returns-come-from-an-analysis-of-the-overnight-effect-in-equities-trading/)
- Lou, Polk & Skouras, "A Tug of War: Overnight versus Intraday Expected Returns" (JFE 2019) is the canonical study (US stocks 1993–2013; momentum and other anomaly premia accrue overnight, with intraday reversals). [classic, not fetched; pre-2020] — [JFE DOI](https://doi.org/10.1016/j.jfineco.2019.03.011)

Equity-index futures overnight drift (specific hour)
- Boyarchenko, Larsen & Whelan, "The Overnight Drift" (NY Fed Staff Report 917 / CEPR DP14462): 1998–2020 E-mini S&P, 5,691 trading days: the 02:00–03:00 ET window earned ~3.7% p.a., >60% of the contract's 5.9% annualized close-to-close return. [pre-2020 sample] — [NY Fed staff report](https://resources.newyorkfed.org/medialibrary/media/research/staff_reports/sr917.pdf?sc_lang=en); [CEPR](https://cepr.org/publications/DP14462)
- Same authors, "The Disappearing Overnight Drift" (Liberty Street Economics, July 2026): Jan 2021–Dec 2025 (1,245 days) the 02:00–03:00 window averaged close to zero; main driver identified is a collapse in the dispersion of end-of-day order imbalance (std dev 6.5% to 2.9%); VIX mean 20.4 to 19.4 and overnight volume share 15% to 16% were little changed. [post-2020] — [Liberty Street 2026](https://libertystreeteconomics.newyorkfed.org/2026/07/the-disappearing-overnight-drift/)
- CXO summary: 3.6% annualized in 2–3am ET turns negative after bid-ask spreads. [secondary] — [CXO](https://cxoadvisory.com/?p=33743)

Crypto
- Liu & Tsyvinski, "Risks and Returns of Cryptocurrency" (NBER w24877, 2018): strong time-series momentum; for Bitcoin, top-fifth last-week performers averaged 11.2% next-week return (Sharpe 0.45) vs 2.6% (Sharpe 0.19) for bottom fifth; effect weaker for Ethereum than Bitcoin/Ripple; crypto Sharpe at daily/weekly horizon ~50–75% higher than stocks, comparable monthly. [pre-2020] — [NBER PDF](https://www.nber.org/system/files/working_papers/w24877/w24877.pdf); [CXO summary](https://www.cxoadvisory.com/currency-trading/crypto-asset-risks-and-returns/)
- Liu, Tsyvinski & Wu (2022): a three-factor model (crypto market, size, momentum) captures a large fraction of cross-sectional expected returns. [post-2020 publication] — summarized in [arXiv 2510.14435](https://arxiv.org/pdf/2510.14435)
- Baur, Cahill, Godfrey & Liu (SSRN 2018; >15M observations, 7 exchanges): time-varying effects, "no consistent or persistent patterns"; lower weekend volume, higher Monday return; conclude Bitcoin is weak-form efficient; no cost analysis. [pre-2020] — [Quantpedia summary](https://quantpedia.com/are-there-any-simple-calendar-effects-in-bitcoin-market/)
- Jahanshahloo, Corbet & Oxley (Finance Research Letters 2022): NYSE hours lead Bitcoin activity on-chain and on exchanges; effects strengthened over time but diminished on weekends; Bitcoin "closer to 12/5 than 24/7". [post-2020] — [Cardiff ORCA](https://orca.cardiff.ac.uk/id/eprint/151082)
- Yaya (2024): day-of-week effects in Bitcoin returns not significant; possible Monday/Friday effects in volatility only. [post-2020] — [J. Statistical Research](https://journals.ui.edu.ng/index.php/jsr/article/view/636)
- "Fundamentals of Perpetual Futures" (arXiv 2212.06888): derives no-arbitrage bounds with trading costs; funding-rate arbitrage carries risk because no maturity forces convergence; for BTC 2020–2024 the funding leg contributed ~15 of a ~53 (excess return units as reported) total from a random-maturity arbitrage strategy, with price convergence most of the rest; authors say gains still need testing against transaction costs. [post-2020] — [arXiv](https://arxiv.org/pdf/2212.06888)

FX
- Krohn, Mueller & Whelan: distinct "W"-shaped 24-hour return pattern tied to benchmark fixings, persistent across every weekday, month and each of 20 sample years. [academic, period not stated in snippet] — [AEA conference paper](https://benny.aeaweb.org/conference/2020/preliminary/paper/2dedYfDH)
- NBER w12413: FX activity and volatility peak at the opening hours of each of the three major centres, no end-of-day spike (unlike equities' U-shape). [pre-2020] — [NBER](https://www.nber.org/papers/w12413.pdf)
- FXEmpire (2025/2026): intraday FX seasonal edges are "very small" and "hard to harness (though not impossible) under retail trading conditions". [vendor] — [FXEmpire](https://www.fxempire.com/education/article/fx-seasonality-what-still-works-and-what-doesnt-in-2026-1545003)
- G10 carry: Citi estimated a 5-long/5-short unleveraged G10 carry basket up just over 4% YTD (May, year not stated in extract) and Citi's Kasikov said a DM carry trade "hasn't made any money" since the GFC; JPMorgan called 2023 the "golden year" (27-currency carry basket >20% in H1 2023, 0.4% in H2); 2024 saw a yen-surge unwind. [post-2020; press] — [Marketscreener/Reuters](https://www.marketscreener.com/news/carry-on-trading-rate-based-g10-currency-bets-make-a-comeback-ce7f5bd2da8bf327); [BNN/Bloomberg on JPM](https://www.bnnbloomberg.ca/jpmorgan-says-the-golden-year-for-carry-trades-is-near-its-end-1.2001790)

Daily-bar ETF / trend
- SG Trend Index: Jan 2023 -1.37%, 2023 "minor losses across all indices"; March 2024 +4.19%, YTD +12.23% at end-March 2024; SG CTA Index record +20.13% in 2022. [post-2020; secondary] — [Top Traders Unplugged Jan 2023](https://www.toptradersunplugged.com/?p=12854); [TTU Mar 2024](https://www.toptradersunplugged.com/?p=14551); [TheFullFX 2022](https://thefullfx.com/year-end-drop-fails-to-dampen-stellar-2022-for-trend-followers/)
- AQR Large Cap Momentum Style Fund (AMOMX, I class) calendar returns: 2020 ~26.8%, 2021 ~25.1%, 2022 ~-17.9%, 2023 ~18.0%, 2024 ~27.8% (long-only momentum fund proxy, net of fees; one Zacks page shows a conflicting 42.5% for 2024 on the N class, likely a data error). [post-2020; fund data] — [Zacks AMOMX](https://zacks.com/funds/mutual-fund/quote/AMOMX/performance); [Yahoo AMOMX](https://ca.finance.yahoo.com/quote/AMOMX/performance)
- Moskowitz, Ooi & Pedersen, "Time Series Momentum" (JFE 2012), 58 futures 1985–2009, 12-month lookback. [classic, not fetched; pre-2020] — [JFE DOI](https://doi.org/10.1016/j.jfineco.2011.11.003)
- Jegadeesh & Titman (1993) and Antonacci's GEM (SSRN 2042750; 1974–2013 backtest 17.43% vs 9.55% ACWI, gross, monthly). [classic/pre-2020] — [CXO on dual momentum](https://cxoadvisory.com/momentum-investing/a-few-notes-on-dual-momentum-investing); [Antonacci SSRN](https://papers.ssrn.com/sol3/papers.cfm?abstract_id=2042750)

PEAD / short-term reversal
- PEAD magnitude has fallen over four decades and may have nearly disappeared (Richardson et al. 2010; Martineau 2021); Kettell, McInnis & Zhao (published March 2026) attribute the decline to falling SUE persistence/signal informativeness, especially in small firms, rather than arbitrage; the drift persists mainly where arbitrage costs are highest (small, low-coverage). A 2005–2020 global thesis finds ~1%/yr remaining, decreasing. [post-2020] — [Columbia PDF](https://business.columbia.edu/sites/default/files-efs/imce-uploads/CEASA/Events%20Page/PEAD_Declined_over_time.pdf); [Colorado record](https://experts.colorado.edu/display/pubid_511043); [Quantpedia PEAD review](https://quantpedia.com/50-years-in-pead-research/); [Aalto thesis](https://aaltodoc.aalto.fi/items/4c764bac-bb75-4221-a59f-244e407b49e0)

### Inferences
- Evidence-to-complexity ranking for a $1k–10k Python bot (researcher's synthesis): (1) daily-bar ETF trend/dual momentum: peer-reviewed, decades-long, one order a day, zero intraday attention; drawback is low Sharpe (~0.5–0.8 class in the classic literature) and long flat stretches (2023 was negative for trend indices). (2) SPY/QQQ overnight hold: two orders a day at 16:00 ET and 09:30 ET (= midnight and 17:30 Dubai), evidence persisted to 2024 but the only post-2020 net-of-cost figure (STOXX, Euro STOXX 50) shows costs eat ~40% of the gross and leave it below buy-and-hold; commission-free US ETFs narrow but do not remove this. (3) Concretum intraday SPY momentum: highest Sharpe with a credible cost treatment claim, but a working paper from an author group that also sells day-trading education, so treat as "vendor-adjacent academic"; requires a bot live 17:30–00:00 Dubai. (4) ORB stocks-in-play: Sharpe 2.81 but needs real-time relative-volume screening of 7,000 names at 09:30 ET, 5-minute bars, many simultaneous positions, and shorting; complexity and data cost are highest.
- Index micro futures do not add strategy evidence; they add leverage, 23h access, no PDT rule, and the 2–3am ET drift, which NY Fed data shows is gone since 2021. Gao/Baltussen-style last-half-hour effects on ES are tradable via MES, but the window is 00:30–01:00 Dubai in winter.
- Crypto: the only peer-reviewed robust effect is weekly time-series momentum (Liu–Tsyvinski, pre-2020 sample); calendar/time-of-day effects are documented as unstable. Funding-rate carry has a theoretical basis but no clean net-of-cost retail study was found.
- FX: no retail-exploitable published edge with post-2020 net-of-cost evidence was found; carry's own house analysts describe it as non-earning since the GFC until a recent uptick.

### Gaps
- Could not access full text of either Concretum paper for cost assumptions, drawdown, hit rate or 2022–2024 per-year results (SSRN not fetched).
- No post-2020 net-of-cost SPY-specific overnight study found; Robot Wealth is a blog with charts only.
- No post-2020 crypto cross-sectional/time-series momentum Sharpe from a primary source.
- No primary SG Trend Index full-year series for 2020–2024.

---

## Key question 2: Which strategies work on daily bars (bot runs once a day) versus requiring intraday attention?

### Takeaway
Daily-bar compatible: ETF trend following (10-month SMA, 12-1 momentum, dual momentum), 12-1 cross-sectional momentum on stocks/ETFs, crypto weekly/daily time-series momentum, crypto funding carry (checked once per funding interval), and the overnight hold (two scheduled orders at fixed times, so a cron-driven bot works). Intraday-only: ORB, first/last-half-hour intraday momentum, Concretum SPY intraday momentum, FX London-open ranges, the ES overnight-drift hour.

### Cited Findings
- Faber-style 10/12-month SMA on S&P 500 monthly closes since 1995 "would have ensured participation in most of the upside price movement while dramatically reducing losses"; EMA version has fewer whipsaws but signalled sells a month later at two major tops. [vendor commentary on monthly rule] — [ETF Trends / Advisor Perspectives](https://www.advisorperspectives.com/commentaries/2023/09/03/moving-averages-sp-finishes-august-down-1-7)
- Liberated Stock Trader's own 200-day MA test on SPY: "underperforms a buy-and-hold strategy in my testing" (period unclear). [vendor/blog] — [Liberated Stock Trader](https://www.liberatedstocktrader.com/200-day-moving-average/)
- GEM toggles between S&P 500, World ex-US and AGG using trailing 12-month returns, monthly. [strategy description] — [einvestingforbeginners](https://einvestingforbeginners.com/?p=11641); Allocate Smartly's Accelerating Dual Momentum cited at ~12% CAGR with no date range. [vendor] — [QuantConnect forum](https://quantconnect.com/forum/discussion/9703)
- Carver's systematic futures approach "only utilise[s] end of day data" (longer-term strategies). [podcast summary, secondary] — [Algorithmic Advantage ep. 33](https://thealgorithmicadvantage.substack.com/p/033-rob-carver-the-comprehensive)
- Liu & Tsyvinski's momentum effect is measured at weekly horizon (last-week return sorts, next-week return). [pre-2020] — [NBER w24877](https://www.nber.org/system/files/working_papers/w24877/w24877.pdf)
- Gao et al. intraday momentum needs the 09:30–10:00 ET return and a trade at 15:30 ET; Concretum SPY strategy uses intraday imbalance signals and trailing stops; ORB uses 5-minute opening range. [see Q1 citations] — [Alpha Architect](https://alphaarchitect.com/2014/08/attention-prop-traders-the-first-half-hour-of-trading-predicts-the-last-half-hour/); [Concretum](https://concretumgroup.com/beat-the-market-an-effective-intraday-momentum-strategy-for-sp500-etf-spy/)
- Overnight-drift window is 02:00–03:00 ET; Krohn-Mueller-Whelan FX pattern is tied to fixing times (London 4pm fix). [see Q1] — [Liberty Street](https://libertystreeteconomics.newyorkfed.org/2026/07/the-disappearing-overnight-drift/); [AEA paper](https://benny.aeaweb.org/conference/2020/preliminary/paper/2dedYfDH)
- STOXX notes the overnight strategy requires a trade at every close and open, which is where costs accrue. [post-2020] — [STOXX](https://stoxx.com/when-do-returns-come-from-an-analysis-of-the-overnight-effect-in-equities-trading/)

### Inferences
- Dubai mapping: a daily-bar ETF/stock bot can run at ~01:00–02:00 Dubai after the US close or at 08:00 Dubai before work, submitting MOO/limit orders for the next session; no attention needed. The overnight hold needs a MOC buy (submitted before 15:50 ET = 23:50 Dubai summer / 00:50 winter) and MOO sell (09:28 ET = 17:28 / 18:28 Dubai), both automatable with cron but both at awkward hours if anything fails.
- Intraday US-share strategies run 17:30–00:00 Dubai summer, 18:30–01:00 winter: feasible after work, but the last-half-hour trades land at midnight/01:00, and ORB screening at 17:30 Dubai collides with evening commute time in winter (18:30).
- The 2–3am ET drift would have been ideal for Dubai (10:00–12:00 local, during work) but is documented as gone since 2021.
- Crypto daily/weekly momentum and funding carry can be scheduled at any Dubai hour; the lack of a market close removes the timing problem but also removes the scheduled "event" that generates most equity anomalies.

### Gaps
- No post-2020 year-by-year trade log for a 200-day/10-month SPY filter was found; cannot report whipsaw counts for 2020, 2022, 2023.
- Allocate Smartly's GEM track record for 2022–2024 was not retrievable (paywalled/not indexed).

---

## Key question 3: Documented post-2020 results for the named effects

### Takeaway
Post-2020 evidence is mixed: SPY overnight effect persisted to mid-2024 (blog-level evidence); ES 2–3am drift vanished (NY Fed, 2021–2025); long-only US momentum funds posted 2020 +27%, 2021 +25%, 2022 -18%, 2023 +18%, 2024 +28%; trend-following indices had a record 2022 and a losing 2023; Concretum's ORB and SPY intraday momentum report high Sharpe over samples ending 2023–2024 but no per-year post-2020 breakdown is public on the summary pages; BTC calendar effects are documented as unstable and weekend/US-hours activity patterns have strengthened then shifted; no post-2020 FX London-open evidence found.

### Cited Findings
- Overnight SPY: persisted through May 2024 per Robot Wealth (charts only). [post-2020, blog] — [Robot Wealth](https://robotwealth.com/revisiting-overnight-vs-intraday-equity-returns/)
- Overnight Euro STOXX 50 ETF 2016–Oct 2025: 12.9% p.a. gross overnight, 7.3% after costs, below the ETF. [post-2020] — [STOXX](https://stoxx.com/when-do-returns-come-from-an-analysis-of-the-overnight-effect-in-equities-trading/)
- ES 2–3am ET drift: ~3.7% p.a. 1998–2020; ~0 Jan 2021–Dec 2025. [post-2020] — [Liberty Street](https://libertystreeteconomics.newyorkfed.org/2026/07/the-disappearing-overnight-drift/)
- 12-1-type momentum proxy (AQR AMOMX): 2020 ~26.8%, 2021 ~25.1%, 2022 ~-17.9%, 2023 ~18.0%, 2024 ~27.8%; AQR International Momentum (AIMOX): 2020 ~16.6%, 2021 ~12.0%, 2022 ~-19.4%, 2023 ~16.7%, 2024 ~8.8%. [post-2020; fund proxies, not UMD] — [Zacks AMOMX](https://zacks.com/funds/mutual-fund/quote/AMOMX/performance); [Zacks AIMOX](https://www.zacks.com/funds/mutual-fund/quote/AIMOX/performance)
- Capital Spectator: momentum and large-cap growth factors "still top US returns in 2024". [post-2020; blog] — [Capital Spectator](https://capitalspectator.com/?p=23053)
- Trend following: SG CTA Index +20.13% in 2022 (record); SG Trend Index -1.37% Jan 2023 and minor losses for 2023; +12.23% YTD end-March 2024. [post-2020; secondary] — [TheFullFX](https://thefullfx.com/year-end-drop-fails-to-dampen-stellar-2022-for-trend-followers/); [TTU Dec 2023](https://www.toptradersunplugged.com/?p=14211); [TTU Mar 2024](https://www.toptradersunplugged.com/?p=14551)
- S&P Systematic Global Macro Index beat SG Trend by 6.48 pp in 2020 and 4.79 pp in early 2021 (SG Trend absolute figures not given). [post-2020] — [S&P Global](https://www.spglobal.com/en/research-insights/market-insights/the-sp-systematic-global-macro-index-trending-to-new-highs)
- ORB stocks-in-play: sample 2016–2023, Sharpe 2.81 (no per-year post-2020 figures on summary pages). [post-2020 sample] — [IDEAS](https://ideas.repec.org/p/chf/rpseri/rp2498.html)
- SPY intraday momentum: 2007–early 2024, Sharpe 1.33 net (no per-year figures on summary page). [post-2020 sample] — [Concretum](https://concretumgroup.com/beat-the-market-an-effective-intraday-momentum-strategy-for-sp500-etf-spy/)
- BTC time-of-day: NYSE hours lead BTC activity; effect strengthened over time, diminished at weekends (FRL 2022). [post-2020] — [Cardiff ORCA](https://orca.cardiff.ac.uk/id/eprint/151082)
- BTC day-of-week: not significant in returns (Yaya 2024). [post-2020] — [JSR](https://journals.ui.edu.ng/index.php/jsr/article/view/636)
- AristoQuant (Medium, Oct 2023, not peer-reviewed): weekday cumulative returns exceed weekend returns, gap narrows in later bull markets. [post-2020; blog] — [Medium](https://medium.com/@aristoquant/bitcoin-weekdays-and-weekends-analysis-00e3aec0ae95)
- PEAD: decline documented through 2020s; 2026 published paper finds trend not significant once signal informativeness is controlled. [post-2020] — [Colorado](https://experts.colorado.edu/display/pubid_511043)
- FX carry 2022: "standout year" (Mackenzie, June 2023); 2023 H1 >20% / H2 0.4% for JPM's 27-currency basket; 2024 yen-surge unwind. [post-2020; press/asset manager] — [Mackenzie PDF](https://www.mackenzieinvestments.com/content/dam/mackenzie/en/insights/jules-boudreau-monthly-commentary-june-2023-en.pdf); [BNN/JPM](https://www.bnnbloomberg.ca/jpmorgan-says-the-golden-year-for-carry-trades-is-near-its-end-1.2001790)

### Inferences
- A 12-1 momentum or GEM bot would have been long US equities through most of 2020–2021 and 2023–2024, and would have taken the 2022 drawdown partially (the long-only momentum fund lost ~18% in 2022; trend indices gained because they could short bonds/go long commodities, which a $1k–10k ETF account can only partly mimic with inverse/commodity ETFs).
- Of the six named effects, only the ES overnight drift has a primary-source post-2020 verdict ("gone"). The overnight SPY effect and the Concretum strategies have post-2020 samples that look favourable but no out-of-sample period after publication (2024).

### Gaps
- No post-2020 study of ES/NQ opening-range breakout on futures specifically was found (ORB evidence is for single stocks).
- No post-2020 evidence on FX London-open range strategies from any academic or regulator source; only trading-education sites.
- No per-year 2022–2024 breakdown for the two Concretum strategies without the full SSRN PDFs.
- No direct Kenneth French UMD annual series was retrieved (fund proxies used instead).

---

## Key question 4: Minimum capital, margin, and which brokers accept UAE residents

### Takeaway
Micro E-mini futures need roughly $2,100–$2,500 overnight initial margin per MES at IBKR-type levels (day margins $40–$150 at discount FCMs), so a $5k–10k account can hold one MES/MNQ overnight; Alpaca crypto fees are 15/25 bps maker/taker at the lowest tier, but Alpaca does not publish a country list and UAE eligibility must be confirmed with support; IBKR has a DIFC branch and third-party sites say UAE residents can open accounts; Bybit holds a full SCA licence for UAE retail, Binance's Dubai VARA licence was limited to qualified retail (AED 500k liquid assets) as of the sources found; Saxo operates via a UAE representative office/DFSA; nothing found on OANDA UAE.

### Cited Findings
Micro futures specs and margin
- MES: $5 multiplier, 0.25-point tick = $1.25; MNQ: $2 multiplier, 0.25 tick = $0.50; cash-settled, quarterly cycle; micros are 1/10 of the E-mini. [vendor spec summaries] — [Schwab](https://www.schwabassetmanagement.com/story/micro-e-mini-futures-contracts); [Ironbeam FAQ](https://www.ironbeam.com/micro-e-mini-futures-faqs/); [NexusFi](https://nexusfi.com/a/instruments/micro-e-mini-futures)
- Overnight margin figures vary by source/date: IBKR-based breakdown $2,301 initial / $2,092 maintenance long MES (undated); a broker list from Sept 2024 showed $1,518; another snapshot gives CME-linked $690 MES / $836 MNQ initial; day-trade margins quoted $40–$150 (MES) and $100–$300 (MNQ). CME margins are risk-based, roughly ~5% of notional, and change with volatility. [vendor; conflicting] — [crosstrade.io](https://crosstrade.io/learn/futures-trading/es-vs-mes); [Optimus Futures](https://optimusfutures.com/blog/micro-vs-mini-futures); [QuantVPS](https://www.quantvps.com/blog/mes-tick-value); [FuturesHive](https://www.futureshive.com/blog/micro-emini-futures-mes-mnq-guide-2025)
- Commission: TradeZero lists $0.39/contract/side for MES; an IBKR user forum post reports ~$0.57 per trade (anecdotal). [vendor/anecdote] — [TradeZero](https://tradezero.com/en-us/support/questions/what-are-the-contract-specifications-for-the-micro-e-mini-s-and-p-500-mes-tradezero-america); [Aeromir forum](https://forums.aeromir.com/threads/interactive-brokers-micro-s-p-e-mini-futures-mes-commissions.2188/post-9839)
- Position-sizing example: a $5,000–$10,000 account can run one MES at a consistent 1% risk per trade. [vendor] — [NexusFi](https://nexusfi.com/a/risk-management/futures-trading-minimum-capital-requirements)
- Carver (podcast summary): ~$100k minimum to capture diversification benefits of a multi-market futures system; $100–500k ideal. [secondary] — [Algorithmic Advantage](https://thealgorithmicadvantage.substack.com/p/033-rob-carver-the-comprehensive)

Crypto
- Alpaca crypto fees: tiered by 30-day volume, 15 bps maker / 25 bps taker at Tier 1 (0–$100k), down to 0/10 bps at $100M+; fee charged on the asset received; spread not published. [primary docs] — [Alpaca crypto fees](https://docs.alpaca.markets/docs/crypto-fees); [Alpaca maker/taker FAQ](https://alpaca.markets/support/crypto-maker-taker-gmt-faq)
- Alpaca crypto availability: "eligible international participants" plus listed US states; Alpaca Crypto LLC is a FinCEN-registered MSB; no FDIC/SIPC protection. [primary] — [Alpaca crypto support](https://alpaca.markets/support/alpaca-cryptocurrency)
- Alpaca's country page lists no countries and tells users to email support; a 2022–2024 forum thread from a Dubai user got no definitive answer, with an unverified claim of a $30k minimum for non-US residents and an error message "crypto trading is not supported in account region" reported by ineligible regions. [primary page + forum] — [Alpaca countries page](https://alpaca.markets/support/countries-alpaca-is-available); [Alpaca forum UAE thread](https://forum.alpaca.markets/t/is-alpaca-api-available-from-united-arab-emirates/10460); [forum region error](https://forum.alpaca.markets/t/crypto-trading-is-not-supported-in-account-region/9530)
- Alpaca has Middle East expansion: Saudi Derayah Financial invested in its $52m Series C (Dec 2024) and it is hiring a Head of BD Middle East covering UAE/GCC. [press] — [BusinessWire](https://businesswire.com/news/home/20241210502819/en/5758591/Alpaca-and-Saudi%e2%80%99s-Derayah-Financial-Announce-Partnership-and-Strategic-Investment-to-Accelerate-Alpaca%e2%80%99s-Middle-East-Business-and-Saudi-Stocks-Offering-Globally); [Greenhouse job](https://job-boards.greenhouse.io/alpaca/jobs/6146873004)
- Bybit: first exchange with full SCA Virtual Asset Platform Operator licence for retail and institutional across the UAE; also provisional VARA licence. [press] — [Yahoo Finance](https://finance.yahoo.com/news/bybit-snags-uae-virtual-asset-142401885.html); [FinanceFeeds](https://financefeeds.com/bybit-gets-licence-operate-virtual-asset-business-dubai/)
- Binance FZE: VARA operational MVP licence (July 2023) limited to institutional and qualified retail (age 21+, AED 500,000 net liquid assets); a 2024 piece claims retail service, conflicting. [press; conflicting] — [Cointelegraph](https://cointelegraph.com/news/binance-wins-operational-crypto-license-in-dubai); [Blockworks](https://blockworks.co/news/binance-dubai-operational-license); [BTW Media](https://btw.media/?p=27013)

Equities/futures brokers
- IBKR: operates a DIFC branch of Interactive Brokers (U.K.) Limited; third-party sites say UAE residents can open accounts with Emirates ID and proof of address, that IBKR accepts AED funding, and that no Islamic/swap-free account is offered. [primary branch page + vendor reviews] — [IBKR DIFC branch](https://www.interactivebrokers.co.uk/en/general/about/difc-branch.php); [comparebroker.io](https://comparebroker.io/brokers/is-interactive-brokers-legal-in-united-arab-emirates); [investingintheweb](https://investingintheweb.com/brokers/best-trading-platforms-uae/)
- Saxo: lists futures and forex; said to operate in the UAE through a representative office licensed by the UAE Central Bank, elsewhere described as DFSA-regulated. [vendor reviews; inconsistent] — [ForexBrokers.com UAE guide](https://www.forexbrokers.com:443/guides/united-arab-emirates); [investingintheweb UAE](https://investingintheweb.com/investment-apps/best-online-brokers-in-uae)
- UAE regulator is the SCA; brokers are not required to be SCA-authorised to accept UAE residents. [vendor] — [ForexBrokers.com](https://www.forexbrokers.com:443/guides/united-arab-emirates)

### Inferences
- With $1k–$5k, overnight micro-futures positions are marginal (one MES at ~$2.1–2.5k initial margin leaves little buffer; a 2% S&P move on one MES is ~$500 or 10% of a $5k account). With $5k–$10k, one or two MES/MNQ held overnight is workable at 1% risk. Day-trade margins of $40–$150 are irrelevant for a day-job trader who cannot babysit intraday positions.
- Crypto is the lowest-capital entry (no margin needed for spot, fractional sizing), but Alpaca crypto for a UAE resident is unconfirmed; Bybit is the only exchange found with explicit UAE-wide retail licensing.
- For US ETFs/shares, IBKR via DIFC/UK appears to be the practical path; the US PDT rule ($25k) constrains intraday share strategies like ORB in a margin account (PDT rule itself not re-sourced in this session; treat as background knowledge).

### Gaps
- No primary CME margin table retrieved (cmegroup.com timed out); figures above are vendor snapshots and conflict.
- No official IBKR statement on UAE onboarding entity, or on IBKR micro-futures commission schedule.
- No Alpaca confirmation of UAE eligibility for equities or crypto, or of any non-US minimum deposit.
- OANDA UAE status: nothing found.
- Saxo's UAE licensing (Central Bank rep office vs DFSA) not resolved.
- Binance's current (2025–2026) retail status in Dubai not resolved.

---

## Key question 5: Where retail traders systematically lose (FX/CFD leverage, crypto perps, 0DTE options)

### Takeaway
Regulator and academic data consistently show large majorities of retail accounts losing in leveraged products: 74–89% of CFD accounts (ESMA 2018 national analyses), 82% (FCA 2016 sample) and 67–77% at individual brokers' current risk warnings; retail 0DTE option buyers lost ~$358k/day and >$70m over two years after daily expirations began (Münster study), with ~60% of losses from transaction costs; on Hyperliquid, front-end (retail-proxy) perp traders lost $1.11bn while market makers gained $208m. Option sellers earned a premium in the 0DTE study, which is the contrast case.

### Cited Findings
- ESMA (March 2018): national regulator analyses found 74–89% of retail CFD accounts typically lose money, average losses per client €1,600–€29,000; measures introduced leverage caps, negative balance protection and mandatory loss-percentage warnings. [pre-2020; regulator] — [ESMA](https://www.esma.europa.eu/node/84933)
- FCA: 2016 proposals cited a client sample in which 82% lost money; a later review found 76% of retail customers using advisory/discretionary CFD services lost money; COBS 22.5 mandates a provider-specific loss percentage in the warning. [regulator; pre-2020 data] — [FCA Handbook COBS 22.5](https://www.handbook.fca.org.uk/handbook/COBS/22/5.html); [Investment Week on FCA](https://investmentweek.co.uk/investment-week/news/3000752/fcas-crackdown-cfds-retail-market); [Investment Week 2](https://investmentweek.co.uk/investment-week/news/3024111/fca-uncovers-significant-client-risk-retail-cfd-market)
- Current broker self-reported CFD loss rates: Fortrade 67% and 75% (two entities); FxPro 77% (page dated May 2026). [vendor disclosures; post-2020] — [Fortrade](https://fortrade.com/faqs/regulation); [BrokerChooser on FxPro](https://brokerchooser.com/ja/broker-reviews/fxpro-review/cfd-risk-warning)
- 0DTE: Beckmeyer, Branger & Gayda (Univ. of Münster, 2023): retail lost ~$358,000/day on 0DTE options after daily expirations began May 2022; >$70m over ~2 years (another write-up aggregates $125m at ~$350k/day); ~60% of daily losses from transaction costs; ~60% from put purchases; average retail long position lost 53% over full sample and 61% since May 2022; "selling insurance earned a large premium"; market makers profited via fees. [post-2020; academic via press] — [Bloomberg](https://www.bloomberg.com/news/articles/2023-04-21/day-traders-lose-358-000-per-day-gambling-on-zero-day-options); [Neudata literature review](https://neudata.co/literature-reviews/zero-day-to-expiry-options-a-losing-bet-for-retail-traders); [WealthManagement](https://www.wealthmanagement.com/equities/retail-investors-are-in-love-with-same-day-options)
- Crypto perps: 2026 Hyperliquid study (AFT 2026 extended abstract) classifies front-end wallets as predominantly retail: front-end traders lost $1.11bn, market makers gained $208m, algorithmic takers roughly broke even (marked against midprice two hours later, net of fees). [post-2020; peer-reviewed venue, extended abstract] — [Dagstuhl AFT 2026](https://drops.dagstuhl.de/entities/document/10.4230/LIPIcs.AFT.2026.36)
- Coinglass: $154.64bn total crypto liquidations in 2025; longs ~80–90% of liquidations in the October 2025 crash; perps offered at 50x–100x+ leverage. [trade press] — [Yahoo Finance](https://finance.yahoo.com/news/3-crypto-futures-trading-mistakes-170000293.html); [KuCoin news](https://www.kucoin.com/news/flash/us-retail-traders-flock-to-high-risk-perpetual-futures-contracts)
- Cointelegraph: professional-heavy venues (CME, OKX, Deribit) show much lower liquidation ratios than retail-driven exchanges. [trade press] — [Cointelegraph](https://cointelegraph.com/markets/3-ways-futures-traders-can-use-leverage-and-avoid-liquidation-losses)
- A widely repeated "70–97% of day traders lose" range has no traceable primary study in the results. [unverified] — [Telegram-ads report](https://telegramads.it/blog/telegram-ads-leverage-derivatives-trading-2026)

### Inferences
- The loss statistics cluster around leverage plus transaction costs, not around any particular market: CFD FX (leverage up to 30:1 under ESMA caps), perps (50–100x), and 0DTE (effective leverage via gamma plus wide spreads). A $1k–10k account trading spot ETFs or one micro contract at 1% risk is structurally outside the population these statistics describe, but any strategy whose gross edge is a few bps per trade (overnight hold, intraday FX seasonality) sits inside the "60% of losses are costs" regime.
- The contrast case (SPX/SPY premium selling) is the only one of the six where a published study attributes positive expected returns to the retail-accessible side (short options), but the same study shows the losses come from buyers, so the premium is paid by the retail flow itself and is exposed to tail events; no post-2020 Sharpe for a retail-sized SPY premium-selling program was found in this session.

### Gaps
- No ESMA aggregate CFD loss update after 2018 was found; only per-broker warnings.
- No peer-reviewed study of retail losses on centralised crypto perp exchanges (Hyperliquid is on-chain, retail is proxied).
- No regulator statistic on retail futures (micro E-mini) account profitability found.
- The 0DTE paper's own PDF was not fetched; numbers come from press and a literature-review summary and differ slightly between write-ups.

---

## Supplementary: per-market comparison table (researcher synthesis of the citations above)

| Market / strategy | Best evidence (period) | Reported effect size | Survives costs? | Post-2020 status | Min capital (practical) | Round-trip cost | Bot cadence | Dubai hours |
|---|---|---|---|---|---|---|---|---|
| ES/NQ micros: 2–3am ET drift | NY Fed 1998–2020 | 3.7% p.a. in 1 hour | CXO: negative after spread | Gone 2021–2025 (NY Fed 2026) | ~$2.5k/MES overnight | ~$0.8–1.2 commissions + 1 tick | intraday, fixed hour | 10:00–12:00 |
| ES micros: last-half-hour momentum | Baltussen JFE 2021 (1974–2020) | "highly significant", reverts next days | not quantified for retail | sample ends 2020 | ~$2.5k/MES | same | intraday | 23:30–01:00 |
| US shares: ORB stocks in play | Concretum 2016–2023 (WP) | Sharpe 2.81, >1,600% | authors say yes, assumptions unseen | in-sample only | PDT rule implies $25k for margin day trading (background) | data + commissions, many fills | intraday 5-min | 17:30–00:00 / 18:30–01:00 |
| SPY intraday momentum | Concretum 2007–2024 (WP) | Sharpe 1.33, 19.6% p.a. net | authors say yes | in-sample to early 2024 | any (SPY fractional) | 1 spread/day | intraday | as above |
| SPY/QQQ overnight hold | Robot Wealth 2024; STOXX 2016–2025 (EU) | EU: 12.9% gross, 7.3% net, < ETF | marginal | persisted to 2024 (blog) | any | 2 spreads/day | 2 scheduled orders | 23:50 and 17:30 |
| 12-1 momentum stocks/ETFs | AQR fund proxy 2020–2024 | +27/+25/-18/+18/+28% | fund net of fees | mixed, 2022 drawdown | any | monthly rebalance | daily/monthly | any |
| PEAD | literature 2010–2026 | ~1%/yr residual (global thesis) | marginal | declining | n/a | n/a | daily | any |
| Crypto TS momentum | Liu–Tsyvinski 2018 | top-quintile weekly Sharpe 0.45 vs 0.19 | not costed | no post-2020 primary | $100s | 30–50 bps (Alpaca T1) | weekly/daily | any |
| Crypto time-of-day/weekend | Baur 2018; FRL 2022; Yaya 2024 | unstable, "efficient" | no | diminishing | $100s | 30–50 bps | intraday | any |
| Crypto funding carry | arXiv 2212.06888 (2020–2024) | funding ~15 of ~53 units BTC | untested | theoretical | perps access needed (Bybit UAE) | funding every 8h + fees | 8-hourly | any |
| FX carry/momentum/time-of-day | JPM/Citi press; KMW fixing paper | G10 carry ~0 since GFC; 2023 H1 +20% basket | small edges "hard to harness" | 2024 unwind | $100s on CFD | spread ~1 pip | daily or intraday | 11:00 London open; 17:00–21:00 overlap |
| ETF trend / dual momentum | Faber, Antonacci (pre-2014); SG indices | SG CTA +20% 2022, 2023 negative | yes (monthly turnover) | mixed | any | 1 spread/month | monthly | any |
| SPX/SPY premium selling (contrast) | Münster 0DTE 2022–2024 | sellers "earned a large premium"; buyers -53% | sellers yes, tail risk | active | SPX needs >$10k margin (background) | spreads + fees | intraday/daily | 17:30–00:00 |

