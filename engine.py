"""Equity-settled grant pricing and employee service-cost projections."""

import ctypes as c
import sys
from calendar import monthrange
from datetime import date
from functools import lru_cache
from math import ceil, erfc, exp, isfinite, log, sqrt
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

VERSION = "Moment-matched binomial v2"
LIB = Path(__file__).with_name(
    "lattice_v2.dll" if sys.platform == "win32" else "lattice_v2.so"
)
native = c.CDLL(str(LIB)).vest_price
native.argtypes = [c.c_double] * 5 + [c.c_int] * 2 + [c.c_double] * 2 + [c.c_int]
native.restype = c.c_double


def shift(day, m):
    y, mm = divmod(day.year * 12 + day.month - 1 + m, 12)
    return date(y, mm + 1, min(day.day, monthrange(y, mm + 1)[1]))


class Grant(BaseModel):
    model_config = ConfigDict(
        str_strip_whitespace=True, extra="forbid", allow_inf_nan=False
    )
    employee: str = Field(min_length=1, max_length=80)
    department: str = Field(default="Engineering", min_length=1, max_length=50)
    scheme: str = Field(default="ESOP 2026", min_length=1, max_length=50)
    start: date = Field(ge=date(1990, 1, 1), le=date(2080, 1, 1))
    units: int = Field(gt=0, le=100000000)
    spot: float = Field(ge=1e-8, le=1e7)
    strike: float = Field(ge=1e-8, le=1e7)
    rate: float = Field(default=6.5, ge=0, le=30)
    dividend: float = Field(default=0, ge=0, le=30)
    vol: float = Field(default=35, ge=1, le=200)
    multiple: float = Field(default=2, ge=0, le=20)
    term: int = Field(default=84, ge=1, le=240)
    vest: int = Field(default=48, ge=1, le=120)
    cliff: int = Field(default=12, ge=0, le=120)
    step: Literal[1, 3, 6, 12] = 12
    condition: Literal["Service", "Market", "Performance"] = "Service"
    target: float = Field(default=0, ge=0, le=1e9)
    probable: bool = True
    forfeiture: float = Field(default=5, ge=0, le=100)
    revision: date | None = None
    revised: float | None = Field(default=None, ge=0, le=100)
    departure: date | None = None
    cohort: str = Field(default="", max_length=150)

    @model_validator(mode="after")
    def check(self):
        if self.cliff > self.vest or self.term < self.vest:
            raise ValueError("Require cliff ≤ vesting period ≤ model term.")
        if self.multiple and self.multiple < 1:
            raise ValueError("Exercise multiple must be zero or at least 1.")
        if self.condition == "Market" and not self.target:
            raise ValueError("Enter a positive vest-date share price target.")
        if (self.revision is None) != (self.revised is None):
            raise ValueError("Enter both revision date and new forfeiture rate.")
        if self.revision and not self.start <= self.revision <= shift(
            self.start, self.vest
        ):
            raise ValueError("Revision must fall within the vesting period.")
        if self.departure and self.departure < self.start:
            raise ValueError("Departure precedes grant date.")
        return self


def grid_size(rate, vol, dividend, term, vest):
    # Refine for long terms and large drift relative to volatility.
    months = term - vest
    minimum = ceil(1.25 * months / 12 * ((rate - dividend) / vol) ** 2)
    return min(2400, max(384, 10 * months, minimum))


@lru_cache(60000)
def unit(spot, strike, rate, vol, dividend, term, vest, gate, multiple, *, steps=None):
    if steps is None:
        steps = grid_size(rate, vol, dividend, term, vest)
    if not 1 <= steps <= 2400:
        raise ValueError("Use between 1 and 2400 post-vest steps.")
    v = native(
        spot,
        strike,
        rate / 100,
        vol / 100,
        dividend / 100,
        term,
        vest,
        gate,
        multiple,
        steps,
    )
    if not isfinite(v) or v < 0:
        raise ValueError(
            "Invalid lattice inputs or probability. Check volatility, yields and grid size."
        )
    return v


def bs(g):
    t = g.term / 12
    s = g.vol / 100 * sqrt(t)
    d = (log(g.spot / g.strike) + (g.rate - g.dividend) * t / 100) / s + s / 2

    def normal(x):
        return erfc(-x / sqrt(2)) / 2

    return g.spot * exp(-g.dividend * t / 100) * normal(d) - g.strike * exp(
        -g.rate * t / 100
    ) * normal(d - s)


