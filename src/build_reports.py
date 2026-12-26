from datetime import datetime, timezone, timedelta
from pathlib import Path
import json, os, re, textwrap
import duckdb
import pandas as pd
import matplotlib
from reportlab.pdfgen import canvas
from reportlab.lib.colors import HexColor
from reportlab.pdfbase import pdfmetrics as fm
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.lib.utils import simpleSplit

ROOT = Path(__file__).resolve().parents[1]
os.chdir(ROOT)
DATA = ROOT / "data/processed"
REP = ROOT / "reports"
REP.mkdir(exist_ok=True)
GH = "https://github.com/sathyadeepreddy/zippto-night-owl"
LIVE = "https://zippto-night-owl-axfyjate6limkmrc3cee7j.streamlit.app/"
MEMO = "cfo_memo_1page.pdf"
DATE = datetime.fromisoformat(
    os.getenv(
        "REPORT_DATE",
        datetime.now(timezone(timedelta(hours=5, minutes=30))).date().isoformat(),
    )
).strftime("%d %b %Y")
AUTHOR = "Punnam Sathyadeep Reddy"
for k, file in [("R", "DejaVuSans"), ("B", "DejaVuSans-Bold"), ("M", "DejaVuSansMono")]:
    fm.registerFont(
        TTFont(k, str(Path(matplotlib.get_data_path()) / "fonts/ttf" / (file + ".ttf")))
    )


def data(name):
    return json.loads((DATA / (name + ".json")).read_text(encoding="utf8"))


def df(name):
    return pd.read_parquet(DATA / (name + ".parquet"))


m = data("metrics_snapshot")
s = data("experiment_summary")
a = m["audit"]
q = m["answers"]
d, n = m["economics"]
o = s["outcomes"]
b = s["balance"]
adj = s["adjusted"]
br = s["bridge"]["base"]
late = s["late_bridges"]
ret = s["retention"]
f = df("forecast_period").set_index("city")
net = f.loc["Network"]
db = duckdb.connect(str(DATA / "night_owl.duckdb"), read_only=True)
cities = ["Bengaluru", "Mumbai", "Gurugram", "Hyderabad"]
ct = (
    db.sql("select * from breakeven where regime='Observed'")
    .df()
    .set_index("city")
    .loc[cities]
)
fee = int(db.sql("select max(delivery_fee) from orders where night").fetchone()[0])
fixed = int(a["fixed_cost"] / a["store_nights"])
share = ct.loss_pct.iloc[2:].sum()
wk = df("weekly_experiment").query("metric=='trips'").sort_values("week")
queries = re.findall(
    r"^-- (\d+)\. (.+?)\n([^;]+);",
    (ROOT / "sql/02_answers_12.sql").read_text(encoding="utf8"),
    re.M,
)
assert len(queries) == 12
W, H = 612, 864
L = 40
R = W - L
D = R - L
N = "#15354E"
T = "#08766E"
G = "#455D70"
A = "#B9771A"
RED = "#B13F32"
P = "#E4F2EF"
F = "#F2F6F8"
B = "#CADBE3"
WHITE = "#FFFFFF"


def ru(v, k=2, plus=False):
    return ("−" if v < 0 else "+" if plus and v > 0 else "") + f"₹{abs(v):,.{k}f}"


def cash(v):
    return ru(v, 0, True)


def pct(v):
    return f"{v:,.2f}%".replace("-", "−")


def prob(p):
    return "<0.0001" if p < 0.0001 else f"{p:.4f}"


def interval(r, fmt=ru):
    return fmt(r["low"]) + " to " + fmt(r["high"])


def rng(r, key="paid_cm"):
    return cash(r[key + "_low95"]) + " to " + cash(r[key + "_high95"])


def text(x, y, v, z=10, c=N, font="R", side="l", limit=None):
    v = str(v)
    if limit and fm.stringWidth(v, font, z) > limit + 0.01:
        raise ValueError((page, y, v))
    pdf.setFillColor(HexColor(c))
    pdf.setFont(font, z)
    {"l": pdf.drawString, "r": pdf.drawRightString, "c": pdf.drawCentredString}[side](
        x, H - y, v
    )


def rect(x, y, w, h, c):
    pdf.setFillColor(HexColor(c))
    pdf.rect(x, H - y - h, w, h, stroke=0, fill=1)


def line(x, y, u, v, c=B, w=0.7):
    pdf.setStrokeColor(HexColor(c))
    pdf.setLineWidth(w)
    pdf.line(x, H - y, u, H - v)


def dot(x, y, c=T, size=3):
    pdf.setFillColor(HexColor(c))
    pdf.circle(x, H - y, size, stroke=0, fill=1)


def para(y, v, z=10.7, w=D, x=L, c=G, lead=None, font="R"):
    lead = lead or z * 1.43
    for l in simpleSplit(v, font, z, w):
        text(x, y, l, z, c, font)
        y += lead
    return y


def link(x, y, title, url):
    w = fm.stringWidth(title, "B", 9)
    text(x, y, title, 9, T, "B")
    line(x, y + 3, x + w, y + 3, T, 0.5)
    pdf.linkURL(url, (x, H - y - 5, x + w, H - y + 10), relative=0, thickness=0)


def begin(num, label, title="", sub=""):
    global page
    page = num
    rect(0, 0, W, 6, T)
    text(L, 35, "ZIPPTO    /    NIGHT OWL", 9.4, T, "B")
    text(R, 35, label.upper(), 9, G, "B", "r")
    line(L, 47, R, 47)
    if title:
        text(L, 86, title, 22, N, "B", limit=D)
    if sub:
        para(111, sub)


def end():
    line(L, 815, R, 815)
    link(L, 837, "Live dashboard", LIVE)
    link(147, 837, "GitHub repository", GH)
    text(
        R,
        837,
        "ZIPPTO"
        + "   /   v1.1     •     "
        + ("CFO MEMO   /   01" if page == 2 else f"{page:02}   /   14"),
        8.4,
        G,
        "B",
        "r",
    )
    pdf.showPage()


