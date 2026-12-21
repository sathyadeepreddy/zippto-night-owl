from dataclasses import replace

import pytest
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