def tranches(g):
    last = 0
    for m in [*range(g.cliff or g.step, g.vest, g.step), g.vest]:
        count = g.units * m // g.vest - last
        last += count
        if not count:
            continue
        value = unit(
            g.spot,
            g.strike,
            g.rate,
            g.vol,
            g.dividend,
            g.term,
            m,
            g.target if g.condition == "Market" else 0,
            g.multiple,
        )
        yield m, shift(g.start, m), count, value


def analyse(g, asof, policy="Ind AS 102", curve=None):
    # Each month is booked on the service anniversary. Estimates are fixed at
    # each cutoff, with cumulative catch-up for revised rates and actual exits.
    parts = list(tranches(g))
    fv = sum(q * v for m, day, q, v in parts)
    vested = lost = 0
    rows = []
    for m, day, q, v in parts:
        if g.departure and g.departure < day and g.departure <= asof:
            lost += q
        elif day <= asof:
            vested += q
        rows.append(
            {
                "month": m,
                "date": day.isoformat(),
                "units": q,
                "post_vest_steps": 0
                if m == g.term
                or g.multiple == 1
                or (
                    g.condition == "Market"
                    and g.multiple > 0
                    and g.target >= g.multiple * g.strike
                )
                else grid_size(g.rate, g.vol, g.dividend, g.term, m),
                "price": v,
                "value": v * q,
            }
        )
    schedule = []
    last = 0
    last_costs = [0.0] * len(parts)
    straight = policy == "ASC 718 · straight" and g.condition == "Service"
    for k in range(1, g.vest + 1):
        when = shift(g.start, k)
        total = floor = prior_total = prior_floor = 0
        for index, (m, day, q, v) in enumerate(parts):
            cutoff = min(day, when)
            if g.departure and g.departure <= cutoff and g.departure < day:
                survival = 0
            elif day <= min(asof, when) or policy == "ASC 718 · actual":
                survival = 1
            elif g.revision and g.revision <= min(day, when):
                survival = (1 - g.revised / 100) ** (m / 12)
            else:
                survival = curve[m] if curve else (1 - g.forfeiture / 100) ** (m / 12)
            if g.condition == "Performance" and not g.probable:
                survival = 0
            cost = q * v * survival
            if k >= m:
                floor += cost
            fraction = min(1, k / (g.vest if straight else m))
            total += cost * fraction
            prior_total += last_costs[index] * fraction
            if k >= m:
                prior_floor += last_costs[index]
            last_costs[index] = cost
            if k == g.vest:
                rows[index]["expected"] = cost
        current = round(max(floor, total), 2)
        schedule.append(
            {
                "date": when.isoformat(),
                "amount": round(current - last, 2),
                "true_up": round(current - round(max(prior_floor, prior_total), 2), 2)
                if k > 1
                else 0,
                "cumulative": current,
            }
        )
        last = current
    return {
        "engine": VERSION,
        "price": fv / g.units,
        "value": fv,
        "cost": last,
        "vested": vested,
        "forfeited": lost,
        "unvested": g.units - vested - lost,
        "parts": rows,
        "schedule": schedule,
    }


def compare(g, asof):
    def scenario(**changes):
        return analyse(Grant(**(g.model_dump() | changes)), asof)

    return dict(
        **analyse(g, asof),
        benchmark=bs(g),
        alternatives=[
            {
                "label": label,
                "price": r["price"],
                "cost": r["cost"],
                "year1": r["schedule"][min(12, g.vest) - 1]["cumulative"],
            }
            for label, r in [
                ("Cliff only", scenario(cliff=g.vest)),
                ("Monthly", scenario(step=1)),
                ("Quarterly", scenario(step=3)),
                ("Annual", scenario(step=12)),
            ]
        ],
        sensitivity=[
            {"vol": vol, "term": term, "price": scenario(vol=vol, term=term)["price"]}
            for vol in sorted({max(1, g.vol - 5), g.vol, min(200, g.vol + 5)})
            for term in sorted(
                {max(g.vest, g.term - 12), g.term, min(240, g.term + 12)}
            )
        ],
    )
