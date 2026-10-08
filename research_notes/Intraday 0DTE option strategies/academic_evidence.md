# Academic and Quantitative Evidence on Buying 0DTE/1DTE Index Options Intraday

Scope: US index ETFs/indices (SPY, QQQ, IWM, SPX/NDX). Each finding is tagged by source type: **[peer-reviewed]**, **[working paper]**, **[exchange/industry]**, **[independent replication, not peer-reviewed]**, **[vendor/blog claim]**. Sample periods are stated wherever the source gave them; pre-2020 samples and futures-based results are flagged explicitly.

---

## Key Question 1: What do studies say about the average P&L of 0DTE option buyers vs sellers, and how does intraday theta decay behave hour by hour on expiration day?

### Takeaway
Every quantitative source found (one working paper using exchange retail-flag data, one working paper on realized SPXW 0DTE payoffs 2016-2026, and vendor straddle studies) agrees that unconditional buying of at-the-money or out-of-the-money 0DTE index options has negative average returns, with roughly 60% of retail losses attributable to transaction costs and the rest to positioning; the 0DTE variance risk premium is positive but economically tiny (~0.2% of spot at most), so the seller's edge is also thin after costs. No peer-reviewed study measures hour-by-hour theta on expiry day; practitioner measurements agree decay is back-loaded (accelerating after ~2-3 PM, sharp drop near 3:30 PM) and that time value decays on a "trading-hours/volume clock" rather than calendar time.

### Cited Findings

