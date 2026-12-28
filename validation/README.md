# Week 1 · Vestly valuation validation

**Decision — use v2 for further evaluation.** The [original engine](https://github.com/lexyZzz/esop/commit/36ddcea24ba508dee202e835ef56a2b4493c3273) missed the price tolerance on 18 of 27 selected cases. Two of the 18 returned an invalid probability. Version 2 passed the price and convergence checks below. These are numerical checks of specified assumptions. A reviewer still needs to approve the inputs and match the award's legal terms to the model.

## What changed in rupees

Consider 10,000 calls with spot and strike ₹100, a 5% continuously compounded rate, 30% annual volatility, no dividends and a five-year term. The options vest at one year if the share price is at least ₹120 then. There is no forced-exercise threshold.

| Valuation | Per option | 10,000 options |
|---|---:|---:|
| Original at four steps per month | ₹16.904820 | ₹1,69,048.20 |
| Original at eight steps per month | ₹20.070675 | ₹2,00,706.75 |
| Independent integration | ₹18.584095 | ₹1,85,840.95 |
| Revised default | ₹18.586562 | ₹1,85,865.62 |

The original default understated the reference by ₹16,792.75. The revised difference is +₹24.67. The prior grid sometimes assigned an entire stock-price node to the wrong side of a discontinuity relative to a continuous distribution. Increasing the step count alone did not reliably reduce the error. The revised method integrates only the portion of each interval that qualifies. It places a forced-exercise threshold exactly on a node. It also matches the first two risk-neutral stock moments, including in low-volatility and high-carry cases.

## Results

| Test set | Passed | Largest absolute difference per option | Largest difference as basis points of spot |
|---|---:|---:|---:|
| [Named benchmarks](benchmarks.csv) | 27 / 27 | ₹0.011970 | 1.197 |
| [Development stress draws](stress.csv) | 450 / 450 | ₹0.075509 | 7.551 |
| [Fresh confirmation draws](confirmation.csv) | 200 / 200 | ₹0.694280 | 3.815 |

The development set used seed 1234 with 449 distinct parameter combinations in 450 draws. The confirmation set used seed 918273 and continuous price, yield and volatility inputs after the grid was chosen. The two randomized sets use zero dividend yield. The named cases include positive dividends and mixed exercise rules. Counts describe this suite only.

**Price tolerance.** Absolute error must be no more than the larger of 0.02% of spot and 0.25% of the reference option price. This engineering threshold limits unstable relative tests for near-zero values. It is not an accounting materiality threshold. Scale the per-option error by grant size before relying on a result. For example, the largest confirmation difference of ₹0.694280 on a ₹893.26 option is about ₹69,428 over 100,000 options. The suite does not establish a uniform error bound.

**Convergence.** Each named case is also priced with 64, 128, 256, 512, 1,024 and 2,048 post-vest steps. The 2,048-step value must meet the price tolerance. The final grid change and the independent finite-difference reference change must each be at most 0.01% of spot. The largest observed changes were ₹0.002506 for the lattice and ₹0.006292 for the reference. Exact reductions do not require a grid. Convergence need not be monotone. The [frozen original results](baseline.csv) use 1, 2, 4, 8 and 16 steps **per month over the full term**, so the step labels differ between versions.

## Independent references

[reference.py](reference.py) does not import Vestly. It uses QuantLib 1.44.1, SciPy 1.18.1 and Python 3.13. Month fractions use the first of the month on a European 30/360 clock.

| Award | Independent computation |
|---|---|
| Optimal exercise, no gate, zero dividend yield | QuantLib analytical European call. With nonnegative rates, early exercise adds no value here. |
| Vesting at maturity | Direct quadrature of the gated terminal payoff, including dividend yield. |
| American with dividends and a vesting lock | QuantLib finite-difference American engine with the first exercise date at vest. Compare 600 and 1,200 time and space nodes. |
| Zero-dividend gate | Integrate the conditional QuantLib European price above the vest-date target. |
| Zero-dividend trigger, with or without gate | Integrate a QuantLib up-and-out call below the threshold. A hit pays a cash rebate equal to threshold minus strike. Paths already above it at vest receive actual intrinsic value. |
| Dividends, gate and trigger together | Separate backward Euler solver on a uniform stock-price grid with an exercise obstacle, immediate-exercise upper boundary and Simpson integration over vesting outcomes. Compare 600 and 1,200 grids. |

The independent checks use different numerical methods under the same economic model. They cannot validate employee behavior, peer selection, projected forfeiture or a particular company's volatility.

## Mathematical assumptions

Let S be spot, K strike, T the model horizon in years and v the vest date in years since grant. The stock follows risk-neutral geometric Brownian motion with flat continuously compounded rate r, continuous dividend yield q and volatility σ. Annual percentages in the app are divided by 100 once. The validation CSV files use annual decimals. The input horizon determines the right-hand endpoint of exercise. Confirm whether shortening it as well as imposing a trigger would count early exercise twice.

1. At vest, log stock is normal with mean μ = log(S) + (r − q − σ²/2)v and standard deviation s = σ√v. Exercise is prohibited before vest. A price gate H is tested once per tranche at vest.
2. At expiration the payoff is max(stock − K, 0). With N post-vesting steps, Δt = (T − v)/N. Write a = (r − q)Δt. Reciprocal factors u = exp(h) and d = exp(−h) solve 2 cosh(h) = exp(a + σ²Δt) + exp(−a). Set p = (exp(a) − d)/(u − d). This gives E[factor] = exp(a) and E[factor²] = exp(2a + σ²Δt), since each factor x satisfies x² = (u + d)x − 1. This differs from the original CRR step size.
3. Discount the probability-weighted continuation by exp(−rΔt). Take the larger of intrinsic and continuation from vest onward. A positive multiple m forces exercise at stock ≥ mK even if waiting is more valuable. The grid approximates a continuously observed trigger. A 1× trigger gives zero proceeds upon a later continuous crossing from below. A model observed only on specified trading dates would differ.
4. Integrate the vest-date value, linearly interpolated in stock, over qualifying prices. For a line A·stock + B on an interval with clipped standardized log-price endpoints l and h, its grant-date contribution is A·S·exp(−qv)·[Φ(h−s)−Φ(l−s)] + B·exp(−rv)·[Φ(h)−Φ(l)]. The grid covers at least nine standard deviations for probability and stock-weighted mass. When v = T, m = 1 or the gate forces immediate exercise for every qualifying outcome, integrate the truncated intrinsic payoff directly.
5. Default N is the larger of 384, ten steps per remaining month and ceil(1.25·(T−v)·((r−q)/σ)²), capped at 2,400. This is a numerical policy, not a universal accuracy guarantee. Model output records the engine and step count per tranche. Zero steps indicates an exact reduction.
6. Grant fair value is the sum of each tranche's integer quantity times its unit price. The cumulative quantity at month j is floor(total units × j / vesting months) on scheduled dates. Service and non-market performance estimates affect expected expense separately. Tests cover tranche reconciliation, forfeiture invariance, exercise ordering, date boundaries, invalid inputs, extreme yields and scale invariance. The full accounting policy and cap table remain outside this validation.

For background, see the [original binomial pricing paper by Cox, Ross and Rubinstein](https://bpb-us-w2.wpmucdn.com/u.osu.edu/dist/7/36891/files/2017/07/CRR79-1yy8av8.pdf) and [Ind AS 102, Appendix B on vesting restrictions and early exercise](https://www.mca.gov.in/Ministry/pdf/IndAS102_2019.pdf#page=23). The stock moment choice and the numerical tolerances are implementation decisions.

## Reproduce

Run from the project root. Stop any process using the v2 library before rebuilding it on Windows. QuantLib and SciPy are needed only for the independent comparisons.

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements-validation.txt
.\.venv\Scripts\python.exe build.py
.\.venv\Scripts\python.exe -m unittest -v
.\.venv\Scripts\python.exe -m validation.run
```

The last command rewrites the three results CSV files and exits unsuccessfully on a failed threshold. The baseline CSV is a static snapshot of commit 36ddcea. Its fields are checked against the named case definitions. To recreate the original columns, use the original compiled price function with the nine decimal inputs from each row followed by the substeps per month. An original return of −1 is recorded as invalid.

Before financial use, reconcile actual grant agreements, confirm monitoring and exercise behavior, and compare a real portfolio with independently reviewed values. Keep earlier reports and their inputs because recalculating existing grants with v2 may change reported fair values and expense forecasts.
