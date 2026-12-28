import csv
import io
import itertools
import json
import math
import os
import random
import secrets
import sqlite3
import statistics
import uuid
from collections import defaultdict
from contextlib import contextmanager
from datetime import UTC, date, datetime, timedelta
from pathlib import Path
from typing import Literal

from fastapi import Depends, FastAPI, HTTPException, Request, UploadFile
from fastapi.responses import JSONResponse, Response
from fastapi.security import HTTPBasic, HTTPBasicCredentials
from fastapi.staticfiles import StaticFiles
from starlette.middleware.trustedhost import TrustedHostMiddleware

from engine import Grant, analyse, compare, shift
from reports import pdf

ROOT = Path(__file__).parent
URL = os.environ.get("DATABASE_URL")
SPACE = Literal["demo", "company"]
POLICY = Literal[
    "Ind AS 102", "ASC 718 · graded", "ASC 718 · straight", "ASC 718 · actual"
]
security = HTTPBasic(auto_error=False)
optional_auth = Depends(security)


def actor(credentials: HTTPBasicCredentials | None = optional_auth):
    accounts = json.loads(os.environ.get("ESOP_USERS", "{}"))
    if not accounts:
        return "Local controller"
    if (
        credentials
        and credentials.username in accounts
        and secrets.compare_digest(
            credentials.password.encode(),
            accounts[credentials.username]["password"].encode(),
        )
    ):
        return credentials.username
    raise HTTPException(401, "Sign in required", headers={"WWW-Authenticate": "Basic"})


current_user = Depends(actor)


def editor(name=current_user):
    accounts = json.loads(os.environ.get("ESOP_USERS", "{}"))
    if accounts and accounts[name]["role"] not in ("controller", "hr"):
        raise HTTPException(403, "Read-only account")
    return name


writer = Depends(editor)
app = FastAPI(title="Vestly", dependencies=[current_user])
app.add_middleware(
    TrustedHostMiddleware, allowed_hosts=["localhost", "127.0.0.1", "testserver"]
)


@app.middleware("http")
async def check_origin(request: Request, call_next):
    origin = request.headers.get("origin")
    if (
        request.method != "GET"
        and origin
        and origin != str(request.base_url).rstrip("/")
    ):
        return JSONResponse({"detail": "Invalid origin"}, 403)
    result = await call_next(request)
    result.headers["Cache-Control"] = "no-store"
    return result


@contextmanager
def db():
    if URL:
        import psycopg

        con = psycopg.connect(URL)
    else:
        con = sqlite3.connect(
            os.getenv("ESOP_DB", ROOT / "portfolio.sqlite3"), timeout=15
        )
    try:
        with con:
            yield lambda sql, *args: con.execute(
                sql.replace("?", "%s") if URL else sql, args
            )
    finally:
        con.close()


def log(q, space, name, action, data):
    q(
        "INSERT INTO audit VALUES(?,?,?,?,?)",
        space,
        datetime.now(UTC).isoformat(),
        name,
        action,
        json.dumps(data),
    )


