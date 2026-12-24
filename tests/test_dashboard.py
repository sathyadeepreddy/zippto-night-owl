from dataclasses import replace
from pathlib import Path
import re

import pytest
from pyarrow.parquet import read_schema
from streamlit.testing.v1 import AppTest
from app.assistant import ask, STARTERS
from app.ledger import Scope, metrics, query, snapshot, official, frame

night = Scope(band="Night 00–04")


def test_default_ledger():
    assert metrics(Scope()).orders.item() == 173726
    row = metrics(night).iloc[0]
    assert row.orders == 29343
    assert round(row.cm_order, 2) == -21.52
    assert round(row.on_time_pct, 2) == 80.31
    assert round(row.repeat_pct, 2) == 85.72
    assert round(row.store_cost, 2) == 2060800
    for dim in ("group", "city", "week", "hour", "store"):
        cuts = metrics(night, dim)
        assert cuts.store_cost.sum() == pytest.approx(row.store_cost)
        assert cuts.contribution.sum() == pytest.approx(row.contribution)


def test_frozen():
    s = replace(night, cities=("Bengaluru",), arm="free_delivery")
    r = metrics(s).iloc[0]
    assert r.orders == 5339
    assert round(r.cm_order, 2) == -12.72
    assert round(r.store_cost, 2) == 272754.76
    assert r.store_cost == pytest.approx(
        query("""select sum(2300.0/store_orders) AS cost from orders
        where arm='free_delivery' and city='Bengaluru' and night""").cost.item()
    )
    assert metrics(replace(s, basis="Full refund")).cm_order.item() == pytest.approx(
        r.full_cm
    )


def test_evidence():
    a = snapshot("metrics_snapshot")["audit"]
    assert a["lag_6h"] == a["linked"] == 10005
    assert [
        sum(r[k] for r in a["promo_hours"][:4]) for k in ("raw_clock", "ist_clock")
    ] == [3751, 5317]
    questions, _ = official()
    assert len(questions) == 12
    for n, _, sql in questions:
        assert len(query(sql)) == len(snapshot("metrics_snapshot")["answers"][n])


@pytest.mark.parametrize(
    "prompt",
    [
        "DROP TABLE orders",
        "DELETE FROM orders",
        "PRAGMA database_list",
        "ATTACH 'x'",
        "select 1; select 2",
        "orders;",
        "WITH x as (delete from orders) select * from x",
        "select * from read_csv('/etc/passwd')",
        "select * from 'bad.csv'",
        "select * from glob('*')",
    ],
)
def test_guard(prompt):
    for f in (ask, query):
        with pytest.raises(ValueError):
            f(prompt)


@pytest.mark.parametrize(
    "prompt,answer",
    list(
        zip(
            STARTERS,
            [
                "−₹52.14",
                "85.96%",
                "36.57%",
                "−₹2,172.24",
                "0.0392",
                "4,892",
                "49",
                "102,224",
            ],
        )
    )
    + [
        ("How many night orders?", "29,343"),
        ("Gross night AOV", "₹475.08"),
        ("Night on-time rate", "80.31%"),
        ("Duplicate orders", "3,702"),
        ("Night refund rate", "2.72%"),
        ("Night order lift", "14.85%"),
        ("Night orders by arm", "15,754"),
        ("Night variable CM", "₹48.71"),
    ],
)
def test_answers(prompt, answer):
    text, scope, sql, df = ask(prompt)
    assert answer in text and scope and len(df) <= 100
    assert sql.startswith(("SELECT", "WITH"))
    if prompt == STARTERS[2]:
        expected = (
            frame("weekly_experiment").query("metric=='trips'").sort_values("week")
        )
        assert df.lift_pct.tolist() == pytest.approx(expected.lift.tolist())


def test_unsupported():
    for prompt in [
        "Weather in Delhi",
        "What is the median order value?",
        "forecast next year",
        "orders week 19",
    ]:
        with pytest.raises(ValueError):
            ask(prompt)


def app():
    t = AppTest.from_file("app/dashboard.py", default_timeout=20).run()
    assert not t.exception
    return t


