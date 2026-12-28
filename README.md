# Vestly

A local ESOP valuation and planning application for equity-settled employee options. The React dashboard uses FastAPI and a C++17 pricing library. All amounts are INR. Fiscal years run from April to March.

## Start on Windows

Open [Vestly](http://127.0.0.1:8043). To start it again after a reboot, run `.\start.ps1` from the project directory. The first run in a fresh copy uses Python 3.13 and the compiled frontend committed under public. If rebuilding the interface, use Node.js 24, `npm.cmd ci` and `npm.cmd run build`. Stop the running server before rebuilding the DLL with `.\.venv\Scripts\python.exe build.py`.

The existing environment uses the machine's Python packages plus project dependencies. A clean Python environment can be prepared with the following commands.

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe build.py
.\start.ps1
```

## Walkthrough

1. Aster Labs is a demo with 148 synthetic grants. The workspace selector switches to a separate empty company register. Use Settings to change the displayed company name and the expense policy. These two preferences and the cap table scenario stay in browser storage.
2. In Grants, download the CSV template from Import. Use one row per grant, with unique employee display names or pseudonymous employee identifiers. Required fields are employee, start, units, spot and strike. Remove the example row. CSV and the first worksheet of an XLSX file are supported. Dates use YYYY-MM-DD. Import appends rows and validates the whole batch before committing. Repeated uploads create new grants.
3. The annual rates are entered as percentages. A step of 1, 3, 6 or 12 represents the number of months between tranches after a cliff. Enter a departure to cancel remaining service rights. Enter a revision date and revised annual rate for a cumulative adjustment. Editing the original terms replaces the working assumptions. Earlier saves are available under Audit log.
4. Valuation compares schedules, term and volatility. To calculate a peer volatility proxy, upload a CSV containing symbol, date and close for each trading day. Supply adjusted positive closes of relevant listed peers in consistent units. The app uses each peer's last 24 months, annualizes the sample standard deviation of daily log returns by √252 and takes an equal-weight mean. Check for missing days and corporate actions before use. Input the matching continuously compounded yield manually.
5. Expenses shows the full fiscal-year forecast, including future months, with true-ups included in each quarterly debit or credit. An individual grant has a monthly CSV. The dashboard compares total granted options, grant-date fair value and unique names to the corresponding prior-year cutoff. FY expense compares full fiscal years. The miniature charts show monthly activity. Prior cutoffs recalculate from current records. They are not locked historical ledgers.
6. Cap table simulates gross issuance, a new financing and a fully allocated pool. The exercise percentage applies to service-vested options plus the accelerated portion of unvested options. The ceiling limits the dilution from all new shares together. Exit proceeds are pro rata before preferences, tax and exercise cash. The starting balances are illustrative in both workspaces and must be replaced.
7. Export provides a PDF, grant register CSV and full calculation JSON. PDF runs and grant changes are logged. Download the audit JSON for stored inputs, model curves and outputs. Preview calculations, browser-only simulations, settings and client-side downloads do not create audit events.

## Numerical validation

See the [Week 1 validation report](validation/README.md) for the assumptions, numerical tolerances, comparison against the original engine and reproducible checks. Run `python build.py` in the project environment when switching to this branch. The new library has a separate filename. Restart the application to load it. Recalculated values can differ from earlier reports. Retain the version and inputs of any report used for review.

## Model basis and limits

- Version 2 integrates the risk-neutral lognormal share distribution at vesting. A moment-matched binomial tree handles exercise after vesting, with 384–2,400 steps when needed. Exercise maximizes intrinsic versus continuation value below a positive forced-exercise threshold. Zero disables that threshold. Monitoring is modeled as continuous. The horizon is supplied by the user. Avoid double-counting shortened life when choosing the horizon and trigger. The Black–Scholes comparison ignores early exercise and vesting.
- A market gate is evaluated only at each vesting date. Failure alone does not trigger a cost reversal. Relative TSR, anytime barriers, modifications, cash settlement and repricing require separate valuation. Performance uses one binary probable outcome for all tranches. Status and dilution track service vesting and assume other conditions are met. Actual exercise, expiry and post-termination windows are not tracked.
- Service survival affects expected quantity separately from grant-date unit fair value. Manual survival at month m is (1 − annual rate)^(m/12). The cumulative monthly calculation replaces estimates with actual service upon reaching vest. Estimates at a revision apply to the original term of each remaining tranche. The true-up column compares the revised cumulative amount with the old estimate at the same service anniversary. Timing uses monthly anniversaries without daily proration.
- The default graded policy treats each tranche separately. ASC 718 straight-line applies a vested-cost floor to service-only awards. ASC 718 actual uses graded recognition and records service forfeitures as they occur. Estimates require accounting review before posting. Reference material includes [Ind AS 102, paragraphs 19–21](https://www.mca.gov.in/Ministry/pdf/IndAS102_2019.pdf), [ASC 718 guidance on forfeiture elections](https://dart.deloitte.com/USDART/home/publications/archive/deloitte-publications/heads-up/2016/fasb-simplifies-accounting-for-share-based) and [graded vesting guidance](https://dart.deloitte.com/USDART/home/publications/archive/deloitte-publications/heads-up/2018/fasb-simplifies-accounting-for-share-based).

## Forfeiture pipeline

The running app needs no ML libraries. To train, install requirements-ml.txt. In the tested Windows Python 3.13 environment the ECOS solver lacks a compatible wheel. The Cox PH and random forest paths work with the following installation. Other scikit-survival estimators that require ECOS are unavailable with this workaround.

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements-ml.txt
.\.venv\Scripts\python.exe -m pip install --no-deps scikit-survival==0.28.0
.\.venv\Scripts\python.exe survival.py
.\.venv\Scripts\python.exe survival.py private/history.csv 2026-03-31 model.json
```

The no-argument run regenerates example_history.csv and sample_model.json. Use the CSV as the schema for your own local data. Supply one row per employee-grant pair. Use grant-date tenure, vest and cliff in months, salary in INR per year, historical prior grant count, and an optional forfeited date. The first of forfeiture, full vest and cutoff ends observation. Forfeiture at full vest is censored. Remove future grants. The training guard requires 100 observations, at least 15 events and 15 censored records. Those minimums do not establish statistical reliability.

Five stratified outer folds group by employee. Three inner folds choose the max_features setting from 0.5 and 1.0 for a 200-tree forest with a minimum of 12 samples per leaf. Predictions are evaluated with Harrell's C and size-weighted absolute error against 12-month Kaplan–Meier forfeiture by grade and tenure. Cohorts with fewer than five observations still at risk at month 12 are omitted from calibration. RSF must improve both metrics to replace Cox. Hazard ratios use standardized numeric features and one-hot categories with a ridge penalty. The synthetic example selects Cox. No company inference follows from that result.

The output JSON includes diagnostics and mean predicted monthly survival by grade, tenure band and department. Review cohort support, censoring, proportional hazards, calibration over longer horizons and stability on later vintages before applying any curve. Reload the company workspace to use model.json. Manual input is the default. The app saves a curve snapshot with each grant, and resaving a grant with that cohort uses the latest fitted curve. A cohort must cover the full vesting horizon.

## Storage and operations

The default is a single local controller on 127.0.0.1 using portfolio.sqlite3. Set DATABASE_URL to a PostgreSQL DSN before initialization to use PostgreSQL instead. Only SQLite was exercised here. Each backend creates grants and audit tables automatically. No data migration or encryption is provided. Avoid shared or public deployment. Optional ESOP_USERS accepts a JSON map of usernames to password and role fields. The controller and hr roles can write. An auditor is read-only for grant changes. HTTP Basic and the local editable audit database require production hardening before sensitive data is loaded. Use synthetic or pseudonymized records for evaluation.

The application does not connect to exchanges, fetch live government yields, parse grant contracts, or generate regulatory filings. The 5,000-row import is synchronous. A large portfolio will require pagination and job processing. No external service receives uploaded files.

## Verification

Run `.\.venv\Scripts\python.exe -m unittest -v` for the finance, import, access and API suite. With a server running on 8043, Chrome installed and Playwright available, `python check_ui.py` checks demo navigation and PDF export, then uses a separate temporary database on port 18043 for write tests. Screenshots and a sample PDF go into checks. The demo PDF export creates an audit record.

