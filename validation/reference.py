"""External reference prices. No dependency on Vestly or its tree."""

from dataclasses import dataclass
from functools import lru_cache
from math import exp, inf, log, pi, sqrt

import numpy as np
import QuantLib as ql
from scipy.integrate import quad, simpson
from scipy.linalg import solve_banded


@dataclass(frozen=True)
class Case:
    name: str
    spot: float = 100
    strike: float = 100
    rate: float = 0.05
    vol: float = 0.30
    dividend: float = 0
    term: int = 60
    vest: int = 12
    gate: float = 0
    multiple: float = 0

    @property
    def method(self):
        if self.vest == self.term:
            return "terminal integral"
        if self.dividend and self.multiple:
            return "mixed FD"
        if self.dividend:
            return "American FD"
        if self.multiple:
            return "barrier integral"
        return "vest integral" if self.gate else "European analytic"


CASES = (
    Case("ATM 1 month", vol=0.20, term=1, vest=1),
    Case("ATM 1 year", vol=0.20, term=12),
    Case("European equivalent"),
    Case("Short OTM", strike=120, vol=0.25, term=6, vest=1),
    Case("Long ITM", strike=55, vol=0.45, term=120, vest=48),
    Case("Zero rate", rate=0),
    Case("Low vol high carry", rate=0.10, vol=0.01),
    Case("Dividend expiry", dividend=0.07, term=36, vest=36),
    Case("American 1m", dividend=0.12, vest=1),
    Case("American 12m", dividend=0.12),
    Case("American 48m", dividend=0.12, vest=48),
    Case("American ITM", strike=70, dividend=0.08, vest=24),
    Case("Expiry target", term=12, gate=120, vol=0.20),
    Case("Target at spot", gate=100),
    Case("Target above spot", gate=120),
    Case("High target", gate=170, vest=24),
    Case("Target below strike", gate=90, vest=6),
    Case("Trigger 1x", multiple=1),
    Case("Trigger 1.1x", multiple=1.1),
    Case("Trigger 1.5x", multiple=1.5),
    Case("Trigger 2x", multiple=2),
    Case("Target and trigger", gate=120, multiple=2),
    Case("Target beyond trigger", gate=160, multiple=1.5),
    Case(
        "Default scale", spot=500, strike=250, rate=0.065, vol=0.35, term=84, multiple=2
    ),
    Case("Dividend and trigger", dividend=0.035, multiple=1.6, gate=110),
    Case("Dividend and gate", dividend=0.12, multiple=2, gate=90),
    Case("Near forward strike", strike=165, rate=0.10, vol=0.01, vest=1, gate=100),
)


def process(c, today, quote):
    dc = ql.Thirty360(ql.Thirty360.European)

    def flat(y):
        return ql.YieldTermStructureHandle(ql.FlatForward(today, y, dc, ql.Continuous))

    return ql.BlackScholesMertonProcess(
        ql.QuoteHandle(quote),
        flat(c.dividend),
        flat(c.rate),
        ql.BlackVolTermStructureHandle(
            ql.BlackConstantVol(today, ql.NullCalendar(), c.vol, dc)
        ),
    )


@lru_cache(None)
def reference(c, resolution=1200):
    previous = ql.Settings.instance().evaluationDate
    try:
        return _value(c, resolution)
    finally:
        ql.Settings.instance().evaluationDate = previous