def seed():
    rng = random.Random(19)
    first = [
        "Aarav",
        "Ananya",
        "Kabir",
        "Meera",
        "Rohan",
        "Ishita",
        "Arjun",
        "Diya",
        "Rahul",
        "Neha",
        "Aditya",
        "Sneha",
        "Nikhil",
        "Kavya",
        "Vikram",
        "Tanya",
    ]
    last = [
        "Sharma",
        "Patel",
        "Mehta",
        "Iyer",
        "Kapoor",
        "Nair",
        "Rao",
        "Singh",
        "Desai",
        "Joshi",
        "Gupta",
        "Malhotra",
    ]
    today = date.today()
    for i in range(148):
        day = today - timedelta(
            days=[2, 5, 7, 9, 12][i] if i < 5 else 15 + (i - 5) * 12 + rng.randrange(10)
        )
        name = first[i % 16] + " " + last[(i + i // 16) % 12]
        dep = ["Engineering", "Product", "Design", "Sales", "Marketing", "Finance"][
            i % 6
        ]
        yield Grant(
            employee=name,
            department=dep,
            scheme="ESOP " + str(day.year),
            start=day,
            units=[12500, 8000, 6500, 10000, 4500][i]
            if i < 5
            else rng.randint(4, 35) * 250,
            spot=round(520 - (today - day).days * 0.16),
            strike=200,
            vol=rng.choice([32, 35, 40]),
            step=rng.choice([3, 12]),
            condition="Market" if i % 11 == 6 else "Service",
            target=600 if i % 11 == 6 else 0,
            vest=36 if i % 4 == 1 else 48,
            departure=shift(day, 8 + i % 12) if i > 45 and i % 5 == 0 else None,
        )


def init():
    with db() as q:
        q(
            "CREATE TABLE IF NOT EXISTS grants (space TEXT, id TEXT PRIMARY KEY, record TEXT NOT NULL)"
        )
        q(
            "CREATE TABLE IF NOT EXISTS audit (space TEXT, stamp TEXT, actor TEXT, action TEXT, record TEXT)"
        )
        if not q("SELECT 1 FROM grants WHERE space='demo'").fetchone():
            for i, g in enumerate(seed()):
                q(
                    "INSERT INTO grants VALUES(?,?,?)",
                    "demo",
                    f"GR-{1148 - i}",
                    g.model_dump_json(),
                )
            log(q, "demo", "System", "Created sample portfolio", {"grants": 148})


init()


def model(space):
    path = ROOT / ("sample_model.json" if space == "demo" else "model.json")
    return json.loads(path.read_text(encoding="utf8")) if path.exists() else None


def curve_for(g, report):
    if not g.cohort:
        return None
    curve = (report or {}).get("curves", {}).get(g.cohort)
    if not curve or len(curve) <= g.vest:
        raise ValueError("Select a cohort covering the entire vesting period.")
    return curve


def portfolio(space, policy, asof):
    report = model(space)
    with db() as q:
        records = q("SELECT id,record FROM grants WHERE space=?", space).fetchall()
    result = []
    for uid, raw in records:
        inputs = json.loads(raw)
        snapshot = inputs.pop("_curve", None)
        g = Grant(**inputs)
        item = analyse(g, asof, policy, snapshot or curve_for(g, report))
        result.append(dict(id=uid, **inputs, **item, survival=snapshot))
    return sorted(result, key=lambda e: e["start"], reverse=True)


@app.get("/api/{space}/portfolio")
def read(
    space: SPACE,
    policy: POLICY = "Ind AS 102",
    asof: date | None = None,
    user=current_user,
):
    return {
        "grants": portfolio(space, policy, asof or date.today()),
        "model": model(space),
        "user": user,
        "today": date.today(),
    }


@app.exception_handler(ValueError)
async def invalid(request, err):
    return JSONResponse({"detail": str(err)[:450]}, 422)


@app.post("/api/price")
def price(g: Grant):
    return compare(g, date.today())


def save(space, rows, name, uid=None):
    report = model(space)
    with db() as q:
        for g in rows:
            curve = curve_for(g, report)
            result = analyse(g, date.today(), curve=curve)
            record = json.dumps(dict(**g.model_dump(mode="json"), _curve=curve))
            key = uid or "GR-" + uuid.uuid4().hex[:8].upper()
            if uid:
                if not q(
                    "UPDATE grants SET record=? WHERE space=? AND id=?",
                    record,
                    space,
                    key,
                ).rowcount:
                    raise HTTPException(404, "Unknown grant")
            else:
                q("INSERT INTO grants VALUES(?,?,?)", space, key, record)
            log(
                q,
                space,
                name,
                ("Updated " if uid else "Created ") + key,
                {
                    "inputs": g.model_dump(mode="json"),
                    "output": result,
                    "asof": str(date.today()),
                    "policy": "Ind AS 102",
                    "curve": curve,
                },
            )
    return {"saved": len(rows)}


@app.post("/api/{space}/grants")
def create(space: SPACE, g: Grant, uid: str | None = None, name=writer):
    return save(space, [g], name, uid)


@app.get("/api/{space}/audit")
def audit(space: SPACE):
    with db() as q:
        return [
            {"stamp": t, "user": u, "action": a, "data": json.loads(r)}
            for t, u, a, r in q(
                "SELECT stamp,actor,action,record FROM audit WHERE space=? ORDER BY stamp DESC",
                space,
            )
        ]


def parse(upload):
    data = upload.file.read(6000001)
    if len(data) > 6000000:
        raise ValueError("File exceeds 6 MB.")
    if upload.filename.lower().endswith(".xlsx"):
        from openpyxl import load_workbook

        try:
            sheet = load_workbook(
                io.BytesIO(data), read_only=True, data_only=True
            ).active
            cells = sheet.iter_rows(values_only=True, max_row=5002, max_col=40)
            header = next(cells)
            rows = [dict(zip(header, line)) for line in cells if any(line)]
        except Exception as exc:
            raise ValueError("Cannot read the first Excel sheet.") from exc
    else:
        rows = list(csv.DictReader(io.StringIO(data.decode("utf-8-sig"))))
    if not 1 <= len(rows) <= 5000:
        raise ValueError("Supply 1–5,000 data rows.")
    return [
        {k.strip().lower(): v for k, v in row.items() if k and v not in ("", None)}
        for row in rows
    ]


@app.post("/api/{space}/import")
def ingest(space: SPACE, file: UploadFile, name=writer):
    grants = []
    for i, r in enumerate(parse(file), 2):
        try:
            if "step" in r:
                r["step"] = int(r["step"])
            grants.append(Grant(**r))
        except ValueError as err:
            raise ValueError(f"Row {i} · {err}") from err
    return save(space, grants, name)


@app.post("/api/peers")
def volatility(file: UploadFile):
    prices = defaultdict(dict)
    for i, r in enumerate(parse(file), 2):
        try:
            day = date.fromisoformat(str(r["date"])[:10])
            v = float(r["close"])
            if not math.isfinite(v) or v <= 0 or day in prices[r["symbol"]]:
                raise ValueError
            prices[r["symbol"]][day] = v
        except (ValueError, KeyError):
            raise ValueError(f"Invalid symbol, date or close in row {i}.")
    result = {}
    for name, series in prices.items():
        a = [p for d, p in sorted(series.items()) if d >= shift(max(series), -24)]
        if len(a) < 3:
            raise ValueError("Supply at least three trading days per peer.")
        result[name] = (
            statistics.stdev(math.log(y / x) for x, y in itertools.pairwise(a))
            * math.sqrt(252)
            * 100
        )
    return {"peers": result, "vol": round(statistics.mean(result.values()), 2)}


@app.get("/api/{space}/report")
def report(space: SPACE, policy: POLICY, asof: date, name=current_user):
    entries = [
        e for e in portfolio(space, policy, asof) if e["start"] <= asof.isoformat()
    ]
    data = pdf(entries, space, asof, policy)
    with db() as q:
        log(
            q,
            space,
            name,
            "Exported valuation report",
            {"asof": str(asof), "policy": policy, "entries": entries},
        )
    return Response(
        data,
        media_type="application/pdf",
        headers={"Content-Disposition": 'attachment; filename="Vestly-valuation.pdf"'},
    )


app.mount("/", StaticFiles(directory=ROOT / "public", html=True))
