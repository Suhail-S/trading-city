# Trading City

Paper-trading bots that copy the rules from the "1DTE Python Bots" videos: five workers buying
same-day (or next-day) QQQ / SPY / IWM options on intraday signals, with tight stops, a trailing
exit, and daily brakes. Everything is logged, and a dashboard shows the workers, the daily
results, the trade list and the running tape.

**This trades a paper account only.** The point is to find out, over a month or more, whether
the rules hold up before any real money is involved.

## Screenshots

From a one-month replay on synthetic (random-walk) bars, so the numbers show the plumbing, not a result.

| | |
|---|---|
| ![City view](docs/screenshots/city.png)<br>The city: one tower per worker, the vault in the middle | ![Inside a worker](docs/screenshots/worker.png)<br>Inside a tower: signal scanner, trade log, performance |
| ![Trades](docs/screenshots/trades.png)<br>Every trade with entry, exit and how it closed | ![Flat view](docs/screenshots/flat.png)<br>The flat dashboard: vault, workers, daily results |

## The rules it implements

| worker    | ticker | entry rule                                                       | side        |
|-----------|--------|------------------------------------------------------------------|-------------|
| QQQ       | QQQ    | price closes back above the EMA50 (`ema50_cross`)                | calls       |
| QQQ OG    | QQQ    | price reclaims VWAP from below (`vwap_reclaim`)                  | calls       |
| QQQ TREND | QQQ    | EMA9 crosses EMA50 with price on the same side of VWAP (`trend`) | calls, puts |
| SPY       | SPY    | `ema50_cross`                                                    | calls       |
| IWM       | IWM    | pullback below EMA9 in an uptrend, then reclaim (`buy_the_dip`)  | calls       |

Every worker shares the same exit and brake logic, all configurable in `config/workers.toml`:

- buys the at-the-money contract, 0DTE by default (`dte = 1` for next-day expiry)
- hard stop at 20% below the option entry price ("stopped out")
- trailing stop: arms once the option is up 10%, exits 8% below the high ("rode the trail")
- time stop after 90 minutes, and everything is flattened at 15:50 ET ("closed at bell")
- daily brakes per worker: loss cap, profit goal ("profit brake hit"), max trades, no entries
  after 15:00, and a short cooldown after every exit
- one position per ticker across all workers (`one_position_per_ticker` in settings), so two bots
  with similar rules cannot double up on the same idea
- a "charge" meter: how close the signal is to firing, in ATR units, like the signal scanner panel

Bars arrive from Alpaca's trade stream (`tradingcity/stream.py`): each 1-minute bar is built live from
the trades and handed to the workers within about a second of the minute ending, instead of being
polled a few seconds later. Polling remains as the fallback whenever the stream is quiet for 90 s.
Stops and trails are checked against a fresh option quote every 2 seconds while a trade is open.

## Install

```sh
git clone https://github.com/Suhail-S/trading-city.git && cd trading-city
```

- **Replay and dashboard:** Python 3.11 or newer, no packages needed.
- **Live paper trading:** Docker with the Compose plugin (or `pip install -r requirements.txt`) and a free Alpaca paper account.

## 1. Replay a month first (no account needed for synthetic data)

```sh
python3 -m tradingcity.replay --start 2026-09-01 --end 2026-09-30 --source synthetic
DATA_DIR=data/replay python3 -m tradingcity.server      # then open http://localhost:8090
```

Synthetic bars are a random walk, so expect that run to lose money. It proves the plumbing, not
the strategy. For a real replay, add Alpaca paper keys to `.env` and run with `--source alpaca`
(minute bars from the free IEX feed), or drop CSV files at `data/bars/QQQ.csv` and use `--source csv`.

Replay prices the option with Black-Scholes from the underlying bar and a per-ticker implied vol
in the config, because free minute-level option history does not exist. Treat replay P&L as a
comparison between rule sets, not a forecast. Live paper trading uses real quotes.

## 2. Paper-trade live

1. Create a free account at <https://alpaca.markets>, switch to **Paper**, enable options trading
   on the paper account (Level 2 is enough), and create API keys.
2. `cp .env.example .env` and fill in the keys.
3. `docker compose up -d --build`

