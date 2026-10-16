# Dubai / UAE resident logistics for running automated trading bots across markets

Research date: 2026-10-16. Everything below was checked against sources reachable on that date. Several broker pricing pages (interactivebrokers.com and its regional mirrors, ibkr.info) returned HTTP 403 to automated fetches, so IBKR fee figures are taken from search-snippet quotes of IBKR pages or from secondary sites and are flagged "CONFIRM WITH BROKER". Items marked **[CONFIRM]** must be verified with the broker before relying on them.

---

## Key Question 1: Interactive Brokers for a UAE resident (entity, minimums, exchanges/products, APIs, data costs)

### Takeaway
IBKR has a DFSA-licensed DIFC branch of Interactive Brokers (U.K.) Limited (licensed 28 Aug 2024, retail endorsement), added DFM and ADX equities in December 2025, supports AED as one of 28 funding currencies, has no minimum deposit or inactivity fee, and offers three Python-usable API routes (TWS API, Web API, and the community ib_async successor to ib_insync). Which legal entity actually carries a given UAE retail account (IBKR LLC vs IB UK/DIFC) could not be confirmed from public pages and must be asked at onboarding.

### Cited Findings
**Entity / regulation**
- The DFSA public register lists "Interactive Brokers (U.K.) Limited (DIFC Branch)", DFSA reference F008423, licence date 28-Aug-2024, with endorsements covering retail clients and arranging custody / dealing in shares, options, futures and other instruments — [DFSA register](https://www.dfsa.ae/public-register/firms/interactive-brokers-uk-limited-difc-branch) (register page itself returned 403 to fetch; details from search-result summary of the register entry) **[CONFIRM]**
- IBKR announced the DIFC office on 16 Oct 2024: "Active traders, high-net-worth investors, and a range of wealth management institutions, including local banks, hedge funds and family offices in the region, can take advantage of Interactive Brokers' powerful trading technology" — [IBKR press release (UK mirror)](https://www.interactivebrokers.co.uk/en/general/about/mediaRelations/10-16-24.php); [BusinessWire](https://www.businesswire.com/news/home/20241016113876/en/Interactive-Brokers-Opens-New-Office-in-DIFC-Dubai)
- A 2025 Hubbis profile says the DIFC branch opened Oct 2024 and is run by the senior executive officer of "Interactive Brokers (U.K.) Limited (DIFC Branch)"; a DIFC-branch job posting describes onboarding for "Institutional and HNWI clients" — [Hubbis](https://hubbis.com/article/interactive-brokers-ready-to-build-in-the-uae-with-technology-innovation-and-client-centric-solutions); [Greenhouse job post](https://job-boards.greenhouse.io/ibkr/jobs/8387065002)
- Broker-review site claims IBKR is "regulated by the DFSA within the DIFC and also complies with the SCA" — [comparebroker.io](https://comparebroker.io/brokers/is-interactive-brokers-legal-in-united-arab-emirates) (secondary; the SCA claim is unverified)

**UAE exchanges (DFM/ADX)**
- IBKR connected to ADX and DFM on 9-10 Dec 2025; "Current clients can begin trading UAE equities immediately through their existing Interactive Brokers accounts"; "UAE-based investors will also benefit from multi-currency account support, including AED, and FX conversions for funding and trading" — [IBKR press release 12-9-25 (UK mirror)](https://www.interactivebrokers.co.uk/en/general/about/mediaRelations/12-9-25.php); [The TRADE, 10 Dec 2025](https://www.thetradenews.com/interactive-brokers-connects-to-uae-exchanges-to-expand-equities-offering/)
- ADX says IBKR clients can "trade all ADX-listed securities directly alongside more than 160 markets" — [Mondo Visione / ADX release](https://mondovisione.com/media-and-resources/news/abu-dhabi-securities-exchange-adx-group-welcomes-global-brokerage-platform-int-20251210/)
- IBKR supports "account funding and trading in 28 currencies, and AED is one of them" — [The TRADE](https://www.thetradenews.com/interactive-brokers-connects-to-uae-exchanges-to-expand-equities-offering/)

**Minimums and account fees**
- IBKR's help article: "there is no monthly minimum activity requirement or inactivity fee"; balance under USD 2,000 means no margin treatment on securities; market data subscriptions are terminated automatically when the balance falls below USD 500 — [IBKR KB article 314](https://ibkb.interactivebrokers.com/de/article/314)
- Minimum deposit listed as $0 by multiple review sites; the old $10/month inactivity fee was dropped July 2021 — [brokerchooser](https://brokerchooser.com/lt/invest-long-term/costs/inactivity-fee-interactive-brokers); [daytrading.com](https://www.daytrading.com/brokers-with-no-inactivity-fees) (secondary)

**Commissions (IBKR pricing pages returned 403; figures from search-snippet quotes of IBKR pages and secondary sites) [CONFIRM]**
- US stocks, Fixed: "USD 0.005 per share", minimum per order USD 1.00, maximum 1% of trade value; Tiered: USD 0.0005–0.0035 per share, minimum per order USD 0.35 — [IBKR Commissions & Fees (investors mirror)](https://investors.interactivebrokers.com/en/pricing/commissions-home.php)
- US options: Tiered "USD 0.15 - 0.65 per contract", Fixed "USD 0.65 per contract" — [IBKR Commissions & Fees](https://investors.interactivebrokers.com/en/pricing/commissions-home.php)
- US futures: about $0.85/contract fixed, tiered as low as $0.25; Micro E-minis (MES/MNQ etc.) and options on micros about $0.25/contract — [daytrading.com E-mini guide](https://www.daytrading.com/e-mini); [stockbrokers.com](https://stockbrokers.com/guides/futures-trading) (secondary, undated)
- IBKR advertises "low 0.03% FX rates" on its US-stock-costs page for UK/EU residents — [IBKR Ireland](https://interactivebrokers.ie/en/trading/us-stock-trading-costs-for-uk-and-eu.php) (the exact FX commission schedule, e.g. the IDEALPRO 0.2 bps / USD 2 minimum, could not be fetched) **[CONFIRM]**

**Market data (IBKR KB pages returned 403; prices from search-snippet quotes of the IBKR KB) [CONFIRM]**
- "US Securities Snapshot and Futures Value Bundle" is "USD 10 per month"; "The monthly fee for this subscription is waived for any month in which the account generates at least USD 30 in commissions"; includes top-of-book for CBOT, CME, COMEX, NYMEX; Level 2 futures requires the separate "Futures Value PLUS Bundle" — [IBKR KB "Subscription considerations for U.S. market data (Non-Professionals)"](https://ibkb.interactivebrokers.com/fr/node/2840)
- "OPRA Top of Book: real-time top of book quotes for all U.S. securities option exchanges" quoted at USD 1.50/month in the KB snippet; a third-party blog instead cites a $4.50/month streaming add-on bundle — [IBKR KB](https://ibkb.interactivebrokers.com/fr/node/2840); contradicted by [pickmytrade blog](https://blog.pickmytrade.io/interactive-brokers-api-cost-automated-strategy/)
- "By default, users will receive free delayed market data for available exchanges" — [IBKR KB](https://ibkb.interactivebrokers.com/fr/node/2840)
- LSE, Eurex/Xetra and DFM/ADX data subscription prices: not retrievable (403). **[CONFIRM in Client Portal > Market Data Subscriptions]**

**APIs**
- IBKR: the original ib_insync "is built using a legacy release of the TWS API and is no longer updated"; IBKR recommends migrating to the "ib_async package"; IBKR "will always advise clients use our direct TWS API implementation whenever possible" — [IBKR TWS API docs: ib_insync and ib_async](https://www.interactivebrokers.com/docs/tws-api/doc/third-party-api-platforms/non-standard-tws-api-languages-and-packages/ib-insync-and-ib-async)
- ib_async 2.0.x is "functionally equivalent to the final ib_insync 0.9.86" apart from the rename and a Python 3.10 minimum; maintained by Matt Stancliff; last push listed 1 May 2026 — [ib_async changelog](https://data.safetycli.com/changelogs/ib-async); [gittrend](https://gittrend.io/repo/ib-api-reloaded/ib_async)
- Web API: "Clients with fully open and funded accounts may use our Web API's Trading features to trade their accounts immediately, without any onboarding or approval process"; individual clients authenticate with "an IBKR username and password" (Client Portal Gateway session); OAuth 2.0 is "for licensed Organizations, Financial Advisors, and IBrokers" (beta); IBKR is merging web APIs into "a single, comprehensive IBKR Web API" — [IBKR Web API trading docs](https://www.interactivebrokers.com/campus/ibkr-api-page/web-api-trading/); [OAuth 2.0 intro](https://www.interactivebrokers.com/docs/web-api/authentication/oauth-2/introduction)
- First-party OAuth 1.0a users "must first email apiintegration@interactivebrokers.com" and use the Self Service Portal to generate keys — [IBKR OAuth 1.0a registration](https://www.interactivebrokers.com/docs/web-api/authentication/oauth-1a/first-party-oauth/registration-process); community IBind wiki (Apr 2026) says a Pro account is needed and basic OAuth needs no explicit approval, but most Account Management endpoints require IBKR review — [IBind wiki](https://github.com/Voyz/ibind/wiki/OAuth-1.0a) (third-party)

**Funding in AED**
- "How to deposit AED to Interactive Brokers": IBKR's AED account sits with a UK bank; funds must be sent by SWIFT to the IBAN beginning "GB"; transfers sent straight to the correspondent bank are rejected; if your bank asks about currency choose AED — [IBKR KB node 4880](https://ibkb.interactivebrokers.com/de/node/4880)

### Inferences
- A Dubai retail resident is most likely onboarded either to Interactive Brokers LLC (US) as a non-US client or to IB (U.K.) Ltd via the DIFC branch; the DIFC branch's public messaging targets active traders, HNWIs and institutions, so retail may still be routed to the global entity. Ask IBKR in writing which entity, which compensation scheme (SIPC vs FSCS/none) and which product set (US options and futures are available to IBKR LLC clients; IB UK retail clients in some regions get CFDs instead) applies.
- With a $1k–$10k account, the $10 US bundle is effectively free in any month with ≥$30 commissions (roughly 35+ Micro contracts or 15+ option contracts at fixed rates); below $500 equity data subscriptions are auto-cancelled, so keep a buffer.
- ib_async + TWS/IB Gateway is the pragmatic Python route; the Web API via Client Portal Gateway is a REST alternative but individual accounts still need a browser-style login session rather than OAuth.

### Gaps
- Exact IBKR entity used for UAE retail residents and whether the DIFC branch accepts retail accounts under its own paper (register says retail endorsement exists; onboarding materials not public).
- Exact current IBKR market-data prices for OPRA, LSE, Eurex/Xetra, DFM/ADX, and IBKR's FX conversion commission schedule (pages blocked).
- Whether IBKR offers US options to UAE residents on the IB UK/DIFC paper (IB UK retail clients in some jurisdictions are restricted to CFDs) — needs broker confirmation.
- Processing time and fees for AED SWIFT deposits to IBKR's UK bank.

---

## Key Question 2: Alpaca for a UAE resident (eligibility, options/crypto, funding)

### Takeaway
Alpaca accepts non-US individuals on a "non-solicited" basis with a $1 minimum, says its partners have opened accounts in the UAE, and funds international accounts only in USD via Rapyd or USD wire; but there is no published country list, no official confirmation that UAE individuals are accepted today, and options for non-US accounts is reported (by a third party) as US/UK-only.

### Cited Findings
- Alpaca's country-availability page says only "Please contact support" to check whether your country is supported — [Alpaca support: countries](https://alpaca.markets/support/countries-alpaca-is-available)
- Alpaca About page: partners have opened "over 7 million brokerage accounts across 40+ countries" including "the United Arab Emirates, Saudi Arabia, Thailand, Turkey, and more"; regulated entities are Alpaca Securities LLC (US broker-dealer), Alpaca Crypto LLC (FinCEN MSB), AlpacaX Crypto Ltd and AlpacaX Securities Ltd (Securities Commission of the Bahamas), AlpacaJapan — [Alpaca About](https://alpaca.markets/about)
- Alpaca's April 2025 Series C ($52M, led by Saudi-based Derayah Financial) press release says it "currently offers global access to stocks, ETFs, options, and fixed income" and plans to "acquire additional regulatory licenses outside of the U.S." — [BusinessWire, 23 Apr 2025](https://www.businesswire.com/news/home/20250423408320/en/Alpaca-Raises-52-Million-in-Series-C-Funding-to-Fuel-Global-Expansion-and-Category-Leadership)
- Alpaca support: "We've lifted our $30,000 minimum deposit ... allowing all non-US users to fund their accounts with as little as $1" — [Alpaca blog: US stock trading for everyone](https://alpaca.markets/blog/international-us-stock-trading-for-everyone); older learn page still says the brokerage "is available internationally on a limited basis for 'non-solicited' customers only" — [Alpaca learn: account eligibility](https://alpaca.markets/learn/account-eligibility/) (the two pages conflict in age)
- Funding for non-US tax residents: via Rapyd from the Banking tab of the live dashboard; "only USD can be deposited into Alpaca Brokerage Accounts"; wires accepted but must be in USD; ACH is for US residents only — [Alpaca support: international users fund account](https://alpaca.markets/support/international-use-fund-account)
- Crypto: available to "eligible international participants" / "select international jurisdictions" plus listed US states; no country list given — [Alpaca support: cryptocurrency](https://alpaca.markets/support/alpaca-cryptocurrency); [Alpaca docs: crypto trading](https://alpaca.markets/docs/crypto-trading)
- Crypto spot fees (30-day volume tiers): Tier 1 (0–$100k) maker 0.15% / taker 0.25%; Tier 2 ($100k–500k) 0.12%/0.22%; Tier 3 0.10%/0.20%; ... Tier 8 ($100M+) 0.00%/0.10% — [Alpaca docs: crypto fees](https://docs.alpaca.markets/docs/crypto-fees)
- Options for non-US: a third-party comparison (checked 8 Oct 2026) says Alpaca opens options accounts for residents of the US and UK only — [QuantWheel](https://quantwheel.com/marketplace/brokers/alpaca-vs-eoption) (third party, unverified)
- Market data plans: Free $0/mo (IEX feed, websocket real-time only, 15-minute delayed via REST, 200 API calls/min, 30-symbol websocket limit, indicative OPRA); Algo Trader Plus $99/mo (all US exchanges real-time, unlimited calls and symbols, real-time OPRA options) — [Alpaca Data](https://alpaca.markets/data)

### Inferences
- For a Dubai resident, Alpaca is plausible for US stocks/ETFs via API (non-solicited international account, USD wire or Rapyd funding), but a UAE bank must send a USD SWIFT wire; AED cannot be deposited. Expect bank FX margin plus SWIFT fees (see Q4).
- Options and crypto on a UAE-resident Alpaca account should be treated as NOT available until Alpaca support confirms in writing.
- Alpaca does not offer futures, UK/EU stocks, UAE stocks, or FX, so it cannot be the single broker for the multi-market plan.

### Gaps
- No official statement that UAE individuals are accepted (the About page refers to partner-opened accounts, e.g. via regional fintech apps, not necessarily direct Alpaca accounts).
- No official list of jurisdictions where Alpaca options or crypto are enabled for international accounts.
- Rapyd fees and timing for UAE deposits not published on the pages fetched.

---

## Key Question 3: Saxo Bank (Dubai), eToro (ADGM), IG, OANDA, Binance/Bybit: UAE eligibility, API, costs, automated trading

### Takeaway
Saxo serves UAE clients from Saxo Bank A/S (Denmark) via a representative office, with a USD 5,000 Classic minimum, OpenAPI live access on application, $1 minimum US stock commission and 0.25% FX; eToro (ME) Limited is ADGM-licensed and eToro now publishes a public trading API aimed at bots; IG routes new UAE accounts to IG International (Bermuda) rather than its DFSA entity and offers REST/streaming APIs to retail; OANDA accepts UAE residents via its BVI entity (its DFSA licence was withdrawn in 2012); Binance FZE holds a full VARA licence with retail access and a direct ADCB AED rail; Bybit holds an SCA federal VASP licence (VARA status still provisional).

### Cited Findings
**Saxo Bank**
- The Dubai office is "the Dubai Representative Office of Saxo Bank A/S", which "does not provide financial services in the UAE"; products are offered by Saxo Bank A/S (Danish FSA-regulated); the rep office is licensed by the Central Bank of the UAE for representative activities only; "66% of retail investor accounts lose money when trading CFDs with this provider" — [Saxo MENA services](https://www.home.saxo/en-mena/services)
- Tiers on the MENA page: Classic "USD 5,000 funding required at opening"; Platinum USD 250,000+; VIP USD 1,250,000+; Elite >USD 4M assets or USD 300M annual volume; products include forex, CFDs, futures, listed options, stocks, bonds, ETFs, mutual funds; up to 24 currencies in up to four sub-accounts — [Saxo MENA services](https://www.home.saxo/en-mena/services)
- Saxo opened an Abu Dhabi office (ADGM) — [PR Newswire](https://prnewswire.co.uk/news-releases/saxo-bank-opens-office-in-abu-dhabi-expands-its-presence-in-the-middle-east-260908731.html) (date not captured; status of any ADGM licence not confirmed) **[CONFIRM]**
- Fees (group-wide, Jan 2024 cuts): minimum US stock commission cut "from $10 to $1"; "The currency conversion transaction fee has been reduced from 1% to 0.25%"; UK trades £3 minimum — [daytrading.com](https://www.daytrading.com/saxo-bank-slashes-fees-on-stocks-etfs-options-futures); [Saxo SG press release 2024](https://home.saxo/en-sg/content/commentaries/pr/press-release/saxo-introduces-better-pricing-lowering-overall-trading-costs-for-investors-04032024); UAE-specific rate card not confirmed **[CONFIRM]**
- OpenAPI: "the backbone of trading platforms such as our own SaxoTraderGO"; developers get a simulation account, build an app, then "apply for an application key for the live environment"; "direct retail or professional clients who have funded a live account" can apply if the app is "for their own personal use or for use within their own entity"; live apps "may need evaluation and approval from Saxo Bank" — [Saxo OpenAPI Learn](https://www.developer.saxo/openapi/learn); [Writing an OpenAPI application](https://www.developer.saxo/openapi/learn/writing-an-openapi-application)
- Islamic account: 2026 reviews say neither Saxo nor IG offers an Islamic/swap-free account to UAE clients — [economies.com IG vs Saxo UAE 2026](https://economies.com/investing/united-arab-emirates/ig-vs-saxo-bank-2026:-which-is-better-in-the-uae -92); [investortrip](https://www.investortrip.com/reviews/saxo/islamic-account) (secondary) **[CONFIRM]**

**eToro**
- eToro (ME) Limited is "licensed and regulated by ADGM's FSRA as an Authorised Person", permission number 220073; Financial Services Permission granted 27 Nov 2023 to operate as a broker for securities, derivatives and cryptoassets — [eToro press release](https://etoro.com/news-and-analysis/press-releases/etoro-recognises-abu-dhabi-as-a-rising-fintech-hub-receives-approval-from-adgm-to-operate-in-the-uae); [Finance Magnates](https://www.financemagnates.com/forex/etoro-solidifies-mena-strategy-with-abu-dhabi-license); [eToro fees page footer](https://www.etoro.com/trading/fees/)
- eToro public API: "Whether you are building an algorithmic trading bot, a custom portfolio dashboard, or integrating eToro data into your fintech app, our API provides the tools you need"; API key requires a verified account; demo sandbox first — [eToro API portal](https://api-portal.etoro.com/index.md); [eToro Builders: algo trading](https://builders.etoro.com/use-cases/algo-trading); [Building your first trading bot](https://builders.etoro.com/blog/building-your-first-trading-bot); Python wrapper on PyPI — [etoropy](https://pypi.org/project/etoropy/)
- Fees: stocks "$1 or $2 per trade (opening and closing), depending on your country and the exchange"; ETFs zero commission; crypto flat 1% per position for Bronze/Silver/Gold (0.95% down to 0.10% for higher tiers); USD withdrawal fee $5 fixed, $30 minimum withdrawal; no inactivity fee; FX conversion fee on non-USD deposits "varies by location, payment method, and Club level" — [eToro fees](https://www.etoro.com/trading/fees/)

**IG**
- IG UAE open-account page shows two entities: "IG UAE ... Locally regulated by the Dubai Financial Services Authority (DFSA)" offering CFDs and physical shares, and "IG International Limited ... Regulated by the Bermuda Monetary Authority (BMA)" offering CFDs only; a notice says the account "will be contracted with IG International Limited" rather than IG Limited — [IG UAE open account](https://ig.com/ae/open-account) **[CONFIRM which entity you get]**
- IG UAE help: "REST and streaming API is available for retail clients via our IG labs site, while our FIX API is only available for institutional clients" — [IG ae: how to use IG API](https://www.ig.com/ae/trading-platforms/trading-apis/how-to-use-ig-api); demo gateway demo-api.ig.com, live api.ig.com — [IG Labs](https://net-labs.ig.com)
- A comparison site lists IG as DFSA-regulated with no minimum deposit for bank transfers and leverage up to 1:200 — [compareforexbrokers](https://compareforexbrokers.com/ae/best-uae) (secondary)

**OANDA**
- OANDA Middle East Corporation Ltd: DFSA licence dated 02-Sep-2009, "Date of Withdrawal 23-Jul-2012" — [DFSA register](https://www.dfsa.ae/public-register/firms/oanda-middle-east-corporation-ltd)
- OANDA's BVI help page lists the United Arab Emirates among countries whose residents "may apply for an OANDA Global Markets account" (BVI entity) — [OANDA BVI eligible countries](https://help.oanda.com/bvi/en/faqs/eligible-ogm-countries-bvi.htm)
- OANDA's platform is marketed as "fully automated" with API trading (older press) — [Mondo Visione 2011](https://mondovisione.com/media-and-resources/news/oanda-expands-to-dynamic-middle-east-market-with-new-regional-office-in-difc-com-2011124/) (dated)

**Binance**
- Binance FZE received an operational MVP licence from VARA in July 2023, initially limited to institutional and "qualified retail" (21+, ~AED 500,000 net liquid assets) — [Gulf News](https://gulfnews.com/business/economy/binance-fze-receives-operational-mvp-licence-from-dubais-vara-1.97282425); [Cointelegraph](https://cointelegraph.com/news/binance-wins-operational-crypto-license-in-dubai)
- Full VASP licence from VARA reported April 2024, allowing Binance FZE "to significantly expand its offerings in Dubai to both retail and institutional investors, including spot trading, margin trading for qualified users, staking"; higher-risk derivatives "limited to accredited investors"; UAE residents were migrated from Binance global to Binance FZE with KYC updates due by 15 Dec 2024 — [Arabian Business](https://arabianbusiness.com/money/wealth/alternative-assets/dubais-vara-grants-crypto-exchange-binance-fze-full-virtual-asset-service-provider-license); [Finance Magnates](https://financemagnates.com/cryptocurrency/binances-regulatory-pivot-uae-users-to-migrate-to-vara-licensed-platform/amp)
- 2 June 2026: Binance launched direct AED deposits/withdrawals via ADCB; deposits free, minimum AED 10, daily maximum AED 7.2m, under the UAE "Client Money Account framework" — [Gulf Business](https://gulfbusiness.com/en/2026/cryptocurrency/binance-launches-regulated-aed-crypto-transfers-in-uae/); [Unlock Blockchain](https://www.unlock-bc.com/en/binance-launches-aed-crypto-transfers-via-adcb)
- Binance's API offers REST and WebSocket endpoints, HMAC-SHA256 auth and IP whitelisting; widely used by bot platforms — [Gainium](https://gainium.io/binance) (third party; FZE-specific API availability not confirmed) **[CONFIRM on Binance FZE]**

**Bybit**
- Sept 2024: Bybit received a "Provisional (Non-Operational) Approval for Virtual Asset Service Provider (VASP) license for Virtual Asset Exchanges services in Dubai for retail, qualified investors, and institutional users" — [AAP/Cision release](https://www.aap.com.au/aapreleases/cision20240916ae07008)
- Bybit later "secured a Virtual Asset Platform Operator License from the Securities and Commodities Authority (SCA)" to offer "regulated virtual asset trading, brokerage, custody, and fiat conversion services to both retail and institutional clients across the UAE"; on VARA it "still appears under in-principle approval" — [Unlock Blockchain](https://www.unlock-bc.com/en/bybit-sca-license-uae) (date not captured)

**Other local options**
- Sarwa Trade is regulated by ADGM FSRA (Sarwa Digital Wealth (Capital) Limited, Category 3C); fees "the greater of $1 per trade or 0.25% of the order amount" for stocks/ETFs and "$4 flat for options" — [Sarwa help: regulated](https://help.sarwa.co/hc/en-us/articles/4407336316305-Is-Sarwa-regulated); [Sarwa help: fees](https://help.sarwa.co/hc/en-us/articles/4410507627281-What-are-the-fees-for-Sarwa-Trade); no developer API found.
- OKX Middle East Fintech FZE got a VARA VASP licence in Jan 2024 (non-operational until conditions met) — [Finance Magnates](https://www.financemagnates.com/cryptocurrency/okx-cements-middle-east-presence-secures-crypto-license-in-dubai/); Crypto.com (CRO DAX Middle East FZE) had an MVP preparatory licence — [Unlock Blockchain](https://www.unlock-bc.com/en/vara-licenses-10-vasps-coinmena) (dated)

### Inferences
- For bot trading of FX/CFDs from Dubai: Saxo (OpenAPI, after live-key approval) and IG (REST/streaming via Labs) are the two with documented retail APIs; OANDA v20 API would be via the BVI entity. Which entity a resident lands on determines investor protection (Saxo A/S under Danish rules; IG International under Bermuda; OANDA under BVI).
- eToro's API is new (public API/App Store launched 2024-25); whether eToro (ME) ADGM clients get the same API access as eToro Europe/UK clients is unverified.
- For crypto, Binance FZE is the clearest fully-licensed retail route with a native AED rail; Bybit is usable under the SCA licence. Both exchanges' global APIs are bot-friendly, but confirm API availability and derivatives access on the UAE entity, since derivatives are gated to accredited users on Binance FZE.

### Gaps
- Saxo: whether live OpenAPI keys are routinely granted to Classic-tier individuals and any restrictions on order frequency.
- eToro (ME): API availability, stock commission tier ($1 vs $2) and FX deposit fee for UAE accounts.
- IG: UAE fee schedule, minimum deposit, and the exact condition under which a resident is contracted with IG Limited (DFSA) vs IG International (BMA).
- OANDA: current contracting entity for UAE residents and v20 API terms; no UAE-licensed OANDA entity found.
- Binance FZE: withdrawal fee amount for AED via ADCB; whether API trading and futures are enabled for UAE retail; Bybit SCA licence date.
- Baraka (DFSA-licensed retail app): no sources retrieved on licence number, fees or API.

---

## Key Question 4: Funding from UAE banks (AED to USD, fees, delays, Wise/Revolut)

### Takeaway
UAE banks charge roughly AED 21–50 for online international transfers (ENBD Dh26.25 since Sept 2025; Mashreq AED 45–50; ADCB ~AED 21 online, plus AED 105 if you choose OUR charges), with the bigger hidden cost being the bank's FX margin; Wise lets UAE residents open an account with Emirates ID and send from AED at about 0.69–0.74% all-in but has no Wise card and no local AED IBAN; Revolut has full CBUAE licences (June 2026) but has not launched to residents.

### Cited Findings
- Emirates NBD began charging "Dh26.25 per international transfer, including DirectRemit, from September 1, 2025"; Private, Priority and Personal Banking Beyond customers exempt; India, Pakistan, Philippines, Egypt (and per Khaleej Times also Sri Lanka and UK) remain free — [Gulf News](https://gulfnews.com/business/banking/emirates-nbd-to-charge-dh2625-for-directremit-money-transfers-from-september-2025-1.500179269); [Khaleej Times](https://www.khaleejtimes.com/uae/emirates-nbd-6-countries-exemption-remittance)
- Xe notes ENBD "may add a margin above the mid-market rate" — [Xe compare ENBD AED-USD](https://www.xe.com/compare/emirates-nbd-aed-to-usd)
- Mashreq Business Online: AED 45–50 for an online international foreign-currency transfer depending on package; "Additional charge for outward remittances ... (applicable to charge code 'OUR' only)" AED 50 — [Mashreq Business Online service charges](https://netbanking.mashreqbank.com/B001/Mashreq%20Buisness%20Online%20UAE%20Service%20Charges.htm) (business schedule)
- ADCB: choosing OUR adds "an additional corresponding bank charge of AED 105 for foreign currency fund transfers"; older personal schedules show ~AED 21 online and AED 78.75 branch outward SWIFT — [ADCB schedule of fees (2018)](https://www.adcb.com/Images/ADCB_SOF_Eng_Aug18_tcm9-144583.pdf) (dated 2018–2020) **[CONFIRM current tariff]**
- Wise: "As of 2026, UAE residents can open a Wise account, verify it with an Emirates ID, and send money abroad from AED at the mid-market rate"; no UAE local account or AED IBAN; incoming AED by SWIFT only; "The Wise card is not available to residents of the UAE" — [uaeexperthub](https://www.uaeexperthub.com/wise-revolut-uae-what-works/) (third party); contradicted by exiap (June 2025) which says "Wise accounts aren't available to them" — [exiap Revolut-in-UAE guide](https://www.exiap.com/guides/revolut-in-united-arab-emirates) **[CONFIRM on wise.com]**
- Wise AED corridor pricing examples: 100,000 AED to UK ≈ 735.55 AED total fee (~0.74%); to Australia 686.82 AED; to Hong Kong 690.21 AED; cheapest when paid from a Wise balance — [Wise AED to GBP](https://wise.com/gb/send-money/send-money-to-the-uk-from-united-arab-emirates); [Wise AED to AUD](https://wise.com/au/send-money/send-money-to-australia-from-dubai); [Wise AED to HKD](https://wise.com/hk/send-money/send-money-to-hong-kong-from-united-arab-emirates)
- Revolut: "UAE residents can not hold a Revolut account" (as of June 2025) — [exiap](https://www.exiap.com/guides/revolut-in-united-arab-emirates); in June 2026 Revolut obtained Stored Value Facilities and Retail Payment Services (Category II) licences from the CBUAE, "the completion of Revolut's regulatory licensing process"; no launch date announced — [AGBI, June 2026](https://www.agbi.com/banking-finance/2026/06/revolut-cleared-for-uae-launch-after-central-bank-approval/); [FinTech Futures](https://www.fintechfutures.com/challenger-banks/revolut-secures-new-licences-in-uae); [Gulf News](https://gulfnews.com/amp/story/business%2Fbanking%2Frevolut-gets-uae-central-bank-licences-ahead-of-full-launch-1.500577498)
- Alpaca requires USD deposits only (Rapyd or USD wire) — [Alpaca support](https://alpaca.markets/support/international-use-fund-account); IBKR accepts AED via SWIFT to a GB IBAN — [IBKR KB 4880](https://ibkb.interactivebrokers.com/de/node/4880)
- PayPal UAE conversion fee 4% on top of PayPal rate; Wio monthly fee 0–49 AED; ENBD foreign card transaction fee 1.99% — [exiap](https://www.exiap.com/guides/revolut-in-united-arab-emirates)

### Inferences
- Cheapest documented route for a $1k–$10k funding: send AED by SWIFT from a UAE bank directly to IBKR's AED account (bank fee ~AED 26–50, no FX at the bank), then convert AED to USD inside IBKR at its FX rate (advertised ~0.03% / small minimum). For Alpaca, you must convert at the UAE bank (margin typically 1–2%, unquantified in sources) or via Wise (~0.7%) and send USD.
- Wise is a practical AED-out rail for residents but its "no card / SWIFT-in only" limits mean it is an outbound tool, not a bank replacement. Revolut should be ignored for planning until it publicly launches.
- Expect 1–3 business days for SWIFT; no source gave IBKR-specific AED crediting times.

### Gaps
- Current personal-account international transfer tariffs for FAB, ADCB and Mashreq (only business/old schedules found).
- Typical AED→USD FX margin at UAE banks (not quantified in any source retrieved).
- Official Wise help page confirming UAE residents' account eligibility (sources conflict).

---

## Key Question 5: Market data costs and free alternatives

### Takeaway
At the $1k–$10k scale, US data can be nearly free (IBKR delayed data free; IBKR US bundle $10/mo waived at $30 commissions; Alpaca IEX feed free), with paid upgrades of $29–$199/mo (Massive/Polygon, Alpaca Algo Trader Plus $99, Databento Standard $199).

### Cited Findings
- IBKR: free delayed data by default; US Securities Snapshot and Futures Value Bundle USD 10/month, waived with ≥USD 30 commissions; OPRA top-of-book quoted at USD 1.50/month — [IBKR KB](https://ibkb.interactivebrokers.com/fr/node/2840) (snippet; page 403) **[CONFIRM]**
- Alpaca Data: Free plan $0 (IEX only, websocket real-time, 15-min delayed REST, 200 calls/min, 30 websocket symbols, 7+ years history, indicative options); Algo Trader Plus $99/mo (all US exchanges, unlimited calls/symbols, real-time OPRA) — [Alpaca Data](https://alpaca.markets/data)
- Polygon.io (rebranded Massive) individual US stock plans: Basic $0 (end-of-day, 5 calls/min), Starter $29, Developer $79 (15-min delayed, unlimited calls), Advanced $199 (real-time, 20+ years history); options/indices/futures priced separately — [QVeris Polygon pricing guide, verified May 2026](https://qveris.ai/guides/polygon-pricing-optimized/) (third party; costbench says "custom pricing") — [costbench](https://costbench.com/software/financial-data-terminals/polygon-io/) **[CONFIRM at polygon.io/pricing]**
- Databento: Standard plan "$199 per month", billed monthly, includes live data and "No license fees", personal use, up to 2 devices; historical pay-as-you-go billed per GB; "Usage-based live data is not available for Databento US Equities" — [Databento pricing](https://databento.com/pricing)
- eToro and Binance data come bundled with their APIs (no separate data fee found) — [eToro API portal](https://api-portal.etoro.com/index.md); [Gainium on Binance API](https://gainium.io/binance)

### Inferences
- Minimal-cost stack: IBKR (delayed or $10 bundle, likely waived) + Alpaca free IEX websocket for US equities + exchange-native crypto websockets at $0. Serious options bots need real-time OPRA: IBKR OPRA add-on (~$1.50–4.50) or Alpaca Plus ($99).
- CME futures live data for a non-IBKR stack (e.g. Databento) is $199/mo, which is disproportionate at $1k–$5k account size; use IBKR's bundle instead.

### Gaps
- Current IBKR prices for non-US data (LSE Level 1, Eurex/Xetra, DFM/ADX) and for CME Level 2 (Futures Value PLUS).
- Databento per-GB and per-message rates (page shows no numbers).

---

## Key Question 6: Tax treatment (UAE personal tax, US withholding and W-8BEN, UK stamp duty)

### Takeaway
The UAE levies no personal income or capital gains tax on individuals (official statements; corporate tax at 9% applies to businesses above AED 375,000 profit); there is no US–UAE income tax treaty, so US-source dividends to a UAE resident are withheld at the full 30% even with a W-8BEN on file (the W-8BEN still must be filed to certify non-US status); UK share purchases attract 0.5% SDRT.

### Cited Findings
- UAE Ministry of Finance undersecretary has repeatedly said there are no plans to tax personal income; reaffirmed Jan 2023 — [Gulf News](https://gulfnews.com/business/economy/uae-affirms-there-are-no-plans-to-introduce-income-tax-on-individuals-1.1705996309815); [Gulf Business](https://gulfbusiness.com/?p=277610)
- Corporate tax introduced Dec 2022, effective financial years from June 2023; third-party guides state 9% on profits above AED 375,000, VAT 5%, and "no personal income tax in the UAE for 2026" — [countrytaxcalc UAE guide](https://www.countrytaxcalc.com/tax-guides/uae-tax-guide/) (secondary)
- The IRS treaty A-to-Z list contains no entry for the United Arab Emirates (U entries: Ukraine, USSR (partial), United Kingdom, US Model, Uzbekistan) — [IRS: US income tax treaties A to Z](https://www.irs.gov/businesses/international-businesses/united-states-income-tax-treaties-a-to-z)
- "there is no US-UAE income tax treaty in force" — [terms.law](https://terms.law/Invest-USA/stocks-trading/dividends.html) (secondary)
- Default NRA withholding: withholding agents "must take 30% off such payments unless you provide documentation supporting a reduced rate"; W-8BEN is filed with the broker, not the IRS; generally valid three years; W-8BEN-E for entities — [Greenback Tax](https://www.greenbacktaxservices.com/tax-qa/nra-30-percent-withholding-treaty-rate/); [terms.law W-8BEN](https://terms.law/Invest-USA/stocks-trading/w8ben.html) (secondary; IRS Pub 515 is the primary reference)
- UK: "You usually pay 0.5% on the transaction" (SDRT when buying electronically; Stamp Duty via stock transfer form over £1,000); 1.5% for certain depositary receipt/clearance schemes; exemptions include new share issues and OEIC/unit trust units bought from the manager; "foreign shares bought outside the UK normally don't attract Stamp Duty or SDRT" — [GOV.UK: Tax when you buy shares](https://www.gov.uk/tax-buy-shares)
- Corporate tax exists for a UAE company; a free-zone/mainland trading company would file W-8BEN-E — [terms.law W-8BEN](https://terms.law/es/Invest-USA/stocks-trading/w8ben.html)

### Inferences
- A Dubai individual pays zero local tax on trading gains, but US dividends lose 30% at source; capital gains and options premiums from US trading are not withheld for non-resident aliens (standard NRA treatment, not separately sourced here). Strategies that are gains-driven (options, futures, momentum) are tax-efficient; dividend-income strategies are not.
- The 0.5% SDRT applies on every UK share buy via IBKR/Saxo, which materially hurts high-turnover UK equity bots; AIM shares and UK ETFs are commonly treated as exempt but the GOV.UK page fetched does not say so (see Gaps).
- A UAE-resident individual with no other tax residency does not need to file anything locally; if the person is also tax-resident elsewhere (e.g. still UK-resident), that jurisdiction's rules override this.

### Gaps
- Primary IRS citation (Pub 515) for the 30% NRA rate on dividends and for non-withholding of capital gains was not fetched; secondary sources only.
- SDRT exemption for AIM shares and ETFs not confirmed on the GOV.UK page retrieved.
- Section 871(m) dividend-equivalent withholding on US options/derivatives for non-US persons was not researched.
- Any UAE "qualifying activity" issues if trading is done through a UAE company (corporate tax) not researched.

---

## Key Question 7: Regulatory points (SCA on foreign brokers, DFSA/ADGM-licensed brokers, VARA, capital controls, bank attitudes to crypto, Islamic accounts)

### Takeaway
The UAE has no capital controls (officially reaffirmed March 2026) and no rule found that bars residents from using foreign-regulated brokers; the SCA instead publishes warnings against specific unlicensed firms and restricts marketing of unlicensed foreign products. Crypto is regulated by VARA (Dubai), ADGM FSRA (Abu Dhabi), DFSA (DIFC) and the SCA federally; banks have moved from blocking crypto transfers (2018-era) to direct integrations with licensed exchanges (Binance–ADCB June 2026). Islamic/swap-free accounts are not offered by Saxo or IG for UAE clients per 2026 reviews; XTB International lists UAE for Islamic accounts.

### Cited Findings
- March 2026 rumours of capital controls were denied: Dubai Media Office called reports "unfounded"; the Ministry of Economy and Tourism stressed "the UAE's firm commitment to policies of economic openness and the free movement of capital"; CBUAE FX reserves >AED 1 trillion — [Gulf News](https://gulfnews.com/business/economy/ministry-of-economy-and-tourism-denies-claims-of-capital-movement-restrictions-in-uae-1.500479364); [L'Orient-Le Jour](https://today.lorientlejour.com/article/1499981/uae-denies-rumors-of-capital-controls.html)
- Real-estate guide: "the UAE has no foreign exchange controls or capital repatriation restrictions"; transfers go through UAE-regulated banks with AML/KYC — [Oliva glossary](https://joinoliva.com/en/learn/glossary/capital-repatriation) (promotional)
- SCA: "Forex brokers wishing to operate in the UAE must obtain a license from the SCA" — [b2broker](https://b2broker.com/news/how-to-get-a-forex-license-in-uae/) (secondary); SCA regulations prohibit marketing of foreign funds to retail unless SCA-approved and via a licensed local promoter; residents may still subscribe to overseas funds "through their offshore bank accounts" — [Gulf News, Apr 2024](https://gulfnews.com/business/banking/in-new-rule-uae-investors-can-no-longer-subscribe-directly-to-foreign-funds-1.1712029824420); [Enterprise](https://enterpriseam.com/uae/2024/04/03/banks-can-no-longer-market-foreign-funds-to-retail-investors-in-the-emirates/)
- SCA issues ongoing public warnings naming specific unlicensed firms (e.g. Sigma-branded firms July 2025; MEX Atlantic June 2025; Golden Brokers Limited and Global Capital Securities Trading Dec 2025) and in May 2025 required finfluencers to be licensed — [Khaleej Times](https://www.khaleejtimes.com/business/uae-sca-warning-unlicensed-finfluencer-companies); [Gulfbase, Aug 2025](https://www.gulfbase.com/news/uae-sca-warns-investors-against-unlicensed-firms-individual-in-dubai/210383); [IOSCO I-SCAN](https://www.iosco.org/i-scan/?id=48027)
- Benzinga: "the main advantage for Dubai residents of using a broker based in Dubai is that you have easier local legal recourse if the broker fails" — [Benzinga](https://benzinga.com/money/forex-trading-in-dubai)
- Crypto regulators: VARA (Dubai), ADGM, DFSA, SCA; "the SCA and other regulatory bodies that govern the crypto landscape in the country do not provide for any passporting arrangements" — [Mondaq](https://www.mondaq.com/fin-tech/1086072/monthly-insight-crypto-assets-in-the-uae); overview graphic — [White & Case](https://www.whitecase.com/sites/default/files/2023-06/uae-virtual-asset-regulators-graphic.pdf)
- Licensed-broker register entries: IB (U.K.) Ltd DIFC Branch (DFSA F008423, 2024) — [DFSA](https://www.dfsa.ae/public-register/firms/interactive-brokers-uk-limited-difc-branch); eToro (ME) Ltd (ADGM FSRA 220073) — [eToro](https://www.etoro.com/trading/fees/); Sarwa Digital Wealth (Capital) Ltd (ADGM 3C) — [Sarwa](https://help.sarwa.co/hc/en-us/articles/4407336316305-Is-Sarwa-regulated); OANDA DFSA licence withdrawn 2012 — [DFSA](https://www.dfsa.ae/public-register/firms/oanda-middle-east-corporation-ltd); IG Limited DFSA-regulated but new accounts contracted with IG International (BMA) — [IG UAE](https://ig.com/ae/open-account); Saxo Dubai is a CBUAE-licensed representative office only — [Saxo MENA](https://www.home.saxo/en-mena/services)
- Bank attitudes, historical: Emirates NBD blocked BitOasis-linked transfers (c. 2018) citing financial-crime controls; Mashreq said it was "not dealing in digital currencies"; decisions were individual bank policy, not CBUAE orders — [Gulf News](https://gulfnews.com/amp/story/your-money%2Fcryptocurrency%2Fbitcoin-investors-angry-after-bitoasis-disables-transfers-1.2154995); [The Asian Banker](https://theasianbanker.com/press-releases/dubais-biggest-bank-defends-blocking-some-cryptocurrency-transfers)
- Bank attitudes, 2026: Binance–ADCB direct AED rail (June 2026); Emirates NBD partnered with Aquanow and Zodia Custody; Rain offers AED banking via local lenders — [Gulf Business](https://gulfbusiness.com/en/2026/cryptocurrency/binance-launches-regulated-aed-crypto-transfers-in-uae/); [AGBI, June 2026](https://www.agbi.com/analysis/banking-finance/2026/06/uae-lenders-deepen-ties-with-regulated-crypto-firms/)
- Islamic accounts: Saxo and IG do not offer Islamic/swap-free for UAE clients (2026 review) — [economies.com](https://economies.com/investing/united-arab-emirates/ig-vs-saxo-bank-2026:-which-is-better-in-the-uae -92); XTB International offers Islamic accounts to clients from certain countries including the UAE (page updated 2022) — [XTB help](https://www.xtb.com/cy/help-center/trading-account-2/islamic-accounts-2); AvaTrade listed with swap-free status subject to grace period — [compareforexbrokers Islamic](https://www.compareforexbrokers.com/ae/uae/islamic/) (secondary)

### Inferences
- No source shows a prohibition on a UAE resident holding an account with a foreign-regulated broker (IBKR LLC, Alpaca, Binance global pre-migration, OANDA BVI); the regulatory risk sits with the broker's marketing, not the client. The practical trade-off is recourse: DFSA/ADGM-licensed entities give local complaint channels.
- For crypto specifically, Binance already migrated UAE residents to Binance FZE, which indicates exchanges now geo-fence UAE users onto the licensed entity; expect the same from Bybit/OKX as their licences go operational.
- Islamic accounts are a FX/CFD-broker feature; for cash equities and crypto spot, no overnight swap arises, so the question matters mainly for FX/CFD bots and futures roll financing.

### Gaps
- No primary SCA circular found addressing residents' use of unlicensed foreign brokers; the SCA Open Data / warnings list would need direct checking.
- VARA public register could not be fetched (URL 404); current licence stage for Bybit, OKX and Crypto.com in Dubai is unconfirmed.
- Current written crypto-transfer policies of FAB and Mashreq not found.
- IBKR Islamic account availability: not confirmed either way.

---

## Key Question 8: Time-zone practicality (Gulf-time windows for US, UK, Frankfurt, UAE, CME Globex, crypto) and fit with a 9-to-6 job

### Takeaway
Dubai is UTC+4 with no DST, so US cash equities trade 17:30–00:00 GST in US summer and 18:30–01:00 GST in US winter; London 11:00–19:30 / 12:00–20:30; Xetra 11:00–19:30 / 12:00–20:30; DFM/ADX 10:00–15:00; CME Globex equity index is open ~23 hours with a one-hour break at 01:00–02:00 GST (summer) or 02:00–03:00 GST (winter); crypto is 24/7. US regular hours sit entirely after a 9-to-6 workday, which is the best fit for supervised bots; UK/EU overlap the workday; DFM/ADX fall squarely inside it.

### Cited Findings
- NYSE "Core Trading Session: 9:30 a.m. to 4:00 p.m. ET"; early sessions from 7:00 a.m. (NYSE Arca from 4:00 a.m.); late sessions 4:00–8:00 p.m. ET on NYSE American/Arca/National/Texas — [NYSE hours](https://www.nyse.com/markets/hours-calendars)
- LSE SETS continuous trading 08:00–16:30 London time; opening auction 07:50–08:00 with random end to 08:00:30; closing auction 16:30–16:35 with random end to 16:35:30 — [Sharescope, Nov 2025](https://knowledge.sharescope.co.uk/2025/11/28/the-trader-understanding-sets-auctions/)
- Xetra: "trading on Xetra takes place from Mondays to Fridays from 9 until 17:30 CET"; Frankfurt floor/retail service 8:00–22:00 CET — [Deutsche Börse trading calendar and hours](https://cashmarket.deutsche-boerse.com/cash-en/trading/trading-calendar-and-trading-hours)
- DFM: "five hours trading session between 10 AM and 3 PM from Monday to Friday" effective 3 Jan 2022; ADX "opening at 10:00am and closing at 3:00pm" — [Dubai Media Office](https://www.mediaoffice.ae/en/news/2021/December/08-12/DFM-announces-new-Trading-Hours-from-Monday-to-Friday); [Dubai Eye](https://www.dubaieye1038.com/news/business/dfm-adx-to-switch-to-new-trading-week/); some aggregators show continuous trading ending 14:44–14:45 with closing auction to 15:00 — [TradingHours DFM](https://www.tradinghours.com/markets/dfm); [Twelve Data ADX](https://support.twelvedata.com/en/articles/5749821-abu-dhabi-securities-exchange-adx)
- CME Globex equity index futures (ES, NQ, RTY, YM, MES, MNQ): "Sunday at 5:00 PM CT" open, "Friday at 4:00 PM CT" close, "Daily maintenance break: 4:00 PM to 5:00 PM CT, Monday through Friday" — [Topstep brokerage help](https://help.topstepbrokerage.com/en/articles/15033711-what-are-the-futures-market-trading-hours) (secondary; CME's own trading-hours page timed out); CME micro E-minis are offset-eligible vs E-minis at 10:1 — [CME FAQ](https://www.cmegroup.com/education/frequently-asked-questions-micro-e-mini-equity-index-futures.html)
- Micro E-mini margins (broker-level, conflicting): StoneX intraday $125 MES / $185 MNQ (updated 15 Jan 2026) — [StoneX day trading margins](https://futures.stonex.com/day-trading-margins); TradeZero initial/overnight $2,862.88 MES (16 Sep 2026) with $50 intraday — [TradeZero](https://tradezero.com/en-us/support/questions/what-are-the-contract-specifications-for-the-micro-e-mini-s-and-p-500-mes-tradezero-america); CME's own FAQ figures ($690 initial MES) are "as of April 23, 2019" and stale — [CME FAQ](https://www.cmegroup.com/articles/faqs/frequently-asked-questions-micro-e-mini-equity-index-futures.html) **[CONFIRM current CME/IBKR margin]**
- UAE time zone: DFM listed on tradinghours.com as GMT+4 — [TradingHours DFM](https://www.tradinghours.com/markets/dfm); the UAE does not observe daylight saving (inference from the fixed GST offset used in all UAE exchange notices above)

### Inferences (Gulf Standard Time conversions, computed from the sourced local hours; GST = UTC+4 year-round)
| Market | Local hours | GST, northern summer | GST, northern winter |
|---|---|---|---|
| US cash equities (NYSE/Nasdaq core) | 09:30–16:00 ET | 17:30–00:00 (EDT, UTC-4) | 18:30–01:00 (EST, UTC-5) |
| US pre-market / after-hours | 04:00–09:30 / 16:00–20:00 ET | 12:00–17:30 / 00:00–04:00 | 13:00–18:30 / 01:00–05:00 |
| US options (OPRA, same as cash core) | 09:30–16:00 ET | 17:30–00:00 | 18:30–01:00 |
| LSE SETS continuous | 08:00–16:30 London | 11:00–19:30 (BST, UTC+1) | 12:00–20:30 (GMT) |
| Xetra / Eurex cash core | 09:00–17:30 CET | 11:00–19:30 (CEST, UTC+2) | 12:00–20:30 (CET) |
| DFM / ADX | 10:00–15:00 GST | 10:00–15:00 | 10:00–15:00 |
| CME Globex equity index (MES/MNQ) | Sun 17:00 – Fri 16:00 CT, break 16:00–17:00 CT daily | open Mon 02:00 GST; daily break 01:00–02:00 GST; close Sat 01:00 GST (CDT, UTC-5) | open Mon 03:00 GST; break 02:00–03:00 GST; close Sat 02:00 GST (CST, UTC-6) |
| US futures RTH (cash-equity overlap) | 08:30–15:00 CT | 17:30–00:00 | 18:30–01:00 |
| Crypto spot/perps | 24/7 | 24/7 | 24/7 |

- Transition quirks: US DST runs second Sunday of March to first Sunday of November; UK/EU DST runs last Sunday of March to last Sunday of October, so for about 2–3 weeks each spring and 1 week each autumn the US and European offsets relative to GST differ from the table (US markets shift one hour earlier in GST before Europe does in March; Europe shifts first in October). Bots should schedule on exchange-local time with a tz library, not fixed GST clock times.
- Fit with a 9-to-6 Dubai job: US regular hours (17:30/18:30 start) begin right at or after end of work and run to midnight/1am, so a US options or equities bot can be monitored live in the evening; CME micros and crypto can be traded overnight with a fully unattended bot, with the Globex maintenance break landing at 01:00–03:00 GST. UK and Frankfurt sessions (11:00–19:30/20:30) overlap the workday almost entirely, so EU/UK bots must run unattended with alerts. DFM/ADX (10:00–15:00) are entirely inside working hours and are the least practical for hands-on supervision.
- Weekly cadence: DFM/ADX trade Mon–Fri since Jan 2022 (aligned with the UAE's Mon–Fri working week), so there is no longer a Sunday-trading overlap problem with global markets.

### Gaps
- CME's own trading-hours page could not be fetched (timeout); the 16:00–17:00 CT maintenance window is from a broker help page.
- Exact DFM/ADX intraday phases (pre-open, closing auction) not confirmed from the exchanges' rulebooks.
- Eurex derivatives hours (which extend to ~22:00 CET) were not separately sourced.

---

## Key Question 9: What does it cost per month to run a serious bot setup at the $1,000–$10,000 account level?

### Takeaway
A lean but "serious" setup can run at roughly $10–$30/month (IBKR data bundle usually waived, free IEX/crypto feeds, a small VPS), rising to about $120–$250/month if you add a paid US equities/options feed (Alpaca Plus $99 or Massive Advanced $199) or Databento ($199); commissions at IBKR fixed rates are $0.25/micro future, $0.65/option contract, $1 minimum per stock order, plus 0.5% SDRT on UK buys and 1% per eToro crypto position.

### Cited Findings
- IBKR: no inactivity fee or minimum; data subscriptions auto-cancel below USD 500 equity — [IBKR KB 314](https://ibkb.interactivebrokers.com/de/article/314); US bundle USD 10/mo waived at USD 30 commissions — [IBKR KB 2840](https://ibkb.interactivebrokers.com/fr/node/2840)
- IBKR commissions: stocks USD 0.005/share min USD 1 (fixed); options USD 0.65/contract fixed, USD 0.15–0.65 tiered; futures ~$0.85 and micros ~$0.25 per contract — [IBKR Commissions](https://investors.interactivebrokers.com/en/pricing/commissions-home.php); [daytrading.com](https://www.daytrading.com/e-mini) **[CONFIRM]**
- Alpaca: stocks commission-free (platform premise; not re-sourced here); crypto 0.15%/0.25% maker/taker at Tier 1 — [Alpaca crypto fees](https://docs.alpaca.markets/docs/crypto-fees); data $0 or $99/mo — [Alpaca Data](https://alpaca.markets/data)
- Massive/Polygon $29–$199/mo; Databento Standard $199/mo — [QVeris](https://qveris.ai/guides/polygon-pricing-optimized/); [Databento](https://databento.com/pricing)
- Saxo: USD 5,000 Classic minimum; $1 min US stock commission; 0.25% FX conversion — [Saxo MENA](https://www.home.saxo/en-mena/services); [daytrading.com](https://www.daytrading.com/saxo-bank-slashes-fees-on-stocks-etfs-options-futures)
- eToro: $1–2 per stock trade, 1% crypto, $5 USD withdrawal (min $30) — [eToro fees](https://www.etoro.com/trading/fees/)
- Funding: ENBD Dh26.25 per international transfer — [Gulf News](https://gulfnews.com/business/banking/emirates-nbd-to-charge-dh2625-for-directremit-money-transfers-from-september-2025-1.500179269); Wise ~0.7% of amount — [Wise](https://wise.com/gb/send-money/send-money-to-the-uk-from-united-arab-emirates)
- UK SDRT 0.5% per purchase — [GOV.UK](https://www.gov.uk/tax-buy-shares); US dividends 30% withheld — [IRS treaty list (no UAE)](https://www.irs.gov/businesses/international-businesses/united-states-income-tax-treaties-a-to-z)
- Hetzner cloud pricing page did not expose plan prices to the fetch — [Hetzner Cloud](https://www.hetzner.com/cloud/) (VPS cost not sourced; see Gaps)

### Inferences
Illustrative monthly budgets (computed from the figures above; VPS cost is an assumption, not sourced):
- **Tier A, $1k–$3k account, US micros + crypto + paper/US equities:** IBKR US bundle $10 (likely waived), Alpaca free IEX feed $0, exchange crypto websockets $0, small VPS ~$5–15 (assumed), one SWIFT top-up ~$7 (AED 26.25). Total ≈ $10–$35/month before commissions. Commissions: 40 micro round-trips ≈ $20; 20 option contracts ≈ $13.
- **Tier B, $5k–$10k account, real-time US options:** add IBKR OPRA (~$1.50–$4.50) or Alpaca Algo Trader Plus $99; VPS ~$10–20. Total ≈ $30–$140/month.
- **Tier C, multi-venue research-grade data:** Databento Standard $199 or Massive Advanced $199 on top of Tier B → ≈ $230–$350/month, which is 2–7% per month of a $5k–$10k account and hard to justify; data cost, not commissions, is the main drag at this scale.
- Saxo's USD 5,000 Classic minimum rules it out below $5k; eToro's 1% crypto fee and $1–2 stock commissions are expensive for high-frequency bots but acceptable for low-turnover ones.

### Gaps
- VPS pricing (Hetzner, DigitalOcean, AWS Bahrain/UAE regions) was not successfully sourced; the $5–20/month figure is an assumption to confirm.
- IBKR's exact FX conversion commission and non-US data prices (403 pages).
- Alpaca stock commission (commission-free) and options per-contract fees for international accounts not re-sourced in this pass.
