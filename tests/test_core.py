import unittest
from datetime import date, datetime, timedelta

from tradingcity.broker import SimBroker, Quote
from tradingcity.data import synthetic_day
from tradingcity.indicators import ATR, EMA, VWAP, Bar, Tape
from tradingcity.journal import Journal
from tradingcity.options import NY, bs_price, occ_symbol, parse_occ, pick_expiry, pick_strike
from tradingcity.strategy import evaluate
from tradingcity.worker import IN_TRADE, OFF_DUTY, WATCHING, Worker, WorkerConfig

import tempfile

D = date(2026, 9, 15)  # a Tuesday


def bar(minute: int, o, h, l, c, v=1000, d=D):
    ts = datetime(d.year, d.month, d.day, 9, 30, tzinfo=NY) + timedelta(minutes=minute)
    return Bar(ts, o, h, l, c, v)


def flat_bars(n: int, price: float, d=D, start=0):
    return [bar(start + i, price, price + 0.05, price - 0.05, price, d=d) for i in range(n)]


class IndicatorTests(unittest.TestCase):
    def test_ema_seeds_with_sma_then_smooths(self):
        e = EMA(3)
        self.assertIsNone(e.update(1)); self.assertIsNone(e.update(2))
        self.assertAlmostEqual(e.update(3), 2.0)
        self.assertAlmostEqual(e.update(6), 2.0 + (6 - 2.0) * 0.5)

    def test_vwap_resets_each_day(self):
        v = VWAP()
        v.update(bar(0, 10, 10, 10, 10, v=100))
        v.update(bar(1, 20, 20, 20, 20, v=100))
        self.assertAlmostEqual(v.value, 15.0)
        v.update(bar(0, 50, 50, 50, 50, v=100, d=D + timedelta(days=1)))
        self.assertAlmostEqual(v.value, 50.0)

    def test_atr_positive_after_warmup(self):
        a = ATR(3)
        for b in flat_bars(5, 100):
            a.update(b)
        self.assertTrue(a.ready)
        self.assertAlmostEqual(a.value, 0.1, places=6)


class OptionTests(unittest.TestCase):
    def test_occ_roundtrip(self):
        s = occ_symbol("QQQ", date(2025, 10, 8), "CALL", 760)
        self.assertEqual(s, "QQQ251008C00760000")
        self.assertEqual(parse_occ(s), ("QQQ", date(2025, 10, 8), "CALL", 760.0))

    def test_expiry_and_strike(self):
        fri = datetime(2026, 9, 18, 10, 0, tzinfo=NY)
        self.assertEqual(pick_expiry(fri, 0), date(2026, 9, 18))
        self.assertEqual(pick_expiry(fri, 1), date(2026, 9, 21))  # skips the weekend
        self.assertEqual(pick_strike(760.49), 760.0)
        self.assertEqual(pick_strike(760.51), 761.0)

    def test_bs_sanity(self):
        atm = bs_price(760, 760, 1 / 365, 0.22, "CALL")
        self.assertTrue(2.5 < atm < 4.5, atm)  # a QQQ 0DTE ATM call is a few dollars
        self.assertAlmostEqual(bs_price(760, 750, 0, 0.22, "CALL"), 10.0)
        self.assertGreater(bs_price(760, 760, 1 / 365, 0.22, "PUT"), 0)


class StrategyTests(unittest.TestCase):
    def _tape_below_then_cross(self):
        t = Tape()
        for b in flat_bars(60, 100):          # EMA50 settles at 100
            t.update(b)
        t.update(bar(60, 99.9, 99.95, 99.85, 99.9))  # dip ~1 ATR below the line
        return t

    def test_ema50_cross_fires_call_on_reclaim(self):
        t = self._tape_below_then_cross()
        s = evaluate("ema50_cross", t, {"sides": ["CALL"]})
        self.assertIsNone(s.side)
        self.assertGreater(s.charge, 0.5)       # close to the line -> well charged
        t.update(bar(61, 99.9, 100.3, 99.9, 100.3))
        s = evaluate("ema50_cross", t, {"sides": ["CALL"]})
        self.assertEqual(s.side, "CALL")
        self.assertIn("FIRE", s.label)

    def test_vwap_reclaim_fires(self):
        t = Tape()
        for b in flat_bars(60, 100):
            t.update(b)
        t.update(bar(60, 99, 99, 98.5, 98.8))
        t.update(bar(61, 99, 101, 99, 100.9))
        s = evaluate("vwap_reclaim", t, {"sides": ["CALL"]})
        self.assertEqual(s.side, "CALL")


class WorkerTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.journal = Journal(self.tmp.name)
        self.broker = SimBroker(default_iv=0.22)

    def tearDown(self):
        self.tmp.cleanup()

    def _worker(self, **over):
        kw = dict(name="T", ticker="QQQ", strategy="ema50_cross", params={"sides": ["CALL"]},
                  contracts=2, stop_pct=0.20, trail_start_pct=0.10, trail_pct=0.08,
                  daily_loss_cap=100000, daily_profit_goal=100000, max_trades=10)
        kw.update(over)
        return Worker(WorkerConfig(**kw), self.broker, self.journal)

    def _warm(self, w, price=760.0):
        for b in flat_bars(60, price):
            self.broker.mark("QQQ", b.close, b.ts + timedelta(minutes=1))
            w.on_bar(b)
        self.assertEqual(w.status, WATCHING)

    def _enter(self, w):
        b1 = bar(60, 759.0, 759.2, 758.8, 759.0)
        self.broker.mark("QQQ", b1.close, b1.ts + timedelta(minutes=1)); w.on_bar(b1)
        b2 = bar(61, 759.5, 761.2, 759.4, 761.0)
        self.broker.mark("QQQ", b2.close, b2.ts + timedelta(minutes=1)); w.on_bar(b2)
        self.assertEqual(w.status, IN_TRADE)
        self.assertEqual(w.position.side, "CALL")
        self.assertEqual(w.position.qty, 2)
        return b2.ts + timedelta(minutes=1)

    def test_enters_and_stops_out(self):
        w = self._worker()
        self._warm(w)
        ts = self._enter(w)
        entry = w.position.entry_price
        # QQQ drops $1.50 in a minute -> a 0DTE ATM call loses well over 20%
        self.broker.mark("QQQ", 759.5, ts + timedelta(seconds=30))
        w.on_quote(ts + timedelta(seconds=30), self.broker.quote(w.position.symbol), 759.5)
        self.assertIsNone(w.position)
        trades = self.journal.read_trades()
        self.assertEqual(len(trades), 1)
        self.assertEqual(trades[0]["how"], "stopped out")
        self.assertLess(trades[0]["pnl"], 0)
        self.assertLess(trades[0]["ret"], -0.15)
        self.assertEqual(w.day_trades, 1)
        self.assertAlmostEqual(w.day_pnl, trades[0]["pnl"])

    def test_trail_exit_after_run_up(self):
        w = self._worker()
        self._warm(w)
        ts = self._enter(w)
        sym = w.position.symbol
        self.broker.mark("QQQ", 764.0, ts + timedelta(seconds=20))   # rips: trail arms
        w.on_quote(ts + timedelta(seconds=20), self.broker.quote(sym), 764.0)
        self.assertTrue(w.position.trail_armed)
        self.broker.mark("QQQ", 763.2, ts + timedelta(seconds=40))   # gives some back -> trail hit
        w.on_quote(ts + timedelta(seconds=40), self.broker.quote(sym), 763.2)
        self.assertIsNone(w.position)
        t = self.journal.read_trades()[-1]
        self.assertEqual(t["how"], "rode the trail")
        self.assertGreater(t["pnl"], 0)

    def test_profit_brake_turns_worker_off(self):
        w = self._worker(daily_profit_goal=50)
        self._warm(w)
        ts = self._enter(w)
        sym = w.position.symbol
        self.broker.mark("QQQ", 766.0, ts + timedelta(seconds=20))
        w.on_quote(ts + timedelta(seconds=20), self.broker.quote(sym), 766.0)
        self.broker.mark("QQQ", 764.5, ts + timedelta(seconds=40))
        w.on_quote(ts + timedelta(seconds=40), self.broker.quote(sym), 764.5)
        self.assertEqual(w.status, OFF_DUTY)
        self.assertIn("profit brake", w.off_reason)

    def test_no_entry_before_start_or_after_last_entry(self):
        w = self._worker(start="10:00")
        self._warm(w)                      # bars 0..59 = 09:30..10:29, so entry window is open at bar 61
        w2 = self._worker(start="12:00")
        self._warm(w2)
        b1 = bar(60, 759.0, 759.2, 758.8, 759.0); self.broker.mark("QQQ", 759.0, b1.ts); w2.on_bar(b1)
        b2 = bar(61, 759.5, 761.2, 759.4, 761.0); self.broker.mark("QQQ", 761.0, b2.ts); w2.on_bar(b2)
        self.assertIsNone(w2.position)
        self.assertEqual(w2.status, WATCHING)

    def test_new_day_resets_and_force_close_flattens(self):
        w = self._worker(force_close="10:40")
        self._warm(w)
        ts = self._enter(w)                # entered at 10:32
        for i in range(62, 72):            # bars through 10:42 -> closed at bell at 10:40
            b = bar(i, 761, 761.1, 760.9, 761)
            self.broker.mark("QQQ", 761, b.ts + timedelta(minutes=1)); w.on_bar(b)
        self.assertIsNone(w.position)
        self.assertEqual(self.journal.read_trades()[-1]["how"], "closed at bell")
        nb = bar(0, 761, 761.1, 760.9, 761, d=D + timedelta(days=1))
        self.broker.mark("QQQ", 761, nb.ts); w.on_bar(nb)
        self.assertEqual(w.day_trades, 0)
        self.assertEqual(w.day_pnl, 0.0)


class SyntheticDataTests(unittest.TestCase):
    def test_synthetic_day_shape(self):
        bars = synthetic_day(D, 760.0, seed=1)
        self.assertEqual(len(bars), 390)
        self.assertEqual(bars[0].ts.time().hour, 9)
        self.assertTrue(all(b.low <= min(b.open, b.close) <= max(b.open, b.close) <= b.high for b in bars))


if __name__ == "__main__":
    unittest.main()


class GateAndAdoptTests(unittest.TestCase):
    def test_entry_gate_blocks_and_adopt_restores_position(self):
        import tempfile as _tf
        tmp = _tf.TemporaryDirectory(); journal = Journal(tmp.name); broker = SimBroker(default_iv=0.22)
        def mk(name):
            return Worker(WorkerConfig(name=name, ticker="QQQ", strategy="ema50_cross", params={"sides": ["CALL"]}, contracts=1,
                                       daily_loss_cap=100000, daily_profit_goal=100000, max_trades=10), broker, journal)
        a, b = mk("A"), mk("B")
        gate = lambda w: ("A holds QQQ" if (w is b and a.position is not None) else None)
        b.entry_gate = gate
        for w in (a, b):
            for bar_ in flat_bars(60, 760):
                broker.mark("QQQ", bar_.close, bar_.ts + timedelta(minutes=1)); w.on_bar(bar_)
        b1 = bar(60, 759.0, 759.2, 758.8, 759.0); b2 = bar(61, 759.5, 761.2, 759.4, 761.0)
        for w in (a, b):
            broker.mark("QQQ", b1.close, b1.ts + timedelta(minutes=1)); w.on_bar(b1)
        broker.mark("QQQ", b2.close, b2.ts + timedelta(minutes=1)); a.on_bar(b2); b.on_bar(b2)
        self.assertIsNotNone(a.position); self.assertIsNone(b.position)   # B stood down because A holds QQQ
        c = mk("C"); c.day = D
        c.adopt("QQQ260915C00760000", "CALL", 2, 3.10, datetime(2026, 9, 15, 10, 31, tzinfo=NY), 760.0, 3.0)
        self.assertEqual(c.status, IN_TRADE); self.assertEqual(c.day_trades, 1); self.assertEqual(c.position.qty, 2)
        tmp.cleanup()


class RehydrateTests(unittest.TestCase):
    def test_new_day_rehydrate_clears_yesterdays_off_duty(self):
        import tempfile as _tf
        tmp = _tf.TemporaryDirectory(); journal = Journal(tmp.name); broker = SimBroker(default_iv=0.22)
        w = Worker(WorkerConfig(name="R", ticker="QQQ", strategy="ema50_cross", params={"sides": ["CALL"]}, last_entry="10:30"), broker, journal)
        for b in flat_bars(70, 760):                      # 09:30 .. 10:39 -> goes off duty after 10:30
            broker.mark("QQQ", b.close, b.ts + timedelta(minutes=1)); w.on_bar(b)
        self.assertEqual(w.status, OFF_DUTY); self.assertIn("session over", w.off_reason)
        morning = lambda days: datetime.combine(D + timedelta(days=days), datetime.min.time(), tzinfo=NY).replace(hour=9, minute=30)
        w.rehydrate(D + timedelta(days=1), morning(1))     # the 09:30 reload on the next morning
        self.assertEqual(w.status, WATCHING); self.assertEqual(w.off_reason, "")
        self.assertEqual(w.day, D + timedelta(days=1)); self.assertEqual(w.day_trades, 0)
        w.rehydrate(D + timedelta(days=1), morning(1))     # a second reload the same day must not undo a brake
        w.paused = True; w.rehydrate(D + timedelta(days=2), morning(2)); self.assertTrue(w.paused); self.assertNotEqual(w.status, WATCHING)
        tmp.cleanup()


class RestingTargetTests(unittest.TestCase):
    def test_resting_sell_fills_on_touch_and_is_cancelled_on_stop(self):
        import tempfile as _tf
        tmp = _tf.TemporaryDirectory(); journal = Journal(tmp.name); broker = SimBroker(default_iv=0.22)
        def mk():
            return Worker(WorkerConfig(name="S", ticker="QQQ", strategy="ema50_cross", params={"sides": ["CALL"]}, contracts=1,
                                       take_profit_pct=0.05, stop_pct=0.20, trail_start_pct=9.0, resting_target=True,
                                       daily_loss_cap=100000, daily_profit_goal=100000, max_trades=10), broker, journal)
        w = mk()
        for b in flat_bars(60, 760):
            broker.mark("QQQ", b.close, b.ts + timedelta(minutes=1)); w.on_bar(b)
        b1 = bar(60, 759.0, 759.2, 758.8, 759.0); broker.mark("QQQ", 759.0, b1.ts + timedelta(minutes=1)); w.on_bar(b1)
        b2 = bar(61, 759.5, 761.2, 759.4, 761.0); broker.mark("QQQ", 761.0, b2.ts + timedelta(minutes=1)); w.on_bar(b2)
        self.assertIsNotNone(w.position.tp_order_id)                     # resting sell placed at entry
        ts = b2.ts + timedelta(minutes=1)
        broker.mark("QQQ", 761.6, ts + timedelta(seconds=10))            # small move up: the touch fills the resting order
        w.on_quote(ts + timedelta(seconds=10), broker.quote("QQQ260915C00761000"), 761.6)
        self.assertIsNone(w.position)
        t = journal.read_trades()[-1]; self.assertEqual(t["how"], "take profit"); self.assertGreater(t["ret"], 0.045)
        # second trade: the stop must cancel the resting order and sell at market
        w2 = mk()
        for b in flat_bars(60, 760):
            broker.mark("QQQ", b.close, b.ts + timedelta(minutes=1)); w2.on_bar(b)
        broker.mark("QQQ", 759.0, b1.ts + timedelta(minutes=1)); w2.on_bar(b1)
        broker.mark("QQQ", 761.0, b2.ts + timedelta(minutes=1)); w2.on_bar(b2)
        oid = w2.position.tp_order_id
        broker.mark("QQQ", 759.3, ts + timedelta(seconds=20))
        w2.on_quote(ts + timedelta(seconds=20), broker.quote(w2.position.symbol), 759.3)
        self.assertIsNone(w2.position); self.assertEqual(journal.read_trades()[-1]["how"], "stopped out")
        self.assertNotIn(oid, broker._limits)                            # cancelled, not left resting
        tmp.cleanup()


