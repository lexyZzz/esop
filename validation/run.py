"""Run from the project root with python -m validation.run."""

import csv
from dataclasses import astuple
from datetime import date
from math import isfinite
from pathlib import Path
from random import Random

from engine import Grant, analyse, unit

from .reference import CASES, Case, reference

ROOT = Path(__file__).parent
GRIDS = (64, 128, 256, 512, 1024, 2048)


def production(c):
    # Exercise the same percentage inputs, grant and tranche path as the API.
    grant = Grant(
        employee="Benchmark",
        units=1,
        start=date(2025, 1, 1),
        spot=c.spot,
        strike=c.strike,
        rate=100 * c.rate,
        vol=100 * c.vol,
        dividend=100 * c.dividend,
        term=c.term,
        vest=c.vest,
        cliff=c.vest,
        condition="Market" if c.gate else "Service",
        target=c.gate,
        multiple=c.multiple,
    )
    result = analyse(grant, grant.start)
    return result["price"], result["parts"][0]["post_vest_steps"]


def lattice(c, n):
    return unit(
        c.spot,
        c.strike,
        100 * c.rate,
        100 * c.vol,
        100 * c.dividend,
        c.term,
        c.vest,
        c.gate,
        c.multiple,
        steps=n,
    )


def stress(seed=1234, count=450):
    rng = Random(seed)
    for i in range(count):
        t = rng.choice([12, 24, 36, 60, 84, 120, 180, 240])
        v = rng.choice([1, 3, 6, 12, min(t, 36)])
        yield Case(
            f"stress-{i:03d}",
            strike=rng.choice([40, 60, 80, 100, 120, 150, 200]),
            rate=rng.choice([0.0, 0.01, 0.05, 0.1]),
            vol=rng.choice([0.10, 0.2, 0.4, 0.6, 0.8, 1.0]),
            term=t,
            vest=v,
            gate=rng.choice([0, 0, 0, 80, 100, 120, 160]),
            multiple=rng.choice([0, 0, 1.05, 1.25, 1.5, 2, 3]),
        )


def confirmation():
    # Continuous draws reserved until after grid choice, with prices in INR.
    rng = Random(918273)
    for i in range(200):
        t = rng.randint(2, 144)
        spot = rng.uniform(20, 2000)
        yield Case(
            f"confirm-{i:03d}",
            spot=spot,
            strike=spot * rng.uniform(0.6, 1.6),
            rate=rng.uniform(0.02, 0.10),
            vol=rng.uniform(0.08, 0.75),
            term=t,
            vest=rng.randint(1, min(96, t)),
            gate=spot * rng.uniform(0.7, 1.6) if i % 2 else 0,
            multiple=rng.uniform(1.01, 3.0) if i % 3 else 0,
        )


def tolerance(c, ref):
    return max(0.0002 * c.spot, 0.0025 * ref)


def evaluate(c):
    ref = reference(c)
    actual, n = production(c)
    err = abs(actual - ref)
    tol = tolerance(c, ref)
    if not all(map(isfinite, (ref, actual, tol))):
        raise ArithmeticError(f"Nonfinite value for {c.name}")
    return dict(
        **vars(c),
        method=c.method,
        reference=ref,
        steps=n,
        price=actual,
        absolute_error=err,
        tolerance=tol,
        passed=err <= tol,
    )


def named():
    with (ROOT / "baseline.csv").open(newline="") as f:
        for c, old in zip(CASES, csv.reader(list(f)[1:]), strict=True):
            if (old[0], *map(float, old[1:10])) != astuple(c):
                raise ValueError(f"Changed baseline case {c.name}")
            row = evaluate(c)
            row["original"] = old[12]
            row["original_pass"] = (
                old[12] != "invalid"
                and abs(float(old[12]) - row["reference"]) <= row["tolerance"]
            )
            row["reference_drift"] = (
                abs(row["reference"] - reference(c, 600))
                if c.method.endswith("FD")
                else 0
            )
            for n in GRIDS:
                row[f"n{n}"] = lattice(c, n)
            row["grid_drift"] = abs(row["n2048"] - row["n1024"])
            row["passed"] &= (
                max(row["reference_drift"], row["grid_drift"]) <= 0.0001 * c.spot
            )
            row["passed"] &= abs(row["n2048"] - row["reference"]) <= row["tolerance"]
            yield row


def save(rows, name):
    with (ROOT / name).open("w", encoding="utf-8", newline="") as out:
        w = csv.DictWriter(out, fieldnames=list(rows[0]), lineterminator="\n")
        w.writeheader()
        w.writerows(rows)


def main():
    checks = list(named())
    other = [evaluate(c) for c in stress()]
    confirm = [evaluate(c) for c in confirmation()]
    save(checks, "benchmarks.csv")
    save(other, "stress.csv")
    save(confirm, "confirmation.csv")
    print(
        "Original four-step prices within tolerance:",
        sum(x["original_pass"] for x in checks),
        "of",
        len(checks),
    )
    for rows, label in (
        (checks, "Benchmarks"),
        (other, "Stress"),
        (confirm, "Confirmation"),
    ):
        worst = max(rows, key=lambda x: x["absolute_error"])
        print(
            f"{label}: {sum(x['passed'] for x in rows)}/{len(rows)}. Largest absolute error {worst['absolute_error']:.7f} INR ({worst['name']})"
        )
    for key in ("reference_drift", "grid_drift"):
        print(key, max(x[key] for x in checks))
    failures = [x["name"] for x in checks + other + confirm if not x["passed"]]
    if failures:
        raise SystemExit("Failed benchmarks: " + ", ".join(failures))


if __name__ == "__main__":
    main()