def _value(c, resolution):
    if c.method == "mixed FD":
        return mixed_fd(c, resolution)
    # Day 1 with a 30/360 counter reproduces the engine's month / 12 horizon.
    today = ql.Date(1, 1, 2025)
    ql.Settings.instance().evaluationDate = today
    expiry = today + ql.Period(c.term, ql.Months)
    start = today + ql.Period(c.vest, ql.Months)
    quote = ql.SimpleQuote(c.spot)
    underlying = process(c, today, quote)
    payoff = ql.PlainVanillaPayoff(ql.Option.Call, c.strike)
    if c.method == "American FD":
        if c.gate or c.multiple:
            raise ValueError(
                "FD reference covers unrestricted American exercise after vest only"
            )
        option = ql.VanillaOption(payoff, ql.AmericanExercise(start, expiry))
        option.setPricingEngine(
            ql.FdBlackScholesVanillaEngine(underlying, resolution, resolution, 4)
        )
        return option.NPV()
    if c.method == "European analytic":
        option = ql.VanillaOption(payoff, ql.EuropeanExercise(expiry))
        option.setPricingEngine(ql.AnalyticEuropeanEngine(underlying))
        return option.NPV()

    # Condition on S at vest. For q=0, exercise before expiry can only be
    # forced. A first hit pays B-K, just like an up-and-out with cash rebate.
    t = c.vest / 12
    mu = log(c.spot) + (c.rate - c.dividend - 0.5 * c.vol**2) * t
    sd = c.vol * sqrt(t)
    trigger = c.multiple * c.strike if c.multiple else inf
    if start < expiry:
        ql.Settings.instance().evaluationDate = start
        post = process(c, start, quote)
        if c.multiple:
            option = ql.BarrierOption(
                ql.Barrier.UpOut,
                trigger,
                trigger - c.strike,
                payoff,
                ql.EuropeanExercise(expiry),
            )
            option.setPricingEngine(ql.AnalyticBarrierEngine(post))
        else:
            option = ql.VanillaOption(payoff, ql.EuropeanExercise(expiry))
            option.setPricingEngine(ql.AnalyticEuropeanEngine(post))

    def integrand(z):
        s = exp(mu + sd * z)
        if start == expiry or s >= trigger:
            price = max(0, s - c.strike)
        else:
            quote.setValue(s)
            price = option.NPV()
        return price * exp(-z * z / 2) / sqrt(2 * pi)

    lower = max(-12, (log(c.gate) - mu) / sd) if c.gate else -12
    upper = 12 + sd
    if lower >= upper:
        return 0.0
    breaks = [(log(level) - mu) / sd for level in (c.strike, trigger)]
    result, error = quad(
        integrand,
        lower,
        upper,
        points=[z for z in breaks if lower < z < upper],
        epsabs=1e-10,
        epsrel=1e-11,
    )
    if error > 1e-7:
        raise ArithmeticError("Quadrature did not converge")
    return exp(-c.rate * t) * result


def mixed_fd(c, n):
    """Independent backward Euler obstacle solver on a uniform rupee grid."""
    # Dirichlet boundaries are zero at S=0 and immediate exercise at B.
    limit = c.multiple * c.strike
    stock = np.linspace(0, limit, n + 1)
    payoff = np.maximum(stock - c.strike, 0)
    values = payoff.copy()
    dt = (c.term - c.vest) / (12 * n)
    j = np.arange(1, n, dtype=float)
    diffusion = 0.5 * dt * (c.vol * j) ** 2
    drift = 0.5 * dt * (c.rate - c.dividend) * j
    band = np.zeros((3, n - 1))
    band[0, 1:] = -(diffusion + drift)[:-1]
    band[1] = 1 + 2 * diffusion + dt * c.rate
    band[2, :-1] = -(diffusion - drift)[1:]
    for _ in range(n):
        rhs = values[1:-1].copy()
        rhs[-1] += (diffusion[-1] + drift[-1]) * payoff[-1]
        continuation = solve_banded((1, 1), band, rhs, check_finite=False)
        values[1:-1] = np.maximum(payoff[1:-1], continuation)
    # Integrate the vest-date payoff on a normal grid. Above the trigger
    # exercise at the actual share price, even if it already exceeds B.
    t = c.vest / 12
    mu = log(c.spot) + (c.rate - c.dividend - 0.5 * c.vol**2) * t
    sd = c.vol * sqrt(t)
    z = np.linspace((log(c.gate) - mu) / sd if c.gate else -12, 12 + sd, 16 * n + 1)
    s = np.exp(mu + sd * z)
    f = np.where(s >= limit, s - c.strike, np.interp(s, stock, values))
    return float(exp(-c.rate * t) * simpson(f * np.exp(-z * z / 2), x=z) / sqrt(2 * pi))