class MomentumTests(unittest.TestCase):
    def _data(self, n=400):
        # synthetic closes: QQQ trends up, TLT trends down, others flat, cash flat
        from tradingcity import momentum as M
        days = [str(date(2024, 1, 1) + timedelta(days=i)) for i in range(n)]
        data = {s: {} for s in M.UNIVERSE + [M.CASH]}
        for i, d in enumerate(days):
            for s in M.UNIVERSE + [M.CASH]:
                base = 100.0
                if s == "QQQ": base = 100 * (1 + 0.001) ** i
                if s == "SPY": base = 100 * (1 + 0.0005) ** i
                if s == "TLT": base = 100 * (1 - 0.0005) ** i
                data[s][d] = base
        return M, data, days

    def test_decide_picks_trending_and_parks_losers_in_cash(self):
        M, data, days = self._data()
        d = M.decide(data, days, len(days) - 1)
        self.assertEqual(d["ranked"][:2], ["QQQ", "SPY"])
        self.assertAlmostEqual(d["weights"]["QQQ"], 0.5); self.assertAlmostEqual(d["weights"]["SPY"], 0.5)
        for s in M.UNIVERSE: data[s] = {k: 100.0 for k in days}   # nothing beats cash -> all cash
        d = M.decide(data, days, len(days) - 1)
        self.assertAlmostEqual(d["weights"].get(M.CASH, 0), 1.0)

    def test_backtest_runs_and_grows_on_a_trend(self):
        M, data, days = self._data(700)
        r = M.backtest(data, capital=5000)
        self.assertGreater(r["final"], 5000); self.assertGreater(r["rebalances"], 5); self.assertIn("QQQ", r["last_holdings"])


class StrongSignalSizingTests(unittest.TestCase):
    def test_two_contracts_only_when_two_triggers_agree(self):
        import tempfile as _tf
        from tradingcity.strategy import Signal
        tmp = _tf.TemporaryDirectory(); journal = Journal(tmp.name); broker = SimBroker(default_iv=0.22)
        w = Worker(WorkerConfig(name="Z", ticker="QQQ", strategy="og", params={"sides": ["CALL", "PUT"]}, contracts=1, contracts_strong=2,
                                daily_loss_cap=100000, daily_profit_goal=100000, max_trades=10), broker, journal)
        for b in flat_bars(60, 760):
            broker.mark("QQQ", b.close, b.ts + timedelta(minutes=1)); w.on_bar(b)
        ts = flat_bars(1, 760)[0].ts + timedelta(minutes=61)
        broker.mark("QQQ", 760, ts)
        w.signal = Signal("CALL", 1.0, "OG VWAP ▲ CALL · FIRE", 0.0, 760.0, 1); w._enter(ts, "CALL", 760.0)
        self.assertEqual(w.position.qty, 1); w._exit(ts, 760.0, "closed by hand")
        w.signal = Signal("CALL", 1.0, "OG VWAP+EMA50 ▲ CALL · FIRE", 0.0, 760.0, 2); w._enter(ts, "CALL", 760.0)
        self.assertEqual(w.position.qty, 2)
        tmp.cleanup()


class HisFeedTests(unittest.TestCase):
    def test_parser_handles_expiry_tag_unnumbered_bot_and_noise(self):
        from tradingcity.hisfeed import parse
        import os
        txt = open(os.path.join(os.path.dirname(__file__), "fixtures", "his_feed_sample.txt"), encoding="utf-8").read()
        tr = parse(txt, 2026)
        self.assertEqual(len(tr), 5)
        self.assertEqual(tr[0]["trader"], "QQQ Trader"); self.assertEqual(tr[0]["exp"], "10/19"); self.assertEqual(tr[0]["day"], "2026-10-16"); self.assertEqual(tr[0]["pnl"], 646.0)
        self.assertEqual(tr[-1]["pnl"], -884.0); self.assertEqual(tr[-1]["held_sec"], 575)


class BarStreamTests(unittest.TestCase):
    def test_trades_build_minute_bars_and_flush_on_boundary(self):
        from tradingcity.stream import BarStream
        s = BarStream("k", "s", ["QQQ"], log=lambda *_: None)
        t0 = datetime(2026, 10, 21, 9, 31, 5, tzinfo=NY)
        s._on_trade("QQQ", 100.0, 10, t0)
        s._on_trade("QQQ", 101.0, 5, t0 + timedelta(seconds=20))
        s._on_trade("QQQ", 99.5, 5, t0 + timedelta(seconds=40))
        self.assertTrue(s.bars.empty())                       # minute not over yet
        s._on_trade("QQQ", 100.2, 1, t0 + timedelta(seconds=56))  # 09:32:01 -> flushes 09:31
        sym, b = s.bars.get_nowait()
        self.assertEqual((sym, b.ts.minute, b.open, b.high, b.low, b.close, b.volume), ("QQQ", 31, 100.0, 101.0, 99.5, 99.5, 20))
        s.close_minute(datetime(2026, 10, 21, 9, 33, 0, tzinfo=NY))   # quiet minute: boundary call flushes 09:32
        sym, b = s.bars.get_nowait(); self.assertEqual((b.ts.minute, b.close, b.volume), (32, 100.2, 1))
        self.assertTrue(s.bars.empty()); self.assertEqual(s.last_price["QQQ"], 100.2)


class TelegramSignalTests(unittest.TestCase):
    def test_parser_reads_english_and_arabic_calls(self):
        from tradingcity.signals_tg import parse
        s = parse("XAUUSD SELL NOW 4118\nSl4125(70pip) \nTP 4107\nTp 4095")
        self.assertEqual((s.kind, s.side, s.entry, s.sl, s.tps), ("entry", "SELL", 4118.0, 4125.0, [4107.0, 4095.0]))
        s = parse("XAUUSD BUY NOW 4131\nSl 4123,(80pip) \nTp 4141\nTp 4150"); self.assertEqual((s.side, s.sl, s.tps[0]), ("BUY", 4123.0, 4141.0))
        s = parse("XAUUSD SELL NOW 4139/40\nSl 4148\nTp 4125"); self.assertEqual(s.entry, 4139.0)
        self.assertEqual(parse("نزلي ستوبك علي 4126(25pip) \nوصالحه للدخول الان").sl, 4126.0)
        self.assertEqual(parse("TP DONE RUNNG 105pip🔥🔥🔥\nتعبنا والله 😂\nRr4.8").kind, "close")
        self.assertEqual(parse("الي مستمر معي يحط قلب ❤️").kind, "noise")

    def test_book_scores_calls_and_notifies(self):
        import tempfile as _tf
        from tradingcity.goldbot import Book
        from tradingcity.signals_tg import parse
        sent = []; b = Book(__import__("pathlib").Path(_tf.mkdtemp()), notify=sent.append)
        b.on_signal(parse("XAUUSD SELL NOW 4118\nSl 4125\nTP 4107", 1, None), 4119.0)
        b.on_signal(parse("نزلي ستوبك علي 4126", 2, None), 4116.0); self.assertEqual(b.state["open"]["sl"], 4126.0)
        b.on_tick(4106.9); self.assertIsNone(b.state["open"]); self.assertEqual(b.state["pnl"], 12.0)
        b.on_signal(parse("XAUUSD BUY NOW 4131\nSl 4123\nTp 4141", 3, None), 4131.5); b.on_tick(4122.0)
        self.assertEqual((b.state["wins"], b.state["losses"]), (1, 1)); self.assertEqual(len(sent), 5)


class TelegramAnyInstrumentTests(unittest.TestCase):
    def test_parser_names_the_instrument_and_defaults_to_gold(self):
        from tradingcity.signals_tg import parse
        s = parse("BTCUSD BUY NOW 80590 Sl 80240")                                   # the 10-25 call that was booked as gold
        self.assertEqual((s.kind, s.symbol, s.side, s.entry, s.sl), ("entry", "BTCUSD", "BUY", 80590.0, 80240.0))
        s = parse("EURUSD SELL NOW 1.0850\nSl 1.0900\nTp 1.0800"); self.assertEqual((s.symbol, s.entry, s.sl, s.tps), ("EURUSD", 1.085, 1.09, [1.08]))
        self.assertEqual(parse("US30 BUY NOW 46500 SL 46300 TP 46800").symbol, "US30")
        self.assertEqual(parse("SELL NOW 4010 SL 4018 TP 4000").symbol, None)        # unnamed: the book treats it as gold
        self.assertEqual(parse("XAUUSD BUY NOW 4131\nSl 4123\nTp 4141").symbol, "XAUUSD")
        self.assertEqual(parse("LTCUSD BUY NOW 95.5 SL 90").symbol, "?LTCUSD")        # named but unknown: refused by the book
        self.assertEqual(parse("TP 1 done").kind, "close")                            # a bare "1" is never a price

    def test_book_runs_gold_and_btc_side_by_side(self):
        import tempfile as _tf
        from tradingcity.goldbot import Book
        from tradingcity.signals_tg import parse
        sent = []; b = Book(__import__("pathlib").Path(_tf.mkdtemp()), notify=sent.append)
        px = {"XAUUSD": 4119.0, "BTCUSD": 80600.0}
        b.on_signal(parse("XAUUSD SELL NOW 4118\nSl 4125\nTP 4107", 1, None), px)
        b.on_signal(parse("BTCUSD BUY NOW 80590 Sl 80240", 2, None), px)
        self.assertEqual(sorted(b.symbols()), ["BTCUSD", "XAUUSD"]); self.assertEqual(b.state["calls"], 2)
        b.state["secure"] = None                                                      # house rules off for this test
        self.assertEqual(b.pos("BTCUSD")["units"], 0.1); self.assertEqual(b.state["open"]["symbol"], "BTCUSD")   # latest, for the dashboard
        b.on_signal(parse("move sl to 80400", 3, None), px); self.assertEqual(b.pos("BTCUSD")["sl"], 80400.0)   # unnamed update -> latest call
        self.assertEqual(b.pos("XAUUSD")["sl"], 4125.0)
        b.on_signal(parse("نزلي ستوبك علي 4126", 4, None, reply_to=1), px); self.assertEqual(b.pos("XAUUSD")["sl"], 4126.0)   # a reply -> that call
        b.on_tick({"XAUUSD": 4119.0, "BTCUSD": 80350.0})                               # BTC stop hit, gold still running
        self.assertEqual(b.symbols(), ["XAUUSD"]); self.assertEqual(b.state["pnl"], round((80400 - 80600) * 0.1, 2))
        b.on_signal(parse("TP DONE", 5, None, reply_to=2), px)                       # a reply to the closed BTC call: gold is left alone
        self.assertEqual(b.symbols(), ["XAUUSD"])
        b.on_tick({"XAUUSD": 4106.9})                                                 # gold target
        self.assertEqual(b.state["positions"], {}); self.assertEqual(b.state["pnl"], round(12.0 + (80400 - 80600) * 0.1, 2))
        rows = b.ledger(); self.assertEqual([r["symbol"] for r in rows], ["BTCUSD", "XAUUSD"]); self.assertEqual(rows[0]["pips"], -200.0)
        self.assertEqual((b.state["wins"], b.state["losses"]), (1, 1)); self.assertTrue(any("BTCUSD" in m and "stop hit" in m for m in sent))
        self.assertEqual(b.command("size btcusd 0.5", px)[:19], "size set to 0.5 BTC"); self.assertEqual(b.size("BTCUSD"), 0.5)

    def test_book_refuses_bad_calls_and_leaves_open_ones_alone(self):
        import tempfile as _tf
        from tradingcity.goldbot import Book
        from tradingcity.signals_tg import Signal, parse
        sent = []; b = Book(__import__("pathlib").Path(_tf.mkdtemp()), notify=sent.append)
        b.on_signal(parse("XAUUSD SELL NOW 4118\nSl 4125\nTP 4107", 1, None), 4119.0)
        far = Signal("entry", "BUY", 80590.0, 80240.0, [], "BUY NOW 80590 Sl 80240", 2, None)       # unnamed, so gold, but nowhere near gold
        b.on_signal(far, 3996.15)
        self.assertEqual(b.symbols(), ["XAUUSD"]); self.assertEqual(b.pos("XAUUSD")["msg_id"], 1)
        self.assertEqual((b.state["calls"], b.state["pnl"]), (1, 0.0)); self.assertIn("nowhere near XAUUSD", sent[-1])
        b.on_signal(parse("LTCUSD BUY NOW 95.5 SL 90", 3, None), 95.5); self.assertIn("not in instruments.py", sent[-1])
        b.on_tick(4107.0)
        wrong = parse("XAUUSD BUY NOW 4100\nSl 4110\nTp 4120", 4, None)
        b.on_signal(wrong, 4100.5); self.assertEqual(b.state["positions"], {}); self.assertIn("profit side", sent[-1])
        self.assertEqual(b.state["calls"], 1)

    def test_totals_come_from_the_ledger_and_old_state_migrates(self):
        import json, tempfile as _tf
        from pathlib import Path
        from tradingcity.goldbot import Book
        d = Path(_tf.mkdtemp())
        rows = [{"side": "SELL", "posted": 4030.0, "fill": 4026.72, "exit": 4010.0, "how": "target 1 hit", "pnl": 167.2, "pips": 167.2, "oz": 10.0, "closed": "2026-10-23T14:10:54+00:00"},
                {"side": "BUY", "posted": 4009.0, "fill": 4008.39, "exit": 4002.0, "how": "stop hit", "pnl": -63.9, "pips": -63.9, "oz": 10.0, "closed": "2026-10-26T08:51:37+00:00"}]
        (d / "ledger.jsonl").write_text("".join(json.dumps(r) + "\n" for r in rows))
        old_open = {"side": "BUY", "posted": 4015.0, "fill": 4014.2, "sl": 4008.0, "sl_posted": 4008.0, "tps": [4025.0], "opened": "2026-10-26T09:00:00+00:00", "msg_id": 77, "high": 4014.2, "low": 4014.2, "moves": [], "oz": 10.0, "deal_id": "DIAAAA1"}
        (d / "state.json").write_text(json.dumps({"open": old_open, "calls": 5, "pnl": 762824.95, "wins": 5, "losses": 0, "started": "2026-10-23", "log": [], "oz": 10.0, "mirror": True}))
        b = Book(d)
        self.assertEqual((b.state["calls"], b.state["pnl"], b.state["wins"], b.state["losses"]), (3, 103.3, 1, 1))
        p = b.pos("XAUUSD"); self.assertEqual((p["units"], p["deal_id"], p["pip"]), (10.0, "DIAAAA1", 0.1)); self.assertIs(b.state["open"], p)
        self.assertEqual(b.size("XAUUSD"), 10.0); self.assertIn("recomputed", b.state["log"][-1])
        b.on_tick(4025.5); self.assertEqual(b.state["positions"], {}); self.assertEqual(b.state["pnl"], 211.3)   # the restored call still closes on its target


