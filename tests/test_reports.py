from pathlib import Path
import json
import pandas as pd
from pypdf import PdfReader
from src.clean_and_build import questions

root = Path(__file__).resolve().parents[1]
data = root / "data/processed"
memo = PdfReader(root / "reports/cfo_memo_1page.pdf")
report = PdfReader(root / "reports/zippto_night_owl_report.pdf")
pages = [p.extract_text() for p in report.pages]
m = json.loads((data / "metrics_snapshot.json").read_text())
s = json.loads((data / "experiment_summary.json").read_text())
answers = (root / "docs/answers.md").read_text(encoding="utf8")


def norm(v):
    return "".join(v.split())


def money(v, k=2):
    return ("−" if v < 0 else "") + f"₹{abs(v):,.{k}f}"


def test_pages_and_links():
    assert len(memo.pages) == 1 and len(report.pages) == 14
    assert memo.pages[0].extract_text() == pages[1]
    for page in [*memo.pages, *report.pages]:
        links = {x.get_object()["/A"]["/URI"] for x in page["/Annots"]}
        assert {
            "https://github.com/sathyadeepreddy/zippto-night-owl",
            "https://zippto-night-owl-axfyjate6limkmrc3cee7j.streamlit.app/",
        } <= links
    assert any(
        x.get_object()["/A"]["/URI"].endswith("/reports/cfo_memo_1page.pdf")
        for x in report.pages[0]["/Annots"]
    )


def test_answers_and_sql():
    rows = [r.split("|") for r in answers.splitlines() if r.startswith("| [Q")]
    assert len(rows) == 12
    for row, (k, _, sql) in zip(rows, questions(), strict=True):
        assert norm(row[3]) in norm(pages[5])
        assert norm(sql + ";") in norm(pages[12 if int(k) <= 6 else 13])
    q = m["answers"]
    for val in [
        f"{q['1'][0]['delivered']:,}",
        money(q["6"][0]["cm"]),
        f"{q['5'][0]['on_time_pct']:.2f}%",
        f"{s['outcomes']['trips']['lift']:.2f}%",
        *[f"{r['orders_per_user']:.8f}" for r in q["12"]],
    ]:
        assert val in answers and val in pages[5]


def test_memo_ledger_and_effects():
    night = next(r for r in m["economics"] if r["period"] == "Night")
    assert round(night["cm_per_order"], 8) == m["answers"]["6"][0]["cm"]
    for val in (
        [
            money(night[k])
            for k in ("cm_per_order", "contribution", "variable_per_order")
        ]
        + [
            money(night["contribution"] - float(night[k]), 0)
            for k in ("goods_reversal", "refunds")
        ]
        + [money(s["outcomes"][k]["delta"]) for k in ("variable", "all_variable")]
        + [money(s["adjusted"]["combined"][k]) for k in ("low", "high", "delta")]
        + [
            f"{s['balance']['omnibus']['p']:.6f}",
            f"{100*m['audit']['night_10m']/night['n']:.2f}%",
            f"{s['outcomes']['trips']['lift']:.2f}%",
        ]
    ):
        assert val in pages[1], val
    for w in [s, *s["late_bridges"].values()]:
        assert money(w["bridge"]["base"]["impact"]) in pages[7]


def test_scenarios():
    for r in pd.read_parquet(data / "forecast_period.parquet").itertuples():
        for key in ("paid_cm", "paid_cm_low95", "paid_cm_high95"):
            v = money(getattr(r, key), 0)
            assert v in pages[10]
            if key == "paid_cm" or r.city != "Network":
                assert v in pages[1]
        if r.city == "Network":
            for k in (
                "orders",
                "orders_low80",
                "orders_high80",
                "orders_low95",
                "orders_high95",
            ):
                assert f"{getattr(r,k):,.0f}" in pages[10]