def head(y, title):
    text(L, y, title, 12.5, N, "B", limit=D)


def note(y, v, h=60):
    rect(L, y, D, h, P)
    rect(L, y, 3, h, T)
    stop = para(y + 18, v, 10, D - 28, L + 14, N, 14)
    if stop > y + h + 9:
        raise ValueError((page, stop))


def table(y, headers, rows, widths, height=25, z=9.5, left=(0,), bold=()):
    assert sum(widths) == D
    for i, row in enumerate([headers, *rows]):
        rect(
            L, y, D, height, N if i == 0 else P if i in bold else F if i % 2 else WHITE
        )
        x = L
        for j, (v, w) in enumerate(zip(row, widths)):
            align = j in left
            c = (
                WHITE
                if not i
                else RED if str(v).startswith("−₹") and " to " not in str(v) else N
            )
            text(
                x + 7 if align else x + w - 7,
                y + height / 2 + z * 0.35,
                v,
                z,
                c,
                "B" if i == 0 or i in bold else "R",
                "l" if align else "r",
                w - 13,
            )
            x += w
        y += height
    line(L, y, R, y)
    return y


def stats(y, items):
    for i, (v, k) in enumerate(items):
        x = L + i * 180
        rect(x, y, 172, 66, F)
        text(x + 11, y + 28, v, 17, RED if v.startswith("−") else T, "B", limit=152)
        text(x + 11, y + 49, k, 9, G, limit=152)


def curve(y, h, xlabels, series, bands=(), ticks=4, pc=False):
    vals = [v for _, vs, _ in series for v in vs] + [
        v for lo, hi, col in bands for v in list(lo) + list(hi)
    ]
    lo, hi = min(vals), max(vals)
    dx = (D - 64) / (len(xlabels) - 1)
    X = lambda i: L + 55 + i * dx
    Y = lambda v: y + h - (v - lo) * h / (hi - lo)
    for j in range(ticks + 1):
        t = lo + (hi - lo) * j / ticks
        text(
            L + 46,
            Y(t) + 3,
            (f"{t:,.0f}%" if pc else f"{t:,.3f}" if hi < 1 else f"{t:,.0f}"),
            8.6,
            G,
            "R",
            "r",
        )
        line(X(0), Y(t), R, Y(t))
    for lower, upper, col in bands:
        start = len(xlabels) - len(lower)
        path = pdf.beginPath()
        path.moveTo(X(start), H - Y(lower[0]))
        for j, v in enumerate(lower):
            path.lineTo(X(j + start), H - Y(v))
        for j in reversed(range(len(upper))):
            path.lineTo(X(j + start), H - Y(upper[j]))
        path.close()
        pdf.setFillColor(HexColor(col))
        pdf.drawPath(path, stroke=0, fill=1)
    x = L + 54
    for label, vs, col in series:
        dot(x, y - 19, col, 3)
        text(x + 8, y - 16, label, 9, G)
        x += fm.stringWidth(label, "R", 9) + 34
        for i, v in enumerate(vs):
            if i:
                line(X(i - 1), Y(vs[i - 1]), X(i), Y(v), col, 1.8)
            dot(X(i), Y(v), col, 3)
    for i, k in enumerate(xlabels):
        text(X(i), y + h + 16, k, 8.5, G, "R", "c")


def cover():
    begin(1, "Decision report    /    28 Sep – 22 Nov 2026")
    rect(0, 68, W, 213, N)
    text(L, 107, "DELIVERY ECONOMICS     /     INDIA AI OPEN", 10, "#83DCD0", "B")
    text(L, 161, "What does midnight cost?", 34, WHITE, "B", limit=D)
    para(
        201,
        f'The average night order earned {ru(n["variable_per_order"])} before staffing. Keeping stores open cost {ru(n["store_cost"]/n["n"])} per delivery. The gap grew largest in the two cities with the fewest orders per shift.',
        14,
        D,
        L,
        WHITE,
        21,
    )
    stats(
        309,
        [
            (ru(n["contribution"], 0), "Eight-week night CM"),
            (pct(o["trips"]["lift"]), "Night order lift from waiver"),
            (ru(o["all_variable"]["delta"]), "24-hour CM change / user"),
        ],
    )
    head(417, "Keep the fee. Test the footprint city by city.")
    para(
        443,
        "End the blanket waiver. Test paid nights in Bengaluru and hold expansion in Mumbai. Review overnight coverage in Gurugram and Hyderabad before renewing staffing commitments.",
        12,
    )
    head(533, "Three decisions, three different comparisons")
    rows = [
        [
            "Store economics",
            "Do night orders cover the shift?",
            "No in all four cities",
        ],
        [
            "Randomised offer",
            "Does the waiver pay for itself?",
            "No, even with daytime gains",
        ],
        [
            "Four-week scenario",
            "Where could paid nights work?",
            "Bengaluru, with downside risk",
        ],
    ]
    table(
        550,
        ["Evidence", "Decision question", "Finding"],
        rows,
        [126, 207, 199],
        32,
        9.8,
        (0, 1, 2),
    )
    para(
        714,
        "The trial varied the delivery fee. Both arms could order at night. Estimating the value of opening a shift would require a separate comparison with stores that remain closed.",
    )
    link(L, 773, "Open the one-page CFO memo", GH + "/blob/main/reports/" + MEMO)
    text(R, 773, AUTHOR + "   /   " + DATE, 9, G, "R", "r")
    end()