class TelegramShorthandTests(unittest.TestCase):
    def test_shorthand_levels_arabic_digits_and_sideless_entry(self):
        import tempfile as _tf
        from tradingcity.goldbot import Book
        from tradingcity.signals_tg import parse
        s = parse("الي خرج يدخل الان 17 ب ستوب 21")                      # 2026-10-26: re-entry after a stop, no BUY/SELL word
        self.assertEqual((s.kind, s.side, s.entry, s.sl), ("entry", None, 17.0, 21.0))
        self.assertEqual(parse("طيب الي ما خرج يكمل واستوب 21(٦٠نقطه) مستمرين 🔥").sl, 21.0)   # Arabic digits read fine
        self.assertEqual(parse("ستوب ٤٠٢١").sl, 4021.0)
        self.assertEqual(Book.expand(17.0, 4016.1), 4017.0); self.assertEqual(Book.expand(21.0, 4016.1), 4021.0)
        self.assertEqual(Book.expand(98.0, 4003.0), 3998.0)                 # just below a hundred: the nearest candidate wins
        self.assertEqual(Book.expand(590.0, 80447.0), 80590.0); self.assertEqual(Book.expand(4017.0, 4016.1), 4017.0)
        self.assertEqual(Book.expand(1.085, 1.0862), 1.085)                  # FX is never shorthand
        sent = []; b = Book(__import__("pathlib").Path(_tf.mkdtemp()), notify=sent.append)
        b.on_signal(s, 4016.1)
        o = b.pos("XAUUSD"); self.assertEqual((o["side"], o["posted"], o["sl"]), ("SELL", 4017.0, 4021.0))
        b.on_signal(parse("نزلي ستوبك علي 19", 2, None), 4014.0); self.assertEqual(o["sl"], 4019.0)   # shorthand stop move
        b.on_signal(parse("حط TP 05", 3, None), 4014.0); self.assertEqual(o["tps"], [4005.0])
        self.assertEqual(parse("يدخل الان 4010", 4, None).kind, "noise")      # no side and no stop: not a call
        from tradingcity.signals_tg import Signal
        b.on_signal(Signal("entry", None, 4010.0, None, [], "enter 4010", 4, None), 4010.2)   # the book refuses it too, the open call stays
        self.assertIn("neither BUY nor SELL", sent[-1]); self.assertIs(b.pos("XAUUSD"), o)
        self.assertTrue(b.command("call XAUUSD BUY NOW 4012 SL 4005 TP 4020", 4012.3).startswith("📞 call taken: XAUUSD"))
        self.assertEqual(b.pos("XAUUSD")["side"], "BUY"); self.assertEqual(b.ledger()[-1]["how"], "new call posted")


class TelegramSecureAndPipCountTests(unittest.TestCase):
    def test_pip_counts_are_not_levels_and_secure_moves_the_stop(self):
        import tempfile as _tf
        from tradingcity.goldbot import Book
        from tradingcity.signals_tg import parse
        s = parse("تامين لعقد 17\nSl 20pip 4015")                                  # 10/26 15:48: was read as stop 20
        self.assertEqual((s.kind, s.sl), ("move_sl", 4015.0))
        s = parse("الي داخل من ال17 علي ربح 70pip\nالي مكمل بعقد 15علي ربح 50نقطه \nنامن الصفقات علي 4017 ونستمر 🔥🔥")   # 10/26 15:15
        self.assertEqual((s.kind, s.sl), ("move_sl", 4017.0))
        self.assertEqual(parse("محدش يخرج قبل الهدف 👌").kind, "noise")
        self.assertEqual(parse("شباب اعملو حساب الاسبرد بعد كدا").kind, "noise")
        s = parse("تامين علي الدخول"); self.assertEqual((s.kind, s.sl, s.to_entry), ("move_sl", None, True))
        self.assertEqual(parse("XAUUSD SELL NOW 4118\nSl 4125 (70pip)\nTP 4107").sl, 4125.0)   # the old format still parses
        self.assertEqual(parse("Sl (70pip) 4125").sl, 4125.0)
        b = Book(__import__("pathlib").Path(_tf.mkdtemp()))
        b.on_signal(parse("الي خرج يدخل الان 17 ب ستوب 21", 1, None), 4016.1)
        o = b.pos("XAUUSD")
        b.on_signal(parse("نامن الصفقات علي 4017 ونستمر", 2, None), 4010.0); self.assertEqual(o["sl"], 4017.0)
        b.on_signal(parse("تامين لعقد 17\nSl 20pip 4015", 3, None), 4009.0); self.assertEqual(o["sl"], 4015.0)
        b.on_signal(parse("تامين علي الدخول", 4, None), 4009.0); self.assertEqual(o["sl"], 4015.0)   # "secure" never loosens: 4015 stays
        self.assertEqual(len(o["moves"]), 2)


class TelegramStopTypoTests(unittest.TestCase):
    def test_wrong_side_stop_typo_is_read_like_the_members_do(self):
        import tempfile as _tf
        from tradingcity.goldbot import Book
        from tradingcity.signals_tg import parse
        sent = []; b = Book(__import__("pathlib").Path(_tf.mkdtemp()), notify=sent.append)
        s = parse("XAUUSD BUY NOW 4000\nSl4093\nTp 4020", 1, None)                 # 10/27: 4093 is a typo for 3993
        b.on_signal(s, 4000.4)
        o = b.pos("XAUUSD"); self.assertEqual((o["side"], o["sl"], o["tps"]), ("BUY", 3993.0, [4020.0]))
        self.assertTrue(any("taking it as 3993" in m for m in sent))
        b.on_tick(4020.0); self.assertEqual(b.state["positions"], {})
        wrong = parse("XAUUSD BUY NOW 4100\nSl 4110\nTp 4120", 2, None)             # 4110 -> 4010 is 90 away: not a typo, refused
        b.on_signal(wrong, 4100.5); self.assertEqual(b.state["positions"], {}); self.assertIn("profit side", sent[-1])
        s = parse("نشتري الان 4000", 3, None); self.assertEqual((s.kind, s.side, s.entry), ("entry", "BUY", 4000.0))   # "we buy now"
        self.assertEqual(parse("نبيع الان 4010 ستوب 4017").side, "SELL")
        self.assertEqual(parse("XAUUSD SELL NOW 4118\nSl4125(70pip)\nTP 4107").side, "SELL")


class TelegramHandFixTests(unittest.TestCase):
    def test_copy_then_call_and_hand_fixes_of_stop_and_target(self):
        import tempfile as _tf
        from tradingcity.goldbot import Book
        from tradingcity.signals_tg import parse
        b = Book(__import__("pathlib").Path(_tf.mkdtemp()))
        self.assertEqual(b.command("copy", 4000.0), "no call seen yet")
        b.on_signal(parse("XAUUSD BUY NOW 4100\nSl 4110\nTp 4120", 1, "2026-10-27T07:08:00+00:00"), 4100.5)   # refused: stop 90 off
        self.assertEqual(b.state["positions"], {})
        txt = b.command("copy", 4100.5); self.assertTrue(txt.endswith("call XAUUSD BUY NOW 4100 Sl 4110 Tp 4120"))
        self.assertTrue(b.command("call XAUUSD BUY NOW 4100 Sl 4093 Tp 4120", 4100.5).startswith("📞 call taken"))
        o = b.pos("XAUUSD"); self.assertEqual(o["sl"], 4093.0)
        self.assertIn("not changed", b.command("sl 4105", 4100.5)); self.assertEqual(o["sl"], 4093.0)       # profit side: refused
        self.assertIn("4093.0 → 4095", b.command("sl 95", 4100.5)); self.assertEqual(o["sl"], 4095.0)      # shorthand works here too
        self.assertIn("→ 4130", b.command("tp 4130", 4100.5)); self.assertEqual(o["tps"], [4130.0, 4120.0])
        self.assertIn("not changed", b.command("tp 4090", 4100.5))
        self.assertTrue(o["moves"][-1]["hand"])


class TelegramRestatedCallTests(unittest.TestCase):
    def test_secure_phrases_and_a_restated_call_do_not_churn(self):
        import tempfile as _tf
        from datetime import datetime, timezone, timedelta
        from tradingcity.goldbot import Book
        from tradingcity.signals_tg import parse
        s = parse("+RUUNG 120pip\nامن دخولك علي 4059 🔥🔥🔥🔥🔥"); self.assertEqual((s.kind, s.sl), ("move_sl", 4059.0))   # 10/28
        s = parse("تامين بعد 150نقطه ربح"); self.assertEqual((s.kind, s.sl, s.to_entry), ("move_sl", None, True))
        self.assertEqual(parse("+RUUNG 120pip\nامن دخولك 🔥").kind, "move_sl")                                    # before the edit
        self.assertEqual(parse("كم شخص جاهز ل خبر الفايده؟ ❤️🔥").kind, "noise")
        s = parse("نبيع الان من 4053"); self.assertEqual((s.kind, s.side, s.entry, s.sl), ("entry", "SELL", 4053.0, None))
        sent = []; b = Book(__import__("pathlib").Path(_tf.mkdtemp()), notify=sent.append)
        now = datetime.now(timezone.utc)
        b.on_signal(parse("XAUUSD SELL NOW 4058/57\nSl 4066(80pip) \nTp 4030", 1, (now - timedelta(minutes=10)).isoformat()), 4056.2)
        first = b.pos("XAUUSD")
        b.on_signal(parse("امن دخولك علي 4059", 2, None), 4046.0); self.assertEqual(first["sl"], 4059.0)
        first["low"] = 4041.0                                                                                      # the call has been 152 pips ahead
        b.on_signal(parse("تامين بعد 150نقطه ربح", 3, None), 4043.0); self.assertEqual(first["sl"], 4056.2)      # to our own entry (the fill), not the posted level
        b.on_signal(parse("نبيع الان من 4053", 4, (now - timedelta(minutes=5)).isoformat()), 4052.1)             # a new level while the first is in profit: added
        self.assertEqual(b.ledger(), []); second = b.pos("XAUUSD"); self.assertIsNot(second, first); self.assertIsNone(second["sl"])
        self.assertEqual(len(b.open_for("XAUUSD")), 2); self.assertEqual(first["sl"], 4056.2)                 # the first keeps running with its own stop
        b.on_signal(parse("XAUUSD SELL NOW 4053\nSl 4060(70pip) \nTp4043\nTp 4030", 5, now.isoformat()), 4056.6)   # the same call, spelled out
        self.assertIs(b.pos("XAUUSD"), second); self.assertEqual((second["sl"], second["tps"]), (4060.0, [4043.0, 4030.0]))
        self.assertEqual(len(b.open_for("XAUUSD")), 2); self.assertEqual(b.ledger(), []); self.assertIn("same call again", sent[-1])
        self.assertIsNotNone(b.last_record(5)); self.assertEqual(b.last_record(5)["kind"], "entry")


class HouseRuleTests(unittest.TestCase):
    def test_stop_goes_to_entry_at_100_and_keeps_half_from_150(self):
        import tempfile as _tf
        from tradingcity.goldbot import Book
        from tradingcity.signals_tg import parse
        sent = []; b = Book(__import__("pathlib").Path(_tf.mkdtemp()), notify=sent.append)
        b.on_signal(parse("XAUUSD SELL NOW 4058/57\nSl 4066(80pip) \nTp 4030", 1, None), 4056.2)     # 10/28's call
        o = b.pos("XAUUSD")
        b.on_tick(4047.0); self.assertEqual(o["sl"], 4066.0)                                            # +92: nothing yet
        b.on_tick(4046.0); self.assertEqual(o["sl"], 4056.2); self.assertIn("stop to entry", sent[-1])  # +102: break-even
        b.on_tick(4043.2); self.assertEqual(o["sl"], 4056.2)                                            # +130: still break-even
        b.on_tick(4041.0); self.assertEqual(o["sl"], 4048.7); self.assertIn("keeping 75", sent[-1])     # +152: keep half of 150
        b.on_tick(4035.5); self.assertEqual(o["sl"], 4046.2)                                            # +207: keep 100
        b.on_tick(4046.5); self.assertEqual(b.state["positions"], {}); self.assertEqual(b.ledger()[-1]["pips"], 100.0)   # closed at the locked stop
        self.assertTrue(any(m.get("auto") for m in b.ledger()[-1]["moves"]))
        b.on_signal(parse("XAUUSD BUY NOW 4000\nSl 3993\nTp 4040", 2, None), 4000.0); o = b.pos("XAUUSD")
        b.on_signal(parse("نزلي ستوبك علي 4005", 3, None), 4012.0); b.on_tick(4012.0); self.assertEqual(o["sl"], 4005.0)   # a tighter channel stop is never loosened
        self.assertEqual(b.command("secure off", 4012.0), "🔒 secure off: only the channel moves stops now")
        b.on_tick(4020.0); self.assertEqual(o["sl"], 4005.0)
        self.assertIn("+80 pips", b.command("secure 80 120", 4012.0)); self.assertEqual(b.state["secure"], {"be": 80, "lock": 120})

    def test_second_same_side_call_runs_beside_the_first_which_keeps_its_stop(self):
        import tempfile as _tf
        from tradingcity.goldbot import Book
        from tradingcity.signals_tg import parse
        sent = []; b = Book(__import__("pathlib").Path(_tf.mkdtemp()), notify=sent.append); b.state["secure"] = None
        b.on_signal(parse("XAUUSD SELL NOW 4128\nSl 4137\nTp4115", 1, "2026-11-01T13:53:00+00:00"), 4128.43)
        first = b.pos("XAUUSD")
        b.on_signal(parse("XAUUSD SELL NOW 4125\nSl 4134\nTp 4110", 2, "2026-11-01T14:23:00+00:00"), 4125.54)   # first is +29 pips: a second call beside it
        second = b.pos("XAUUSD"); self.assertEqual(len(b.open_for("XAUUSD")), 2); self.assertIsNot(second, first)
        self.assertEqual((first["sl"], first["tps"]), (4137.0, [4115.0])); self.assertEqual(b.ledger(), [])       # 11/05: its stop used to jump to the entry and close it flat
        self.assertEqual(b.state["open"]["posted"], 4125.0)
        b.on_tick(4129.0); self.assertEqual(len(b.open_for("XAUUSD")), 2)                                        # back through the first entry: both still run
        b.on_signal(parse("XAUUSD SELL NOW 4131\nSl 4140\nTp 4118", 3, "2026-11-01T14:40:00+00:00"), 4131.2)   # the first two are losing: still kept, a third beside them
        self.assertEqual(len(b.open_for("XAUUSD")), 3); self.assertEqual(b.ledger(), [])
        b.on_signal(parse("XAUUSD SELL NOW 4133\nSl 4142\nTp 4120", 4, "2026-11-01T14:50:00+00:00"), 4133.0)   # a fourth: the oldest makes room
        self.assertEqual(len(b.open_for("XAUUSD")), 3); self.assertEqual(b.ledger()[-1]["how"], "new call posted"); self.assertNotIn(first["id"], b.state["positions"])
        b.on_signal(parse("XAUUSD BUY NOW 4133\nSl 4125\nTp 4150", 5, "2026-11-01T15:00:00+00:00"), 4133.0)    # opposite side: replaces them all
        self.assertEqual([p["side"] for p in b.open_for("XAUUSD")], ["BUY"])
        self.assertEqual(b.command("close", 4134.0).split("\n")[0][:16], "XAUUSD BUY @ 413"); self.assertEqual(b.state["positions"], {})