Two containers start: `trading-city-bots` (the workers, idle outside 09:30 to 16:00 ET, which is
17:30 to 00:00 in Dubai) and `trading-city-dashboard` on <http://server-ip:8090>.

The dashboard opens as the 3D city: one tower per worker (height follows what it has earned, the
beam shows its state: cyan charging, green in a call, red in a put, dim when off duty), a desk with
a signal-scanner monitor in front of each tower, the vault dome in the middle, the day strip and
the tape along the bottom. Drag to look, scroll to zoom, WASD to walk, click a tower to visit its
desk, click the vault for the payroll chart. Keys 1 to 5 jump to a worker, 0 is the overview and
V opens payroll. `/?visit=QQQ%20OG` opens straight at that desk. `/index.html` is the flat view
of the same data, which is lighter on a phone. Logs live in
`data/live/`: `trades.jsonl` (one line per closed trade), `events.jsonl` (every decision), and
`state.json` (what the dashboard shows).

Without Docker:

```sh
python3 -m venv .venv && . .venv/bin/activate && pip install -r requirements.txt
set -a; . ./.env; set +a
python3 -m tradingcity.live &          # the workers
python3 -m tradingcity.server          # the dashboard
```

## The slow bot (dual momentum)

`tradingcity/momentum.py` is the first item from `reports/Markets beyond US options.md`: once a
month, at the open of the first trading day, rank SPY, QQQ, IWM, EFA, EEM, VNQ, GLD and TLT by
the average of their 3, 6 and 12-month returns, hold the top two equally, and put any of them
that is not beating cash (BIL) into BIL instead. One decision a month, fractional shares, a
$5,000 slice of the paper account (`MOMENTUM_CAPITAL`). It runs as the `momentum` container,
state in `data/momentum/`, and has its own building in the city.

```sh
docker run --rm -i -v "$PWD:/app" -w /app --env-file .env trading-city-bots python -m tradingcity.momentum backtest
docker run --rm -i -v "$PWD:/app" -w /app --env-file .env trading-city-bots python -m tradingcity.momentum signal
```

Alpaca's free daily history starts in mid-2020, so the backtest covers Aug 2021 to Oct 2026
only: $5,000 to about $8,300 (10.1% a year), worst drawdown −21%, against 11.0% a year and a
−25% drawdown for holding SPY. The years: 2021 0%, 2022 −16%, 2023 +16%, 2024 +14%, 2025 +34%,
2026 +11% so far. Faster lookbacks did better on this window and slower ones worse; the blend is
the conventional, less curve-fitted choice. The case for the strategy is its decades-long record
in the literature, not these five years. Expect it to lag a roaring bull market and to earn its
keep by sidestepping the long declines.

## Telegram follower (any instrument the channel calls)