def memo():
    begin(2, "Decision memo    /    " + DATE)
    text(L, 67, "To  CFO, Zippto      ·      From  " + AUTHOR, 9.5, N, "B")
    text(R, 67, "v1.1   /   DuckDB reconciled", 9, T, "B", "r")
    text(
        L,
        86,
        "Subject   Late-night delivery and free-delivery experiment recommendation",
        9.6,
        G,
    )
    text(L, 117, "End the blanket waiver now.", 22, N, "B")
    para(
        138,
        f"Test a ₹{fee} fee in Bengaluru. Hold Mumbai expansion. Review shorter hours or fewer overnight stores in Gurugram and Hyderabad.",
        11,
        D,
        L,
        N,
        15,
    )
    head(185, "1    Sparse demand leaves the staffing bill uncovered")
    v = n["contribution"]
    para(
        203,
        f'Average CM falls from {ru(n["variable_per_order"])} before staffing to {ru(n["cm_per_order"])} after it. Eight-week CM was {ru(v)}. Deducting refunds before the 22% margin gives {cash(v-float(n["goods_reversal"]))}. Charging the full refund gives {cash(v-float(n["refunds"]))}. Gurugram and Hyderabad account for {pct(share)} of the loss.',
        9.8,
        lead=13.6,
    )
    text(L, 259, "Orders per open store-night", 9.2, G, "B")
    text(
        R,
        259,
        "Teal bars show actuals    /    Amber marks break-even",
        8.6,
        G,
        "R",
        "r",
    )
    for i, (city, r) in enumerate(ct.iterrows()):
        y = 275 + i * 14
        text(L, y, city, 9, N)
        rect(132, y - 7, 318, 6, F)
        rect(132, y - 7, r.trips_per_night * 6, 6, T)
        rect(131 + r.minimum_orders * 6, y - 10, 2, 12, A)
        text(
            R, y, f"{r.trips_per_night:.2f}  /  {r.minimum_orders:.0f}", 9, N, "B", "r"
        )
    head(345, "2    The waiver bought extra trips at a loss")
    last = late["W8"]["bridge"]["base"]
    para(
        364,
        f'The randomised offer lifted orders {pct(o["trips"]["lift"])}, but extra trips recovered only {pct(100*br["incremental"]/-br["fee"])} of baseline fees waived. Variable CM changes per assignee were {ru(o["variable"]["delta"])} at night and {ru(o["all_variable"]["delta"])} over 24 hours. Adjusted 24-hour effect {ru(adj["combined"]["delta"])} (95% CI {interval(adj["combined"])}). In week 8, lift was {pct(wk.lift.iloc[-1])}. Forgone baseline fees reached {ru(-last["fee"],0)} and the total effect was {cash(last["impact"])}.',
        9.8,
        lead=13.5,
    )
    head(435, "3    The service promise and repeat figures need context")
    para(
        453,
        f'{pct(q["5"][0]["on_time_pct"])} met the 15-minute night promise. Only {pct(100*a["night_10m"]/n["n"])} met ten minutes. Week 1–2 buyers returned in weeks 5–8 at similar rates ({pct(ret["free"])} free, {pct(ret["control"])} paid, p = {ret["p"]:.3f}). This selected cohort provides little evidence of habit formation.',
        9.8,
        lead=13.3,
    )
    head(509, "Four-week scenario   /   23 Nov – 20 Dec 2026")
    text(
        L,
        526,
        "₹25 fee modeled at launch close. Ranges reflect demand uncertainty only. No actuals supplied.",
        9.4,
        G,
    )
    rows = [
        [k, action, cash(f.loc[k].paid_cm), rng(f.loc[k])]
        for k, action in zip(
            cities,
            [
                "Pilot paid nights",
                "Hold and reassess",
                "Review footprint",
                "Review footprint",
            ],
        )
    ]
    table(
        536,
        ["City", "Action", "Paid CM", "95% range"],
        rows,
        [87, 128, 98, 219],
        19,
        9.1,
        (0, 1),
    )
    para(
        649,
        f"Network CM moves from {cash(net.cm)} to {cash(net.paid_cm)} ({cash(net.paid_cm-net.cm)}). Closing four stores overnight removes up to {ru(fixed*4*28,0)} in gross cost per city if avoidable. Deduct lost variable CM and weigh retention and brand risk.",
        9.6,
        lead=13,
    )
    head(706, "Decision gates   /   first 30 days")
    para(
        725,
        "Proposed gate. Scale only if Bengaluru earns positive CM per store-night and conversion and repeat each stay within two percentage points of a concurrent paid comparison. Otherwise hold. Check whether rider shifts require 15 days’ notice before changing coverage.",
        9.7,
        lead=13.2,
    )
    para(
        772,
        f'Baseline differences were jointly significant (Wald p = {b["omnibus"]["p"]:.6f}). Shared rider capacity can spill across arms. Recheck the forecast if competitors cut fees or festive demand shifts.',
        9.5,
        lead=13,
    )
    end()