class TelegramFollowUpTargetTests(unittest.TestCase):
    def test_stop_and_target_in_one_message_and_no_loosening(self):
        import tempfile as _tf
        from tradingcity.goldbot import Book
        from tradingcity.signals_tg import parse
        s = parse("شباب امن دخولك علي 3900\nهدفك 3930\nالي مستمر معي يا هدف يا تامين يحط قلب ❤️‍🔥")   # 10/30 message 7688
        self.assertEqual((s.kind, s.sl, s.tps), ("move_sl", 3900.0, [3930.0]))
        self.assertEqual((parse("هدفك 3930").kind, parse("هدفك 3930").tps), ("set_tp", [3930.0]))
        self.assertEqual(parse("الهدف 3930 والستوب 3895").sl, 3895.0); self.assertEqual(parse("الهدف 3930 والستوب 3895").tps, [3930.0])
        s = parse("RUUNG 170pip\nحط تامين 🔥🔥"); self.assertEqual((s.kind, s.to_entry, s.tps), ("move_sl", True, []))
        self.assertEqual(parse("TP DONE RUNNG 105pip").kind, "close"); self.assertEqual(parse("حط TP 4125").tps, [4125.0])
        self.assertEqual(parse("XAUUSD BUY NOW 3900/3901\nSl 3891(90pip) \nTp متابع معكم").tps, [])
        sent = []; b = Book(__import__("pathlib").Path(_tf.mkdtemp()), notify=sent.append); b.state["split"] = 0   # staged exit tested elsewhere
        b.on_signal(parse("XAUUSD BUY NOW 3900/3901\nSl 3891(90pip) \nTp متابع معكم", 1, None), 3901.83)
        o = b.pos("XAUUSD")
        b.on_tick(3917.0); self.assertEqual(o["sl"], 3909.33)                                            # house rule: +152, keep 75
        b.on_signal(parse("RUUNG 170pip\nحط تامين 🔥🔥", 2, None), 3917.0)                             # channel: secure at entry (3900)
        self.assertEqual(o["sl"], 3909.33); self.assertIn("already tighter", sent[-1])                   # ours is tighter: kept
        b.on_signal(parse("شباب امن دخولك علي 3900\nهدفك 3930", 3, None), 3914.0)
        self.assertEqual((o["sl"], o["tps"]), (3909.33, [3930.0])); self.assertIn("Target 3930", sent[-1])   # the target was taken, the stop kept
        b.on_signal(parse("هدفك 3925", 4, None), 3914.0); self.assertEqual(o["tps"], [3925.0, 3930.0])   # a moved target goes first
        b.on_signal(parse("نزلي ستوبك علي 3905", 5, None), 3916.0); self.assertEqual(o["sl"], 3909.33)  # explicit but below the house floor: kept
        self.assertIn("house rule already locked", sent[-1])
        b.on_signal(parse("نزلي ستوبك علي 3912", 5, None), 3916.0); self.assertEqual(o["sl"], 3912.0)   # a tighter channel stop is applied
        moves_before = len(o["moves"])
        b.on_signal(parse("نزلي ستوبك علي 3912", 6, None), 3916.0); self.assertEqual(len(o["moves"]), moves_before)   # same level: no-op
        b.on_signal(parse("نزلي ستوبك علي 3910", 7, None), 3916.0); self.assertEqual(o["sl"], 3910.0)   # explicit widening above the floor: allowed
        s2 = parse("RUUNG 130pip\nحط تامين", 2, None); self.assertFalse(b.is_new_version(s2))          # an edited "secure" is not a new ask
        self.assertTrue(b.is_new_version(parse("حط تامين علي 3910", 2, None)))
        b.on_tick(3925.2); self.assertEqual(b.state["positions"], {}); self.assertEqual(b.ledger()[-1]["how"], "target 1 hit")


class TelegramSplitCallTests(unittest.TestCase):
    def test_a_call_spread_over_three_messages_and_todays_phrases(self):
        import tempfile as _tf
        from tradingcity.goldbot import Book
        from tradingcity.signals_tg import parse
        s = parse("اشتري ذهب الان"); self.assertEqual((s.kind, s.side, s.symbol, s.entry), ("entry", "BUY", "XAUUSD", None))   # 11/04 12:15
        s = parse("AT 4035\n\nTP 4044\nTP4050"); self.assertEqual((s.kind, s.side, s.entry, s.tps), ("entry", None, 4035.0, [4044.0, 4050.0]))
        s = parse("اشتري ذهب الان من 39\nاستوبك 31"); self.assertEqual((s.kind, s.side, s.entry, s.sl), ("entry", "BUY", 39.0, 31.0))
        self.assertEqual((parse("استوبك ع 39").kind, parse("استوبك ع 39").sl), ("move_sl", 39.0))
        s = parse("اشتري ظهب الان 60"); self.assertEqual((s.kind, s.side, s.symbol, s.entry), ("entry", "BUY", "XAUUSD", 60.0))   # 11/06: gold misspelled
        self.assertEqual(parse("بيع دهب الان").side, "SELL"); self.assertEqual(parse("هدفك مفتوح").kind, "noise"); self.assertEqual(parse("اشتري").kind, "noise")
        b0 = Book(__import__("pathlib").Path(_tf.mkdtemp())); b0.on_signal(parse("اشتري ظهب الان 60", 1, None), 4061.2)
        self.assertEqual((b0.pos("XAUUSD")["side"], b0.pos("XAUUSD")["posted"]), ("BUY", 4060.0))                               # "60" read next to the price
        self.assertEqual(parse("خرجنا✔️").kind, "close"); self.assertEqual(parse("خرجت على الهدف الاول عشان راس المال 🫡").kind, "close")
        self.assertEqual(parse("ننتظر دخول جديد").kind, "noise"); self.assertEqual(parse("هل نشتري الان؟").kind, "noise")
        self.assertEqual(parse("لوت خفيف").kind, "noise"); self.assertEqual(parse("70 PIP RUNNING 🔥🔥🔥").kind, "noise")
        self.assertEqual(parse("امن دخولك واستمر").to_entry, True)
        sent = []; b = Book(__import__("pathlib").Path(_tf.mkdtemp()), notify=sent.append); b.state["split"] = 0   # staged exit tested elsewhere
        b.on_signal(parse("اشتري ذهب الان", 1, None), 4033.9)
        o = b.pos("XAUUSD"); self.assertEqual((o["side"], o["posted"], o["fill"], o["sl"], o.get("market")), ("BUY", 4033.9, 4033.9, None, True))
        self.assertIn("at market", sent[-1])
        b.on_signal(parse("Sl 4026", 2, None), 4034.5); self.assertEqual(o["sl"], 4026.0)
        b.on_signal(parse("AT 4035\n\nTP 4044\nTP4050", 3, None), 4036.0)                     # the same call, now with its level and targets
        self.assertIs(b.pos("XAUUSD"), o); self.assertEqual((o["posted"], o["tps"], o.get("market")), (4035.0, [4044.0, 4050.0], None))
        self.assertIn("level 4035", sent[-1])
        b.on_tick(4044.1); self.assertEqual(b.state["positions"], {}); self.assertEqual(b.ledger()[-1]["how"], "target 1 hit")
        b.on_signal(parse("اشتري ذهب الان من 39\nاستوبك 31", 4, None), 4040.4)
        o = b.pos("XAUUSD"); self.assertEqual((o["posted"], o["sl"]), (4039.0, 4031.0))
        b.on_signal(parse("TP 4050\nTP 4062", 5, None), 4041.0); self.assertEqual(o["tps"], [4050.0, 4062.0])
        b.on_signal(parse("استوبك ع 39", 6, None), 4042.0); self.assertEqual(o["sl"], 4039.0)
        b.on_signal(parse("خرجنا✔️", 7, None), 4041.5); self.assertEqual(b.state["positions"], {}); self.assertEqual(b.ledger()[-1]["how"], "channel said close / TP done")
        self.assertTrue(b.command("call xauusd buy", 4040.0).startswith("📞 call taken")); self.assertTrue(b.pos("XAUUSD").get("market"))


class StagedExitTests(unittest.TestCase):
    def test_half_out_at_first_target_rest_runs_to_second(self):
        import tempfile as _tf
        from tradingcity.goldbot import Book
        from tradingcity.signals_tg import parse
        sent = []; b = Book(__import__("pathlib").Path(_tf.mkdtemp()), notify=sent.append)
        b.state["sizes"]["XAUUSD"] = 10.0; b.state["double"] = False                                # fixed size here; doubling has its own test
        b.on_signal(parse("XAUUSD BUY NOW 4035\nTP 4044\nTP4050\nSL 4026", 1, None), 4038.1)     # 11/04's first call
        o = b.pos("XAUUSD"); self.assertEqual((o["units"], o["tps"]), (10.0, [4044.0, 4050.0]))
        b.on_tick(4044.2)
        self.assertIs(b.pos("XAUUSD"), o); self.assertEqual((o["units"], o["tps"], o["sl"], o["half_done"]), (5.0, [4050.0], 4038.1, True))
        rows = b.ledger(); self.assertEqual((rows[-1]["units"], rows[-1]["pnl"], rows[-1]["how"]), (5.0, 29.5, "target 1 hit · 50% out"))
        self.assertIn("50% out", sent[-2]); self.assertIn("stop to entry", sent[-1])
        b.on_tick(4046.0); self.assertEqual(o["sl"], 4038.1)                                             # not yet halfway to 4050
        b.on_tick(4047.1); self.assertEqual(o["sl"], 4044.0); self.assertIn("ladder", sent[-1])          # halfway: the stop steps up to the first target
        b.on_tick(4050.3)
        self.assertEqual(b.state["positions"], {}); rows = b.ledger()
        self.assertEqual((rows[-1]["units"], rows[-1]["pnl"], rows[-1]["how"]), (5.0, 59.5, "target 2 hit"))
        self.assertEqual((b.state["pnl"], b.state["calls"], b.state["wins"], b.state["losses"]), (89.0, 1, 1, 0))   # one call, scored once
        # the rest stopped at the entry: zero on that half, the first half keeps its profit
        b.on_signal(parse("XAUUSD BUY NOW 4035\nTP 4044\nTP4050\nSL 4026", 2, None), 4038.1); o = b.pos("XAUUSD")
        b.on_tick(4044.2); b.on_tick(4037.9)
        self.assertEqual(b.state["positions"], {}); self.assertEqual(b.ledger()[-1]["how"], "stop hit"); self.assertEqual(b.ledger()[-1]["pnl"], 0.0)
        self.assertEqual((b.state["calls"], b.state["wins"]), (2, 2))
        # the rest reaches halfway, then turns: it leaves at the first target, not at the entry
        b.on_signal(parse("XAUUSD BUY NOW 4035\nTP 4044\nTP4050\nSL 4026", 8, None), 4038.1); o = b.pos("XAUUSD")
        b.on_tick(4044.2); b.on_tick(4047.5); b.on_tick(4043.9)
        self.assertEqual(b.state["positions"], {}); self.assertEqual((b.ledger()[-1]["exit"], b.ledger()[-1]["pnl"]), (4044.0, 29.5))
        # the channel says TP1 done before our level is touched: half out at the market
        b.on_signal(parse("XAUUSD BUY NOW 4035\nTP 4044\nTP4050\nSL 4026", 3, None), 4038.1); o = b.pos("XAUUSD")
        s = parse("TP1 DONE 90 PIP 🔥🔥🔥", 4, None); self.assertEqual((s.kind, s.tp_n), ("close", 1))
        b.on_signal(s, 4043.5); self.assertIs(b.pos("XAUUSD"), o); self.assertEqual(o["units"], 5.0); self.assertEqual(o["sl"], 4038.1)
        s = parse("FULL TARGET 🔥🔥✔️ 150 PIP ARE DONE", 5, None); self.assertEqual((s.kind, s.tp_n), ("close", None))
        b.on_signal(s, 4049.0); self.assertEqual(b.state["positions"], {})
        # one target only, or split off: the whole call closes at the first target as before
        b.on_signal(parse("XAUUSD BUY NOW 4035\nTP 4044\nSL 4026", 6, None), 4038.1); b.on_tick(4044.2)
        self.assertEqual(b.state["positions"], {}); self.assertEqual(b.ledger()[-1]["how"], "target 1 hit")
        self.assertIn("split off", b.command("split off", 4040.0))
        b.on_signal(parse("XAUUSD BUY NOW 4035\nTP 4044\nTP4050\nSL 4026", 7, None), 4038.1); b.on_tick(4044.2)
        self.assertEqual(b.state["positions"], {}); self.assertEqual(b.ledger()[-1]["units"], 10.0)
        self.assertIn("40% out", b.command("split 40", 4040.0)); self.assertEqual(b.split_pct(), 40)

    def test_ig_limit_sits_on_the_second_target_only_when_ig_can_split(self):
        import tempfile as _tf
        from tradingcity.goldbot import Book
        from tradingcity.signals_tg import parse
        class FakeIG:
            place = True; last_error = None
            def __init__(self): self.calls = []
            def market(self, s): return {"contract": 100.0, "min_size": 0.1, "scale": 1.0, "dp": 2, "min_stop": 1.0}
            def contracts(self, s, u): return max(0.1, round(u / 100, 2))
            def min_stop(self, s): return 1.0
            def open(self, s, side, units, sl, tp): self.calls.append(("open", units, sl, tp)); return "D1"
            def move_stop(self, s, d, sl, tp): self.calls.append(("move", sl, tp))
            def close(self, d, s, side, units): self.calls.append(("close", units))
            def balance(self): return None
        ig = FakeIG(); b = Book(__import__("pathlib").Path(_tf.mkdtemp()), broker=ig); b.state["double"] = False
        b.state["sizes"]["XAUUSD"] = 10.0                                              # 10 oz = IG's minimum: cannot split on IG
        b.on_signal(parse("XAUUSD BUY NOW 4035\nTP 4044\nTP4050\nSL 4026", 1, None), 4038.1); o = b.pos("XAUUSD")
        self.assertEqual(ig.calls[-1], ("open", 10.0, 4026.0, 4044.0)); self.assertFalse(b.can_split_on_ig(o))
        b.on_tick(4044.2); self.assertIsNone(o["deal_id"]); self.assertNotIn(("close", 5.0), ig.calls)   # IG closed in full at TP1, paper runs on
        b.on_tick(4050.3); self.assertEqual(b.state["positions"], {})
        ig.calls.clear(); b.state["sizes"]["XAUUSD"] = 20.0                           # 20 oz: IG can take half
        b.on_signal(parse("XAUUSD BUY NOW 4035\nTP 4044\nTP4050\nSL 4026", 2, None), 4038.1); o = b.pos("XAUUSD")
        self.assertEqual(ig.calls[0], ("open", 20.0, 4026.0, 4044.0)); self.assertEqual(ig.calls[1], ("move", 4026.0, 4050.0))   # IG holds TP2
        b.on_tick(4044.2); self.assertIn(("close", 10.0), ig.calls); self.assertEqual(o["deal_id"], "D1"); self.assertEqual(ig.calls[-1], ("move", 4038.1, 4050.0))