`tradingcity/goldbot.py` logs in to Telegram as a dedicated account, listens to one signal channel
(`TG_CHANNEL`) and paper-trades every call in its own ledger under
`data/telegram/`. Every instrument in `tradingcity/instruments.py` is followed (gold, silver, BTC, ETH,
the majors, oil, US30/NAS100/SPX500/GER40); a call that names none is gold, one that names something
unknown is refused and you get a DM. One position per instrument at a time, each priced from its own
market (IG epic per symbol: `IG_EPIC_BTCUSD=...` overrides, else IG's search), each sized in its own
units (`size BTCUSD 0.5` in Telegram; gold keeps `TG_LOT_OZ`). A call whose entry or stop is further
than the instrument's band (a few percent) from the live price is refused: that is what a BTC call
parsed as gold looked like. Updates ("move sl", "TP done") go to the call they reply to, else the
instrument they name, else the latest open call. On a restart open calls come back from `state.json`,
totals are recomputed from `ledger.jsonl`, and channel messages posted in the gap are fetched and the
ones under `TG_CATCH_UP_MIN` (30) minutes old are applied.

Several calls can run on one instrument (the channel adds entries while the first runs): a new same-side
call keeps a running call that is in profit, with its stop moved to its entry, and replaces one that is
losing; an opposite-side call replaces. House rules on top of the channel, `secure 100 150` in Telegram
(`secure off` to disable): at +100 pips the stop goes to the entry, from +150 it keeps half of the best
run in steps of 50 pips. The channel's own stop moves still apply, and a stop is never loosened.
Two targets are taken in stages (`split 50`, `split off` for all-out at the first): half closes at the
first target, the stop on the rest goes to the entry, the rest runs to the second. "TP1 DONE" from the
channel does the same at the market price; "TP DONE" / "FULL TARGET" close everything. On IG the half
must still be at least IG's minimum (0.1 contract = 10 oz on gold), so at 10 oz IG closes in full at the
first target and only the paper half runs on; `size 20` lets IG follow the split.

A second opinion on every call comes from Claude (`tradingcity/reviewer.py`): agree / disagree / unsure
with a reason, DM'd as the call opens, stored in `data/telegram/reviews.jsonl` and settled when the call
closes, so `reviews` in Telegram shows whether the verdicts have been worth anything. It never changes a
trade. Key in `ANTHROPIC_API_KEY` or the file `data/telegram/anthropic.key`; model `TG_REVIEW_MODEL`
(default `claude-opus-5-5`); `review off` to silence it.

Deploying the telegram bot: its code is bind-mounted (`./tradingcity`), so after a change run
`docker compose --profile telegram restart telegram`. No image build is needed unless requirements.txt
changes. Docker's data root is on /mnt/wd1tb; when that disk is slow, builds and container recreates hang. It is deliberately separate from the city's options bots: own totals, own building
(the teal one with the dish), never counted in the vault. The parser (`tradingcity/signals_tg.py`)
reads English and Arabic: "SELL NOW 4118 / SL 4125 / TP 4107", "نزلي ستوبك علي 4126" (move the
stop), "TP DONE" (close). Fills use the price at the moment the message arrives, and the posted price
is recorded next to it, so the follower's slippage is part of what gets measured. Every entry, stop
move and close is also sent as a Telegram DM (`TG_NOTIFY`, default the bot account's Saved Messages).

Set up once:

1. Make a Telegram account for the bot (any number that can receive one SMS), join the channel from it.
2. At <https://my.telegram.org> (logged in as that account) create an app: copy the api_id and api_hash
   into `.env` as `TG_API_ID` / `TG_API_HASH`.
3. First login (interactive, asks for the SMS code once; the session is then saved in `data/telegram/`):
   ```sh
   docker compose run --rm -it telegram python -m tradingcity.goldbot live
   ```
   Ctrl-C after "listening to …", then run it for good: `docker compose --profile telegram up -d telegram`.
4. Optional: an OANDA practice account (`OANDA_TOKEN`, `OANDA_ACCOUNT`) gives real XAU_USD bid/ask
   every 2 s instead of Yahoo's free one-minute gold future quote.

The point is the ledger: after thirty or so calls it gives the channel's real win rate, average pips
and risk-reward on a follower's fills, which is a number no channel posts about itself.

## Away from home (Tailscale)

Same recipe as the medicine stack: the dashboard runs inside its own Tailscale node `city`
(`trading-city-tailscale`), so through Tailscale only the dashboard is reachable, nothing else on
the server. Login state lives in `data/tailscale/` and survives rebuilds.

Set up once:

1. `docker compose exec tailscale tailscale up --hostname=city --accept-dns=false` prints a link.
   Open it on a phone signed in to the family Tailscale account and tap **Connect**. Do not run
   it twice while waiting; each run makes a new link.
2. Put the node's address into the medicine stack's phone book so `city.home` resolves away from home:
   ```sh
   docker compose exec tailscale tailscale ip -4            # e.g. 100.x.y.z
   cd ../medicine_inventory
   sed -i 's|^address=/city.home/.*|address=/city.home/100.x.y.z|' dns/dnsmasq.conf
   docker compose restart dns
   ```
   Until then the entry points at the server's LAN address, which works at home only.
3. On the phone: `http://city.home` (plain HTTP; Tailscale encrypts the link). At home the LAN
   address `http://<server-ip>:8090` also works, and so does `http://city.home` without
   Tailscale: the router's DNS host table points `city.home` at the server, and the gym stack's
   nginx on port 80 forwards that name to the dashboard (`workout_tracker/proxy/templates/city.conf.template`). Tailscale's own MagicDNS name `http://city`
   works too once the node is approved.

### Manual controls

Every bot can be stopped by hand from either view: **Pause** (no new entries; an open position
still runs to its own exit), **Resume**, and **Close position by hand** (market sell now, booked
as "closed by hand"). The top bar has **pause all** / **resume all**. The dashboard writes the
command to `data/live/commands.jsonl`; the bots read and apply it within a second or two. Paused
bots stay paused across restarts (`data/live/paused.json`). The same thing from a shell:

```sh
curl -X POST http://localhost:8090/api/control -H 'Content-Type: application/json' \
     -d '{"worker": "QQQ OG", "action": "pause"}'      # pause | resume | flatten, worker or "all"
```

### Charts

The bots write today's 1-minute bars with VWAP and EMA50 for each ticker to `data/live/bars.json`
and record the option's price every few seconds while a trade is open. Outside, three billboards
show QQQ, SPY and IWM live with entry and exit markers. Inside a room, the centre monitor shows
the stock's day with that worker's trades, and under it the option's price path against entry,
stop, target and trail while a trade is open (or the last closed trade's path afterwards).

### After a server restart

Nothing to do. Docker starts on boot and all three containers are `restart: unless-stopped`.
The Tailscale node reconnects from `data/tailscale/tailscaled.state` with the same address, so
`city.home` keeps working. The bots reload today's trades, P&L and brakes from the journal,
hand every open position back to the worker that opened it (found through the journal's entry
events; anything unexplained is flattened and booked as "flattened on restart"), rebuild the
charts from the day's bars, and carry on. Verified with a full `docker compose down && up`.
The only thing that does not survive a reboot is a `tailscale` node that was never logged in.

Restart the node and the dashboard together (`docker compose restart tailscale dashboard`), never
the node alone, because the dashboard lives inside its network.

## 3. Judge it after 20+ days

The dashboard's daily bars and the replay summary give the numbers the videos never show: how
many days end red, win rate, average win versus average loss, the worst day and the drawdown.
If the win rate is below about 50% with wins no bigger than losses, the rules do not work in
this form, however green one Tuesday looked.

## Layout

```
config/workers.toml      the five workers and their numbers
tradingcity/indicators.py   EMA, VWAP, ATR on 1-minute bars
tradingcity/strategy.py     the four entry rules and the charge meter
tradingcity/worker.py       one bot: entries, stop/trail/time exits, daily brakes
tradingcity/broker.py       SimBroker (replay) and AlpacaBroker (paper)
tradingcity/options.py      contract selection, OCC symbols, Black-Scholes for replay
tradingcity/data.py         minute bars from Alpaca, CSV, or a synthetic generator
tradingcity/replay.py       backtest over a date range
tradingcity/live.py         the live loop
tradingcity/server.py       dashboard API + static page
dashboard/city.html         the 3D city (default view): towers, billboards (click for the full chart), rooms, him-vs-us, trade cards
dashboard/index.html        the flat dashboard
tests/                      python3 -m unittest discover -s tests
```

## Tuning

`tradingcity/sweep.py` runs every combination in a grid file on cached CSV bars, on a training
range and a separate validation range, in parallel, and ranks by validation profit factor:

```sh
python3 -m tradingcity.replay --start 2026-07-01 --end 2026-10-07 --save-bars data/bars   # cache bars once
python3 -m tradingcity.sweep --grid grids/exits.json --train 2026-07-01:2026-08-31 --validate 2026-09-01:2026-10-07
```

### What the sweeps found (Jul 1 to Oct 7 2026, QQQ/SPY/IWM minute bars, Black-Scholes option prices)

The rules exactly as filmed (`config/workers.original.toml`: 20% stop, trail from +10% with 8%
give-back, 6 trades a day from 09:31, no filters) lost on 53 of 69 days, about −$23,000 at 2 to
3 contracts, with a 38% win rate and wins the same size as losses. Nothing about that is a
near miss. What changed it, in order of effect:

| change | why it matters |
|---|---|
| stop 50%, trail arms at +30% and gives back 30%, hard target +60% | a 20% stop on a 0DTE is inside one minute of noise; the tight trail cut winners to the size of losers. Wins went from +$56 to about +$175 against −$95 losses |
| 3 trades a day, 5-minute cooldown, no entries 11:30 to 13:30 | halves the trade count; spread and theta were eating a few dollars on every one of 20 trades a day |
| trend filter + 0.15 ATR confirmation | calls only above VWAP with a non-falling EMA50, and the signal bar must close 0.15 ATR past the line |
| QQQ on the "OG" any-trigger rule (calls), IWM on the opening-range breakout | the EMA50 cross alone and buy-the-dip were the weakest rules |

Result of the installed config (`config/workers.toml`):

| period | P&L | days green / red | trades | win rate | avg win / loss | profit factor | max drawdown |
|---|---|---|---|---|---|---|---|
| Jul 1 to Aug 31 (tuned on) | +$1,864 | 21 / 21 | 290 | 38% | +$174 / −$96 | 1.11 | −$2,874 |
| Sep 1 to Oct 7 (held out) | +$3,696 | 15 / 11 | 178 | 42% | +$169 / −$85 | 1.42 | −$1,305 |

Things that did not help: a chop filter (it blocks VWAP reclaims by definition), a volume filter,
an EMA50-slope regime filter, 1DTE contracts, and starting later than 09:31.

### The long test (Jan 2025 to Oct 2026, 439 trading days)

Running the same rules over 21 months of bars (`data/bars-long/`) is sobering:

| rules | total | green / red days | win rate | profit factor | max drawdown |
|---|---|---|---|---|---|
| as filmed (`workers.original.toml`) | −$139,732 | 89 / 352 | 39% | 0.64 | −$140,020 |
| installed, whole period | +$5,786 | 220 / 219 | 38% | 1.04 | −$7,863 |
| installed, out of sample only (Jan 2025 to Jun 2026) | +$226 | 184 / 187 | 38% | 1.00 | |
| installed, tuning window only (Jul to Oct 2026) | +$5,560 | 36 / 32 | 39% | 1.21 | |
| installed but 1DTE (now the live config) | +$13,035 | 221 / 218 | 45% | 1.06 | −$10,809 |
| installed but 1DTE, out of sample only (Jan 2025 to Jun 2026) | +$12,960 | 189 / 182 | 45% | 1.08 | |
| breakout only, 1DTE, 2 trades/day (`experiments/orb-1dte.toml`) | −$4,910 | 177 / 221 | 46% | 0.94 | −$11,402 |
| breakout only, 0DTE | −$9,684 | 166 / 232 | 38% | 0.86 | −$13,186 |
| installed, no profit target, trail only | −$14,360 | 178 / 261 | 36% | 0.84 | −$24,734 |

### The first hour (Oct 9, 2026)

The original trader's own caption, "trade only the first 30 minutes and get out", was the one
rule we had never tested. It holds up, and it is the strongest result in this project:

| window (installed rules) | total | green / red days | win rate | profit factor | max drawdown | worst day |
|---|---|---|---|---|---|---|
| all day, 1DTE | +$5,786 | 220 / 219 | 38% | 1.04 | −$7,863 | −$1,293 |
| first 30 min, 1DTE | +$4,629 | 173 / 184 | 47% | 1.23 | −$2,168 | −$351 |
| first 30 min, 0DTE | +$4,587 | 167 / 190 | 42% | 1.26 | −$1,166 | −$446 |
| first 60 min, 1DTE (now live) | +$7,297 | 213 / 196 | 48% | 1.24 | −$1,963 | −$527 |

Both early windows are positive in every sub-period (2025, Jan to Jun 2026, Jul to Oct 2026),
which the all-day rules are not. The rule came from outside our own sweeps, so it is a single
hypothesis test rather than the best of many. The as-filmed rules restricted to the first 30
minutes still lose (−$27,437), so the window helps, but only together with the wider stop and
the target. His own description of the bots (Oct 9 video) settled the last open question: every trigger
works in both directions, a close above buys a call and a close below buys a put. Tested inside
the first-hour window on the same 21 months:

| first hour, 1DTE | total | win rate | profit factor | max drawdown | calls / puts |
|---|---|---|---|---|---|
| our rules, calls only | +$7,297 | 48% | 1.24 | −$1,963 | +$3,796 / +$3,501 |
| our rules, calls and puts | +$8,040 | 47% | 1.18 | −$1,693 | +$4,007 / +$4,033 |
| any-trigger rule, both sides, filters kept (now live) | +$12,827 | 47% | 1.20 | −$2,644 | +$6,382 / +$6,445 |
| any-trigger rule, both sides, no filters (his rules + our exits) | +$122 | 43% | 1.03 | −$6,165 | |

The live rule is positive in 2025, Jan to Jun 2026 and Jul to Oct 2026 (profit factor 1.12,
1.23, 1.46), and calls and puts earn the same, which is what a symmetric rule should look like.
The entry filters (above VWAP with a non-falling EMA50 for calls, the mirror for puts, and a
0.15 ATR confirmation) are what separate it from break-even. Oct 14 correction: he said every trigger fires, not that every bot watches every trigger. Three
QQQ bots on the same any-trigger rule were one bot with two spares. Giving them back their own
signals (EMA50 cross, VWAP cross, trend), both directions, and letting each hold its own position
because the signals differ, does better still and is positive in every period:

| first hour, 1DTE, both sides | total | profit factor | max drawdown | worst day |
|---|---|---|---|---|
| any-trigger on every bot, one position per ticker | +$12,827 | 1.20 | −$2,644 | −$1,100 |
| distinct QQQ strategies, one position per ticker | +$13,913 | 1.24 | −$2,149 | −$685 |
| distinct QQQ strategies, each its own position (now live) | +$17,905 | 1.27 | −$2,691 | −$887 |

Live config since Oct 14: QQQ on `ema50_cross`, QQQ OG on `vwap_reclaim`, QQQ TREND on `trend`,
SPY and IWM on `og`, all both sides, entries 09:31 to 10:30, flat by 11:00, one contract each,
`one_position_per_ticker = false`.

### His exits (Oct 16, 2026)

A video of his Monday Oct 12 open showed the other half of his system: "PROFIT LOCK 5%", exits
within the first minute at +4.6% and +11%, 38 contracts, then the bots switched off for the day.
Tested in our framework (first hour, 1DTE, both sides, one trade per bot per day):

| exits | total | win rate | green days | profit factor | max drawdown |
|---|---|---|---|---|---|
| ours: stop 50%, target 60%, trail (live) | +$17,905 | 47% | 209 / 441 | 1.27 | −$2,691 |
| his: target 5%, stop 20%, one shot a day | +$4,668 | 76% | 275 / 441 | 1.22 | −$1,505 |
| his, entries 09:31 to 09:35 only | +$4,436 | 76% | 249 / 370 | 1.26 | −$967 |

Both are real in this data. His style wins three trades in four and has far more green days,
which is why his feed looks the way it does, but it earns about a quarter as much per contract
and was flat in Jan to Jun 2026. His dollar results come from size (38 contracts, about
$12,000 at risk per trade), not from a bigger edge. Mixing the two (only QQQ OG on his exits)
made less than either. With up to three shots per bot across the first hour his exits make
+$6,047 (74% wins, 3,233 trades). But that number depends entirely on the replay crediting a
+5% target the moment a minute's high touches it: with targets filled only at minute closes
(`INTRABAR=close`) the same rules make −$9,628, while our holding exits barely move (+$17,905
touch, +$16,736 close). His style lives or dies on fill speed, which 1-minute bars cannot settle.
"Lock at +5% then let it run" variants (`lock_pct`) all lose in the replay for the same reason.

So the bots can now place the take-profit as a resting limit sell the instant they enter
(`resting_target = true`): a touch fills in seconds, like his, instead of waiting for the next
5-second quote check. Live since Oct 16: QQQ OG runs his exits that way as a real-fill trial;
the other four keep the holding exits. Full scalp config: `config/experiments/scalp-3shots-hour.toml`.

So: the tuned rules are break-even outside the window they were tuned on. The three-month edge
was the window, not the rules. Only the 1DTE variant is positive outside its tuning window, and it is flat inside it, which is
what a non-fitted result looks like; it is the live config since Oct 8, 2026. Its edge is still thin
(profit factor about 1.06 to 1.11, months swinging ±$7,000 at 2 to 3 contracts). The +60% target
matters: the trail-only version is the worst of the lot. Treat the paper account as a test of the plumbing,
not as a money machine, and read `reports/Intraday 0DTE option strategies.md` before changing
anything else: the next honest step is re-pricing the replay at real bid/ask quotes, which will
make every number here worse, not better.