**Retail 0DTE buyers lose money (Beckmeyer, Branger, Gayda, "Retail Traders Love 0DTE Options... But Should They?", SSRN 4404704) [working paper]**
- Sample: intraday trade data Jan 2005-Feb 2023, 0DTE subset Jan 2021-Feb 2023 (March 2023 version). Roughly 75% of retail trades in S&P 500 options were 0DTE; more than 40% of all traded SPX contracts expired same day — [WealthManagement.com summary of the paper](https://wealthmanagement.com/equities/retail-investors-are-love-same-day-options)
- Retail investors lost more than $70 million over the ~2-year 0DTE sample; average daily losses $184,000 for the full sample, rising to $358,000/day after May 16, 2022 (introduction of daily SPX expirations) — [WealthManagement.com](https://wealthmanagement.com/equities/retail-investors-are-love-same-day-options)
- Later versions of the paper (sample extended to Feb 2021-Sep 2023) report $241,000 average daily retail losses and $350,000/day after May 16, 2022; the figures are version-dependent, so cite the specific version used — [ResearchGate listing](https://www.researchgate.net/publication/370012499_Retail_Traders_Love_0DTE_Options_But_Should_They); [FoFI 2024 conference version PDF](https://wp.lancs.ac.uk/fofi2024/files/2024/04/FoFI-2024-146-Leander-Gayda.pdf)
- About 60% of daily losses came from transaction costs and about 60% came from positions in 0DTE **put** options — [WealthManagement.com](https://wealthmanagement.com/equities/retail-investors-are-love-same-day-options)
- Retail **long** option positions lost 53% of their value over the full sample (61% since May 2022); retail **short** positions returned +48% (+56% since May 2022) — [WealthManagement.com](https://wealthmanagement.com/equities/retail-investors-are-love-same-day-options)
- Retail effective spreads were 6.1% for calls and 4.9% for puts (non-retail: 13.1% and 10.1%), i.e. retail gets price improvement but spreads are still ~5-6% of premium per side — [WealthManagement.com](https://wealthmanagement.com/equities/retail-investors-are-love-same-day-options)
- 72.2% of retail orders were for a single contract; most 0DTE positions were closed before expiration; retail kept trading with under an hour to expiry; retail were net buyers, leaving market makers net short — [WealthManagement.com](https://wealthmanagement.com/equities/retail-investors-are-love-same-day-options)
- Authors' explanation: "strong preference for high-risk, lottery-like assets... Their hunger for lottery-like assets leads to large aggregate losses" — [WealthManagement.com](https://wealthmanagement.com/equities/retail-investors-are-love-same-day-options)
- Multi-leg retail trades also lose on average but their net losses plateaued from early 2023 — [SSRN/ResearchGate summary](https://www.researchgate.net/publication/370012499_Retail_Traders_Love_0DTE_Options_But_Should_They)

**Realized 0DTE payoffs and the 0DTE variance risk premium (Vilkov, "0DTE Trading Rules", SSRN 4641356; annotated draft on GitHub) [working paper]**
- Data: SPXW 0DTE options, Sept 2016-Jan/Feb 2026, Cboe 30-minute option bars with NBBO; main analysis opens positions at 10:00 ET and holds to 16:00 ET cash settlement; moneyness 0.98-1.02 — [Vilkov annotated paper (GitHub)](https://github.com/vilkovgr/0dte-strategies/blob/main/docs/paper/paper-annotated.md); [SSRN](https://ssrn.com/abstract=4641356)
- The full-sample 0DTE variance risk premium (implied minus realized variance to expiry) is positive and statistically significant but economically small: median realized VRP from 10:00 ET to expiry is ~0.0011% of the underlying; even with zero realized variance the premium is only ~0.20% of spot — [Vilkov annotated paper](https://github.com/vilkovgr/0dte-strategies/blob/main/docs/paper/paper-annotated.md)
- Buying ATM-to-OTM calls and most puts loses on average (PnL scaled by spot); selling slightly OTM calls and puts is profitable in up to 75% of observations; short strangles win in at least 75% of observations; median PnL for ATM long directional spreads is typically negative; risk reversals are the only structure with positive mean, median and 25th-percentile PnL, but the mean is only ~0.01% of spot — [Vilkov annotated paper](https://github.com/vilkovgr/0dte-strategies/blob/main/docs/paper/paper-annotated.md)
- Left-tail expected shortfall ES(1%) of short structures is ~0.58-1.58% of the underlying, large relative to average daily PnL; moving from mid to bid/ask + 0.5 bp lowers mean PnL and Sharpe for most strategies — [Vilkov annotated paper](https://github.com/vilkovgr/0dte-strategies/blob/main/docs/paper/paper-annotated.md)
- Conditional rules set at 10:00 ET (logistic classifier of net PnL > 0, 252-day rolling window, predictors: 0DTE implied variance, implied skew, slope, lagged realized moments, lagged strategy PnL), out-of-sample April 2019-Feb 2026, annualized gross/net Sharpe: put ratio spread 1.18/0.93; short strangle/straddle 0.56/0.39; iron butterfly/condor 0.77/-0.20; call ratio spread unattractive; top-3 basket 1.12/0.82; all-strategy basket 0.81/0.25; ridge-logit / elastic-net-logit reach net Sharpe slightly above 1.0 — [Vilkov annotated paper](https://github.com/vilkovgr/0dte-strategies/blob/main/docs/paper/paper-annotated.md)
- VIX-regime sorting: bear put and put ratio spreads earn more on high-VIX days, call spreads earn more on low-VIX days; entry-time variants (prior-day 16:00, 13:00, 10:00, 15:00) leave qualitative findings unchanged — [Vilkov annotated paper](https://github.com/vilkovgr/0dte-strategies/blob/main/docs/paper/paper-annotated.md)
- SSRN abstract summary: "a positive 0DTE variance risk premium exists, but at same-day horizons its economic size is small and hard to capture after realistic trading costs. Returns are wide and tail-dominated" — [SSRN 4641356](https://ssrn.com/abstract=4641356)

**Expiring SPX option returns, monthly expiry window (Baltussen, Terstegge, Whelan, "The Derivative Payoff Bias") [working paper, AEA 2025]**
- Unhedged ATM SPX put returns from the 3rd-Thursday close to expiry averaged -51% (counterfactual expiry return -30.9%); ATM calls averaged +1.8% from Thursday close to Friday open vs counterfactual -33.2% — [AEA 2025 program paper](https://www.aeaweb.org/conference/2025/program/paper/N7rsBN2N). Note: monthly 3rd-Friday expirations, not a daily-0DTE sample.

**Exchange data on who buys and sells 0DTE [exchange/industry]**
- Cboe: SPX 0DTE flow is closely balanced between buyers and sellers (example: an August 2023 SPX put, ~52,000 contracts bought vs ~55,000 sold, market makers net short ~3,000); >95% of customer opening volume is in capped-risk formats; naked short calls/puts <5% of new customer positions; retail ~50-60% of SPX 0DTE volume — [Cboe research note "0DTE Index Options and Market Volatility"](https://cdn.cboe.com/resources/education/research_publications/gammasqueezes.pdf); [Concretum Research summary citing Cboe](https://concretumgroup.substack.com/p/the-rise-of-0dte-options)
- SPX 0DTE average daily volume: 388k contracts (Q1 2022) to 1.98M (Q1 2025); record monthly ADV 3.3M in June 2026; record 66.2% share of SPX volume in July 2026; retail share 57% in June 2026 (Cboe commentary quoted by Concretum; the June 2026 figures could not be verified directly on Cboe's site) — [Concretum Research](https://concretumgroup.substack.com/p/the-rise-of-0dte-options)

**0DTE implied vs realized (small-sample backtests)**
- Iron condors on SPX 0DTE over 12 months of 1-minute data were profitable in both tested variants; implied volatility in the 0DTE market was overstated relative to realized — [Profitability of selected 0DTE index options strategies (ResearchGate, 2025)](https://www.researchgate.net/publication/388321185_Profitability_of_selected_0DTE_index_options_strategies). Short sample; treat as weak evidence.
- **[vendor/blog claim]** FlashAlpha replayed 193 SPY Wednesday sessions (Jul 2022-Apr 2026): the 10:00 ET ATM straddle implied move contained the close 71.0% of the time vs ~68.3% under fair pricing; median realized/implied move ratio 0.589 vs ~0.674 fair; realized moves ran ~13% below implied; worst single miss was a +8.72% day vs 3.51% implied — [FlashAlpha](https://flashalpha.com/articles/are-0dte-straddles-overpriced-193-spy-sessions-data-study); [DEV Community write-up](https://dev.to/tomasz_dobrowolski_35d32c/are-0dte-straddles-overpriced-i-replayed-193-spy-sessions-to-find-out-58eh)

**Intraday theta decay profile on expiry day (no peer-reviewed measurement found)**
- **[vendor/blog claim]** Option Alpha sampled SPX 0DTE 5-wide vertical spreads every minute over ~30 calendar days in mid-2024: decay is exponential, gradual in the morning, accelerating in the afternoon, with a sharp drop-off around 3:30 PM ET; they infer that entering (short) early in the day yields lower returns — [Option Alpha: The Truth About 0DTE Options Time Decay](https://optionalpha.com/blog/0dte-options-time-decay); [Option Alpha video](https://optionalpha.com/videos/0dte-options-time-decay-research-how-to-take-advantage-of-it)
- **[vendor/blog claim, model-based]** Moontower: a uniform-calendar-time model overstates early-day decay; using intraday volume as the "vol-time" clock, the 0DTE straddle barely decays over quiet midday periods (e.g. noon to 12:30), does not start decaying until the open, and loses all value over the 6.5-hour session — [Moontower: Pricing 0DTEs](https://blog.moontower.ai/pricing-0dtes/)
- **[vendor/blog claim, closed-form]** ATM straddle ≈ 0.8 × S × σ × √T, so per-hour decay on expiry day is far steeper than for a 30-day option — [HMA Quant](https://hmaquant.substack.com/p/0dte-options-how-zero-day-trading)
- **[vendor/blog claim, illustrative only, unsourced]** MarketXLS: ATM SPX option loses ~$0.40-0.60 in the first hour; ~60-70% of time value is gone in the final three hours — [MarketXLS](https://marketxls.com/blog/0dte-theta-decay-what-every-trader-should-know)
- Vilkov notes OTM time value is already small a few hours before expiry, which limits premium available to sellers (and symmetrically the cost to buyers late in the day) — [Vilkov annotated paper](https://github.com/vilkovgr/0dte-strategies/blob/main/docs/paper/paper-annotated.md)

### Inferences
- The retail long-side loss rate (53-61% of premium lost over a two-year sample) combined with ~5-6% effective spreads per side implies a buyer needs a directional edge on the order of several percent of premium per trade just to break even; the measured 0DTE VRP (~0.2% of spot ceiling) is not the main drag for buyers — spreads and poor positioning are.
- Because time value follows a trading-hours/volume clock with a lull at midday and steep decay after ~2:30-3:30 PM, a buyer who holds through the midday lull pays relatively little theta, while a buyer who enters after 2 PM is competing against the steepest decay. This is consistent across the (non-academic) sources but is not measured in a peer-reviewed study.
- The seller-side edge is also small and tail-dominated (ES(1%) ~0.6-1.6% of spot), so the market is close to fair at same-day horizons; the exploitable component is directional/timing skill, not the premium itself.

### Gaps
- No peer-reviewed paper measures 0DTE time value hour by hour across many sessions; FlashAlpha's SPY dataset and Option Alpha's SPX spread sampling are the only empirical curves and both are vendor-run.
- Vilkov's single-leg mean/median payoff tables for ATM calls/puts/straddles are in tables not reproduced in the annotated text; exact numbers could not be retrieved (SSRN returns 403 to automated fetch).
- Beckmeyer et al.'s results on retail P&L by time of day of entry were not retrievable (PDF text extraction failed; no pdftotext/pypdf available in this environment).
- Todorov et al. "Intraday Volatility Patterns from Short-Dated Options" (SPX options 2018-2020) PDF could not be text-extracted; its quantitative intraday variance ratios are missing.

---

## Key Question 2: Which intraday return predictabilities on SPY/QQQ are statistically robust and still present after 2020?

### Takeaway
Market intraday momentum (first half-hour / rest-of-day predicts last half-hour) is the most replicated effect (two JFE papers, SPY 1993-2013 and 60+ futures 1974-2020), with the equity-index effect tied to dealers' negative gamma and leveraged-ETF rebalancing; but out-of-sample studies (Rosa 2022; QuantConnect 2015-2020; two 2025-26 replications of the Zarattini SPY momentum strategy) show the plain version has faded, survives only inside ~2 bps/trade of slippage, and is strongest on high-volatility, high-volume, negative-dealer-gamma days. The intraday vol/volume U-shape is robust; broad intraday technical rules on SPY have no value after data-snooping correction.

### Cited Findings

**Gao, Han, Li, Zhou (2018, Journal of Financial Economics) "Market Intraday Momentum" [peer-reviewed; pre-2020 sample]**
- SPY data 1993-2013: the first half-hour return (measured from the previous close, so it includes the overnight move) predicts the last half-hour return; the predictability is stronger on more volatile days, higher-volume days, recession days and major macro news days; also exists for 10 other actively traded ETFs — [SSRN 2440866](https://papers.ssrn.com/sol3/papers.cfm?abstract_id=2440866); [ScienceDirect](https://www.sciencedirect.com/science/article/abs/pii/S0304405X18301351)
- Paper's reported market-timing average annual returns: 6.67% (SPY), 11.72% (IWM), 24.22% (IYR); equal-weighted 14.2%; stated to remain significant after trading fees — [QuantConnect replication page quoting the paper](https://www.quantconnect.com/research/15348/intraday-etf-momentum/)
- The paper frames intraday volume and volatility as U-shaped with high volume and volatility in the last half hour — [search summary of Gao et al. introduction](https://www.sciencedirect.com/science/article/abs/pii/S0304405X18301351)
- **[independent replication]** QuantConnect implemented the rule on SPY/IWM/IYR with minute data, Jan 2015-Aug 2020: strategy Sharpe -0.63 vs benchmark 0.58 over the full period; strategy Sharpe +1.45 during the Feb-Mar 2020 crash (benchmark -1.47); 0.31 during the Mar-Jun 2020 recovery; "produces lower returns over our testing period" — [QuantConnect](https://www.quantconnect.com/research/15348/intraday-etf-momentum/)
- Asia-Pacific replication (Pacific-Basin Finance Journal 2023): the effect "is not as pervasive in the APAC markets when compared to the US evidence" — [Monash PBFJ paper](https://researchmgt.monash.edu/ws/files/519509174/494419119_oa.pdf)

**Baltussen, Da, Lammers, Martens (2021, JFE 142(1):377-403) "Hedging Demand and Market Intraday Momentum" [peer-reviewed; futures, sample ends May 2020]**
- 60+ futures (17 equity index, 16 bond, 21 commodity, 8 currency), Dec 1974-May 2020, one-minute data; rest-of-day return predicts last-30-minute return; pooled out-of-sample R² for equity-index futures 2.88%; significant and positive in 14 of 17 equity-index futures — [Danfin summary of the working paper](https://danfin.net/intraday-momentum-final-30-minutes); [SSRN 3760365](https://papers.ssrn.com/sol3/papers.cfm?abstract_id=3760365)
- NQ (Nasdaq-100 futures, Apr 1996-May 2020, 9:30-16:00 session): coefficient 6.36 (×100), t = 7.97, adj. R² 4.10%, OOS R² 3.76% — [Danfin](https://danfin.net/intraday-momentum-final-30-minutes)
- S&P 500 futures on negative-dealer-gamma days: coefficient 6.63, t = 4.78, R² 3.58%; **positive-gamma days show no significant momentum** — [Danfin](https://danfin.net/intraday-momentum-final-30-minutes)
- Equal-weighted timing portfolios (gross of costs): equity-index futures 6.86% annualized, Sharpe 1.73, success rate 55%; bonds 2.16%/1.62/55%; commodities 4.34%/1.42/56%; currencies 0.85%/0.87/53%; the last-half-hour move reverts within ~2 days for equities; S&P 500 futures kept a positive net Sharpe assuming a one-tick cost — [Danfin](https://danfin.net/intraday-momentum-final-30-minutes)
- Predictability ends at the 4:00 PM cash close (rest-of-day returns do not predict the 4:00-4:15 futures return); markets with more leveraged-ETF activity show stronger momentum; mechanism is gamma-hedging demand from option market makers and leveraged ETFs — [Danfin](https://danfin.net/intraday-momentum-final-30-minutes); [Harbourfront Quant summary](https://harbourfrontquant.substack.com/p/market-intraday-momentum-and-hedging)
- Follow-up: Park and Zhao (2025, working paper) argue hedging demand becomes inelastic outside dealers' break-even ranges, strengthening momentum on large-move days — [NFA 2025 paper](https://portal.northernfinanceassociation.org/viewp.php?n=2240183764)
- Baltussen, Da, Soebhag "End-of-Day Reversal": for **individual stocks** early-day return negatively predicts the last half-hour return (reversal, not momentum) — [EFMA 2024 paper](http://www.efmaefm.org/0EFMAMEETINGS/EFMA%20ANNUAL%20MEETINGS/2024-Lisbon/papers/EndofDayReversal_withnames.pdf)

**Rosa (2022, Journal of Futures Markets 42(12):2218-2234) "Understanding intraday momentum strategies" [peer-reviewed; S&P 500, Nasdaq-100, DJIA futures]**
- Out of sample, the forecasting power of the overnight/early return for the final half hour "vanishes" rather than decays, suggesting sample-specific predictability; a Markov-switching model finds two regimes with predictability depending on signal strength; a threshold strategy (trade only when the signal is large) beats an always-active one — [Wiley](https://onlinelibrary.wiley.com/doi/abs/10.1002/fut.22375); [EconPapers](https://econpapers.repec.org/RePEc:wly:jfutmk:v:42:y:2022:i:12:p:2218-2234)

**Zarattini, Aziz, Barbon (2024/25, SSRN 4824172) "Beat the Market: An Effective Intraday Momentum Strategy for S&P500 ETF (SPY)" [working paper; authors run trading-education businesses]**
- SPY 2007-early 2024: total return 1,985% net of costs, 19.6% annualized, Sharpe 1.33; trend positions are initiated as soon as price breaks a "noise band" rather than only in the last 30 minutes; tested commissions/slippage, day-of-week and volatility regimes — [SSRN 4824172](https://papers.ssrn.com/sol3/papers.cfm?abstract_id=4824172); [Concretum summary](https://concretumgroup.com/beat-the-market-an-effective-intraday-momentum-strategy-for-sp500-etf-spy/)
- Rules as described by a reviewer: noise band = N × VolSinceOpen (historical average absolute move from the open to each time of day, capturing intraday volatility seasonality); long above the upper band / short below the lower band; VWAP trailing stop (exit long when price crosses below the day's VWAP, reverse for shorts); early exit if trade moves against; volatility-targeted sizing; flat at close; hit ratio ~43% with convex payoff; better in VIX > 20 regimes — [QuantMacro paper review](https://quantmacro.substack.com/p/paper-review-an-effective-intraday)
- **[independent replication]** codecat-ops replication on SPY and ES: Sharpe 1.11, alpha +16.7%/yr (t = 2.85), beta ≈ 0 vs paper's 1.33/19.6%; **recent Sharpe ≈ 0 on both instruments, described as "edge compression since 2025"** — [GitHub codecat-ops](https://github.com/codecat-ops/zarattini-2024-momentum-spy)
- **[independent replication]** francesco-nicolo replication (58 SPY backtests, closed-form cost model, Deflated Sharpe): the 271.4% return falls to zero at 2.2 bps of slippage per trade beyond the quoted spread; beta -0.05 and max drawdown 9.0% vs 40.2% for buy-and-hold held up — [GitHub francesco-nicolo](https://github.com/francesco-nicolo/intraday-momentum-replication)
- **[independent replication]** A pre-registered test of 50 published intraday futures rules under White's reality check found "the best one fades after publication" — [GitHub NostroBenJ](https://github.com/NostroBenJ/intraday-strategy-replication)

**Overnight vs intraday (Lou, Polk, Skouras 2019, JFE 134(1):192-213) [peer-reviewed; pre-2020]**
- Across 14 strategies, profits accrue either entirely overnight (reversal, momentum) or entirely intraday, with opposite signs across components; the smoothed overnight-minus-intraday spread forecasts a strategy's close-to-close performance — [LSE PDF](https://personal.lse.ac.uk/polk/research/TugOfWar.pdf); [RePEc](https://ideas.repec.org/a/eee/jfinec/v134y2019i1p192-213.html)
- Companion paper "The Day Destroys the Night, Night Extends the Day": average quarterly market overnight return 1.8% vs average quarterly intraday return ≈ 0 — [LSE PDF](https://personal.lse.ac.uk/polk/research/LouPolkSkouras.pdf)

**Time-of-day volatility and volume (U-shape)**
- Andersen and Bollerslev (1997) found a U-shaped diurnal pattern in S&P 500 absolute 5-minute returns; an options-based study of SPX short-dated options 2018-2020 (with 5-minute SPY) also finds "the familiar U-shape with volatility higher at market open and market close relative to the middle of the trading day" — [Todorov et al., Kellogg PDF](https://www.kellogg.northwestern.edu/faculty/todorov/htm/papers/odp.pdf)
- Dissenting detail: ICI found the first 30 minutes substantially more volatile than the last 30 minutes, with end-of-day volatility only slightly above midday (older sample) — [ICI](https://www.ici.org/viewpoints/view_12_etfs_intraday)
- On days with large overnight gaps, the SPY volume profile moves from a U toward an inverted J (front-loaded) — [Quintet Volume Projection, arXiv 1904.01412](https://arxiv.org/pdf/1904.01412)

**Intraday reversal on 0DTE / positive-gamma days (Dim, Eraker, Vilkov 2024; Adams, Dim, Eraker, Fontaine, Ornthanalai, Vilkov 2025) [working papers, resubmitted to RFS]**
- Index volatility is ~60 annualized bps lower on days with 0DTE trading (identified from Tue/Thu expirations before May 2022); market makers hold larger net gamma on expiration days and stay net long gamma through the day; higher net gamma predicts lower volatility over the next 10 minutes, stronger E-mini order-flow reversals and negative high-frequency momentum, fading after ~1 hour; the hedging-to-volatility multiplier is ~-4 — [Quantpedia summary](https://quantpedia.com/do-sp500-0dtes-options-increase-market-volatility/); [SSRN 4692190](https://doi.org/10.2139/ssrn.4692190); [SSRN 5641974](https://papers.ssrn.com/sol3/papers.cfm?abstract_id=5641974)

**Intraday technical rules on SPY (Marshall, Cahan, Cahan 2008, Journal of Empirical Finance 15:199-210) [peer-reviewed; pre-2020]**
- 7,846 rules (filter, moving average, support/resistance, channel breakout, OBV) on 5-minute SPY data Jan 2002-Dec 2003: none profitable after bootstrap data-snooping adjustment; "no evidence of any systematic intraday inefficiencies" — [ScienceDirect](https://www.sciencedirect.com/science/article/abs/pii/S0927539807000588); [EconPapers](https://econpapers.repec.org/RePEc:eee:empfin:v:15:y:2008:i:2:p:199-210)

### Inferences
- The robust, mechanism-backed effect is last-half-hour continuation on days when dealers/leveraged ETFs are short gamma; on 0DTE-heavy, positive-dealer-gamma days (increasingly common since 2022) the same literature predicts reversal and dampened volatility, which is the opposite of what a long-gamma, trend-riding buyer wants.
- Effect sizes are small (OOS R² ~3-4%, hit rate ~55%, annual return ~7% on SPY gross) and both the academic and replication evidence put the break-even cost at ~2 bps/trade, which is well below the ~5-6% of premium effective spread on 0DTE options; the ETF-level edge does not map one-for-one into options without a large payoff-convexity benefit.
- Every post-2020 out-of-sample test found (QuantConnect 2015-20, Rosa, codecat-ops 2025-26) shows the plain SPY momentum rule at or below zero Sharpe except during high-volatility crash regimes.

### Gaps
- Gao et al.'s exact regression coefficients, R², and net-of-cost Sharpe could not be retrieved (SSRN and ScienceDirect blocked automated fetch); the numbers above are the annual returns quoted by QuantConnect.
- No peer-reviewed study was found that tests intraday momentum on QQQ or IWM ETFs specifically after 2020; the NQ-futures evidence ends May 2020.
- No source directly re-estimates the volatility U-shape on SPY across 2020-2026.

---

## Key Question 3: Does the opening-range-breakout evidence (Zarattini & Aziz) support trading it with options, and what stop/target structure did those papers use?

### Takeaway
The QQQ 5-minute ORB paper's rules are: trade in the direction of the first 5-minute candle at the 9:35 open, stop at the opening bar's opposite extreme (1R), 10R profit target, flat at close, risk 1% of equity per trade with a 4× leverage cap. The headline 33% annualized alpha / Sharpe 1.12 reproduces within noise at zero slippage but collapses to Sharpe 0.23 with 2 cents of entry slippage; the break-even is ~2.2 cents/share, only ~2-3% of trades hit the 10R target, ~75% are stopped, and 2022 supplies most of the P&L — so the structure is a low-hit-rate, high-convexity bet that depends on trend days, which is directionally compatible with long options but with far less cost headroom.

### Cited Findings

**Zarattini & Aziz (2023, SSRN 4416622, revised Apr 2025) "Can Day Trading Really Be Profitable?" [working paper; authors run trading-education businesses]**
- QQQ, Jan 2016-Feb 2023: if QQQ rises (falls) in the first 5-minute bar, buy (sell) at the start of the second bar; no trade on a doji; annualized alpha 33% net of commissions; active portfolio +1,484% vs +169% for QQQ (sources disagree whether 169% is cumulative or annualized; the Concretum page gives total return 1,484% vs 169%); TQQQ used to overcome broker leverage limits — [SSRN 4416622](https://papers.ssrn.com/sol3/papers.cfm?abstract_id=4416622); [Concretum Group](https://concretumgroup.com/can-day-trading-really-be-profitable/)
- **[independent replication, giovannibrusco]** Replicated rules: entry at 9:35 open in direction of the 9:30-9:35 bar; stop at the 9:30 bar's low (long) or high (short) = 1R; target +10R; flat at session close; sizing = min(1% of equity / per-share risk, 4× equity / price) — [GitHub replication](https://github.com/giovannibrusco/zarattini-2023-orb-qqq)
- Replication results (no slippage): 1,775 trades (paper 1,795), net PnL $138,639 on $25k, $0.070/share, t = 1.79, Sharpe 1.06 (paper 1.12), CAGR 30.4%, max drawdown 22.4%; with $0.02/share entry slippage + $0.04/share on stops: net PnL $4,860, CAGR 2.7%, Sharpe 0.23, t = 0.52, max DD 43.9%; net PnL crosses zero at ~2.2¢/share entry slippage (QQQ spread ~1¢): "the edge lives inside the bid-ask spread" — [GitHub replication](https://github.com/giovannibrusco/zarattini-2023-orb-qqq)
- Trade outcome distribution: +10R target hit on ~2-3% of trades; ~75% exit on the stop; ~22% exit flat at the close — [GitHub replication](https://github.com/giovannibrusco/zarattini-2023-orb-qqq)
- NQ-confirmation filter (09:25 NQ bar must agree): 844 trades, $0.125/share, t = 2.05, Sharpe 0.77, CAGR 15.6%, DD 31.1%; placebo with QQQ's own 09:25 bar: t = 1.27 (n.s.); buy-and-hold Sharpe 0.72, CAGR 15.3%, DD 35.6%; bootstrap 95% Sharpe CIs overlap heavily (filter [0.05, 1.41] vs B&H [-0.03, 1.47]); 2022 accounts for 76% of filtered PnL and 38% of baseline PnL; filter loses money in 2017, 2020 and early 2023; sharp 2023 drawdown suggests decay at end of sample — [GitHub replication](https://github.com/giovannibrusco/zarattini-2023-orb-qqq)
- Critical reviews: results are backtests with simplified execution; the 9,350% leveraged-ETF variant comes from a parameter search; low win rate with large occasional winners and heavy dependence on leverage — [Danfin review](https://danfin.net/opening-range-breakout-research); [CXO Advisory (paywalled)](https://www.cxoadvisory.com/technical-trading/day-trading-with-an-opening-range-breakout-strategy/)

**Zarattini, Barbon, Aziz (2024, SSRN 4729284; Swiss Finance Institute RP 24-98) "A Profitable Day Trading Strategy for the U.S. Equity Market" [working paper]**
- Universe >7,000 US stocks 2016-2023; net performance above 1,600%, Sharpe 2.81; edge comes from "Stocks in Play" selected by opening relative volume vs 14-day average; a plain ORB on all stocks was weak and "selecting the day's most unusually active stocks by opening relative volume did almost all the work"; 5-minute ORB outperformed other opening-range lengths — [SSRN 4729284](https://papers.ssrn.com/sol3/papers.cfm?abstract_id=4729284); [Danfin review](https://danfin.net/opening-range-breakout-research); [Wikipedia summary](https://en.wikipedia.org/wiki/Andrew_Aziz)
- Stop structure: a function of entry price and 14-day ATR (worked example: stop = 10% of daily ATR, e.g. 10% × $5 = $0.50 from entry); filters price > $5, 14-day ADV ≥ 1M shares, 14-day ATR > $0.50 (computed from prior days) — [QuantConnect replication](https://www.quantconnect.com/research/18444/opening-range-breakout-for-stocks-in-play/); [Quantified Strategies summary](https://www.quantifiedstrategies.com/stocks-in-play-trading-strategy-day-trading/)

### Inferences
- Both ORB papers are non-peer-reviewed working papers by authors with a commercial interest; the independent QQQ replication is the best evidence, and it says the per-trade edge (~7¢/share, t ≈ 1.8) is real-but-marginal and smaller than realistic option bid-ask costs.
- The ORB payoff shape (hit rate ~25%, winners from the ~2-3% of days that run 10R) is structurally similar to a long ATM 0DTE option: both are long-convexity bets paid for by many small losses. An option replaces the hard 1R stop with premium at risk, which removes stop slippage on gap days but adds theta and spread.
- The stock-ORB paper's finding that **relative volume** (unusual activity) is what makes ORB work suggests that for an index-ETF bot the analogous filter is an abnormal opening volume/volatility day, not the breakout per se.
- 2022 (a trending bear market with VIX > 20) dominated ORB P&L; 2017, 2020 (post-March) and early 2023 lost — consistent with the strategy only paying on sustained trend days.

### Gaps
- The exact SSRN PDF text of either Zarattini paper could not be fetched; stop/target details come from the replication and reviews, which agree with each other.
- No paper tests ORB with options; the option-translation inferences above are the researcher's, not published results.
- The 2025 revision of SSRN 4416622 may contain updated out-of-sample results (2023-2025) that could not be verified.

---

## Key Question 4: Is there evidence that intraday trend-following rules (EMA crosses, VWAP reclaims) have an edge on index ETFs, or are they mostly noise?

### Takeaway
The only rigorous test of a broad family of intraday technical rules on SPY (7,846 rules incl. moving averages and channel breakouts, 2002-2003) found none profitable after data-snooping correction; no peer-reviewed study of EMA9/EMA50 crosses or VWAP reclaims on intraday index ETFs was found. The one credible trend rule with documented results (Zarattini "Beat the Market") is a volatility-scaled breakout from the open with a VWAP trailing stop — and even that shows ~zero Sharpe since 2025 in replication. Marketing-style EMA/VWAP win-rate claims are unverified.

### Cited Findings
- Marshall, Cahan, Cahan (2008): 7,846 intraday rules in five families (filter, moving average, support/resistance, channel breakout, OBV) on SPY 5-minute closes, 2002-2003, 81 bars per day: none profitable under two bootstrap data-snooping methods — [ScienceDirect](https://www.sciencedirect.com/science/article/abs/pii/S0927539807000588); [ResearchGate](https://www.researchgate.net/publication/222624909_Does_intraday_technical_analysis_in_the_US_equity_market_have_value)
- Baltussen et al. (2021): intraday momentum in equity-index futures exists only on negative-dealer-gamma days (S&P 500: coef 6.63, t = 4.78), with no significant momentum on positive-gamma days — [Danfin summary](https://danfin.net/intraday-momentum-final-30-minutes)
- Adams et al. / Dim-Eraker-Vilkov: positive dealer net gamma (typical on 0DTE expiration days since 2022) predicts order-flow reversals and negative high-frequency momentum over the following ~1 hour — [Quantpedia](https://quantpedia.com/do-sp500-0dtes-options-increase-market-volatility/)
- Zarattini, Aziz, Barbon "Beat the Market": the trend trigger is a breakout beyond N × historical move-since-open ("noise band"), not an EMA cross; VWAP is used as a trailing stop (exit long when price crosses below VWAP); hit ratio ~43%; paper Sharpe 1.33 (2007-2024) — [QuantMacro review](https://quantmacro.substack.com/p/paper-review-an-effective-intraday); replication Sharpe 1.11 with ~0 Sharpe since 2025 — [GitHub codecat-ops](https://github.com/codecat-ops/zarattini-2024-momentum-spy)
- Rosa (2022): a threshold rule (act only when the signal is large) beats an always-on intraday momentum rule — [Wiley](https://onlinelibrary.wiley.com/doi/abs/10.1002/fut.22375)
- The only "VWAP crossover" backtest found (Quantified Strategies) uses a rolling N-day VWAP moving average on **daily** SPY, not the session-anchored intraday VWAP; its drawdowns run -40% to -62% and it reports no significance tests or costs — [Quantified Strategies](https://www.quantifiedstrategies.com/vwap-trading-strategy/) **[vendor/blog claim]**
- Popular EMA/VWAP/RSI crossover articles and TradingView scripts present win rates with no significance tests, costs or out-of-sample results — e.g. [Medium EMA/VWAP article](https://medium.com/@redsword_23261/multi-period-ema-crossover-with-vwap-high-win-rate-intraday-trading-strategy-54ca8955bb38) **[vendor/blog claim, unverified]**

### Inferences
- Fixed-parameter EMA crosses on 1-5 minute bars are members of the rule families Marshall et al. rejected; absent new evidence they should be treated as noise generators whose apparent edge comes from the subset of trending days (which an ORB or noise-band rule captures more directly).
- The literature's two robust conditioning variables for intraday continuation are (i) realized/implied volatility level (Gao: volatile, high-volume days; Zarattini: VIX > 20) and (ii) dealer gamma sign (Baltussen; Adams et al.). An EMA/VWAP trigger without such a filter has no documented edge.
- VWAP reclaims are better supported as an **exit/trailing-stop** device (per "Beat the Market") than as an entry signal.

### Gaps
- No academic or independent study of EMA9/EMA50 or EMA50 crosses on intraday SPY/QQQ/IWM was found at all; the question is answered by absence of evidence plus the broad-family rejection in 2008 (pre-2020 sample, so market structure differs).
- No study was found testing session-anchored VWAP reclaim entries on index ETFs with costs and significance tests.

---

## Key Question 5: What does the literature say about long-gamma intraday strategies needing trending/high-realized-vol days, and how to identify such days?

### Takeaway
A long ATM 0DTE position is a bet that the realized intraday move exceeds the implied move; the 0DTE straddle is roughly fairly priced on average (realized/implied ≈ 0.59 median vs 0.67 fair per the one SPY study; VRP ≈ 0.2% of spot ceiling), so the buyer's P&L comes entirely from the right tail of trend days. The literature identifies such days ex ante through (a) high VIX / high early-session realized volatility and volume, (b) negative or low dealer gamma, (c) macro-news days, and (d) large signal thresholds; 0DTE expiration days themselves tend to be lower-vol and more mean-reverting.

### Cited Findings
- Gao et al. (2018): intraday momentum is stronger on more volatile days, higher-volume days, recession days and major macroeconomic news release days (SPY 1993-2013) — [SSRN 2440866](https://papers.ssrn.com/sol3/papers.cfm?abstract_id=2440866)
- Baltussen et al. (2021): last-half-hour continuation exists on negative-dealer-gamma days (coef 6.63, t = 4.78) and not on positive-gamma days; markets with more leveraged-ETF activity show stronger momentum — [Danfin](https://danfin.net/intraday-momentum-final-30-minutes)
- Adams et al. (2025): on 0DTE expiration days market makers are net long gamma all day; index vol is ~60 annualized bps lower on such days (pre-2022 identification); higher net gamma predicts lower 10-minute-ahead volatility and order-flow reversal; the vol-dampening gap disappears once 0DTEs trade every day in 2022 — [Quantpedia](https://quantpedia.com/do-sp500-0dtes-options-increase-market-volatility/)
- Zarattini, Aziz, Barbon "Beat the Market": better performance when VIX > 20 (not linear); noise band widens fast after the open, slows midday, widens into the close, mirroring the vol U-shape — [QuantMacro review](https://quantmacro.substack.com/p/paper-review-an-effective-intraday)
- Rosa (2022): predictability depends on signal strength (Markov-switching regimes); threshold strategies beat always-on — [Wiley](https://onlinelibrary.wiley.com/doi/abs/10.1002/fut.22375)
- QQQ ORB replication: 2022 (high-VIX bear market) produced 76% of filtered-strategy PnL and 38% of baseline PnL; 2017, post-March 2020 and early 2023 lost — [GitHub replication](https://github.com/giovannibrusco/zarattini-2023-orb-qqq)
- Vilkov (0DTE Trading Rules): the only predictors tested at 10:00 ET are option-implied (0DTE implied variance, skew, slope) and lagged realized moments; put-side short structures earn more on high-VIX days, call spreads on low-VIX days; overnight move and early-session return are **not** tested as predictors — [Vilkov annotated paper](https://github.com/vilkovgr/0dte-strategies/blob/main/docs/paper/paper-annotated.md)
- **[vendor/blog claim]** FlashAlpha SPY 10:00 ET straddle (193 Wednesdays, 2022-2026): implied move contained the close 71.0% vs ~68.3% fair; median realized/implied 0.589 vs ~0.674 fair; worst miss +8.72% realized vs 3.51% implied — i.e. the buyer's payoff is concentrated in rare outsized days — [FlashAlpha](https://flashalpha.com/articles/are-0dte-straddles-overpriced-193-spy-sessions-data-study)
- **[vendor/blog claim]** Verdad: an ATM 0DTE straddle "is the purest way to speculate on realized versus implied volatility"; a seller profits when fair (expected realized) vol is below implied — [Verdad](https://verdadcap.com/archive/zero-day-options)
- Volume profile moves from U-shape to inverted-J (front-loaded) on large overnight-gap days — [arXiv 1904.01412](https://arxiv.org/pdf/1904.01412)
- Park and Zhao (2025, working paper): hedging demand becomes inelastic when prices move outside dealers' break-even ranges, strengthening intraday momentum on large-move days — [NFA 2025](https://portal.northernfinanceassociation.org/viewp.php?n=2240183764)

### Inferences
- Combining the sources, the ex-ante "long-gamma day" screen with literature support is: VIX (or 0DTE implied variance) elevated, abnormal opening volume/range relative to the 14-day average (the stock-ORB paper's relative-volume logic), scheduled macro release day, and dealer gamma estimated negative or small. Days that fail these screens are where the Adams et al. reversal effect and the straddle's slightly-rich pricing dominate.
- Since daily SPX expirations (May 2022) make every day a 0DTE day with dealers typically long gamma, the baseline environment has become less trend-friendly than the pre-2022 samples most momentum papers rely on; this is consistent with the post-2024 edge compression seen in replications.
- Because the straddle is roughly fairly priced, a one-sided ATM call or put that is right about direction on a trend day captures the full realized move minus a small premium; the challenge is purely in the directional/day-selection hit rate, not in the option pricing.

### Gaps
- No study was found that directly tests a long ATM 0DTE call/put or straddle conditioned on early-session realized vol, ORB width or VIX and reports net returns; the only conditional 0DTE results (Vilkov) are for short/spread structures.
- Dealer gamma (GEX) estimates require OPRA open-interest/positioning data; no public, validated real-time proxy was documented in the sources found.

---

## Key Question 6: Implications for a rules-based bot that buys ATM 0DTE calls/puts on QQQ, SPY and IWM after a VWAP reclaim, EMA50 cross, EMA9/50 cross or opening-range break

### Takeaway
The evidence implies the bot's expected return is negative unless it (1) trades only on a filtered subset of high-volatility / high-relative-volume / negative-gamma days, (2) accepts a low hit rate with a convex exit structure (ORB-style 10R target or hold-to-close on trend days, not small fixed targets), (3) keeps per-trade option spread cost well under the ~2 bps-of-underlying break-even documented for the ETF versions, and (4) avoids entries after ~2:30 PM when theta decay steepens and avoids relying on EMA crosses as the sole trigger.

### Cited Findings
- Cost headroom for the ETF versions of these strategies is ~2.2¢/share (QQQ ORB) and ~2.2 bps/trade (SPY momentum) — [GitHub ORB replication](https://github.com/giovannibrusco/zarattini-2023-orb-qqq); [GitHub momentum replication](https://github.com/francesco-nicolo/intraday-momentum-replication) — versus retail 0DTE effective spreads of 6.1% (calls) / 4.9% (puts) of premium — [WealthManagement.com](https://wealthmanagement.com/equities/retail-investors-are-love-same-day-options)
- Retail long 0DTE positions lost 53-61% of value with ~60% of losses from transaction costs and ~60% from puts — [WealthManagement.com](https://wealthmanagement.com/equities/retail-investors-are-love-same-day-options)
- ORB structure that produced the published alpha: stop at opening bar extreme (1R), 10R target, flat at close, 1% risk; only 2-3% of trades hit 10R; 75% stopped — [GitHub ORB replication](https://github.com/giovannibrusco/zarattini-2023-orb-qqq)
- "Beat the Market" structure: volatility-scaled noise band entry, VWAP trailing stop, vol-targeted size, flat at close, hit rate ~43%, better when VIX > 20 — [QuantMacro review](https://quantmacro.substack.com/p/paper-review-an-effective-intraday)
- Momentum/continuation is conditional on volatility, volume, macro news and negative dealer gamma; positive-gamma (typical 0DTE expiry) days show reversal — [Gao et al. SSRN](https://papers.ssrn.com/sol3/papers.cfm?abstract_id=2440866); [Danfin on Baltussen et al.](https://danfin.net/intraday-momentum-final-30-minutes); [Quantpedia on Adams et al.](https://quantpedia.com/do-sp500-0dtes-options-increase-market-volatility/)
- Theta decay on expiry day is back-loaded with a sharp drop around 3:30 PM (Option Alpha, SPX, 2024) and follows a volume clock with a midday lull (Moontower model) — [Option Alpha](https://optionalpha.com/blog/0dte-options-time-decay); [Moontower](https://blog.moontower.ai/pricing-0dtes/) **[vendor/blog claims]**
- Intraday technical rule families (moving averages, channel breakouts) on SPY 5-minute data had no value after data-snooping correction (2002-2003) — [ScienceDirect](https://www.sciencedirect.com/science/article/abs/pii/S0927539807000588)
- The 0DTE VRP ceiling is ~0.2% of spot and the straddle is roughly fairly priced, so the long side's cost is mainly spread, not premium richness — [Vilkov annotated paper](https://github.com/vilkovgr/0dte-strategies/blob/main/docs/paper/paper-annotated.md); [FlashAlpha](https://flashalpha.com/articles/are-0dte-straddles-overpriced-193-spy-sessions-data-study)

### Inferences
- Of the four triggers, only the opening-range break has published (non-peer-reviewed) evidence of positive alpha, and that evidence is marginal (t ≈ 1.8), regime-dependent (2022-heavy) and cost-fragile. VWAP reclaim and EMA crosses have no supporting evidence as entries; VWAP has support as a trailing-stop exit.
- A bot using ATM 0DTE options instead of the ETF converts the hard stop into premium-at-risk; to replicate the ORB payoff it should size the premium to ~1% of equity, let winners run to close on trend days, and not use tight profit targets (the published edge comes from the ~2-3% of trades that reach 10R).
- Day filters with literature support: VIX/0DTE implied variance elevated (>20 per Zarattini), opening relative volume/range above its 14-day norm (stock-ORB logic), macro release days (Gao), and avoiding confirmed positive-dealer-gamma days (Baltussen; Adams et al.). Rosa's threshold result argues for trading fewer, larger signals.
- Entry timing: the vol/volume U-shape and ORB evidence favour entries in the first 30-60 minutes; the theta evidence argues against new long entries after ~2:30-3:00 PM, while the last-half-hour momentum literature (which requires the day's direction to already be established) is a hold-into-close argument, not a late-entry argument.
- Expect the SPY/QQQ version to have a hit rate near 25-45% and to be unprofitable in low-vol, range-bound regimes (2017, mid-2020 to 2021, early 2023, and per the 2025-26 replication, recently).

### Gaps
- IWM-specific intraday evidence is limited to Gao et al.'s 1993-2013 timing return (11.72%/yr) and the QuantConnect 2015-2020 backtest; no ORB or 0DTE-option study on IWM was found.
- No source provides measured net returns of any long 0DTE option strategy conditioned on an intraday trigger; this is the central empirical gap and would need to be filled with the bot's own backtest using option-level NBBO data (e.g. Cboe 30-minute bars as in Vilkov, or ThetaData 1-minute).