class ReviewerTests(unittest.TestCase):
    def test_context_verdict_record_and_settlement(self):
        import json, tempfile as _tf
        from pathlib import Path
        from tradingcity import reviewer
        from tradingcity.goldbot import Book
        from tradingcity.signals_tg import parse
        import os
        d = Path(_tf.mkdtemp()); sent = []; b = Book(d, notify=sent.append); b.state["sizes"]["XAUUSD"] = 10.0
        os.environ["TG_DIR"] = str(d); os.environ.pop("ANTHROPIC_API_KEY", None)            # keep the real key out of the test
        self.addCleanup(os.environ.pop, "TG_DIR", None)
        self.assertFalse(b.review_enabled())                                             # no key anywhere: reviewer stays off
        (d / "anthropic.key").write_text("sk-test\n"); self.assertEqual(reviewer.api_key(d), "sk-test"); self.assertTrue(b.review_enabled())
        b.on_signal(parse("XAUUSD SELL NOW 4058/57\nSl 4066(80pip) \nTp 4030", 1, None), 4056.2); o = b.pos("XAUUSD")
        ctx = reviewer.build_context(o, 4056.2, b.ledger(), broker=None)
        self.assertEqual(ctx["call"]["side"], "SELL"); self.assertEqual(ctx["distances"]["stop_pips"], 98); self.assertEqual(ctx["distances"]["target1_pips"], 262)
        self.assertAlmostEqual(ctx["distances"]["reward_to_risk_t1"], 2.67, places=2); self.assertNotIn("market", ctx)   # no IG: no candles, no guessing
        self.assertEqual(ctx["channel_record"], {"closed_calls": 0}); self.assertIn("channel_text", ctx["call"])
        asked = {}
        def fake_ask(ctx, key, model=reviewer.MODEL):
            asked["ctx"] = ctx; asked["key"] = key
            return {"verdict": "disagree", "confidence": 70, "reason": "entry is at the top of the day's range after a long run", "risks": ["stop inside hourly noise"],
                    "better_stop": None, "better_target": 4040.0, "model": "claude-opus-5-5", "tokens_in": 1800, "tokens_out": 120, "seconds": 9.0}
        real = reviewer.ask; reviewer.ask = fake_ask
        try:
            txt = b.review(o, 4056.2)
        finally:
            reviewer.ask = real
        self.assertEqual(asked["key"], "sk-test"); self.assertIn("🤖⛔ reviewer disagree · 70%", txt); self.assertIn("target 4040", txt); self.assertIn("not applied", txt)
        self.assertEqual(o["review"]["verdict"], "disagree"); self.assertEqual(o["sl"], 4066.0)              # a verdict never changes the trade
        rows = [json.loads(l) for l in (d / "reviews.jsonl").read_text().splitlines()]; self.assertEqual(len(rows), 1); self.assertEqual(rows[0]["verdict"], "disagree")
        b.on_tick(4066.5)                                                                                     # stop hit: the disagree was right
        rows = [json.loads(l) for l in (d / "reviews.jsonl").read_text().splitlines()]; self.assertEqual(len(rows), 2)
        self.assertTrue(rows[1]["settled"]); self.assertTrue(rows[1]["right"]); self.assertEqual(rows[1]["how"], "stop hit")
        s = reviewer.summary(d); self.assertIn("1 reviews", s); self.assertIn("1 / 1 verdicts right", s); self.assertIn("disagree: 1 settled · 0 won", s)
        self.assertEqual(b.command("reviews", 4060.0), s)
        self.assertIn("off", b.command("review off", 4060.0)); self.assertFalse(b.review_enabled())
        rec = reviewer.channel_record(b.ledger(), "XAUUSD", "SELL"); self.assertEqual((rec["closed_calls"], rec["losses"], rec["this_side"]["calls"]), (1, 1, 1))
        # a call posted in phases: judged without its stop, then again once the stop is there; the summary counts it once
        b.command("review on", 4128.0)
        b.on_signal(parse("نبيع الان 28", 5, None), 4128.43); o = b.pos("XAUUSD")
        self.assertEqual(reviewer.build_context(o, 4128.43, b.ledger())["call"]["details"], "stop and target not posted yet")
        verdicts = iter([("unsure", 40), ("agree", 65)])
        def fake2(ctx, key, model=reviewer.MODEL):
            v, c = next(verdicts)
            return {"verdict": v, "confidence": c, "reason": "r", "risks": [], "better_stop": None, "better_target": None, "model": "m", "tokens_in": 1, "tokens_out": 1, "seconds": 1.0}
        reviewer.ask = fake2
        try:
            b.review(o, 4128.43); self.assertTrue(o["review"]["partial"])
            b.on_signal(parse("XAUUSD SELL NOW 4128\nSl 4137\nTp4115", 6, None), 4128.6)          # details arrive: same call
            self.assertEqual((o["sl"], o["tps"]), (4137.0, [4115.0])); self.assertTrue(o["review"]["partial"])
            self.assertEqual(reviewer.build_context(o, 4128.6, b.ledger())["call"]["details"], "complete")
            b.review(o, 4128.6); self.assertFalse(o["review"]["partial"]); self.assertEqual(o["review"]["verdict"], "agree")
        finally:
            reviewer.ask = real
        self.assertIn("2 reviews", reviewer.summary(d)); self.assertIn("agree 1 · disagree 1 · unsure 0", reviewer.summary(d))
        self.assertEqual(reviewer._atr([{"h": 10, "l": 8, "c": 9}, {"h": 11, "l": 9, "c": 10}, {"h": 12, "l": 9, "c": 11}]), 2.5)

    def test_macro_calendar_and_daily_levels(self):
        import tempfile as _tf
        from datetime import datetime, timezone
        from pathlib import Path
        from tradingcity import reviewer
        d = Path(_tf.mkdtemp()); now = datetime(2026, 11, 6, 12, 50, tzinfo=timezone.utc)             # 40 minutes before US payrolls
        feed = [{"title": "Average Hourly Earnings m/m", "country": "USD", "date": "2026-11-06T08:30:00-05:00", "impact": "High", "forecast": "0.3%", "previous": "0.1%"},
                {"title": "Unemployment Claims", "country": "USD", "date": "2026-11-05T08:30:00-05:00", "impact": "Medium", "forecast": "197K", "previous": "194K"},
                {"title": "ECB President Speaks", "country": "EUR", "date": "2026-11-06T09:00:00-05:00", "impact": "High", "forecast": "", "previous": ""},
                {"title": "Wholesale Inventories", "country": "USD", "date": "2026-11-06T10:00:00-05:00", "impact": "Low", "forecast": "", "previous": ""},
                {"title": "Prelim UoM Sentiment", "country": "USD", "date": "2026-11-06T10:00:00-05:00", "impact": "Medium", "forecast": "", "previous": "71.0"}]
        calls = []
        cal = reviewer.calendar_events(d, now, fetch=lambda url: calls.append(url) or feed)
        self.assertEqual([e["title"] for e in cal["us_events_3h_back_to_24h_ahead"]], ["Average Hourly Earnings m/m", "Prelim UoM Sentiment"])   # US only, medium and up, in the window
        self.assertEqual(cal["next_high_impact_in_minutes"], 40); self.assertEqual(cal["us_events_3h_back_to_24h_ahead"][0]["dubai_time"], "Fri 17:30")
        reviewer.calendar_events(d, now, fetch=lambda url: calls.append(url) or []); self.assertEqual(len(calls), 1)      # second read comes from the disk cache
        base = 1_793_000_000; series = [(base + i * 3600, 100.0 + i * 0.01) for i in range(60)]
        real = reviewer._yahoo_hourly; reviewer._yahoo_hourly = lambda tk: series if tk == "DX-Y.NYB" else [(t, 4.9 - i * 0.002) for i, (t, _) in enumerate(series)]
        try:
            m = reviewer.macro()
        finally:
            reviewer._yahoo_hourly = real
        self.assertEqual(m["dollar_index"]["change_24h_pct"], 0.24); self.assertEqual(m["us_10y_yield"]["change_24h_bp"], -4.8)
        class FakeIG:
            ig = True
            def market(self, s): return {"epic": "X", "scale": 1.0}
        days = [{"t": f"2026-10-{20 + i:02d} 00:00", "o": 4000 + i * 10, "h": 4020 + i * 10, "l": 3990 + i * 10, "c": 4010 + i * 10} for i in range(12)]
        realc = reviewer._candles; reviewer._candles = lambda broker, sym, res, n: days if res == "D" else []
        try:
            o = {"symbol": "XAUUSD", "side": "SELL", "posted": 4128.0, "fill": 4128.4, "sl": 4137.0, "tps": [4115.0], "units": 10.0}
            ctx = reviewer.build_context(o, 4128.4, [], broker=FakeIG())
        finally:
            reviewer._candles = realc
        ht = ctx["higher_timeframe"]; self.assertEqual(ht["yesterday"], {"high": 4120.0, "low": 4090.0, "close": 4110.0})          # the forming day is left out
        self.assertEqual(ht["last_5_days"]["high"], 4120.0); self.assertEqual(ht["price_vs_yesterday_close_pips"], 184); self.assertEqual(len(ht["daily_closes"]), 10)
        self.assertNotIn("macro", ctx); self.assertNotIn("calendar", ctx)                                    # no web calls unless live=True


class MessageFormatTests(unittest.TestCase):
    def test_messages_are_valid_telegram_html_and_plain_text_drops_the_markup(self):
        import re, tempfile as _tf
        from tradingcity import messages as M
        from tradingcity.goldbot import Book
        from tradingcity.signals_tg import parse
        sent = []; b = Book(__import__("pathlib").Path(_tf.mkdtemp()), notify=sent.append); b.html = True; b.state["sizes"]["XAUUSD"] = 10.0
        b.on_signal(parse("XAUUSD SELL NOW 4128\nSl 4137\nTp4115 <b>&", 1, None), 4128.43)
        e = sent[-1]; self.assertIsInstance(e, M.Html)
        self.assertEqual(e.split("\n")[0], "🔴 <b>SELL XAUUSD</b> <code>#1</code> · 10 oz"); self.assertIn("Entry <code>4128.43</code> · posted 4128", e)
        self.assertIn("Stop <code>4137</code> · 86 pips", e); self.assertIn("Target <code>4115</code> · 134 pips", e)
        self.assertIn("<blockquote>XAUUSD SELL NOW 4128 Sl 4137 Tp4115 &lt;b&gt;&amp;</blockquote>", e)      # channel text can never inject markup
        self.assertEqual(M.plain(e).split("\n")[1], "Entry 4128.43 · posted 4128"); self.assertIn("Tp4115 <b>&", M.plain(e))
        b.on_tick(4115.0); c = sent[-1]
        self.assertEqual(c.split("\n")[0], "✅ <b>Closed</b> <b>SELL XAUUSD</b> <code>#1</code> · target 1 hit"); self.assertIn("<b>+134.30</b> · +134 pips · exit <code>4115</code>", c)
        self.assertIn("Total <b>+134.30</b> · 1 W / 0 L", c)
        for text in sent + [b.command("help", 4120.0), b.command("status", 4120.0), b.command("ledger", 4120.0)]:
            tags = re.findall(r"<(/?)(\w+)[^>]*>", text); stack = []
            for close, tag in tags:                                                   # every tag is one Telethon renders, and they nest properly
                self.assertIn(tag, ("b", "i", "code", "pre", "blockquote"))
                if close: self.assertEqual(stack.pop(), tag)
                else: stack.append(tag)
            self.assertEqual(stack, [])
        h = b.command("help", 4120.0); self.assertIn("<b>Trade</b>", h); self.assertIn("<code>close all</code>  close everything", h)
        self.assertIn("<pre>", b.command("ledger", 4120.0)); self.assertIn("No open call", b.command("status", 4120.0))
        self.assertEqual(M.to_html("size <units> & more"), "size &lt;units&gt; &amp; more"); self.assertEqual(M.to_html(M.Html("<b>x</b>")), "<b>x</b>")
        self.assertEqual((M.px("XAUUSD", 4137.0), M.px("XAUUSD", 4128.43), M.px("EURUSD", 1.08512), M.px("BTCUSD", 80447.83), M.px("XAUUSD", None)), ("4137", "4128.43", "1.08512", "80447.8", "—"))
        b.html = False; self.assertNotIn("<", b.command("status", 4120.0)); self.assertIn("Commands", b.command("help", 4120.0))