def audit():
    begin(
        3,
        "01    /    Data quality",
        "One delivery, one event ID",
        "Orders cover 3 August to 22 November 2026. A refund is a separate financial event. Removing its suffix too early can erase the sale it reverses.",
    )
    head(166, "From raw events to unique deliveries")
    vals = [
        a["raw_rows"],
        a["unique_events"],
        a["unique_events"] - a["tests"],
        a["deliveries"] + a["linked"],
        a["deliveries"],
    ]
    for i, (v, k) in enumerate(
        zip(
            vals,
            [
                "Raw events",
                "After copies",
                "After tests",
                "After cancellations",
                "After refunds",
            ],
        )
    ):
        x = 48 + i * 106
        top = 300 - (v - 310000) * 0.0034
        rect(x, top, 86, 300 - top, T if i == 4 else N)
        text(x + 43, top - 6, f"{v:,}", 10, N, "B", "c")
        text(x + 43, 315, k, 8.6, G, "R", "c")
        if i:
            text(x + 43, 331, f"−{vals[i-1]-v:,}", 9, G, "R", "c")
    text(
        L,
        350,
        "Bars start at 310,000 events. Counts under each step show the rows removed.",
        8.8,
        G,
    )
    head(383, "The clock changes which orders belong to the night")
    para(
        405,
        f'Add 330 minutes only to the {a["utc_rows"]:,} UTC records. Map {a["city_changes"]:,} inconsistent city labels through the store master. The NIGHT15 promotion provides a check on both sides of midnight.',
        10,
    )
    for i, (name, k) in enumerate(
        [("Before", "promo_before"), ("After", "promo_after")]
    ):
        y = 460 + 24 * i
        text(L, y, name, 10, N, "B")
        rect(115, y - 10, 325, 11, F)
        rect(115, y - 10, 325 * a[k] / a["promo_after"], 11, A if not i else T)
        text(R, y, f'{a[k]:,} of {a["promo_after"]:,}', 10, N, "B", "r")
    head(524, "Why the exclusions reconcile")
    for i, (label, body) in enumerate(
        [
            (
                "3,702 duplicate IDs",
                "Same source and label 1,133. Label alone changed 1,022. Source alone changed 775. Both changed 772. Keep the first copy after checking economic equivalence.",
            ),
            (
                "18,921 missing times",
                "102 cancellation copies, 123 refund copies and 30 test cancellations explain the 255 gap. The rest are 8,661 cancellations and 10,005 refunds. Zero deliveries lack a time.",
            ),
            (
                "10,005 refunds",
                "Each -R matches one parent, store and customer exactly six hours earlier. Attribute value to the original trip. The last posting on 23 November adds no trading night.",
            ),
            (
                "275 negative bases",
                "Two binary floating-point ties inflated the initial 277. Decimal comparisons agree with integer paise. Keep all legitimate deliveries even when net GMV falls below discount.",
            ),
        ]
    ):
        y = 551 + 62 * i
        line(L, y - 14, R, y - 14)
        text(L, y, label, 9.8, T, "B")
        para(y, body, 9.4, D - 144, L + 144, lead=12.5)
    link(L, 800, "Full anomaly register and treatment", GH + "/blob/main/docs/audit.md")
    end()


def ledger():
    begin(
        4,
        "02    /    Unit economics",
        "The average trip covers variable costs",
        "The launch ledger covers 28 September to 22 November. Night runs from midnight to just before 04:00 IST. Day includes the remaining 20 hours.",
    )
    head(169, "Contribution per night delivery")
    vals = [
        float(n[k]) / n["n"] * sign
        for k, sign in [
            ("goods_margin", 1),
            ("fees", 1),
            ("rider_cost", -1),
            ("packaging", -1),
            ("store_cost", -1),
        ]
    ]
    total = 0
    line(L, 326, R, 326)
    for i, (v, name) in enumerate(
        zip(vals + [sum(vals)], ["Goods", "Fee", "Rider", "Packaging", "Store", "CM"])
    ):
        if i == 5:
            total = 0
        x = L + 13 + i * 89
        y = 326 - total * 1.06
        total += v
        top = min(y, 326 - 1.06 * total)
        rect(x, top, 60, abs(v) * 1.06, RED if i == 5 else T if v > 0 else A)
        if i < 4:
            line(x + 60, 326 - 1.06 * total, x + 89, 326 - 1.06 * total, G)
        text(x + 30, top - 6 if v > 0 else 339 - 1.06 * total, ru(v), 9.2, N, "B", "c")
        text(x + 30, 380, name, 9.6, G, "R", "c")
    rows = []
    for k, label in [
        ("gross", "Gross GMV"),
        ("discounts", "Discounts"),
        ("goods_margin", "Goods margin"),
        ("fees", "Delivery fee"),
        ("net_revenue", "Net revenue"),
        ("rider_cost", "Rider"),
        ("packaging", "Packaging"),
        ("variable_total", "Variable CM"),
        ("store_cost", "Night staffing"),
        ("contribution", "Contribution"),
    ]:
        rows.append(
            [
                label,
                *[
                    v
                    for r in (n, d)
                    for v in (ru(float(r[k])), ru(float(r[k]) / r["n"]))
                ],
            ]
        )
    table(
        401,
        ["Launch ledger", "Night total", "Per trip", "Day total", "Per trip"],
        rows,
        [117, 130, 73, 139, 73],
        22,
        9.1,
        bold=(8, 10),
    )
    para(
        666,
        "Goods earn 22% of GMV after discounts. Add the fee and deduct rider, packaging and staffing costs. Rider rates use local hour. Shoulder hours 04–06 and 22–24 cost ₹42, core day ₹34 and night ₹58. Daytime store overhead was unavailable.",
        10.1,
    )
    note(
        730,
        f'Night contribution stays negative. Deducting 22% of refunds gives {ru(n["net_cm_per_order"])} per trip. Deducting the entire refund gives {ru(n["full_cm_per_order"])}. Both preserve original fees and fulfilment costs.',
        65,
    )
    end()


