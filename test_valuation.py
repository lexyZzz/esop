"""Regression and property tests that require only the app dependencies."""

from datetime import date
from itertools import product
from math import exp, isfinite
from unittest import TestCase

from engine import Grant, analyse, bs, native, unit

START = date(2024, 2, 29)


def price(s=100, k=100, r=5, sig=30, q=0, t=60, v=12, gate=0, m=0):
    return unit(s, k, r, sig, q, t, v, gate, m)


class Valuation(TestCase):
    def test_saved_independent_reference_prices(self):
        # Frozen from validation/reference.py, independently of engine.bs.
        for args, expected in [
            ({"t": 1, "v": 1, "sig": 20}, 2.51206708604),
            ({"t": 12, "sig": 20}, 10.45058357219),
            ({"q": 12}, 13.338654),
            ({"m": 2}, 32.69294297),
            ({"gate": 120}, 18.58409495253),
            ({"m": 2, "gate": 120}, 16.4057016195),
            ({"m": 2, "gate": 90, "q": 12}, 11.24568612),
            ({"v": 1, "k": 165, "r": 10, "sig": 1, "gate": 100}, 0.853221107),
        ]:
            with self.subTest(args=args):
                self.assertAlmostEqual(price(**args), expected, delta=0.02)

    def test_optimal_call_without_dividends(self):
        for strike in (75, 100, 125):
            g = Grant(
                employee="A",
                units=100,
                start=START,
                spot=100,
                strike=strike,
                rate=5,
                vol=30,
                term=60,
                multiple=0,
            )
            for v in (1, 12, 36, 59, 60):
                self.assertAlmostEqual(price(k=strike, v=v), bs(g), delta=0.02)

    def test_delaying_exercise_on_dividend_stock(self):
        values = [price(v=v, q=12) for v in (1, 12, 24, 36, 48, 60)]
        self.assertEqual(values, sorted(values, reverse=True))
        self.assertGreater(values[0] - values[-1], 3)

    def test_barrier_is_observed_at_vesting_only(self):
        # A spot below the target today does not disqualify the grant.
        vals = [price(gate=g) for g in [0, 90, 100, 120, 150]]
        self.assertEqual(vals, sorted(vals, reverse=True))
        self.assertGreater(vals[-1], 0)
        # A small move in the target should have a small but nonzero effect.
        self.assertTrue(0 < price(gate=120) - price(gate=120.01) < 0.01)

    def test_forced_exercise(self):
        vals = [price(m=m) for m in (1, 1.1, 1.5, 2, 0)]
        self.assertEqual(vals, sorted(vals))
        self.assertAlmostEqual(vals[0], price(t=12), places=9)
        # If the gate already exceeds the trigger, all qualifiers exercise at vest.
        self.assertAlmostEqual(price(gate=160, m=1.5), price(t=12, gate=160), places=9)

    def test_no_arbitrage_and_finite_extremes(self):
        for v, sig, r, q, m in product(
            (1, 120), (1, 200), (0, 30), (0, 30), (0, 1.01, 20)
        ):
            value = price(v=v, sig=sig, r=r, q=q, m=m, t=240)
            self.assertTrue(isfinite(value))
            self.assertGreaterEqual(value, 0)
            self.assertLessEqual(value, 100 * exp(-q * v / 1200) + 1e-7)
            self.assertGreaterEqual(value + 1e-7, price(v=v, t=v, sig=sig, r=r, q=q))

    def test_scale_invariance(self):
        for m in (0, 1.5, 2):
            self.assertAlmostEqual(
                price(s=500, k=500, gate=600, m=m), 5 * price(gate=120, m=m), places=8
            )

    def test_invalid_native_inputs(self):
        for v, n, sig in (
            (-1, 10, 0.2),
            (61, 100, 0.2),
            (12, 0, 0.2),
            (12, 2401, 0.2),
            (1, 50, 0),
            (1, 50, float("nan")),
        ):
            self.assertLess(native(100, 100, 0.05, sig, 0, 60, v, 0, 0, n), 0)

    def test_weighted_grant_and_service_cost(self):
        g = Grant(
            employee="Test",
            units=101,
            spot=100,
            strike=100,
            start=START,
            rate=5,
            vol=30,
            multiple=2,
            vest=36,
            term=60,
            cliff=12,
            step=12,
            forfeiture=10,
        )
        a = analyse(g, START)
        self.assertEqual([p["units"] for p in a["parts"]], [33, 34, 34])
        expected = [qty * price(v=12 * y, m=2) for y, qty in enumerate([33, 34, 34], 1)]
        self.assertAlmostEqual(a["price"] * 101, sum(expected))
        cost = sum(raw * 0.9**y for y, raw in enumerate(expected, 1))
        self.assertAlmostEqual(a["cost"], cost, delta=0.0051)
        b = analyse(g.model_copy(update={"forfeiture": 100}), START)
        self.assertEqual(b["value"], a["value"])
        self.assertEqual(b["cost"], 0)
        self.assertAlmostEqual(
            a["schedule"][11]["cumulative"],
            sum(raw * 0.9**y / y for y, raw in enumerate(expected, 1)),
            delta=0.0051,
        )