class OneCallControlTests(unittest.TestCase):
    def test_replies_tags_and_reactions_act_on_one_call_and_an_edit_never_reopens_it(self):
        import tempfile as _tf
        from datetime import datetime, timezone, timedelta
        from tradingcity.goldbot import Book
        from tradingcity.signals_tg import parse
        got = []
        b = Book(__import__("pathlib").Path(_tf.mkdtemp())); b._notify_cb = lambda m: got.append((m, b.notify_pid)); b.state["sizes"]["XAUUSD"] = 10.0; b.state["secure"] = None
        now = datetime.now(timezone.utc)
        b.on_signal(parse("نبيع الان 28", 7001, (now - timedelta(minutes=2)).isoformat()), 4128.43)                  # 11/05 17:53, the pre-signal
        first = b.pos("XAUUSD"); self.assertEqual(got[-1][1], first["id"])                                           # every message names its call
        b.on_signal(parse("XAUUSD SELL NOW 4128\nSl 4137\nTp4115", 7002, (now - timedelta(minutes=1)).isoformat()), 4128.6)    # the full call, merged
        self.assertEqual(first["msg_ids"], [7001, 7002]); self.assertEqual(b.state["taken"], [7001, 7002])
        self.assertIs(b.position_for_msg(7002), first)
        again = parse("XAUUSD SELL NOW 4128\nSl 4137\nTp4115", 7002, None)                                          # the same message "edited" after a restart
        self.assertFalse(b.edit_is_new_call(again)); self.assertEqual(len(b.open_for("XAUUSD")), 1)
        typo = parse("XAUUSD BUY NOW 4100\nSl 4110\nTp 4120", 7003, None); b.on_signal(typo, 4100.5)               # refused: stop on the wrong side, far off
        self.assertTrue(b.edit_is_new_call(parse("XAUUSD BUY NOW 4100\nSl 4090\nTp 4120", 7003, None)))            # corrected by editing: a new call
        self.assertFalse(b.edit_is_new_call(typo))                                                                    # an edit that changes nothing is not
        b.on_signal(parse("XAUUSD SELL NOW 4120\nSl 4131\nTp 4105", 7004, now.isoformat()), 4119.0)                # a second call beside the first (first is in profit)
        second = b.pos("XAUUSD"); self.assertEqual(len(b.open_for("XAUUSD")), 2); self.assertEqual((first["sl"], second["sl"]), (4137.0, 4131.0))
        t1, t2 = "#" + first["id"].split(":")[1], "#" + second["id"].split(":")[1]
        msgs = b.watch_messages(4118.0); self.assertEqual([pid for _, pid in msgs], [first["id"], second["id"]])     # one watcher message per call
        self.assertIn(f"{t1} · 10 oz", msgs[0][0]); self.assertIn("1 of 2", msgs[0][0]); self.assertIn("2 of 2", msgs[1][0])
        b.remember_message(555, first["id"]); self.assertEqual(b.pid_for_message(555), first["id"]); self.assertIsNone(b.pid_for_message(556))
        self.assertIn("4131.0 → 4126", b.command(f"sl {t2} 4126", 4118.0)); self.assertEqual((first["sl"], second["sl"]), (4137.0, 4126.0))   # by tag
        self.assertIn("→ 4110", b.command("tp 4110", 4118.0, first["id"])); self.assertEqual((first["tps"][0], second["tps"][0]), (4110.0, 4105.0))  # by reply
        self.assertIn("stop to entry 4119", b.command("be", 4117.0, second["id"])); self.assertEqual(second["sl"], 4119.0)
        self.assertIn(t1, b.command("status", 4118.0, first["id"])); self.assertNotIn(t2, b.command("status", 4118.0, first["id"]))
        self.assertIn("closed at 4118", b.command("close", 4118.0, first["id"]))                                      # a reply closes that call, not the latest
        self.assertEqual([o["id"] for o in b.open_for("XAUUSD")], [second["id"]])
        self.assertIn("already closed", b.command("close", 4118.0, first["id"])); self.assertIn("no open call #99", b.command("close #99", 4118.0))
        self.assertEqual(b.ledger()[-1]["how"], "closed by hand")


class DoubleSizeTests(unittest.TestCase):
    def test_two_targets_trade_double_so_each_half_is_a_normal_position(self):
        import tempfile as _tf
        from datetime import datetime, timezone, timedelta
        from tradingcity.goldbot import Book
        from tradingcity.signals_tg import parse
        class FakeIG:
            place = True; last_error = None
            def __init__(self): self.calls = []; self.n = 0
            def market(self, s): return {"contract": 100.0, "min_size": 0.1, "scale": 1.0, "dp": 2, "min_stop": 1.0}
            def contracts(self, s, u): return max(0.1, round(u / 100, 2))
            def min_stop(self, s): return 1.0
            def open(self, s, side, units, sl, tp): self.n += 1; self.calls.append(("open", units, sl, tp)); return f"D{self.n}"
            def move_stop(self, s, d, sl, tp): self.calls.append(("move", d, sl, tp))
            def close(self, d, s, side, units): self.calls.append(("close", d, units))
            def balance(self): return None
        ig = FakeIG(); sent = []; b = Book(__import__("pathlib").Path(_tf.mkdtemp()), notify=sent.append, broker=ig); b.state["sizes"]["XAUUSD"] = 10.0; b.state["secure"] = None
        self.assertTrue(b.state["double"])
        # a complete call with two targets: one 20 oz deal, IG holds the second target, half is closed by the bot at the first
        b.on_signal(parse("XAUUSD SELL NOW 4079\nSl 4087\nTp 4067\n4040", 1, None), 4076.59); o = b.pos("XAUUSD")
        self.assertEqual((o["units"], o["doubled"]), (20.0, True)); self.assertEqual(ig.calls[:2], [("open", 20.0, 4087.0, 4067.0), ("move", "D1", 4087.0, 4040.0)])
        self.assertIn("20 oz", sent[-1]); self.assertIn("Double size for two targets", sent[-1])
        b.on_tick(4067.0)
        self.assertEqual((o["units"], o["sl"], o["tps"]), (10.0, 4076.59, [4040.0])); self.assertIn(("close", "D1", 10.0), ig.calls); self.assertEqual(o["deal_id"], "D1")
        self.assertEqual((b.ledger()[-1]["units"], b.ledger()[-1]["pnl"]), (10.0, 95.9))                # the closed half is a full normal position
        b.on_tick(4040.0); self.assertEqual(b.state["positions"], {}); self.assertEqual(b.ledger()[-1]["pnl"], 365.9)
        # one target only: the usual size
        b.on_signal(parse("XAUUSD SELL NOW 4079\nSl 4087\nTp 4067", 2, None), 4076.59); self.assertEqual(b.pos("XAUUSD")["units"], 10.0); b.on_tick(4067.0)
        # a call in phases: 10 oz on the pre-signal, topped up to 20 when the two targets arrive, as a second IG deal
        ig.calls.clear(); now = datetime.now(timezone.utc)
        b.on_signal(parse("نبيع الان 28", 3, (now - timedelta(minutes=1)).isoformat()), 4128.40); o = b.pos("XAUUSD"); self.assertEqual(o["units"], 10.0)
        b.on_signal(parse("XAUUSD SELL NOW 4128\nSl 4137\nTp 4115\nTp 4100", 4, now.isoformat()), 4128.60)
        self.assertIs(b.pos("XAUUSD"), o); self.assertEqual((o["units"], o["fill"], o["doubled"]), (20.0, 4128.5, True))
        self.assertEqual(o["deal_ids"], ["D3", "D4"]); self.assertEqual(o["deal_units"], {"D3": 10.0, "D4": 10.0}); self.assertIn(("open", 10.0, 4137.0, 4100.0), ig.calls)
        self.assertEqual(ig.calls[-2:], [("move", "D3", 4137.0, 4100.0), ("move", "D4", 4137.0, 4100.0)]); self.assertIn("Size 10 → 20 oz", sent[-1])
        b.on_tick(4115.0)                                                                               # half out: the second deal is closed whole
        self.assertIn(("close", "D4", 10.0), ig.calls); self.assertEqual((o["units"], o["deal_ids"], o["deal_id"], o["sl"]), (10.0, ["D3"], "D3", 4128.5))
        self.assertEqual(ig.calls[-1], ("move", "D3", 4128.5, 4100.0))
        b.command("close", 4110.0); self.assertEqual(ig.calls[-1], ("close", "D3", 10.0)); self.assertEqual(b.state["positions"], {})
        # targets arriving as a follow-up a few minutes after the entry top it up too; long after, they do not
        b.on_signal(parse("اشتري ذهب الان من 39\nاستوبك 31", 5, now.isoformat()), 4040.4); o = b.pos("XAUUSD"); self.assertEqual(o["units"], 10.0)
        b.on_signal(parse("TP 4050\nTP 4062", 6, None), 4041.0); self.assertEqual((o["units"], o["tps"]), (20.0, [4050.0, 4062.0])); self.assertIn("Size 10 → 20 oz", sent[-1])
        b.command("close", 4041.0)
        b.on_signal(parse("XAUUSD BUY NOW 4039\nSl 4031", 7, (now - timedelta(minutes=45)).isoformat()), 4040.4); o = b.pos("XAUUSD")
        b.on_signal(parse("TP 4050\nTP 4062", 8, None), 4041.0); self.assertEqual(o["units"], 10.0); b.command("close", 4041.0)
        # off: every call trades the usual size
        self.assertIn("double off", b.command("double off", 4041.0)); self.assertIn("double off", b.command("status", 4041.0))
        b.on_signal(parse("XAUUSD SELL NOW 4079\nSl 4087\nTp 4067\n4040", 9, None), 4076.59); self.assertEqual(b.pos("XAUUSD")["units"], 10.0)
        self.assertIn("double on", b.command("double on", 4076.0))


class UnlabelledTargetTests(unittest.TestCase):
    def test_bare_second_target_and_unnumbered_tp_done(self):
        import tempfile as _tf
        from tradingcity.goldbot import Book
        from tradingcity.signals_tg import parse
        s = parse("XAUUSD SELL NOW 4079\nSl 4087\nTp 4067\n4040")                                 # 11/06: the second target had no label
        self.assertEqual((s.kind, s.side, s.entry, s.sl, s.tps), ("entry", "SELL", 4079.0, 4087.0, [4067.0, 4040.0]))
        self.assertEqual(parse("XAUUSD BUY NOW 4035\nSL 4026\nTP 4044 / 4050 / 4062").tps, [4044.0, 4050.0, 4062.0])
        self.assertEqual(parse("XAUUSD SELL NOW 4118\nSl4125(70pip) \nTP 4107\nTp 4095").tps, [4107.0, 4095.0])       # labelled ones as before
        self.assertEqual(parse("XAUUSD SELL NOW 4118\nTP 4107 (110pip)\nSl 4125").tps, [4107.0])                       # a pip count is not a target
        self.assertEqual(parse("XAUUSD SELL NOW 4118\nTp 4107\nSl 4125").tps, [4107.0])                                # nor is the stop
        self.assertEqual((parse("TP DONE 120pipزيرو 🔥🔥🔥").kind, parse("TP DONE 120pipزيرو 🔥🔥🔥").tp_n), ("close", 0))
        self.assertEqual(parse("TP2 DONE").tp_n, 2); self.assertEqual(parse("FULL TARGET 🔥 150 PIP ARE DONE").tp_n, None); self.assertEqual(parse("خرجنا✔️").tp_n, None)
        self.assertEqual((parse("زيرو").kind, parse("زيرو").to_entry), ("move_sl", True))                                  # "zero": stop to break-even
        sent = []; b = Book(__import__("pathlib").Path(_tf.mkdtemp()), notify=sent.append); b.state["sizes"]["XAUUSD"] = 10.0; b.state["secure"] = None; b.state["double"] = False
        b.on_signal(s, 4076.59); o = b.pos("XAUUSD"); self.assertEqual(o["tps"], [4067.0, 4040.0])
        b.on_signal(parse("TP DONE 120pipزيرو 🔥🔥🔥", 2, None), 4069.36)                              # the first target is done: half out, the rest runs
        self.assertIs(b.pos("XAUUSD"), o); self.assertEqual((o["units"], o["sl"], o["tps"], o["half_done"]), (5.0, 4076.59, [4040.0], True))
        self.assertEqual((b.ledger()[-1]["units"], b.ledger()[-1]["pnl"]), (5.0, 36.15)); self.assertIn("50% out", sent[-2])
        b.on_signal(parse("TP DONE", 3, None), 4041.0); self.assertEqual(b.state["positions"], {})    # the next "TP DONE" closes the rest
        self.assertEqual(b.ledger()[-1]["pnl"], 177.95); self.assertEqual((b.state["calls"], b.state["wins"]), (1, 1))
        b.on_signal(parse("XAUUSD SELL NOW 4079\nSl 4087\nTp 4067", 4, None), 4076.59)               # one target only: "TP DONE" closes it all
        b.on_signal(parse("TP DONE 120pip", 5, None), 4069.36); self.assertEqual(b.state["positions"], {}); self.assertEqual(b.ledger()[-1]["units"], 10.0)