def density():
    begin(
        5,
        "02    /    Store footprint",
        "Low overnight volume drives the loss",
        "Each city operated four stores for 56 nights. The payroll hurdle is the same in each market. Demand per store varies almost twofold.",
    )
    stats(
        155,
        [
            (pct(share), "Gurugram + Hyderabad share"),
            (f'{n["n"]/a["store_nights"]:.2f}', "Orders per store-night"),
            (f'{a["store_nights"]:,}', "Store-nights charged"),
        ],
    )
    head(257, "Contribution and density by city")
    table(
        275,
        ["City", "Trips", "Variable / trip", "CM / trip", "Total CM", "Loss share"],
        [
            [
                k,
                f"{r.n:,.0f}",
                ru(r.variable_per_order),
                ru(r.cm_per_order),
                ru(r.contribution),
                pct(r.loss_pct),
            ]
            for k, r in ct.iterrows()
        ],
        [97, 62, 99, 79, 111, 84],
        28,
        9.2,
    )
    head(454, "Orders needed to cover one open night")
    rows = [
        [
            k,
            f"{r.trips_per_night:.2f}",
            f"{r.minimum_orders:.0f}",
            f"{f.loc[k].paid_target:.0f}",
            f"{f.loc[k].free_target:.0f}",
        ]
        for k, r in ct.iterrows()
    ]
    table(
        474,
        ["City", "Observed", "Current mix", "₹25 paid", "₹0 free"],
        rows,
        [124, 100, 116, 96, 96],
        26,
        9.8,
    )
    para(
        630,
        f"Divide {ru(fixed,0)} by the relevant variable contribution per trip and round up to a whole order. Paid and free thresholds use the corresponding trial arm’s unit economics. Volume may change when fees change.",
        10.5,
    )
    head(701, "A fairer speed comparison")
    para(
        724,
        f'Night orders met their 15-minute promise {pct(q["5"][0]["on_time_pct"])} of the time. Hold the promise at ten minutes and only {a["night_10m"]:,} night trips qualify ({pct(100*a["night_10m"]/n["n"])}), versus {pct(q["5"][1]["on_time_pct"])} by day. Do not read the higher night SLA as faster delivery.',
    )
    link(
        L,
        797,
        "City and hour detail",
        GH + "/blob/main/reports/figures/03_city_hours.png",
    )
    end()


def answers():
    begin(
        6,
        "03    /    Official answers",
        "Twelve questions, reconciled",
        "Unless specified, figures use unique delivered orders during the eight launch weeks. Monetary values are in rupees. SQL appears on pages 13–14.",
    )
    rows = (ROOT / "docs/answers.md").read_text(encoding="utf8").splitlines()
    y = 154
    for i, row in enumerate([v for v in rows if v.startswith("| [Q")], 1):
        _, _, k, v, _ = row.split("|")
        k = k.strip()
        v = v.strip()
        lh = simpleSplit(k, "B", 9.4, 156)
        rv = simpleSplit(v, "R", 9.8, 315)
        h = max(len(lh), len(rv)) * 13 + 17
        if i % 2:
            rect(L, y, D, h, F)
        text(L + 7, y + 17, f"{i:02}", 9.4, T, "B")
        para(y + 17, k, 9.4, 156, L + 36, N, 13, "B")
        para(y + 17, v, 9.8, 315, L + 207, N, 13)
        y += h
    assert y < 720
    para(
        y + 25,
        "Q8 counts repeat orders even on the same night. Q10 precedes test and status exclusions. Q11 counts UTC stamps before deduplication. Q12 includes all assignees, including zero-order customers. Frequency among buyers alone is 3.46851607 free and 3.07026661 paid.",
        9.6,
    )
    note(
        713,
        "Reproduce Q12 by dividing deliveries by assigned customers in each arm. Calculate the ratio before rounding. Rounding the displayed 14.855% a second time would shift the answer by 0.01 percentage point.",
        62,
    )
    link(
        L,
        798,
        "Official wording and individual queries",
        GH + "/blob/main/docs/answers.md",
    )
    end()


def readout():
    begin(
        7,
        "04    /    Experiment",
        "The waiver changed frequency",
        "All 42,000 customers could order at night. Assignment determined who paid ₹25. Compare 21,098 free with 20,902 control, counting customers with zero orders.",
    )
    head(160, "Pre-launch standardised differences")
    metrics = b["metrics"]
    for i, (k, r) in enumerate(metrics.items()):
        y = 182 + 13 * i
        name = {
            "conversion_pct": "Active",
            "tenure_days": "Tenure",
            "refund_pct": "Refunds",
            "on_time_pct": "On time",
            "gross": "GMV",
            "aov": "AOV",
        }.get(k, k.title())
        text(L, y, name, 8.6, G)
        line(126, y - 3, 249, y - 3, B)
        line(190, y - 10, 190, y + 4, N)
        dot(190 + 1800 * r["smd"], y - 3, T, 3)
        text(292, y, f"{r['smd']:+.4f}", 8.5, N, "R", "r")
    para(
        187,
        f'Assignment split p = {b["srm"][1]:.3f}. The largest absolute gap is only 0.031 SD, but activity and tenure differ. The joint Wald test finds imbalance (χ² = {b["omnibus"]["chi2"]:.2f}, df = 10, p = {b["omnibus"]["p"]:.6f}). Check assignment records. The test alone cannot establish a failed randomisation.',
        10,
        249,
        323,
        lead=14.5,
    )
    head(349, "Free minus paid   /   eight-week outcomes")
    rows = []
    for k, name in [
        ("conversion_pct", "Converted (%)"),
        ("trips", "Trips / user"),
        ("gross", "GMV / user"),
        ("variable", "Variable CM / user"),
        ("cm", "Allocated CM / user"),
        ("per_buyer", "Trips / buyer"),
        ("aov", "Gross AOV"),
        ("net_aov", "Net AOV"),
    ]:
        r = o[k]
        fmt = (
            (lambda x: f"{x:.4f}")
            if k in ["trips", "per_buyer"]
            else (lambda x: f"{x:.2f}") if k == "conversion_pct" else ru
        )
        rows.append(
            [
                name,
                fmt(r["control"]),
                fmt(r["free"]),
                fmt(r["delta"]),
                interval(r, fmt),
                prob(r["p"]),
            ]
        )
    table(
        365,
        ["Night measure", "Paid", "Free", "Effect", "95% CI", "p"],
        rows,
        [128, 69, 69, 68, 133, 65],
        22,
        8.9,
        bold=(4,),
    )
    para(
        583,
        "The first five rows use assignment. Conversion differences are percentage points. Trips per buyer and AOV condition on buying. Use customer-level Welch tests, a two-proportion z test for conversion and customer-clustered influence values for ratios.",
        9.6,
    )
    head(642, "After baseline adjustment   /   HC3 intervals")
    table(
        660,
        ["Per assignee", "Effect", "95% CI", "p"],
        [
            [
                name,
                (ru if k != "orders" else lambda x: f"{x:+.4f}")(adj[k]["delta"]),
                interval(adj[k], ru if k != "orders" else lambda x: f"{x:+.4f}"),
                prob(adj[k]["p"]),
            ]
            for k, name in [
                ("orders", "Night trips"),
                ("night", "Night variable CM"),
                ("combined", "24-hour variable CM"),
            ]
        ],
        [186, 91, 175, 80],
        22,
        9.2,
    )
    para(
        770,
        "Controls include city, tenure, pre-launch activity, order count and spend. Adjusted night and all-hours contribution effects remain negative.",
        9.6,
    )
    end()


