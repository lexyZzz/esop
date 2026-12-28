from collections import defaultdict
from io import BytesIO

from reportlab.lib.colors import HexColor
from reportlab.lib.pagesizes import A4
from reportlab.pdfgen.canvas import Canvas


def pdf(entries, space, asof, policy):
    buf = BytesIO()
    c = Canvas(buf, pagesize=A4)
    c.setTitle("Vestly | Grant valuation")
    ink = "#132E31"
    green = "#087962"

    def label(x, y, s, size=9, bold=False, color=ink):
        c.setFont("Helvetica-Bold" if bold else "Helvetica", size)
        c.setFillColor(HexColor(color))
        c.drawString(x, y, str(s))

    def page(title):
        label(
            36,
            793,
            "VESTLY    /    "
            + ("SAMPLE PORTFOLIO" if space == "demo" else "COMPANY PORTFOLIO"),
            10,
            True,
            green,
        )
        label(36, 754, title, 22, True)
        label(
            36,
            730,
            f"{asof}    |    {policy}    |    INR    |    Equity-settled awards",
        )
        label(
            36,
            32,
            "Planning estimate for review    /    Moment-matched binomial v2    /    Not an audit opinion",
            8,
        )
        label(527, 32, f"{c.getPageNumber():02d}", 9, True, green)

    def table(title, headers, positions, rows, start=690):
        page(title)
        y = start
        for row in [headers, *rows]:
            if y < 65:
                c.showPage()
                page(title + " (continued)")
                y = 690
                line(headers, y, positions, True)
                y -= 21
            line(row, y, positions, row is headers)
            y -= 21
        c.showPage()

    def line(row, y, positions, head):
        c.setFillColor(HexColor("#DDF3EA" if head else "#F3F7F6"))
        c.rect(36, y - 6, 523, 19, fill=1, stroke=0)
        for x, item, edge in zip(positions, row, positions[1:] + [558]):
            text = str(item)
            font = "Helvetica-Bold" if head else "Helvetica"
            width = c.stringWidth(text, font, 8)
            label(x, y, text, min(8, 8 * (edge - x - 4) / max(width, 1)), head)

    def money(v):
        return f"{v:,.2f}"

    page("Grant valuation summary")
    for i, (key, value) in enumerate(
        [
            ("Grants", len(entries)),
            ("Options granted", sum(e["units"] for e in entries)),
            ("Grant-date fair value", money(sum(e["value"] for e in entries))),
            ("Projected lifetime cost", money(sum(e["cost"] for e in entries))),
            (
                "Expense through cutoff",
                money(
                    sum(
                        m["amount"]
                        for e in entries
                        for m in e["schedule"]
                        if m["date"] <= str(asof)
                    )
                ),
            ),
        ]
    ):
        label(36, 670 - i * 42, key, 12)
        label(310, 670 - i * 42, value, 14, True, green)
    label(36, 400, "Calculation basis", 15, True)
    for i, t in enumerate(
        [
            "American exercise starts at each vesting date. The model horizon and yields are supplied assumptions.",
            "The share price test is observed at vesting. Failure of the market test alone does not reverse expense.",
            "Service estimates affect quantities. Non-market performance uses the supplied probable outcome.",
            "Monthly costs post on grant anniversaries. The report includes forecast periods after the cutoff.",
            "Review each award agreement, service outcome and policy election before posting entries.",
            "See the accompanying application audit history for the exact inputs and monthly schedules.",
        ]
    ):
        label(36, 365 - i * 23, t)
    c.showPage()
    periods = defaultdict(float)
    for e in entries:
        for row in e["schedule"]:
            year, month = map(int, row["date"].split("-")[:2])
            periods[f"FY {year + (month > 3)} Q{(month - 4) % 12 // 3 + 1}"] += row[
                "amount"
            ]
    acc = 0
    rows = []
    for k, v in sorted(periods.items()):
        acc += v
        rows.append(
            [
                k,
                money(v),
                money(acc),
                "Staff cost" if v >= 0 else "Equity reserve",
                "Equity reserve" if v >= 0 else "Staff cost",
            ]
        )
    table(
        "Quarterly journal schedule",
        ["Quarter", "Net cost", "Cumulative", "Debit", "Credit"],
        [42, 130, 247, 366, 462],
        rows,
    )
    table(
        "Grant assumptions",
        [
            "Grant",
            "Grant date",
            "Spot",
            "Strike",
            "Vol %",
            "Rate %",
            "Div %",
            "Term (mo)",
            "Trigger",
            "Exit %/yr",
        ],
        [40, 118, 183, 233, 283, 324, 364, 400, 454, 499],
        [
            [
                e["id"],
                e["start"],
                e["spot"],
                e["strike"],
                e["vol"],
                e["rate"],
                e["dividend"],
                e["term"],
                e["multiple"],
                e["forfeiture"],
            ]
            for e in entries
        ],
    )
    table(
        "Tranche reconciliation",
        [
            "Grant",
            "Vesting",
            "Condition",
            "Options",
            "FV each",
            "Gross FV",
            "Expected cost",
        ],
        [40, 116, 182, 270, 321, 387, 470],
        [
            [
                e["id"],
                t["date"],
                e["condition"]
                + (" " + str(e["target"]) if e["condition"] == "Market" else ""),
                t["units"],
                money(t["price"]),
                money(t["value"]),
                money(t["expected"]),
            ]
            for e in entries
            for t in e["parts"]
        ],
    )
    c.save()
    return buf.getvalue()