class ClaudeSignalTests(unittest.TestCase):
    def test_signal_is_proposed_then_taken_only_on_go(self):
        import json, os, tempfile as _tf
        from datetime import datetime, timezone, timedelta
        from pathlib import Path
        from tradingcity import reviewer
        from tradingcity.goldbot import Book
        d = Path(_tf.mkdtemp()); sent = []; b = Book(d, notify=sent.append); b.state["sizes"]["XAUUSD"] = 10.0; b.state["secure"] = None
        os.environ["TG_DIR"] = str(d); os.environ.pop("ANTHROPIC_API_KEY", None); self.addCleanup(os.environ.pop, "TG_DIR", None)
        self.assertEqual(b.propose("XAUUSD", 4100.0)[0], None)                                   # no key: nothing is asked
        (d / "anthropic.key").write_text("sk-test")
        answers = []
        def fake(ctx, key, model=reviewer.MODEL):
            self.assertEqual(ctx["instrument"]["symbol"], "XAUUSD"); self.assertEqual(ctx["price_now"], 4100.0); self.assertIn("your_past_signals", ctx)
            return {**answers.pop(0), "model": "m", "tokens_in": 3000, "tokens_out": 300, "seconds": 12.0}
        real = reviewer.propose; reviewer.propose = fake
        try:
            answers.append({"action": "wait", "entry": None, "stop": None, "target1": None, "target2": None, "confidence": 35, "reason": "No clean level nearby.", "risks": []})
            pid0, txt = b.propose("XAUUSD", 4100.0); self.assertIn("wait", txt); self.assertIn("nothing to take", b.command("go", 4100.0, pid0))
            self.assertIn("no signal is waiting", b.command("go", 4100.0))
            answers.append({"action": "sell", "entry": 4100.0, "stop": 4110.0, "target1": 4088.0, "target2": 4078.0, "confidence": 61, "reason": "Rejected yesterday's high twice.", "risks": ["payrolls tomorrow"]})
            pid, txt = b.propose("XAUUSD", 4100.0)
        finally:
            reviewer.propose = real
        self.assertTrue(pid.startswith("prop:")); self.assertIn("Claude signal · 🔴 SELL XAUUSD · 61%", txt); self.assertIn("Entry 4100 · now 4100", txt)
        self.assertIn("Stop 4110 · 100 pips", txt); self.assertIn("Target 4088 → 4078 · 120 pips", txt); self.assertIn("Reward to risk 1.2 : 1", txt); self.assertIn("Reply go or react 👍", txt)
        self.assertIn("XAUUSD SELL NOW 4100\nSL 4110\nTP 4088\nTP 4078\n", txt)                 # the call in the channel's own format, at the bottom
        from tradingcity.signals_tg import parse as _p
        s = _p("XAUUSD SELL NOW 4100\nSL 4110\nTP 4088\nTP 4078"); self.assertEqual((s.side, s.entry, s.sl, s.tps), ("SELL", 4100.0, 4110.0, [4088.0, 4078.0]))   # and the parser reads it back
        self.assertEqual(b.state["positions"], {})                                               # proposing opens nothing
        self.assertIn("chasing", b.command("go", 4094.0, pid)); self.assertEqual(b.state["positions"], {})          # price ran 60 pips past the entry: refused
        self.assertIn("already expired", b.command("go", 4100.0, pid))
        reviewer.propose = lambda ctx, key, model=reviewer.MODEL: {"action": "sell", "entry": 4100.0, "stop": 4110.0, "target1": 4088.0, "target2": 4078.0, "confidence": 61,
                                                                    "reason": "Rejected yesterday's high twice.", "risks": [], "model": "m", "tokens_in": 1, "tokens_out": 1, "seconds": 1.0}
        try:
            pid2, _ = b.propose("XAUUSD", 4100.0)
            self.assertIn("dropped the SELL XAUUSD signal", b.command("no", 4100.0, pid2)); self.assertIn("already dropped", b.command("go", 4100.0, pid2))
            pid3, _ = b.propose("XAUUSD", 4100.0)
        finally:
            reviewer.propose = real
        self.assertIn("🤖 taken: SELL XAUUSD #", b.command("go", 4099.5))                         # a bare "go" takes the latest waiting signal, at the market
        o = b.pos("XAUUSD"); self.assertEqual((o["side"], o["fill"], o["posted"], o["sl"], o["tps"], o["source"]), ("SELL", 4099.5, 4100.0, 4110.0, [4088.0, 4078.0], "claude"))
        self.assertIn("already taken", b.command("go", 4099.5, pid3))
        b.on_tick(4088.0); b.on_tick(4078.0)                                                    # half at the first target, the rest at the second
        rows = b.ledger(); self.assertEqual([r["source"] for r in rows], ["claude", "claude"]); self.assertEqual(rows[-1]["how"], "target 2 hit")
        b.state["proposals"][pid3]["ts"] = (datetime.now(timezone.utc) - timedelta(minutes=45)).isoformat(); b.state["proposals"][pid3]["status"] = "pending"
        self.assertIn("has expired", b.command("go", 4100.0, pid3))
        self.assertEqual(len((d / "proposals.jsonl").read_text().splitlines()), 4)
        ctx = reviewer.signal_context("XAUUSD", 4100.0, b.ledger()); self.assertEqual(ctx["your_past_signals"]["taken"], 1); self.assertEqual(ctx["news_digest"], "not available")


class IGScaleTests(unittest.TestCase):
    def test_ig_points_convert_both_ways_and_a_wrong_scale_is_caught(self):
        from tradingcity.goldbot import IGBroker, Feed
        m = {"scale": 10000.0, "dp": 1}
        self.assertEqual(IGBroker.level(m, 1.0900), 10900.0); self.assertIsNone(IGBroker.level(m, None))
        self.assertEqual(IGBroker.level({"scale": 1.0, "dp": 2}, 4125.456), 4125.46)
        self.assertIsNone(IGBroker.scale_fix(1.0, 4018.4, 4018.0))               # gold: fine
        self.assertEqual(IGBroker.scale_fix(1.0, 11210.2, 1.1210), 10000.0)      # EUR/USD quoted in points, our table said 1
        self.assertEqual(IGBroker.scale_fix(100.0, 5409.4, 54.09), None)         # silver in cents, table right
        self.assertIsNone(IGBroker.scale_fix(1.0, 7648.0, 5300.0))               # off but not a power of ten: leave it
        self.assertIsNone(IGBroker.scale_fix(1.0, 100.0, None))
        class A:
            def price(self, s): return None if s == "BTCUSD" else 4000.0
        class B:
            def price(self, s): return 80000.0
        f = Feed(A(), B()); self.assertEqual((f.price("XAUUSD"), f.price("BTCUSD")), (4000.0, 80000.0)); self.assertEqual(f.used, {"BTCUSD"})


class TelegramSetTargetTests(unittest.TestCase):
    def test_set_tp_message_updates_open_call(self):
        import tempfile as _tf
        from tradingcity.goldbot import Book
        from tradingcity.signals_tg import parse
        self.assertEqual(parse("حط TP 4125").kind, "set_tp"); self.assertEqual(parse("حط TP 4125").tps, [4125.0])
        self.assertEqual(parse("نتايج يوم الاربعاء 10/21\n-70pip\n+105pip").kind, "noise")
        b = Book(__import__("pathlib").Path(_tf.mkdtemp()))
        b.on_signal(parse("XAUUSD SELL NOW 4135\nSl 4142(70pip)\nTp بنتابع", 1, None), 4135.4)
        b.on_tick(4128.0); self.assertIsNotNone(b.state["open"])          # no target yet: keeps running on its stop
        b.on_signal(parse("حط TP 4125", 2, None), 4128.0); self.assertEqual(b.state["open"]["tps"], [4125.0])
        b.on_tick(4124.9); self.assertIsNone(b.state["open"]); self.assertAlmostEqual(b.state["pnl"], 10.4)


class PendingZoneTests(unittest.TestCase):
    def test_a_zone_away_from_the_price_waits_then_fills_and_is_dropped_on_stop_target_or_cancel(self):
        import tempfile as _tf
        from datetime import datetime, timezone, timedelta
        from tradingcity.goldbot import Book
        from tradingcity.signals_tg import parse
        # 11/23: "امر معلق بيع من 3666-3670 ستوب3676 هدف 3652" with gold at 3649.6 was sold at the market, 16 dollars under the zone
        s = parse("امر معلق بيع من 3666-3670 ستوب3676 هدف 3652", 1, None)
        self.assertEqual((s.kind, s.side, s.entry, s.far, s.sl, s.tps, s.pending, s.now), ("entry", "SELL", 3666.0, 3670.0, 3676.0, [3652.0], True, False))
        sent = []; b = Book(__import__("pathlib").Path(_tf.mkdtemp()), notify=sent.append)
        b.on_signal(s, 3649.58)
        self.assertEqual(b.state["positions"], {}); r = b.pending_for("XAUUSD")
        self.assertEqual((r["side"], r["posted"], r["far"], r["sl"], r["tps"], r["id"]), ("SELL", 3666.0, 3670.0, 3676.0, [3652.0], "XAUUSD:1"))
        self.assertIn("waiting for 3666", sent[-1]); self.assertIn("#1", sent[-1])
        b.on_tick(3655.0); b.on_tick(3665.9); self.assertEqual(b.state["positions"], {})               # not there yet
        b.on_tick(3666.2)                                                                                # touched: in at the market, same tag
        o = b.pos("XAUUSD"); self.assertEqual((o["id"], o["side"], o["posted"], o["fill"], o["sl"], o["tps"]), ("XAUUSD:1", "SELL", 3666.0, 3666.2, 3676.0, [3652.0]))
        self.assertEqual(b.state["pending"], {}); self.assertIn("SELL XAUUSD", sent[-1])
        # a zone with the far edge written first: the near edge is still the one the price meets first
        b2 = Book(__import__("pathlib").Path(_tf.mkdtemp()), notify=sent.append)
        b2.on_signal(parse("الذهب بيع معلق من 3682-3677 ستوب 3688 هدف3662", 2, None), 3670.0)
        r = b2.pending_for("XAUUSD"); self.assertEqual((r["posted"], r["far"]), (3677.0, 3682.0))
        # the stop level is reached before the entry: dropped. The target first: dropped. 12 hours: dropped
        b2.on_tick(3688.5); self.assertIsNone(b2.pending_for("XAUUSD")); self.assertIn("not taken", sent[-1]); self.assertIn("stop level", sent[-1])
        b2.on_signal(parse("بيع معلق من 3561-3565 ستوب 3570 هدف 3547", 3, None), 3555.0)
        b2.on_tick(3546.9); self.assertIsNone(b2.pending_for("XAUUSD")); self.assertIn("target", sent[-1])
        b2.on_signal(parse("بيع معلق من 3561-3565 ستوب 3570 هدف 3547", 4, None), 3555.0)
        b2.pending_for("XAUUSD")["created"] = (datetime.now(timezone.utc) - timedelta(hours=13)).isoformat()
        b2.on_tick(3556.0); self.assertIsNone(b2.pending_for("XAUUSD")); self.assertIn("12 hours", sent[-1])
        # the channel cancels it, or posts the opposite side; "cancel" by hand; a follow-up stop lands on the pending call
        b2.on_signal(parse("بيع معلق من 3561-3565 ستوب 3570 هدف 3547", 5, None), 3555.0)
        self.assertEqual(parse("الصفقات ملغيه").kind, "cancel"); self.assertEqual(parse("اذا ستمر هابط ولمس 3537 الصفقات ملغيه").kind, "noise")
        b2.on_signal(parse("الصفقات ملغيه", 6, None), 3555.0); self.assertIsNone(b2.pending_for("XAUUSD")); self.assertIn("cancelled", sent[-1])
        b2.on_signal(parse("الذهب محافظ كبيره بيع من 3612-3628", 7, None), 3555.5)                      # 11/20: sold 56 dollars under the zone
        r = b2.pending_for("XAUUSD"); self.assertIsNone(r["sl"])
        b2.on_signal(parse("الاستوب للجميع 3650", 8, None), 3556.0); self.assertEqual(r["sl"], 3650.0)     # the stop that followed
        self.assertIn("cancelled #", b2.command("cancel", 3556.0)); self.assertIsNone(b2.pending_for("XAUUSD"))
        b2.on_signal(parse("بيع معلق من 3561-3565 ستوب 3570 هدف 3547", 9, None), 3555.0)
        b2.on_signal(parse("XAUUSD BUY NOW 3555 Sl 3548 Tp 3570", 10, None), 3555.0)
        self.assertIsNone(b2.pending_for("XAUUSD")); self.assertEqual(b2.pos("XAUUSD")["side"], "BUY")
        # status lists what waits; close #tag on a waiting call drops it; a NOW call never waits; a call at the price never waits
        b3 = Book(__import__("pathlib").Path(_tf.mkdtemp()), notify=sent.append)
        b3.on_signal(parse("بيع الان 3616-3625 ستوب 3630 هدف 3596", 11, None), 3614.0)
        self.assertEqual((b3.pos("XAUUSD")["posted"], b3.pos("XAUUSD")["tps"]), (3616.0, [3596.0])); self.assertIsNone(b3.pending_for("XAUUSD"))
        b3.on_signal(parse("للمخاطرين فقط بيع من 3562-3566 ستوب 3569 هدف 3553", 12, None), 3554.33)     # 11/24: sold 8 dollars under the zone, target 1 dollar away
        self.assertEqual(len(b3.open_for("XAUUSD")), 1); r = b3.pending_for("XAUUSD"); self.assertEqual(r["posted"], 3562.0)
        st = b3.command("status", 3554.33); self.assertIn("waiting for 3562", st); self.assertIn("#", st)
        self.assertIn("cancelled", b3.command("close " + __import__("tradingcity.messages", fromlist=["tag"]).tag(r), 3554.33)); self.assertIsNone(b3.pending_for("XAUUSD"))
        b3.on_signal(parse("بيع الذهب من 3519 ستوب 3533 هدف 3510 3494", 13, None), 3525.09)             # 11/25: the price is already past the level: in now
        self.assertEqual(len(b3.open_for("XAUUSD")), 2); self.assertEqual(b3.open_for("XAUUSD")[-1]["tps"], [3510.0, 3494.0])

    def test_a_call_past_its_level_is_taken_at_once_while_there_is_more_to_win_than_to_lose(self):
        import tempfile as _tf
        from tradingcity.goldbot import Book
        from tradingcity.signals_tg import parse
        # 11/25: "sell from 3483, stop 3490, target 3467" with gold at 3478.99 waited for 3483; the price went straight to 3467
        text = "من يحب يخاطر بيع من 3483 ستوب 3490 هدف 3467"
        sent = []; b = Book(__import__("pathlib").Path(_tf.mkdtemp()), notify=sent.append)
        b.on_signal(parse(text, 1, None), 3478.99)
        o = b.pos("XAUUSD"); self.assertIsNone(b.pending_for("XAUUSD"))
        self.assertEqual((o["side"], o["posted"], o["fill"], o["sl"], o["tps"]), ("SELL", 3483.0, 3478.99, 3490.0, [3467.0]))
        self.assertIn("Taken at once, 40 pips past the posted level", sent[-1]); self.assertIn("120 pips to the target, 110 to the stop", sent[-1])
        b.on_tick(3466.9); self.assertIsNone(b.pos("XAUUSD")); self.assertGreater(b.state["pnl"], 0)
        # further gone, so less to win than to lose: waits as before
        b.on_signal(parse(text, 2, None), 3476.0); self.assertIsNone(b.pos("XAUUSD")); self.assertEqual(b.pending_for("XAUUSD")["posted"], 3483.0)
        b.command("cancel", 3476.0)
        # "wait on": always wait for the level
        self.assertIn("wait on", b.command("wait on", 3478.99)); b.on_signal(parse(text, 3, None), 3478.99)
        self.assertIsNone(b.pos("XAUUSD")); self.assertIsNotNone(b.pending_for("XAUUSD")); self.assertIn("wait on", b.command("status", 3478.99))
        self.assertIn("wait off", b.command("wait off", 3478.99)); self.assertIn("wait off", __import__("tradingcity.messages", fromlist=["x"]).plain(__import__("tradingcity.messages", fromlist=["x"]).help_text()))