def novelty():
    begin(
        8,
        "04    /    Fee economics",
        "Extra trips covered 22% of waived fees",
        "The bridge scales control frequency to the free group. This estimates how many trips would have paid the fee. Fixed staffing stays unchanged across arms.",
    )
    rows = []
    for k, r, lift in [("All eight", br, o["trips"]["lift"])] + [
        (k, v["bridge"]["base"], v["frequency"]["lift"]) for k, v in late.items()
    ]:
        rows.append(
            [k, pct(lift), *[ru(r[v]) for v in ("incremental", "fee", "mix", "impact")]]
        )
    table(
        159,
        ["Window", "Lift", "Extra trips", "Fees lost", "Mix", "CM change"],
        rows,
        [75, 60, 96, 105, 86, 110],
        28,
        9.2,
    )
    para(
        294,
        f'The free group placed {br["extra"]:,.1f} extra trips above an estimated {br["baseline"]:,.1f} baseline. Value each extra trip at {ru(br["unit"])} excluding the fee. That recovers {pct(-100*br["incremental"]/br["fee"])} of lost fees. Differences in basket and discount economics account for the remaining mix term.',
        10,
    )
    head(365, "Weekly night frequency lift")
    curve(
        417,
        135,
        ["W" + str(i) for i in range(1, 9)],
        [("Free vs paid, %", wk.lift.tolist(), T)],
        [(wk.lift_low.tolist(), wk.lift_high.tolist(), P)],
        pc=True,
    )
    text(R, 398, "Shading shows pointwise 95% confidence intervals", 8.5, G, "R", "r")
    para(
        603,
        f"Lift fell from {pct(wk.lift.iloc[0])} to {pct(wk.lift.iloc[-1])}. Week 8 spans {pct(wk.lift_low.iloc[-1])} to {pct(wk.lift_high.iloc[-1])}. The windows overlap. The final week cannot establish a permanent steady state.",
        10.3,
    )
    head(670, "No detectable improvement in early-buyer retention")
    para(
        694,
        f'Of those buying in weeks 1–2, 2,266 of 2,872 free buyers and 1,855 of 2,361 control buyers returned in weeks 5–8. The gap was {ret["delta"]:.2f} points (95% CI {ret["low"]:.2f} to {ret["high"]:.2f}, p = {ret["p"]:.3f}). Assignment could affect who joined this cohort.',
        10.4,
    )
    note(
        751,
        "To test whether a habit persists, follow both original assignment groups after the waiver ends. Keep the same eligibility rules and track all-hours contribution.",
        50,
    )
    end()


def groups():
    begin(
        9,
        "04    /    Heterogeneity",
        "No clear target for a narrower waiver",
        "Each dot measures the change in night variable contribution per assigned customer. Lines show 95% confidence intervals. Negative values favour keeping the fee. Days measure tenure.",
    )
    head(158, "Free minus paid   /   ₹ per assignee")
    sub = [r for r in s["subgroups"] if r["metric"] == "variable"]

    def X(v):
        return 397 + v * 10

    for x, t in [(L, "Segment"), (452, "Effect"), (510, "FDR q"), (R, "MDE ₹")]:
        text(x, 190, t, 9, G, "B", "l" if x == L else "r")
    for v in [-20, -15, -10, -5, 0]:
        line(X(v), 200, X(v), 475, N if v == 0 else B)
        text(X(v), 190, v, 8.6, G, "R", "c")
    for i, r in enumerate(sub):
        y = 214 + i * 25
        group = {"city": "City", "prior_trips": "Prior trips", "tenure": "Days"}[
            r["segment"]
        ]
        text(L, y, group + "   /   " + str(r["level"]), 9.4, N)
        line(X(r["low"]), y - 3, X(r["high"]), y - 3, T, 1.6)
        dot(X(r["delta"]), y - 3, N, 3.4)
        for x, k in [(452, "delta"), (510, "q"), (R, "mde")]:
            text(x, y, prob(r[k]) if k == "q" else f"{r[k]:.2f}", 9.2, G, "R", "r")
    para(
        505,
        f'Minimum detectable effect (MDE) uses 2.80 standard errors for roughly 80% power. Benjamini–Hochberg correction covers 33 within-group contrasts. Across nine separate interaction tests the lowest adjusted q was {min(v["q"] for v in s["interactions"]):.3f}. A difference within a segment does not establish a difference between segments.',
        10.1,
    )
    head(592, "Could this result be wrong?")
    boot = s["bootstrap"]
    para(
        616,
        f'Resampling customers within arms {s["resamples"]:,} times gives a night variable CM interval of {interval(boot["variable"])} and a 24-hour interval of {interval(boot["all_variable"])}. Capping customer outcomes at pooled 1st and 99th percentiles changes the night estimate to {ru(s["skew"]["variable"]["winsor"]["delta"])}. The sign survives both checks.',
        10.5,
    )
    note(
        695,
        "Shared riders and stores allow congestion to spill between arms. Customer-level intervals miss system-wide shocks. Shared capacity and the short follow-up limit what a full rollout could deliver.",
        65,
    )
    link(
        L,
        803,
        "All segment estimates and corrected tests",
        GH + "/blob/main/docs/estimates.md",
    )
    end()


