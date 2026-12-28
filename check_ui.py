import os
import tempfile
import time
from pathlib import Path
from subprocess import Popen

import httpx
from playwright.sync_api import sync_playwright

out = Path("checks")
out.mkdir(exist_ok=True)

with sync_playwright() as p:
    b = p.chromium.launch(channel="chrome", headless=True)
    page = b.new_page(viewport={"width": 1440, "height": 1000})
    errors = []
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.on("console", lambda m: print(m.text[:250]) if m.type == "error" else None)
    page.goto("http://127.0.0.1:8043")
    page.wait_for_selector("h1", timeout=8000)
    page.wait_for_timeout(350)
    portfolio = page.request.get("http://127.0.0.1:8043/api/demo/portfolio").json()

    def fiscal(day):
        return int(day[:4]) - int(int(day[5:7]) < 4)

    def expense(year):
        return sum(
            m["amount"]
            for g in portfolio["grants"]
            for m in g["schedule"]
            if fiscal(m["date"]) == year
        )

    year = fiscal(portfolio["today"])
    annual = expense(year)
    if annual >= 1e7 and expense(year - 1) > 0:
        card = page.locator(".kpi").nth(2)
        assert card.locator("strong").inner_text() == f"₹{annual / 1e7:.2f} Cr"
        assert (
            card.locator(".trend span").inner_text()
            == f"{abs(annual / expense(year - 1) - 1):.1%}"
        )
        print("Fiscal expense and annual comparison passed")
    for w in (1440, 1280, 390):
        page.set_viewport_size({"width": w, "height": 1000})
        page.wait_for_timeout(250)
        page.screenshot(path=out / f"layout{w}.png")
    page.set_viewport_size({"width": 1440, "height": 950})
    for title in (
        "Grants",
        "Employees",
        "Valuation",
        "Expenses",
        "Forfeitures",
        "Cap table",
        "Audit log",
        "Settings",
        "Methodology",
        "Overview",
    ):
        page.locator(f'nav [title="{title}"]').click(timeout=2000)
        page.wait_for_timeout(200)
        print(title, page.locator("h1").inner_text(timeout=2000))
    page.get_by_text("New grant").click()
    page.screenshot(path=out / "modal.png")
    page.keyboard.press("Escape")
    page.locator(".list tbody tr").first.click()
    page.get_by_text("Edit grant").click()
    page.keyboard.press("Escape")
    page.get_by_text("Export", exact=True).click()
    with page.expect_download(timeout=5000) as download:
        page.get_by_text("Valuation report", exact=False).click()
    print(download.value.suggested_filename)
    download.value.save_as(out / "sample.pdf")
    with tempfile.TemporaryDirectory() as folder:
        server = Popen(
            [
                str(Path(".venv/Scripts/python.exe").resolve()),
                "-m",
                "uvicorn",
                "main:app",
                "--port",
                "18043",
                "--log-level",
                "warning",
            ],
            env={
                **os.environ,
                "DATABASE_URL": "",
                "ESOP_USERS": "{}",
                "ESOP_DB": str(Path(folder) / "test.db"),
            },
        )
        try:
            for _ in range(50):
                assert server.poll() is None
                try:
                    if httpx.get("http://127.0.0.1:18043/", timeout=0.3).is_success:
                        break
                except httpx.RequestError:
                    time.sleep(0.2)
            assert server.poll() is None
            page.set_default_timeout(4000)
            page.goto("http://127.0.0.1:18043/")
            page.locator(".org").click()
            page.get_by_text("My company", exact=True).click()
            page.get_by_text("No matching records").wait_for()
            page.get_by_text("New grant").click()
            page.get_by_placeholder("Full name").fill("Sample Test")
            page.get_by_text("Create grant", exact=True).click()
            page.get_by_text("Sample Test").click()
            page.get_by_text("Edit grant").click()
            page.get_by_label("Options", exact=True).fill("6500")
            page.get_by_text("Save changes").click()
            page.locator(".kpi strong").first.get_by_text("6,500").wait_for()
            page.reload()
            page.get_by_text("Sample Test").wait_for()
            response = httpx.get("http://127.0.0.1:18043/api/company/portfolio").json()
            assert response["grants"][0]["units"] == 6500
            page.locator('nav [title="Expenses"]').click()
            assert "NaN" not in page.locator("table").inner_text()
            page.locator('nav [title="Overview"]').click()
            page.locator(".org").click()
            page.get_by_text("Aster Labs · Demo").click()
            page.locator(".kpi strong").last.get_by_text("148").wait_for()
            print("Create, edit, persistence and workspace isolation passed")
        finally:
            server.terminate()
            server.wait()
    assert not errors, errors
    b.close()