class ConditionalAndHalfCloseTests(unittest.TestCase):
    def test_if_sentences_wait_for_the_candle_and_half_closes_happen_at_the_level(self):
        import tempfile as _tf
        from datetime import datetime, timezone, timedelta
        from tradingcity.goldbot import Book
        from tradingcity.signals_tg import parse
        sent = []; b = Book(__import__("pathlib").Path(_tf.mkdtemp()), notify=sent.append); b.state["secure"] = None
        b.on_signal(parse("بيع الذهب من 3519 ستوب 3533 هدف 3510 3494", 1, None), 3525.09); o = b.pos("XAUUSD")
        # 11/25: "if the current half-hour closes above 3530.5 we exit" closed the call at once for -30
        s = parse("النصف الساعه الحاليه اذا اغلقت فوق 3530.5 نخرج من الصفقة باقي اربع دقائق", 2, None)
        self.assertEqual((s.kind, s.cond, s.cond_dir, s.cond_level, s.cond_tf), ("close", True, "above", 3530.5, 30))
        b.on_signal(s, 3528.0); self.assertIs(b.pos("XAUUSD"), o); c = o["cond"]; self.assertEqual((c["dir"], c["level"], c["tf"]), ("above", 3530.5, 30))
        self.assertIn("exit condition", sent[-1])
        b.on_tick(3531.0); self.assertIs(b.pos("XAUUSD"), o)                                         # the candle has not closed yet
        o["cond"]["at"] = (datetime.now(timezone.utc) - timedelta(seconds=1)).isoformat()
        b.on_tick(3529.0); self.assertIs(b.pos("XAUUSD"), o); self.assertNotIn("cond", o); self.assertIn("not met", sent[-1])
        b.on_signal(s, 3528.0); o["cond"]["at"] = (datetime.now(timezone.utc) - timedelta(seconds=1)).isoformat()
        b.on_tick(3531.0); self.assertIsNone(b.pos("XAUUSD")); self.assertIn("condition met", b.ledger()[-1]["how"])
        # other "if" sentences do nothing but are passed on; "اذا ضرب هدف قبل التفعيل ملغي" inside a call does not spoil the call
        b.on_signal(parse("XAUUSD SELL NOW 3620 Sl 3632 Tp 3600 3590", 3, None), 3620.0); o = b.pos("XAUUSD"); n = len(sent)
        b.on_signal(parse("اذا ضربت تامين دخول انتظر اغلاق الساعه", 4, None), 3615.0); self.assertEqual(o["sl"], 3632.0); self.assertIn("condition", sent[-1])
        self.assertEqual(parse("الذهب بيع من 3620 ستوب 3624 هدف 3510 اذا ضرب هدف قبل التفعيل ملغي").kind, "entry")
        # 11/19: "عند 3740 اغلق نصف العقد" closed everything at 3743.6; now: half out when 3740 prints, the rest runs
        s = parse("عند 3740 اغلق نصف العقد", 5, None); self.assertEqual((s.kind, s.level, s.half), ("close", 3740.0, True))
        b.on_signal(parse("بيع الذهب الان 3755", 6, None), 3753.46); o2 = b.open_for("XAUUSD")[-1]
        b.on_signal(s, 3743.59); self.assertEqual(o2["tps"][0], 3740.0); self.assertTrue(o2.get("half_next")); self.assertEqual(o2["units"], b.size("XAUUSD"))
        b.on_tick(3739.8); self.assertIs(b.open_for("XAUUSD")[-1], o2); self.assertTrue(o2["half_done"]); self.assertEqual(o2["units"], b.size("XAUUSD") / 2)
        self.assertEqual(b.ledger()[-1]["how"], "target 1 hit · 50% out"); self.assertEqual(o2["sl"], o2["fill"])
        # "اغلق نصف العقد" with no level: half out now
        b.on_signal(parse("XAUUSD BUY NOW 3700 Sl 3690 Tp 3720", 7, None), 3700.0); o3 = b.open_for("XAUUSD")[-1]
        b.on_signal(parse("اغلق نصف العقد", 8, None), 3705.0); self.assertTrue(o3["half_done"]); self.assertEqual(b.ledger()[-1]["how"], "channel said close half · 50% out")
        # 11/17's numbered targets and "stop loss" in Arabic; 11/22's "stop" that was really "double at"
        s = parse("بيع 3882 تدبيل 3885 هدف اول 3879 هدف ثاني 3876 هدف ثالث 3873 هدف ثامن 3857 ايقاف خساره 3896 الي حسابه صغير", 9, None)
        self.assertEqual((s.kind, s.side, s.entry, s.sl, s.tps), ("entry", "SELL", 3882.0, 3896.0, [3879.0, 3876.0, 3873.0, 3857.0]))
        self.assertEqual(parse("هدف اول 3578 هدف ثاني 3566").tps, [3578.0, 3566.0]); self.assertEqual(parse("الهدف الاول 3560 الهدف الثاني 3535").tps, [3560.0, 3535.0])
        self.assertEqual(parse("الذهب بيع من 3625-3635 ستوب 3638 هدف 3610-3580").tps, [3610.0, 3580.0])
        self.assertEqual(parse("احجز وامن 200 نقطه ولله الحمد والمنه").kind, "noise")                   # was a stop move to 20
        self.assertEqual(parse("الجميع يغلق عقد 16 وامن العقد 25").kind, "close")                        # was a stop move to 25


class ReactionReplayTests(unittest.TestCase):
    def test_a_reaction_acts_once_and_never_on_an_old_message(self):
        import tempfile as _tf
        from datetime import datetime, timezone, timedelta
        from tradingcity.goldbot import Book, REACTION_MAX_AGE
        b = Book(__import__("pathlib").Path(_tf.mkdtemp()))
        b.remember_message(1152, "XAUUSD:28")
        self.assertTrue(b.reacted_once(1152, "👎")); self.assertFalse(b.reacted_once(1152, "👎")); self.assertTrue(b.reacted_once(1152, "👀"))
        b2 = Book(b.dir); self.assertFalse(b2.reacted_once(1152, "👎"))                                  # survives a restart
        self.assertLess(b.message_age(1152), 5); self.assertIsNone(b.message_age(999))
        b.state["sent_ts"]["1152"] = (datetime.now(timezone.utc) - timedelta(hours=7)).isoformat()
        self.assertGreater(b.message_age(1152), REACTION_MAX_AGE)


class IGStillOpenTests(unittest.TestCase):
    def test_a_stop_hit_in_the_book_closes_ig_when_ig_never_held_that_stop(self):
        import tempfile as _tf
        from tradingcity.goldbot import Book
        from tradingcity.signals_tg import parse
        class FakeIG:
            place = True; last_error = None
            def __init__(self): self.calls = []; self.held = ["D1"]
            def market(self, s): return {"contract": 100.0, "min_size": 0.1, "scale": 1.0, "dp": 2, "min_stop": 1.0}
            def contracts(self, s, u): return max(0.1, round(u / 100, 2))
            def min_stop(self, s): return 1.0
            def open(self, s, side, units, sl, tp): self.calls.append(("open", units, sl, tp)); return "D1"
            def move_stop(self, s, d, sl, tp): self.calls.append(("move", sl, tp))
            def close(self, d, s, side, units): self.calls.append(("close", d, units)); self.held = []
            def open_deals(self): return list(self.held)
            def balance(self): return None
        # 11/17: "هدف ثامن 3857" became the stop; IG refused it ("stop too close"), the book closed "stop hit", IG stayed in for 8 days
        ig = FakeIG(); b = Book(__import__("pathlib").Path(_tf.mkdtemp()), broker=ig); b.state["sizes"]["XAUUSD"] = 10.0; b.state["secure"] = None
        b.on_signal(parse("بيع الذهب 3881", 1, None), 3881.0); o = b.pos("XAUUSD")
        b.on_tick(3870.0)
        b.on_signal(parse("بيع 3882 تدبيل 3885 هدف اول 3879 هدف ثامن 3857 ايقاف خساره 3896", 2, None), 3870.0)
        self.assertEqual((o["sl"], o["tps"]), (3896.0, [3879.0, 3857.0]))          # now read as the stop and the targets they are
        b.state["prices"]["XAUUSD"] = 3870.0
        b._channel_stop(o, 3857.0); self.assertEqual(o["sl"], 3896.0)              # a "stop" past the price on the profit side is refused
        b.on_tick(3897.0)                                                           # the stop: the book closes, and IG still holds the deal -> closed there too
        self.assertIsNone(b.pos("XAUUSD")); self.assertEqual(ig.calls[-1], ("close", "D1", 10.0)); self.assertEqual(ig.held, [])
        # when IG's own stop already did it, nothing more is sent
        b.on_signal(parse("XAUUSD SELL NOW 3880 Sl 3890 Tp 3860", 3, None), 3880.0); n = len(ig.calls); ig.held = []
        b.on_tick(3891.0); self.assertIsNone(b.pos("XAUUSD")); self.assertEqual(len(ig.calls), n)


class NotCountedTests(unittest.TestCase):
    def test_a_call_ig_refuses_is_followed_but_never_scored(self):
        import tempfile as _tf
        from tradingcity.goldbot import Book
        from tradingcity.signals_tg import parse
        class FakeIG:
            place = True; last_error = None
            def __init__(self): self.refuse = False
            def market(self, s): return {"contract": 100.0, "min_size": 0.1, "scale": 1.0, "dp": 2, "min_stop": 1.0}
            def contracts(self, s, u): return 0.1
            def min_stop(self, s): return 1.0
            def open(self, s, side, units, sl, tp):
                if self.refuse: self.last_error = "IG rejected the order: Stop level exceeds Maximum Stop Distance"; return None
                self.last_error = None; return "D1"
            def move_stop(self, s, d, sl, tp): pass
            def close(self, d, s, side, units): pass
            def open_deals(self): return []
            def balance(self): return None
        ig = FakeIG(); sent = []; b = Book(__import__("pathlib").Path(_tf.mkdtemp()), notify=sent.append, broker=ig); b.state["sizes"]["XAUUSD"] = 10.0; b.state["secure"] = None
        ig.refuse = True
        b.on_signal(parse("XAUUSD SELL NOW 3620 Sl 3624 Tp 3600", 1, None), 3616.82); o = b.pos("XAUUSD")      # 11/24: IG refused, the book lost -31.80
        self.assertIn("IG did not take it", o["not_counted"]); self.assertIn("Not counted", sent[-1])
        self.assertEqual(b.state["calls"], 0)
        b.on_tick(3624.5)
        self.assertIsNone(b.pos("XAUUSD")); r = b.ledger()[-1]; self.assertTrue(r["not_counted"]); self.assertEqual(r["pnl"], -71.8)
        self.assertEqual((b.state["calls"], b.state["pnl"], b.state["losses"]), (0, 0.0, 0)); self.assertIn("Not counted", sent[-1])
        self.assertIn("✗", b.command("ledger", 3620.0))
        ig.refuse = False
        b.on_signal(parse("XAUUSD SELL NOW 3620 Sl 3624 Tp 3600", 2, None), 3616.82); b.on_tick(3599.0)      # a call IG took scores as before
        self.assertEqual((b.state["calls"], b.state["pnl"], b.state["wins"]), (1, 168.2, 1))



class SecureAfterPipsTests(unittest.TestCase):
    def test_after_n_pips_secure_waits_for_the_n_pips(self):
        import tempfile as _tf
        from tradingcity.goldbot import Book
        from tradingcity.signals_tg import parse
        s = parse("بعد تحقيق 50 نقطه امن دخولك"); self.assertEqual((s.kind, s.to_entry, s.after_pips), ("move_sl", True, 50))
        self.assertEqual(parse("اذا حققت 50 نقطه امن دخولك").after_pips, 50); self.assertIsNone(parse("شباب حققنا 90 نقطه امن دخولك").after_pips)
        sent = []; b = Book(__import__("pathlib").Path(_tf.mkdtemp()), notify=sent.append)
        # 11/25 20:08: at +23 pips the channel said "after 50 pips secure your entry" and the bot moved the stop at once
        b.on_signal(parse("XAUUSD BUY NOW 3572.54 Sl 3569 Tp 3580", 1, None), 3572.54); o = b.pos("XAUUSD")
        b.on_tick(3574.84)
        b.on_signal(s, 3574.84)
        self.assertEqual(o["sl"], 3569.0); self.assertEqual(o["secure_at"], 50); self.assertIn("once +50 pips", sent[-1])
        b.on_tick(3576.0); self.assertEqual(o["sl"], 3569.0)                                  # +35: not yet
        b.on_tick(3577.6); self.assertEqual(o["sl"], 3572.54); self.assertNotIn("secure_at", o)   # +51: stop to entry
        self.assertIn("+50 pips reached", sent[-1])
        # already past it when the message comes: at once
        b.on_signal(parse("XAUUSD BUY NOW 3572.54 Sl 3569 Tp 3580", 2, None), 3572.54); o2 = b.open_for("XAUUSD")[-1]
        b.on_tick(3578.0); b.on_signal(parse("بعد تحقيق 50 نقطه امن دخولك", 3, None), 3578.0); self.assertEqual(o2["sl"], 3572.54)


class CloseWhichTests(unittest.TestCase):
    def test_sell_from_80_is_a_call_and_close_80_closes_only_that_entry(self):
        import tempfile as _tf
        from tradingcity.goldbot import Book
        from tradingcity.signals_tg import parse
        # 11/30 05:11-05:34 Dubai: "sell from 80" was read as a close (اغلق), "sell from 90" was taken, then "close 80" closed our 90
        s = parse("بيع من 80 بس نزل سريع اول ما اغلق 5 دقائق"); self.assertEqual((s.kind, s.side, s.entry), ("entry", "SELL", 80.0))
        s2 = parse("شباب اغلق 80"); self.assertEqual((s2.kind, s2.which), ("close", 80.0))
        self.assertEqual(parse("بيع 3882 هدف اول 3879").kind, "entry"); self.assertEqual(parse("الصفقات مغليه").kind, "cancel")
        sent = []; b = Book(__import__("pathlib").Path(_tf.mkdtemp()), notify=sent.append); b.state["secure"] = None
        b.on_signal(s, 3679.5); a = b.pos("XAUUSD"); self.assertEqual((a["side"], a["posted"], a["fill"]), ("SELL", 3680.0, 3679.5))
        b.on_signal(parse("ممكن اضافه بيع من 90 كمان بنفس الاستوب 3705", 2, None), 3690.51)
        self.assertEqual(len(b.open_for("XAUUSD")), 2); c = b.open_for("XAUUSD")[-1]; self.assertEqual((c["posted"], c["sl"]), (3690.0, 3705.0))
        b.on_signal(s2, 3684.0)
        self.assertEqual([o["posted"] for o in b.open_for("XAUUSD")], [3690.0]); self.assertEqual(b.ledger()[-1]["fill"], 3679.5)   # the 80 went, the 90 stays
        b.on_signal(parse("شباب الاستوب 3682", 3, None), 3676.0); self.assertEqual(c["sl"], 3682.0)
        b.on_signal(parse("الاهداف بعد التأمين الهدف الاول 3668 الهدف التاني 3651", 4, None), 3676.0); self.assertEqual(c["tps"], [3668.0, 3651.0])
        # "close 80" when we never held the 80: ours is kept, with a note
        b.on_signal(parse("شباب اغلق 80", 5, None), 3670.0); self.assertEqual(len(b.open_for("XAUUSD")), 1); self.assertIn("kept open", sent[-1])
        # a close without a number still closes the latest, as before
        b.on_signal(parse("خرجنا", 6, None), 3670.0); self.assertEqual(b.open_for("XAUUSD"), [])