def halo():
    begin(
        10,
        "Bonus 01    /    Daytime demand",
        "Daytime gains fall short",
        "Compare daytime outcomes by original fee assignment. Both groups could use night delivery. Their daytime difference estimates the spillover from the offer.",
    )
    head(158, "Daytime orders per assigned customer before launch")
    pre = s["pretrend"]
    curve(
        214,
        118,
        [f"W{i}" for i in range(1, 9)],
        [
            (k, [v[key] for v in pre["pre_weeks"]], col)
            for k, key, col in [
                ("Future free group", "free", T),
                ("Future paid group", "control", N),
            ]
        ],
    )
    para(
        380,
        f'The joint pre-trend test gives p = {pre["joint_p"]:.3f}. A linear slope test finds a difference (p = {pre["slope"]["p"]:.3f}). Prefer the randomised post-launch contrast. Treat the difference in changes (DiD) as a sensitivity check.',
        10.3,
    )
    h = df("halo_summary").set_index(["source", "metric", "window"])
    rows = []
    for k, label, fmt in [
        ("trips", "Day trips", lambda x: f"{x:.4f}"),
        ("variable", "Day CM", ru),
    ]:
        for win in ["post", "change"]:
            r = h.loc[("assignment", k, win)]
            rows.append(
                [
                    label + ("   /   post" if win == "post" else "   /   DiD"),
                    fmt(r.control),
                    fmt(r.free),
                    fmt(r.delta),
                    interval(r, fmt),
                    prob(r.p),
                ]
            )
    table(
        437,
        ["Per user", "Paid", "Free", "Gap", "95% CI", "p"],
        rows,
        [121, 69, 69, 66, 141, 66],
        23,
        9.3,
    )
    day = h.loc[("assignment", "variable", "post")]
    stats(
        577,
        [
            (ru(o["variable"]["delta"]), "Night CM / user"),
            (ru(day.delta, 2, True), "Day CM / user"),
            (ru(o["all_variable"]["delta"]), "Combined CM / user"),
        ],
    )
    head(683, "Did actual night buyers place more daytime orders?")
    r = h.loc[("self_selected", "trips", "post")]
    di = h.loc[("self_selected", "trips", "change")]
    para(
        707,
        f"Night buyers averaged {r.free:.3f} daytime trips versus {r.control:.3f} for non-buyers. The change gap was {di.delta:.3f} trips (p = {di.p:.3f}). Schedules and shopping needs can influence both outcomes. This self-selected comparison cannot establish displacement.",
    )
    text(
        L,
        792,
        "The 24-hour interval uses day and night totals summed within each customer.",
        9.3,
        G,
    )
    end()


def outlook():
    begin(
        11,
        "Bonus 02    /    23 Nov – 20 Dec 2026",
        "What four more weeks could cost",
        f"Plan for {net.orders:,.0f} orders at the current mix. The 80% range is {net.orders_low80:,.0f}–{net.orders_high80:,.0f} and the 95% range is {net.orders_low95:,.0f}–{net.orders_high95:,.0f}. Even the high end falls short of covering staffing at the historical mix.",
    )
    w = df("forecast_weekly").query("city=='Network'").sort_values("date")
    hist = (
        df("store_nights")
        .groupby("service_date")
        .orders.sum()
        .values.reshape(8, 7)
        .sum(axis=1)
    )
    curve(
        185,
        98,
        [f"W{i}" for i in range(1, 9)] + ["23 Nov", "30 Nov", "7 Dec", "14 Dec"],
        [("Actual W1–8  /  current mix forecast", list(hist) + w.orders.tolist(), N)],
        [
            (w["orders_low" + k].tolist(), w["orders_high" + k].tolist(), col)
            for k, col in [("95", "#D7E3EF"), ("80", "#89CFC5")]
        ],
    )
    text(R, 169, "Teal 80%    /    Blue 95%", 8.5, G, "R", "r")
    head(332, "Rolling backtest   /   three seven-day folds")
    scores = pd.DataFrame(s["forecast"]["scores"])
    rows = []
    for city in cities + ["Network"]:
        sel = scores[scores.city == city].sort_values("wape").iloc[0]
        rows.append(
            [
                city,
                sel.model,
                *[f"{sel[k]:.2f}" for k in ["mae", "rmse"]],
                pct(sel.wape),
                pct(sel.mape),
            ]
        )
    table(
        348,
        ["Market", "Best WAPE", "MAE", "RMSE", "WAPE", "MAPE"],
        rows,
        [119, 101, 75, 75, 81, 81],
        19,
        9.2,
        (0, 1),
    )
    para(
        481,
        "Compare seasonal naive, damped smoothing, ridge and the trailing mean on 2–22 November. Mean7 holds the last seven-day average constant. Each week therefore repeats 1,223 Bengaluru, 1,111 Mumbai and 619 Gurugram orders. The same 21 days informed model choice and scoring.",
        9.5,
        lead=12.8,
    )
    head(540, "Modeled CM   /   central estimate and 95% demand range")
    table(
        555,
        ["Market", "Current mix", "95% range", "All paid", "95% range"],
        [
            [
                k,
                cash(f.loc[k].cm),
                rng(f.loc[k], "cm"),
                cash(f.loc[k].paid_cm),
                rng(f.loc[k]),
            ]
            for k in cities + ["Network"]
        ],
        [75, 79, 149, 77, 152],
        21,
        8.25,
        bold=(5,),
    )
    para(
        701,
        "The paid case scales volume by city control-to-pooled order frequency and uses paid unit contribution. Staffing stays fixed. Aggregate simultaneous city errors before estimating network uncertainty. Multiply horizon-specific rolling RMSE by 1.28155 or 1.95996. Only 15 overlapping 28-day windows inform the normal approximation. Coverage is unverified. Pricing response, weather and holiday shifts are outside the bands.",
        9.9,
        lead=13.5,
    )
    link(
        L,
        798,
        "All model comparisons and calibration details",
        GH + "/blob/main/docs/forecast.md",
    )
    end()