def test_pages():
    t = app()
    for page in t.sidebar.radio[0].options:
        t.sidebar.radio[0].set_value(page).run()
        assert not t.exception, page
        assert t.title[0].value == page
        if page == "Experiment & halo":
            for window in ("W5–W8", "W8"):
                t.main.radio[0].set_value(window).run()
                assert not t.exception
        if page == "4-week forecast":
            t.main.radio[0].set_value("Daily").run()
            assert not t.exception
        if page == "Audit & answers":
            t.button(key="run12").click().run()
            assert not t.exception and len(t.session_state["result12"]) == 2
            t.main.radio[0].set_value("Cleaning checks").run()
            assert not t.exception
        if page == "Ask the data":
            t.button(key="chip0").click().run()
            assert (
                not t.exception and "Hyderabad" in t.session_state["history"][0][1][0]
            )


def test_filters():
    t = app()

    def html():
        assert not t.exception
        return " ".join(x.proto.body for x in t.get("html"))

    assert "173,726" in html()
    t.selectbox(key="band").set_value("Night 00–04").run()
    assert all(v in html() for v in ("29,343", "−₹21.52", "80.31%"))
    t.multiselect(key="cities").select("Bengaluru")
    t.selectbox(key="arm").set_value("free_delivery").run()
    assert "5,339" in html() and "−₹12.72" in html()
    t.sidebar.radio[0].set_value("City & store economics").run()
    assert not t.exception
    t.slider[0].set_range(1, 8).run()
    assert not t.exception
    t.sidebar.button[1].click().run()
    assert t.slider[0].value == (9, 16) and not t.exception


@pytest.mark.parametrize(
    "prompt,expected",
    [
        ("Night lift in week 8", "-0.03%"),
        ("Network break even", "48"),
        ("What is the total night loss?", "−₹631,513.43"),
        ("Night orders by weekday", "4,308"),
        ("Night orders by hour", "12,281"),
        ("Which store-night was best?", "₹1,580.29"),
        ("4-week forecast", "14,141"),
    ],
)
def test_dimensions(prompt, expected):
    assert expected in ask(prompt)[0]


def test_multiscope():
    s = Scope(("Mumbai", "Gurugram"), "Night 00–04", (10, 13))
    assert metrics(s).store_cost.item() == pytest.approx(8 * 28 * 2300)
    hours = sum(
        metrics(replace(s, band=f"{h:02}–{h+1:02}")).store_cost.item() for h in range(4)
    )
    assert hours == pytest.approx(metrics(s).store_cost.item())
    assert metrics(replace(s, weeks=(1, 8))).orders.item() == 0
    assert metrics(replace(s, weeks=(1, 8))).contribution.item() == 0


def test_cap_and_fallback():
    assert len(ask("Best store-night")[3]) == 100
    assert len(query("SELECT * FROM orders", 3)) == 3
    for prompt in (
        "weekly orders by city",
        "orders by category",
        "What is the temperature?",
    ):
        with pytest.raises(ValueError):
            ask(prompt)


def test_processed_dictionary_covers_parquet_schemas():
    root = Path(__file__).resolve().parents[1]
    dictionary = (root / "docs/data_dictionary.md").read_text(encoding="utf8")
    groups = [
        (("deliveries",), "### `deliveries.parquet`", "### `users.parquet`"),
        (("users",), "### `users.parquet`", "### `store_nights.parquet`"),
        (("store_nights",), "### `store_nights.parquet`", "### Derived measures"),
        (("weekly_experiment", "halo_summary"), "## Experiment estimates", "## Night demand forecasts"),
        (("forecast_backtest",), "## Night demand forecasts", "### Outlook"),
        (("forecast_daily", "forecast_weekly", "forecast_period"), "### Outlook", None),
    ]
    processed = root / "data/processed"
    checked = set()
    for names, start, end in groups:
        section = dictionary.split(start, 1)[1]
        if end:
            section = section.split(end, 1)[0]
        documented = set(re.findall(r"`([a-zA-Z_][a-zA-Z0-9_]*)`", section))
        for name in names:
            path = processed / f"{name}.parquet"
            checked.add(path)
            missing = set(read_schema(path).names) - documented
            assert not missing, f"{name}: undocumented columns {sorted(missing)}"
    assert checked == set(processed.glob("*.parquet"))


@pytest.mark.parametrize("comment", ["-- review note", "/* review note */"])
def test_comment_markers_rejected(comment):
    with pytest.raises(ValueError):
        ask(f"Night orders {comment}")
    with pytest.raises(ValueError):
        query(f"SELECT 1 {comment}")
