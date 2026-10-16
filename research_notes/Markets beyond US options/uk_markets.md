# UK market (LSE, FTSE, ICE derivatives, spread betting/CFDs) for a Dubai-based systematic retail trader

Research date: 2026-10-16. Labels used below: [REG] regulated/official fact (exchange, regulator, tax authority, broker schedule); [PEER] peer-reviewed or working-paper academic result; [PRACT] practitioner claim, blog replication or broker marketing. Anything older than ~2023 is dated inline.

## Key Question 1: Which UK instruments have tight enough costs for intraday rules-based trading, and what does a round trip cost in each?

### Takeaway
For intraday rules, the viable UK instruments are the ICE FTSE 100 future (round trip of roughly one 0.5-point tick plus ~GBP 2-4 in fees on ~GBP 90k notional, i.e. around 1 bp) and index CFDs (IG quotes a 1-point FTSE 100 spread). Cash UK shares are structurally expensive for intraday because of 0.5% SDRT on every purchase; share CFDs avoid SDRT but cost ~0.2% round trip in commission at IG UAE plus spread and overnight funding.

### Cited Findings

**Cash UK shares**
- [REG] SDRT is charged at 0.5% of the consideration on agreements to transfer chargeable securities (electronic/paperless purchases); physical stock-transfer-form stamp duty is also 0.5% but only above GBP 1,000 — [HMRC STSM031070](https://www.gov.uk/hmrc-internal-manuals/stamp-taxes-shares-manual/stsm031070); [HMRC STSM014010](https://gov.uk/hmrc-internal-manuals/stamp-taxes-shares-manual/stsm014010)
- [REG] PTM levy: flat GBP 1.50 per qualifying trade, applies only when the issuer is incorporated in the UK/Channel Islands/Isle of Man, the trade is on a UK regulated exchange or MTF, is agency-based, and the transaction exceeds GBP 10,000; IBKR's worked example: a GBP 15,000 purchase incurs GBP 1.50 — [Interactive Brokers PTM levy disclosure](https://interactivebrokers.co.uk/en/includes/disclosures/eu-stk-ptm-levy.php)
- [REG] IBKR (2019 notice): tiered commission on UK stocks is 0.050% (5 bps) of trade value for monthly trade value up to GBP 40m; exchange, clearing and regulatory fees passed through without markup — [IBKR notice](https://gdcdyn.interactivebrokers.com/en/index.php?f=44074)
- [PRACT] Blogger's reading of IBKR LSE pricing for USD-denominated LSE ETFs (Jan 2025): fixed = 0.05% of trade value, minimum USD 4; tiered = minimum USD 1.70 plus exchange fee 0.0045% (min GBP 0.10) and clearing GBP 0.06; crossover where fixed becomes cheaper ~USD 7,200 per trade — [Guy Rutenberg](https://www.guyrutenberg.com/2025/01/04/tiered-vs-fixed-commissions-in-ibkr/)
- [PRACT] Aviva share-dealing FAQ confirms the retail-facing PTM levy wording: GBP 1.50 on trades over GBP 10,000, taken automatically — [Aviva](https://aviva.co.uk/faq/answer/share-dealing/1014)
- [PEER] Momentum cost study on UK stocks (1986-2005 sample, 3,520 companies): round-trip trading friction measured from quoted spreads was about 6.7% for past losers and 3.8% for past winners, i.e. small/illiquid UK names are very expensive to trade — [ICMA Centre, Li, Brooks and Miffre](https://www.icmacentre.ac.uk/discussion-papers/low-cost-momentum-strategies)

**Share CFDs and index CFDs (IG UAE, DFSA entity)**
- [REG/broker schedule] IG UAE: FTSE 100 CFD spread 1 point in market hours (wider out of hours); UK share CFD commission 0.1% large caps, 0.25% mid caps, 0.35% small caps (no minimum stated on page); currency conversion 0.5% on CFD trades not in the account base currency; no inactivity fee; overnight funding on shares/indices based on relevant interbank rate; monthly fees for live exchange price data, DMA on some shares, and ProRealTime — [IG UAE charges](https://www.ig.com/ae/charges)
- [PRACT/broker] CMC (UK page): spread betting profits are usually exempt from CGT and Stamp Duty for UK individuals; spread betting offered to "eligible UK residents"; non-UK tax residents "may be taxed differently in their country of residence" — [CMC Markets](https://www.cmcmarkets.com/en-gb/spread-betting/spread-betting-tax-uk)
- [PRACT] A ORB replication on CFD minute data (2015-2026) assumed round-trip costs of 1.5 index points on FTSE 100 and 2.5 points on DAX — [MQL5 blog replication](https://www.mql5.com/en/blogs/post/776235)

**FTSE 100 futures and options (ICE Futures Europe)**
- [REG] FTSE 100 Index Future (code Z): GBP 10 per index point; tick 0.5 points = GBP 5.00; quarterly Mar/Jun/Sep/Dec; last trading day third Friday, trading ceases after 10:15 London once the expiry value is set; cash-settled against an EDSP from an intraday LSE auction; product page lists London trading hours 01:00-21:00 with pre-open 00:35 — [ICE product page](https://www.ice.com/products/38716764/FTSE-100-Index-Future); [ICE spec PDF](https://www.ice.com/api/productguide/spec/38716764/pdf)
- [REG, dated] ICE clearing/exchange fee for standard screen-traded FTSE 100 futures per lot per side shown as GBP 0.09 exchange + GBP 0.21 clearing = GBP 0.30 in an older ICE circular; a 2023 ICE Clear Europe SEC filing proposed raising the outright/basis clearing fee from GBP 0.24 to GBP 0.27 and the cash-settlement fee from GBP 0.35 to GBP 0.40 — [ICE IFEU fees PDF](https://www.ice.com/publicdocs/futures/IFEu_Fees_Equity_Products.pdf); [SEC filing 34-97789](https://www.sec.gov/files/rules/sro/iceeu/2023/34-97789-ex5.pdf)
- [REG, snippet only] IBKR Europe futures commission page lists a GBP product (likely ICE FTSE 100) at tiered GBP 0.65/contract (up to 1,000 contracts/month) falling to GBP 0.15 above 20,000, or fixed GBP 1.70 all-in; exchange and regulatory fees bundled in the fixed rate — [IBKR futures Europe commissions](https://interactivebrokers.co.uk/en/pricing/commissions-futures-europe.php?re=europe)
- [REG] Mini FTSE 100 future exists at GBP 1 per index point (ICE spec dated July 2026) — [ICE spec via search](https://www.ice.com/api/productguide/spec/83049148/pdf)
- [REG] FTSE 100 index option (ESX): cash-settled, European-style, GBP 10/pt, tick 0.5 (GBP 5), serial months out to two years; ICE May 2026 report: ADV ~18,035 lots in May, YTD ADV 25,336, open interest 1,065,337; weekly FTSE 100 options expanded Feb 2026 — [ICE equity derivatives newsletter](https://www.ice.com/equity-derivatives/equity-derivatives-monthly-newsletter); [TradeInformer, Feb 2026](https://tradeinformer.com/institutional-trading/ice-futures-europe-expands-ftse-100-weekly-options)
- [REG] UK single-stock options on ICE: April 2024 ADV 50,512 lots, open interest 3.38m (across the whole suite); a new "Mini UK Stock options" suite launched Jan 2026 traded 4,250 lots in March 2026 across 16 of 33 contracts, led by Glencore, Barclays, Shell, Vodafone — [ICE newsletter (2024)](https://www.THEICE.COM/equity-derivatives-newsletter); [ICE March 2026 report](https://www.ice.com/equity-derivatives/equity-derivatives-monthly-newsletter)

### Inferences
- Cash shares: for a GBP 10,000 intraday round trip the SDRT alone is GBP 50 (0.5% on the buy), versus ~GBP 10 of commission at 5 bps each way; stamp duty makes cash shares roughly 5-10x more expensive than CFDs/futures for intraday and is only tolerable for multi-week holding periods (consistent with Agyei-Ampomah's finding that UK momentum only survives costs at horizons beyond six months; see KQ3).
- FTSE future: at an index level of ~8,000-9,000, one contract is ~GBP 80-90k notional; crossing a 0.5-point spread (GBP 5) plus ~GBP 1-2 per side in exchange/clearing/IBKR fees gives a round trip of roughly GBP 7-9, i.e. ~1 bp of notional. This is the cheapest UK instrument by far but requires futures margin and the GBP 10/pt size (the GBP 1/pt mini exists but liquidity was not verified).
- FTSE 100 CFD at IG: 1-point spread on a GBP 10/pt standard contract = GBP 10 round trip (~1.1-1.3 bp), comparable to the future on spread but with overnight funding and a 0.5% FX conversion if the account base currency is not GBP (effectively a one-off cost per deposit/withdrawal, not per trade, if funded in GBP).
- UK share CFDs at IG UAE: 0.2% round-trip commission on large caps plus the underlying spread; no SDRT. This is tradeable for swing/multi-day rules but thin for intraday edges below ~30 bp.
- Single-stock options liquidity in the UK is thin relative to the US; the Mini UK stock options suite doing ~4,250 lots/month across 33 names in March 2026 implies very few names are tradeable with tight markets.

### Gaps
- I could not retrieve IBKR's current published GBP schedule for LSE stocks (403 on both .com and .co.uk pages); the 5 bps tiered rate is from a 2019 notice and the fixed-rate minimum (often cited as GBP 3) was not confirmed from a primary source.
- Whether CFDs are exempt from SDRT was not confirmed from a primary HMRC source in this research; brokers (IG, CMC) state spread bets and CFDs carry no stamp duty, and CFDs are not transfers of chargeable securities, but cite with care.
- AIM shares: the stamp duty exemption for shares on recognised growth markets (introduced 2014) was not verified in this research; treat as unverified.
- Current ICE FTSE 100 futures fee row (post-2023) could not be read reliably; use the ICE IFEU fee PDF directly.
- Liquidity (spread, depth) of the Mini FTSE 100 future was not found.

## Key Question 2: What are the documented intraday patterns on the FTSE 100 around 08:00, the US open (14:30 UK) and the 16:30 close, with numbers?

### Takeaway
The peer-reviewed UK-specific evidence is old (1990s FTSE futures studies showing U-shaped intraday volatility and a US-open effect) and thin on tradeable effect sizes; the only numeric intraday-rule result on the FTSE found is a practitioner replication of the 5-minute opening-range breakout that is positive gross (+0.05 R/trade) and negative net (-0.08 R/trade) over 2015-2026. Closing-auction volume share on the LSE has risen to ~40% of lit volume, and European evidence shows ~23% of the closing-auction return reverses overnight.

### Cited Findings

**UK open (08:00) and opening auction**
- [REG/PRACT] SETS opening auction call runs 07:50-08:00 with a randomised end between 08:00:00 and 08:00:30; closing auction 16:30-16:35 with randomised end 16:35:00-16:35:30; randomisation exists to stop participants timing order withdrawals around the uncrossing — [Sharescope, Nov 2025](https://knowledge.sharescope.co.uk/2025/11/28/the-trader-understanding-sets-auctions/)
- [REG/PRACT] After the closing call, a short modified continuous session follows in which orders can only execute at the closing auction price; regular hours 08:00-16:30 — [interactive investor](https://www.ii.co.uk/analysis-commentary/dont-be-shy-ask-iiwhy-after-hours-trading-allowed-ii523903)
- [REG, dated 2016] LSE introduced a two-minute midday auction at 12:00 for SETS securities (continuous trading pauses), first run Monday 21 March 2016 — [Finextra](https://www.finextra.com/pressarticle/63627/lse-to-start-mid-day-auction-from-monday); [The Trade](https://www.thetradenews.com/lseg-to-launch-intra-day-auction-on-monday/)
- [PRACT] Opening-range-breakout replication (Zarattini-Aziz 5-minute rule unchanged, CFD cash-session minute data, Jan 2015-Jun 2026): FTSE 100 gross +0.050 R/trade (t = 1.1), net -0.079 R/trade (t = -1.8), hit rate 23.2%, 10R-target hits 2.2%, 2,899 sessions gross/2,796 net, round-trip cost assumed 1.5 points; DAX gross +0.116 R (t = 2.4), net -0.038 R (t = -0.8). Net minus a random-direction benchmark: FTSE +0.106 R (t = 2.0), DAX +0.128 R (t = 2.5). Author's conclusion: the pattern reproduces gross, the trade does not survive costs — [MQL5 blog replication](https://www.mql5.com/en/blogs/post/776235)
- [PEER, original is US-only] The source paper (Zarattini and Aziz, SSRN 4416622) reports on QQQ: 24% hit rate, +0.13 R/trade, ~33%/yr with 4x leverage; charges commission but not spread or slippage, no out-of-sample period — summarised in the same [MQL5 post](https://www.mql5.com/en/blogs/post/776235)
- [PRACT] Common ORB practice on FTSE: mark the high/low of the first 30-40 minutes (08:00-08:40) and trade the break — [Capital.com](https://capital.com/en-gb/learn/trading-strategies/market-opening-trading-strategy)

**US open (14:30 UK)**
- [PEER, 1990s] Abhyankar, Copeland and Wong, using transaction-level FTSE 100 futures data (LIFFE), found returns vary across the day "reflecting in particular the influence of the US market openings in early afternoon London-time", and document intraday patterns in volatility and bid-ask spreads; published in European Journal of Finance 1999 (earlier 1995 working paper) — [Cardiff ORCA record](https://orca.cardiff.ac.uk/id/eprint/49180/)
- [PEER, dated] The FTSE 100 futures literature shows higher volatility in the first and last hours of trading than in the middle of the day — [cited in a 2016 Gestin paper](https://gestin.ipcb.pt/public/site/arquivo/2016Gestin13art07.pdf)
- [PEER, international] Gao, Han, Li and Zhou's "first half-hour predicts last half-hour" result on SPY was extended internationally by a Reading working paper finding the effect "economically and statistically significant in the international stock markets" and that the US first half-hour return predicts last half-hour returns of international markets — [Alpha Architect summary of Gao et al.](https://alphaarchitect.com/2014/08/attention-prop-traders-the-first-half-hour-of-trading-predicts-the-last-half-hour/); [Reading accepted version](https://reading-9.eprints-hosting.org/95566/1/Accepted-Version.pdf)

**16:30 close and closing auction**
- [PRACT/data vendor] On the LSE, closing-auction volume as a share of lit continuous volume rose from ~30% in Jan 2018 to nearly 40%; higher volatility is associated with a lower closing-auction share — [BMLL Market Lens #2](https://www.bmlltech.com/news/market-insight/closing-auction-volumes-what-affects-closing-auction-volume-share/)
- [PEER, European not UK-specific] Bender, Clapham and Schwemmlein: higher closing-auction volumes significantly reduce liquidity and activity in continuous trading, and 23% of the closing-auction return is systematically reversed overnight — [Goethe University eFinance Lab](https://www.efinance.wiwi.uni-frankfurt.de/de/lehre/masterarbeiten/auswahl-abgeschlossener-masterarbeiten/lead-lag-structures-in-ultra-high-frequency-trading.html); [eFinance Lab event](https://www.eflab.de/events/detail/jour-fixe-the-impact-of-high-closing-auction-volumes-on-market-quality-and-price-discovery-1)
- [PEER, US] Bogousslavsky and Muravyev: closing prices deviate from closing quote midpoints; deviations revert by half shortly after the close and fully overnight — [AEA 2021 paper](https://aeaweb.org/conference/2021/preliminary/paper/H9T4hef7)
- [PEER, dated] LSE's introduction of a closing call auction improved opening and closing market quality, with the largest gains in the least active securities — [Aston, "Market quality changes in the London stock market"](https://research.aston.ac.uk/en/publications/market-quality-changes-in-the-london-stock-market/)

### Inferences
- The only UK-specific intraday rule with a published number is the ORB replication, and it shows the edge (~0.1 R vs random direction) is roughly equal to a 1.5-point round-trip cost. On the ICE future (0.5-point tick), costs are lower than the CFD assumption, so a re-run on futures data could be marginally positive, but this is untested.
- US-open volatility clustering at 14:30 UK is well documented but no study found quantifies a directional or mean-reversion edge at that time on the FTSE.
- The 40% closing-auction share plus ~23% overnight reversal (European evidence) suggests a "fade the auction imbalance" rule may exist on FTSE 100 names, but no UK-specific effect size was found; MOC/LOC-style participation requires a DMA broker, which IG offers at a monthly fee.

### Gaps
- No peer-reviewed study was found that splits FTSE 100 cash-index returns into 08:00-14:30 / 14:30-16:30 segments or quantifies an overnight-vs-intraday return decomposition for the UK.
- The Reading international intraday-momentum paper could not be fetched (DNS failure) so whether the FTSE 100 is in its sample and its UK coefficient are unconfirmed.
- No UK-specific measurement of closing-auction price reversal versus auction volume share was found.
- Concretum Research's own European intraday work was not located; the only Concretum references were third-party adaptations.

## Key Question 3: Which systematic strategies on UK equities have peer-reviewed or reproducible evidence after costs?

### Takeaway
Cross-sectional momentum has the deepest UK literature and survives costs only at long formation/holding horizons (>6 months) or when restricted to cheap-to-trade liquid stocks; the Halloween/Sell-in-May effect on the FTSE 100 is not significant out-of-sample since 2003; FTSE 100 index-revision effects are documented with an anticipation strategy earning ~11 bp/day excess in one study; AIM listings systematically underperform (a short-side/avoidance finding rather than a tradeable long).

### Cited Findings

**Momentum (UK)**
- [PEER working paper, 2007] Li, Brooks and Miffre: 3,520 UK companies 1986-2005; pre-cost momentum spread ~1.9%/month; round-trip friction ~6.7% (losers) and ~3.8% (winners) absorbs gross profit; a "low-cost" variant screening for cheapest-to-trade winners and losers still leaves enhanced returns — [ICMA Centre](https://www.icmacentre.ac.uk/discussion-papers/low-cost-momentum-strategies); [paper PDF](https://reading-clone.eprints-hosting.org/36097/1/36097.pdf)
- [PEER, European Financial Management 2007] Agyei-Ampomah, UK 1988-2003: net of costs, momentum profits vanish at ranking/holding horizons of 6 months or less; profitability returns beyond six months as lower turnover cuts costs — [Aston](https://research.aston.ac.uk/en/publications/the-post-cost-profitability-of-momentum-trading-strategies-furthe/)
- [PEER, FMPM 2010] Siganos: UK momentum returns remain strong after commissions, stamp duty, short-selling costs and bid-ask spreads — [Glasgow eprints](https://eprints.gla.ac.uk/33326)
- [PEER thesis] Durham thesis: UK momentum profits fade after six-month holding periods from 2000 onward; trading costs alone do not eliminate profits among liquid stocks — [Durham e-theses](https://etheses.durham.ac.uk/id/eprint/2066)
- [PRACT] The "27.7% net annual return" figure sometimes quoted for UK low-cost momentum is from a CXO Advisory summary, not the original paper — [CXO Advisory](https://cxoadvisory.com/momentum-investing/trading-friction-as-a-momentum-killer)

**Seasonality (Sell in May / Halloween)**
- [PEER] Dichtl and Drobetz (2013) tested five total-return indices including the FTSE 100: Halloween effect significant over full samples, but since liquid investable proxies became available it weakens substantially and is not significant for FTSE 100, CAC 40 and Euro Stoxx 50; since Jan 2003 the effect is no longer evident — [CXO summary of Dichtl and Drobetz](https://www.cxoadvisory.com/calendar-effects/halloween-indicator-out-of-sample-test)
- [PEER] Bouman and Jacobsen (2002, AER): Sell-in-May outperforms in 36 of 37 markets; UK evidence traced back to 1694; Jacobsen and Zhang (108 indices, 1693-2011) find Nov-Apr minus May-Oct average difference of 4.52% — [Alpha Architect](https://alphaarchitect.com/?p=10597); [City AM](https://www.cityam.com/?p=235715)

**Index rebalance (FTSE 100 revisions)**
- [REG] FTSE UK Index Series review timetable (2026): market-cap cut-off on the Tuesday before the first Friday of Mar/Jun/Sep/Dec (3 March 2026); indicative changes notified ~2 days before cut-off (24 Feb 2026); confirmed changes announced after close on Wednesday 4 March 2026; implementation after close on the third Friday, effective the following Monday — [FTSE Russell UK FAQ 2026](https://www.lseg.com/content/dam/ftse-russell/en_us/documents/policy-documents/ftse-faq-document-uk-2026.pdf); [2023 FAQ](https://www.lseg.com/content/dam/ftse-russell/en_us/documents/policy-documents/ftse-faq-document-uk-2023.pdf)
- [PEER] Fernandes and Mergulhão: anticipatory trading explains ~40% (additions) and ~23% (deletions) of cumulative abnormal returns; a strategy built on ex-ante membership-change probabilities produced an average daily excess return of 11 bp over the FTSE 100 — [FGV repository](https://repositorio.fgv.br/items/1d09d99d-f300-4d95-897a-40a7e0c9c478/full)
- [PEER, 2007] Mazouz and Saadouni: OLS abnormal returns suggest temporary price effects of FTSE 100 revisions, while random-coefficient and GARCH models suggest permanent effects; added stocks show permanent volume/spread changes, deleted stocks temporary — [Aston](https://research.aston.ac.uk/en/publications/new-evidence-on-the-price-and-liquidity-effects-of-the-ftse-100-i/)
- [PEER, 2002] Mase (Brunel): positive (negative) long-run abnormal performance after inclusion (deletion), with short-term reversals attributed to index-tracker buying/selling pressure — [Brunel BURA](https://bura.brunel.ac.uk/bitstream/2438/912/1/02-25.pdf)
- [PEER] Daya, Mazouz and Freeman (1986-2009): significant improvement in informational efficiency for stocks added to the FTSE 100, no change for deletions — [Bradford Scholars](https://bradscholars.brad.ac.uk/entities/publication/18e0f837-75b0-459a-97c5-28da499eb2b1)

**Dividends / ex-dividend day**
- [PEER, 2006] Basuki: UK ex-day price-drop ratios rose from 0.519 pre-abolition of the dividend tax credit (1997) to 0.574 post-abolition, concentrated in the highest-yield group — [Gadjah Mada IJB](https://jurnal.ugm.ac.id/v3/gamaijb/article/view/14874)
- [PEER thesis] LSE ex-dividend anomaly determinants: market cap, asset growth and closely held shares positively related to the price-drop-to-dividend ratio; volatility and liquidity negatively related — [UCP repository](https://repositorio.ucp.pt/entities/publication/327edfc3-0a08-48f3-b4c9-2761ea822870)

**Small cap / AIM**
- [PEER, JAE 2013] Gerakos, Lang and Maffett: AIM firms underperform newly listed firms on regulated exchanges on post-listing returns and failure rates, comparable to US Pink Sheets listings; abnormally high pre-listing accruals with post-listing reversals; underperformance partially mitigated by high-quality auditors/Nomads and more pronounced for firms with higher retail ownership — [Tuck/Dartmouth PDF](https://faculty.tuck.dartmouth.edu/images/uploads/faculty/joseph-gerakos/GerakosLangMaffett_AIM.pdf); [Piotroski discussion](https://academicnewsletter.sufe.edu.cn/info/412425)
- [PRACT, 2025] 598 companies on AIM as of July 2025 per LSE; over five years a comparison index returned 23.2% vs 3.4% for the index including AIM — [Trustnet](https://www.trustnet.com/news/13483176/aim-a-failed-market-or-a-hunting-ground-for-private-equity)

### Inferences
- A Python bot trading UK cross-sectional momentum should use 12-month formation with 6-12 month holding on liquid FTSE 350 names via share CFDs (no SDRT) or cash shares if holding long enough to amortise 0.5% stamp duty; shorting losers via cash is impractical, CFDs make the short leg feasible.
- The FTSE 100 revision calendar is fully deterministic (cut-off Tuesday, announcement Wednesday, effective after third Friday), making an anticipation strategy mechanically implementable from public market-cap rankings; the 11 bp/day figure is pre-cost and from one study.
- Sell in May on the FTSE 100 should be treated as not actionable post-2003.
- AIM evidence is a reason to exclude AIM from long-only screens, not a standalone strategy, given shorting AIM names is largely impossible for retail.

### Gaps
- No UK-specific study found on pairs trading, mean reversion, or short-term reversal with cost treatment.
- No study quantifying ex-dividend-day trading profits for UK shares after SDRT and spreads was found.
- No recent (post-2015) peer-reviewed UK momentum after-cost study was found; all core references are 2007-2010.

## Key Question 4: Can a UAE resident open accounts with the main UK brokers and spread-betting firms, and which provide an API usable from Python?

### Takeaway
IG (DFSA-regulated IG Limited, DIFC) and Interactive Brokers (IBKR UK DIFC branch, or IBKR's global entities) serve UAE residents and both have REST/streaming APIs with mature Python wrappers; spread betting is a UK/Ireland product and is not offered through IG's UAE entity, so a Dubai resident gets CFDs instead. Saxo operates a UAE representative office; Trading 212 reportedly onboards UAE residents under its UK entity; Spreadex and CMC eligibility for UAE residents is unverified.

### Cited Findings
- [REG] IG UAE is IG Limited, registered in DIFC, authorised and regulated by the DFSA (reference F001780); product menu lists CFDs on forex, indices, shares, commodities, options, futures etc. plus a separate stock trading account; spread betting is not mentioned; "APIs" and algorithmic trading are listed under integration options — [IG UAE about us](https://www.ig.com/ae/about-us); [IG UAE API page](https://www.ig.com/ae/trading-platforms/trading-apis/how-to-use-ig-api)
- [PRACT/broker] "Spread betting is a UK and Ireland-specific product"; CFDs are the product available to non-UK residents — [IG spread betting vs CFDs tax page](https://www.ig.com/uk/learn/trading/spread-betting-vs-cfds-tax)
- [PRACT] FxPro (as an example of industry norm): spread betting only available to clients of its UK entity who reside in the UK — [FxPro press release](https://www.fxpro.com/press-release/fxpro-opens-new-dubai-office)
- [PRACT] IG's REST + streaming (Lightstreamer) API: four rate-limit types (historical data, per-account overall, per-account trading, application overall); demo limits are lower than live and change without notice; error `error.public-api.exceeded-account-allowance`; the community `trading-ig` Python library wraps both and exposes limits via `get_client_apps()`; "not an official IG project" — [trading-ig FAQ](https://trading-ig.readthedocs.io/en/latest/faq.html); [ig_markets README](https://github.com/ericgarrigues/ig_markets)
- [REG] Interactive Brokers (U.K.) Limited (DIFC Branch) holds a DFSA Category 4 licence, targets active traders, HNWIs and institutions, and arranges access to brokerage/custody delivered by its FCA-regulated UK head office; IBKR supports funding and trading in 28 currencies including AED and in Dec 2025 added ADX and DFM equities — [IBKR DIFC branch](https://interactivebrokers.co.uk/en/general/about/difc-branch.php); [IBKR press release 12-9-25](https://www.interactivebrokers.co.uk/en/general/about/mediaRelations/12-9-25.php)
- [REG] Saxo's UAE presence: Saxo Bank A/S (Danish FSA) operates in the UAE under a representative-office licence from the UAE Central Bank; a 2024 broker review names Saxo its top DFSA-regulated pick accepting UAE residents — [Saxo MENA](https://home.saxo/en-mena/rates-and-conditions/stocks/stocks-available); [ForexBrokers.com UAE guide](https://www.forexbrokers.com/guides/united-arab-emirates)
- [PRACT] Trading 212: reportedly available to UAE residents under its FCA-regulated UK entity, not locally licensed, AED not a supported base currency — [MatchMyBroker (referral site)](https://www.matchmybroker.com/articles/trading-212-uae-review); [Traders Union country list](https://tradersunion.com/brokers/forex/view/trading_212/available-countries/)
- [PRACT, unverified] A review site lists UAE among countries Spreadex serves, with a restricted list of US, Syria, Cuba, China, North Korea, Iran etc. — [TopBrokers Spreadex review](https://topbrokers.com/forex-brokers/spreadex-review/)
- [PRACT] CMC Markets described as having an established UAE presence with 10,000+ instruments (no regulatory detail) — [Gulf News](https://gulfnews.com/your-money/saving-investment/uae-learning-to-invest-how-to-choose-an-online-trading-platform-that-best-suits-your-needs-1.1667205669178)
- [PRACT] IG and Pepperstone offer Islamic accounts and AED deposits for UAE traders — [CompareBroker](https://comparebroker.io/compare/pepperstone-vs-ig-united-arab-emirates)
- [REG/data] LSEG Data Library for Python retrieves 1-minute intraday bars for London tickers (e.g. BP.L); a community thread reports suspect volume figures for London equities and notes bars include auction prints outside regular hours — [LSEG developer community](https://community.developers.lseg.com/discussion/133426/api-for-technical-analysis-1-min-ticks); [LSEG volume thread](https://community.developers.refinitiv.com/discussion/55558/wrong-volumes-in-1-min-bar-get-timeseries-for-london-equities)
- [PRACT] `lse-data` on PyPI is a third-party client (London Strategic Edge, not the exchange) offering 1s-1mo candles from a ClickHouse tape store; UK coverage and licensing unconfirmed — [PyPI lse-data](https://pypi.org/project/lse-data/)

### Inferences
- The practical Python stack for a Dubai resident is: IBKR (TWS API / ib_insync-style wrappers) for LSE shares, ICE FTSE futures and options, with native historical bars for LSE and ICE instruments on a data subscription; and/or IG UAE's REST/streaming API for index and share CFDs (demo account available for bot testing). Both IG's streaming feed and IBKR's historical bars can supply the minute data needed for ORB/intraday rules without a separate vendor, subject to each broker's rate limits and data-subscription fees.
- Because the UAE entity of IG offers CFDs rather than spread bets, the UK "tax-free spread betting" angle is irrelevant to a Dubai resident; the economically equivalent product is the CFD.
- IBKR's DIFC branch page targets "active traders, HNWIs and institutions"; retail UAE residents are commonly onboarded through IBKR's global entities (third-party comparison sites list IBKR as available in the UAE), but the exact onboarding entity for a Dubai retail individual was not confirmed.

### Gaps
- No primary source confirmed whether Spreadex, CMC Markets or Saxo accept UAE-resident retail individuals today, or what Saxo charges for LSE stocks for UAE clients.
- Trading 212's official supported-countries page was not retrieved; it also has no public trading API relevant to this use case (not verified in this research).
- IG UAE's API page was listed but not fetched; whether IG UAE API accounts carry different limits from IG UK was not determined.
- IBKR's own current FX conversion cost (commonly cited as 0.2 bp, min USD 2) was not retrieved from a primary page.

## Key Question 5: Is the UK session practical for someone in Dubai with a day job?

### Takeaway
UK regular hours (08:00-16:30 London) fall at 11:00-19:30 Gulf time in British Summer Time and 12:00-20:30 in GMT; the US-open burst at 14:30 UK lands at 17:30/18:30 Gulf and the 16:30 close at 19:30/20:30 Gulf, so the open collides with the working day but the US-open window and the close are after a standard Gulf working day.

### Cited Findings
- [REG] LSE regular session 08:00-16:30 UK time with opening call 07:50 and closing auction 16:30-16:35 — [Sharescope](https://knowledge.sharescope.co.uk/2025/11/28/the-trader-understanding-sets-auctions/); [interactive investor](https://www.ii.co.uk/analysis-commentary/dont-be-shy-ask-iiwhy-after-hours-trading-allowed-ii523903)
- [REG] UK is on GMT+1 from the last Sunday in March to the last Sunday in October — [Keytrade Bank London transaction rules](https://keytradebank.be/en/transaction-rules-london)
- [REG] ICE FTSE 100 future trades 01:00-21:00 London on the product page, i.e. it is available well before and after the cash session — [ICE product page](https://www.ice.com/products/38716764/FTSE-100-Index-Future)
- [PRACT] IG's FTSE 100 CFD quotes 24-hour-style out-of-hours prices with wider spreads — [IG UAE charges](https://www.ig.com/ae/charges)

### Inferences
- The UAE keeps UTC+4 year-round with no daylight saving (general knowledge, no source fetched), so: UK open = 11:00 GST (Apr-Oct) / 12:00 GST (Nov-Mar); midday auction 12:00 UK = 15:00/16:00 GST; US open 14:30 UK = 17:30/18:30 GST; close/auction 16:30-16:35 UK = 19:30-20:35 GST.
- The 08:00 ORB window is mid-morning in Dubai, so an unattended bot is required; the US-open and close windows are compatible with monitoring after work. ICE futures' 01:00-21:00 session also allows pre-market and post-close participation, though liquidity outside 08:00-16:30 was not quantified.
- UK holidays (bank holidays) differ from UAE holidays; Friday is a normal LSE day while the UAE weekend is Sat-Sun since 2022 (not sourced here), so there is no structural weekday mismatch.

### Gaps
- No source was fetched for UAE time-zone rules or for ICE FTSE futures liquidity by hour; both are stated from general knowledge/inference.

## Key Question 6: What are the tax and regulatory facts for a Dubai resident (spread betting treatment, UAE tax, FCA leverage caps, acceptance of UAE residents)?

### Takeaway
UK spread-betting tax exemption is an HMRC gambling-rule outcome for UK individuals and is moot for a Dubai resident, who is offered CFDs instead; the UAE levies no personal income tax (PwC, reviewed Aug 2025) and individual investment income is not taxed; FCA leverage caps (30:1 to 2:1, 50% margin close-out, negative balance protection) apply to FCA-regulated firms' retail clients, while IG's UAE entity operates under DFSA rules.

### Cited Findings
- [REG] HMRC BIM22015: a spread bettor is not normally taxed on profits and gets no loss relief; the bookmaker is taxable; the exemption does not apply where the bet is used commercially (e.g. hedging), then BIM56880 applies — [HMRC BIM22015](https://www.gov.uk/hmrc-internal-manuals/business-income-manual/bim22015); [HMRC BIM56900](https://www.gov.uk/hmrc-internal-manuals/business-income-manual/bim56900)
- [PRACT/broker] CMC: spread betting usually exempt from CGT and stamp duty for UK individuals; CFD gains generally taxable as capital gains with loss offset; non-UK tax residents may be taxed in their own country of residence — [CMC Markets](https://www.cmcmarkets.com/en-gb/spread-betting/spread-betting-tax-uk)
- [REG] UAE: no personal income tax at federal or emirate level (PwC summary last reviewed 26 Aug 2025); natural persons conducting a business with turnover over AED 1m are subject to 9% corporate tax, but wages and personal investment income do not count toward that threshold — [PwC Tax Summaries UAE](https://taxsummaries.pwc.com/united-arab-emirates/individual/taxes-on-personal-income)
- [PRACT] Secondary guides state capital gains, dividends and interest are tax-free for UAE individuals — [CountryTaxCalc UAE guide 2026](https://www.countrytaxcalc.com/tax-guides/uae/expat-tax-guide-2026/)
- [REG] FCA permanent CFD rules (effective 1 Aug 2019 for CFDs, 1 Sep 2019 for CFD-like options): leverage limited to 30:1-2:1 depending on underlying volatility; close-out at 50% of required margin; negative balance protection; "references to CFDs include financial spread bets and rolling spot forex" — [FCA press release](https://www.fca.org.uk/news/press-releases/fca-confirms-permanent-restrictions-sale-cfds-and-cfd-options-retail-consumers)
- [PRACT] Tiered caps as commonly reported: 30:1 major FX; 20:1 non-major FX, gold, major indices; 10:1 other commodities and non-major indices; 5:1 individual shares — [BrokerChooser UK leverage](https://brokerchooser.com/sq/safety/leverage-margin-limits-uk)
- [REG] IG UAE operates under the DFSA (IG Limited, DIFC, F001780), not the FCA — [IG UAE](https://www.ig.com/ae/about-us)
- [REG] Interactive Brokers (U.K.) Limited DIFC Branch is DFSA Category 4 licensed — [IBKR DIFC branch](https://interactivebrokers.co.uk/en/general/about/difc-branch.php)
- [REG] UK ex-dividend/dividend tax: not directly relevant for a non-resident holding via CFDs; for cash shares, UK does not generally withhold tax on dividends to non-residents (not sourced in this research; see gaps)

### Inferences
- For a Dubai resident the "spread betting is tax-free" advantage has no value: profits would be untaxed in the UAE whichever product is used, and spread bets are not offered to UAE residents anyway. CFDs through IG's DFSA entity or futures through IBKR are the natural choices.
- FCA leverage caps bind only for clients of FCA entities; a DFSA-entity client faces DFSA retail leverage rules, which were not researched here (IG's UAE margin tables would be the source). Do not assume FCA 20:1 index / 5:1 share caps apply.
- UK stamp duty (SDRT) is charged on the transaction regardless of the buyer's residency, so a Dubai resident buying cash LSE shares pays 0.5% like anyone else.

### Gaps
- DFSA retail leverage and margin rules for IG UAE clients were not researched.
- UK withholding on dividends for non-residents and any UK tax exposure for a non-resident trading UK futures/CFDs were not sourced (generally none for non-residents absent UK trade/permanent establishment, but unverified here).
- Whether HMRC would ever treat a non-resident's spread betting/CFD trading as a UK trade was not addressed by any source.