def judgment():
    begin(
        12,
        "05    /    Dashboard and analytical judgment",
        "How to check a result",
        "The public app runs from a read-only DuckDB catalog and compact Parquet and JSON files. The navigation separates exploratory filters from fixed study populations.",
    )
    rows = [
        ["Overview", "Change city, hours, weeks, fee arm or refund treatment."],
        [
            "City & store economics",
            "Inspect 28 stores, 16 overnight locations and their cost thresholds.",
        ],
        [
            "Experiment & halo",
            "Compare all assignees over the full trial and the two late windows.",
        ],
        [
            "Four-week forecast",
            "Inspect city models, current demand and the paid scenario.",
        ],
        [
            "Audit & answers",
            "Run each official query and inspect the cleaning evidence.",
        ],
        ["Ask the data", "Choose a starter or ask for a single metric and grouping."],
    ]
    table(152, ["View", "What to check"], rows, [158, 374], 23, 9.3, (0, 1))
    head(346, "Two safeguards behind the numbers")
    para(
        371,
        "Each delivery retains ₹2,300 divided by the original store-night volume. Filters add those shares. A shift with zero orders is charged separately to a complete all-arm night. The public Bengaluru free-delivery slice keeps ₹272,754.76 across 5,339 trips.",
        10.1,
    )
    para(
        427,
        "Questions select SQL templates through validated slots. One read-only SELECT or WITH query may run for five seconds and return 100 rows. The SQL and CSV stay visible. The optional classifier is off. Unsupported questions receive a refusal.",
        10.1,
    )
    head(494, "AI judgment   /   what changed under review")
    para(
        517,
        "AI assisted with code, tests, charts and drafting. Independent calculations and checks against the cost sheet changed these decisions.",
        10,
    )
    for i, (k, v) in enumerate(
        [
            (
                "Event identity",
                "Exact rows missed 2,569 copies. Match the full ID first, including the refund suffix.",
            ),
            (
                "Metric wording",
                "Use gross AOV and literal cost-sheet CM. Show refund alternatives separately.",
            ),
            (
                "Precision",
                "Integer paise removed two false ties from 277 floating-point flags.",
            ),
            (
                "Profit bridge",
                f'Two terms left {ru(br["mix"])} unexplained. A basket and discount mix term closed the gap.',
            ),
            (
                "Forecast tails",
                "The empirical 95% radius hit the largest error. The width ratio moved from 1.02× to 1.53×.",
            ),
            (
                "Browser checks",
                "Replace missing-value labels and internal field names. Test reset, CSV export and refusal in the public app.",
            ),
        ]
    ):
        y = 565 + i * 38
        line(L, y - 12, R, y - 12)
        text(L, y, k, 9.4, T, "B")
        para(y, v, 9.3, D - 129, L + 129, lead=12.1)
    link(L, 801, "Detailed judgment log", GH + "/blob/main/docs/ai_judgment_log.md")
    end()


def appendix(num, qs):
    begin(
        num,
        "Appendix    /    DuckDB SQL",
        f"Official queries   /   {qs[0][0]}–{qs[-1][0]}",
        "Run from the repository root against data/processed/night_owl.duckdb. The adjacent Parquet files supply the underlying rows. Line wraps preserve SQL tokens.",
    )
    y = 156
    for k, title, sql in qs:
        lines = []
        for l in (sql + ";").splitlines():
            lines += textwrap.wrap(
                l,
                98,
                subsequent_indent="    ",
                break_long_words=False,
                break_on_hyphens=False,
            )
        rect(L, y, D, 18, F)
        text(
            L + 6,
            y + 12,
            "Q"
            + k
            + "    /    "
            + [
                "Delivered orders",
                "Net GMV by city",
                "Night share",
                "Average order value",
                "Delivered within promise",
                "Contribution after store costs",
                "Lowest city CM",
                "Night repeat",
                "Refund value share",
                "Duplicate events",
                "UTC stamps",
                "Orders per assigned customer",
            ][int(k) - 1],
            9,
            T,
            "B",
        )
        y += 32
        for l in lines:
            text(L + 5, y, l, 8.55, N, "M", limit=D - 8)
            y += 12
        y += 10
    assert y < 790
    if num == 13:
        note(
            705,
            "Q6 computes the store bill from the complete calendar. The calendar includes empty shifts, so low volume never reduces the total staffing charge.",
            54,
        )
    link(
        L,
        798,
        "Open the original SQL with the organiser’s wording",
        GH + "/blob/main/sql/02_answers_12.sql",
    )
    end()


def build(name, pages):
    global pdf
    pdf = canvas.Canvas(
        str(REP / name), pagesize=(W, H), invariant=1, pageCompression=1
    )
    pdf.setTitle(
        "Zippto Night Owl   /   "
        + ("CFO decision memo" if name == MEMO else "Night delivery economics")
    )
    pdf.setAuthor(AUTHOR)
    pdf.setCreator("Zippto Night Owl")
    for draw in pages:
        draw()
    pdf.save()


if __name__ == "__main__":
    build(MEMO, [memo])
    build(
        "zippto_night_owl_report.pdf",
        [
            cover,
            memo,
            audit,
            ledger,
            density,
            answers,
            readout,
            novelty,
            groups,
            halo,
            outlook,
            judgment,
            lambda: appendix(13, queries[:6]),
            lambda: appendix(14, queries[6:]),
        ],
    )
