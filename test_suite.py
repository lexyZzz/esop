import io
import os
import tempfile
import time
import unittest
from datetime import date

from fastapi.testclient import TestClient
from openpyxl import Workbook

from engine import Grant, analyse, bs, shift

START = date(2025, 1, 31)


def grant(**kwargs):
    return Grant(
        **(
            {
                "employee": "Example",
                "start": START,
                "spot": 100,
                "strike": 90,
                "units": 1000,
                "term": 60,
                "vol": 25,
                "multiple": 0,
                "forfeiture": 10,
            }
            | kwargs
        )
    )


class Finance(unittest.TestCase):
    def test_no_dividend_convergence(self):
        g = grant()
        self.assertAlmostEqual(analyse(g, START)["price"], bs(g), delta=0.08)

    def test_gate(self):
        normal = analyse(grant(), START)
        gated = analyse(grant(condition="Market", target=190), START)
        self.assertGreater(normal["value"], gated["value"])
        self.assertGreater(gated["cost"], 0)
        self.assertEqual(
            gated["price"],
            analyse(grant(condition="Market", target=190, forfeiture=40), START)[
                "price"
            ],
        )

    def test_vesting(self):
        self.assertEqual(shift(START, 1), date(2025, 2, 28))
        g = grant(units=113, step=1)
        self.assertEqual(sum(x["units"] for x in analyse(g, START)["parts"]), 113)
        self.assertEqual(analyse(g, shift(START, 12))["vested"], 28)

    def test_true_up(self):
        g = grant(vest=12)
        a = analyse(g, START)
        b = analyse(g, shift(START, 12))
        self.assertEqual(a["schedule"][:11], b["schedule"][:11])
        self.assertAlmostEqual(b["cost"], a["value"], delta=0.01)
        self.assertAlmostEqual(a["cost"], a["value"] * 0.9, delta=0.01)
        for k in (1, 6, 12):
            revised = analyse(
                grant(vest=12, revised=80, revision=shift(START, k)), START
            )
            self.assertEqual(a["schedule"][: k - 1], revised["schedule"][: k - 1])
            self.assertAlmostEqual(
                revised["schedule"][k - 1]["cumulative"],
                a["value"] * 0.2 * k / 12,
                delta=0.01,
            )

    def test_partial_exit(self):
        g = grant(departure=shift(START, 18))
        a = analyse(g, shift(START, 30))
        self.assertEqual(a["vested"], 250)
        self.assertEqual(a["forfeited"], 750)
        self.assertLess(a["schedule"][17]["amount"], 0)
        self.assertAlmostEqual(a["cost"], a["parts"][0]["value"], delta=0.01)

    def test_curves_and_performance(self):
        self.assertEqual(analyse(grant(), START, curve=[1] + [0] * 48)["cost"], 0)
        self.assertEqual(
            analyse(grant(condition="Performance", probable=False), START)["cost"], 0
        )
        self.assertGreater(
            analyse(grant(), START, "ASC 718 · actual")["cost"],
            analyse(grant(), START)["cost"],
        )

    def test_reconcile(self):
        for policy in (
            "Ind AS 102",
            "ASC 718 · graded",
            "ASC 718 · straight",
            "ASC 718 · actual",
        ):
            a = analyse(grant(), START, policy)
            self.assertAlmostEqual(sum(m["amount"] for m in a["schedule"]), a["cost"])
            self.assertAlmostEqual(
                sum(p["expected"] for p in a["parts"]), a["cost"], delta=0.01
            )

    def test_throughput(self):
        t = time.perf_counter()
        prices = [
            analyse(grant(spot=100 + i / 100), START)["value"] for i in range(2000)
        ]
        print(
            "2000 unique grants, pricing and scheduling (seconds)",
            round(time.perf_counter() - t, 2),
        )
        self.assertGreater(prices[-1], prices[0])


class API(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        os.environ.pop("DATABASE_URL", None)
        os.environ.pop("ESOP_USERS", None)
        os.environ["ESOP_DB"] = os.path.join(cls.tmp.name, "test.db")
        from main import app

        cls.client = TestClient(app)

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def test_cycle(self):
        client = self.client
        base = "/api/company/"

        def records():
            return client.get(base + "portfolio").json()["grants"]

        self.assertFalse(records())
        bad = b"employee,start,units,spot,strike\nEmployee,2025-01-31,10,20,30\nBroken,2025-01-31,-1,20,30"
        self.assertEqual(
            client.post(base + "import", files={"file": ("data.csv", bad)}).status_code,
            422,
        )
        self.assertFalse(records())
        r = client.post(
            base + "import", files={"file": ("data.csv", bad.split(b"\nBroken")[0])}
        )
        self.assertEqual(r.status_code, 200, r.text)
        uid = records()[0]["id"]
        r = client.post(
            base + "grants?uid=" + uid, json=grant().model_dump(mode="json")
        )
        self.assertEqual(r.status_code, 200)
        self.assertEqual(records()[0]["units"], 1000)
        wb = Workbook()
        wb.active.append(["employee", "start", "units", "spot", "strike"])
        wb.active.append(["Second", START, 1000, 100, 90])
        f = io.BytesIO()
        wb.save(f)
        r = client.post(base + "import", files={"file": ("data.xlsx", f.getvalue())})
        self.assertEqual(r.status_code, 200, r.text)
        self.assertEqual(len(records()), 2)
        r = client.get(
            base + "report", params={"policy": "Ind AS 102", "asof": str(START)}
        )
        self.assertTrue(r.content.startswith(b"%PDF"))
        self.assertEqual(len(client.get(base + "audit").json()), 4)
        self.assertEqual(len(client.get("/api/demo/portfolio").json()["grants"]), 148)

    def test_peers(self):
        raw = b"symbol,date,close\nABC,2025-01-01,100\nABC,2025-01-02,101\nABC,2025-01-03,100"
        r = self.client.post("/api/peers", files={"file": ("peer.csv", raw)})
        self.assertAlmostEqual(r.json()["vol"], 22.34, delta=0.01)

    def test_price_api_uses_v2_and_percentage_inputs(self):
        from engine import VERSION

        award = grant(
            strike=100,
            vol=30,
            rate=5,
            vest=12,
            condition="Market",
            target=120,
        )
        result = self.client.post("/api/price", json=award.model_dump(mode="json"))
        self.assertEqual(result.status_code, 200, result.text)
        values = result.json()
        self.assertEqual(values["engine"], VERSION)
        self.assertEqual(values["parts"][0]["post_vest_steps"], 480)
        self.assertAlmostEqual(values["price"], 18.58409495, delta=0.005)
        self.assertAlmostEqual(values["price"], analyse(award, START)["price"])
        self.assertAlmostEqual(values["value"], award.units * values["price"])

    def test_policy(self):
        from unittest.mock import patch

        with patch.dict(
            os.environ, ESOP_USERS='{"check":{"password":"test","role":"auditor"}}'
        ):
            self.assertEqual(self.client.get("/api/company/portfolio").status_code, 401)
            self.assertEqual(
                self.client.post(
                    "/api/company/grants",
                    json=grant().model_dump(mode="json"),
                    auth=("check", "test"),
                ).status_code,
                403,
            )
