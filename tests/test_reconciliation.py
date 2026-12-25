from pathlib import Path
from decimal import Decimal
import json
import numpy as np
import pandas as pd
import duckdb
import pytest
from src.clean_and_build import DB, RAW, OUT, SQL, questions


@pytest.fixture(scope="session")
def db():
    with duckdb.connect(str(DB), read_only=True) as con:
        yield con


@pytest.fixture(scope="session")
def raw():
    return pd.read_csv(RAW / "orders.csv")


@pytest.fixture(scope="session")
def panel(raw):
    a = raw.drop_duplicates("order_id").set_index("order_id")
    d = a.query("not is_test and status=='DELIVERED'").copy()
    r = a.query("not is_test and status=='REFUNDED'").copy()
    r.index = r.index.str.removesuffix("-R")
    d["ts"] = pd.to_datetime(d.created_at, format="mixed", utc=True).dt.tz_localize(
        None
    ) + pd.to_timedelta(d.source_system.eq("legacy_pos") * 330, unit="min")
    d["city"] = d.store_id.map(
        pd.read_csv(RAW / "stores.csv").set_index("store_id").city
    )
    d["arm"] = d.customer_id.map(
        pd.read_csv(RAW / "experiment_assignment.csv")
        .set_index("customer_id")
        .experiment_group
    )
    d["hr"] = d.ts.dt.hour
    d["night"] = d.hr < 4
    d["period"] = np.where(d.night, "Night", "Day")
    d["wk"] = (d.ts - pd.Timestamp("2026-09-28")).dt.days // 7 + 1
    d["band"] = pd.cut(
        d.hr,
        [-1, 3, 5, 11, 17, 21, 23],
        labels=["00–04", "04–06", "06–12", "12–18", "18–22", "22–24"],
    ).astype(str)
    d["refund"] = -r.gmv.reindex(d.index, fill_value=0)
    for col in ["gmv", "refund", "discount", "delivery_fee"]:
        d[col] = (100 * d[col]).round().astype("int64")
    d["net"] = d.gmv - d.refund
    d["rider"] = np.select([d.night, (d.hr < 6) | (d.hr >= 22)], [58, 42], 34)
    d["v"] = 22 * (d.gmv - d.discount) + 100 * d.delivery_fee - 10000 * (d.rider + 7)
    d["charge"] = np.where(
        d.night,
        2300 / d.groupby(["store_id", d.ts.dt.date, "night"]).gmv.transform("size"),
        0,
    )
    return d


def test_waterfall(raw, db):
    a = raw.drop_duplicates("order_id")
    b = a[~a.is_test]
    assert (len(raw), len(a), len(b), len(b[b.status != "CANCELLED"])) == (
        340249,
        336547,
        335647,
        326986,
    )
    assert db.execute(
        "select count(*),count(distinct city),count(*) filter(city is null) from orders"
    ).fetchone() == (316981, 4, 0)
    assert db.execute(
        "select count(*),count(distinct buyer),sum((arm='control')::int) from users"
    ).fetchone() == (42000, 42000, 20902)
    assert db.execute(
        "select count(*) from orders anti join users using(buyer,arm,city)"
    ).fetchone() == (0,)
    assert db.execute(
        "select count(*) from orders where on_time is null"
    ).fetchone() == (0,)
    assert (
        raw.loc[raw.discount.gt(raw.gmv) & raw.status.ne("REFUNDED"), "is_test"].sum()
        == 171
    )
    assert (
        ~raw.customer_id.isin(pd.read_csv(RAW / "customers.csv").customer_id)
    ).equals(raw.is_test)


def test_duplicate_equivalence(raw):
    pairs = raw[raw.order_id.duplicated(False)]
    assert raw.duplicated().sum() == 1133
    assert pairs.groupby("order_id")[
        ["source_system", "city"]
    ].nunique().value_counts().to_dict() == {
        (1, 1): 1133,
        (1, 2): 1022,
        (2, 1): 775,
        (2, 2): 772,
    }
    assert pairs.order_id.nunique() == 3702 and len(pairs) == 7404
    assert pairs.drop_duplicates("order_id").order_id.is_unique
    assert (
        raw.loc[~raw.is_test & raw.status.eq("DELIVERED"), "order_id"]
        .duplicated()
        .sum()
        == 3461
    )


def test_missing(raw):
    missing = raw[raw.delivered_minutes.isna()]
    assert len(missing) == 18921
    assert missing[missing.order_id.duplicated()].status.value_counts().to_dict() == {
        "REFUNDED": 123,
        "CANCELLED": 102,
    }
    unique = missing.drop_duplicates("order_id")
    assert len(unique[unique.is_test & unique.status.eq("CANCELLED")]) == 30
    assert unique[~unique.is_test].status.value_counts().to_dict() == {
        "REFUNDED": 10005,
        "CANCELLED": 8661,
    }
    assert 18921 - 8661 - 10005 == 123 + 102 + 30


def test_clocks(panel, db):
    d = panel
    before = d.created_at.str[11:13].astype(int) < 4
    promo = d.promo_code.eq("NIGHT15")
    assert ((promo & before).sum(), (promo & d.night).sum(), promo.sum()) == (
        3751,
        5317,
        5317,
    )
    assert ((~before & d.night).sum(), (before & ~d.night).sum()) == (8835, 6767)
    assert db.execute(
        """select count(*) from orders where rider<>case when hr<4 then 58 when hr<6 or hr>=22 then 42 else 34 end"""
    ).fetchone() == (0,)
    assert db.execute("select count(*) from orders where hr in (4,5)").fetchone() == (
        0,
    )
    assert db.execute(
        "select count(*) from orders where hr in (22,23) and rider=42"
    ).fetchone() == (29173,)
    assert str(d.ts.max()) == "2026-11-22 23:59:33"
    assert (
        str(db.execute("select last_event from audit").fetchone()[0])
        == "2026-11-23 05:03:47"
    )


def test_refunds(raw, panel, db):
    r = raw.query("status=='REFUNDED'").drop_duplicates("order_id").copy()
    assert r.order_id.str.endswith("-R").all()
    r.index = r.order_id.str[:-2]
    assert len(r) == 10005 and r.index.is_unique and panel.index.is_unique
    p = panel.loc[r.index]
    assert (p.customer_id == r.customer_id).all() and (p.store_id == r.store_id).all()
    t = pd.to_datetime(r.created_at, format="mixed", utc=True).dt.tz_localize(
        None
    ) + pd.to_timedelta(r.created_at.str.endswith("Z") * 330, unit="m")
    assert (t - p.ts == pd.Timedelta(hours=6)).all()
    assert ((p.wk <= 0) & (t >= "2026-09-28")).sum() == 33
    assert ((~p.night) & (t.dt.hour < 4)).sum() == 2946
    assert db.execute("select count(*) from orders where refund>0").fetchone() == (
        10005,
    )


def test_refund_precision(panel, db):
    d = panel
    binary = d.gmv / 100 - d.refund / 100 < d.discount / 100
    exact = d.net < d.discount
    assert (binary.sum(), exact.sum(), (binary & d.net.eq(d.discount)).sum()) == (
        277,
        275,
        2,
    )
    assert (
        db.execute("""select post,night,count(*),sum(floor_delta) from orders
 where net_gmv<discount group by all order by 1,2""").fetchall()
        == [
            (False, False, 101, Decimal("630.7158")),
            (True, False, 144, Decimal("1001.6842")),
            (True, True, 30, Decimal("231.3432")),
        ]
    )


def test_calendar_and_slices(db):
    assert db.execute(
        "select count(*),count(distinct store_id),count(distinct service_date),sum(fixed),sum(unallocated) from store_nights"
    ).fetchone() == (896, 16, 56, 2060800, 0)
    assert db.execute(
        "select min(service_date)::varchar,max(service_date)::varchar from store_nights"
    ).fetchone() == ("2026-09-28", "2026-11-22")
    for keys in ["arm", "hr", "arm,hr"]:
        assert (
            db.execute(
                f"""with pieces as (select store_id,service_date,{keys},fsum(store_night_cost_share) AS allocated
   from orders where night group by all)
   select count(*) from (select store_id,service_date from pieces group by all having round(sum(allocated),8)<>2300)"""
            ).fetchone()
            == (0,)
        )
    assert db.execute(
        "select count(*) from orders where night and store_night_cost_share<>2300.0/store_orders"
    ).fetchone() == (0,)


def test_synthetic():
    with duckdb.connect() as c:
        sql = (SQL / "01_clean.sql").read_text(encoding="utf8")
        c.execute(sql.split("CREATE OR REPLACE TEMP TABLE stamped")[0])
        c.execute("delete from raw")
        c.execute(
            "insert into people values ('fixture', 42001, 'Bengaluru', 'control', 100)"
        )
        c.execute(
            """insert into raw (seq,order_id,customer_id,store_id,created_at,source_system,status,is_test,gmv,discount,delivery_fee)
  select i,id,'fixture','SBEN00',stamp,'app',kind,false,value,0,0 from (values
  (1,'a','2026-09-27 23:59:59','DELIVERED',100),
  (2,'a-R','2026-09-28 05:59:59','REFUNDED',-20),
  (3,'b','2026-09-28 00:00:00','DELIVERED',100),
  (4,'c','2026-09-28 04:00:00','DELIVERED',100),
  (5,'d','2026-09-28 03:59:59','DELIVERED',100)) x(i,id,stamp,kind,value)"""
        )
        c.execute(
            sql[
                sql.index("CREATE OR REPLACE TEMP TABLE stamped") : sql.index(
                    "COPY (FROM facts"
                )
            ]
        )
        assert c.execute(
            "select post,night,rider,refund from delivered order by order_id"
        ).fetchall() == [
            (False, False, 42, 20),
            (True, True, 58, 0),
            (True, False, 42, 0),
            (True, True, 58, 0),
        ]
        assert c.execute(
            "select sum(unallocated)+(select sum(fixed/nullif(store_orders,0)) from facts) from calendar"
        ).fetchone() == (2060800,)

        c.execute("create view store_nights as from calendar")
        c.execute("create view users as from people")
        view = sql[
            sql.index("CREATE OR REPLACE VIEW orders") : sql.index(
                "CREATE OR REPLACE TABLE audit"
            )
        ]
        c.execute(view.replace("'data/processed/deliveries.parquet'", "facts"))
        c.execute((SQL / "03_unit_economics.sql").read_text(encoding="utf8"))
        assert c.execute(
            "select store_cost from economics where period='Night' and grain='period'"
        ).fetchone() == (2060800,)
        assert c.execute(
            "select count(*) from calendar where unallocated=2300"
        ).fetchone() == (895,)
        q6 = c.execute(questions()[5][2]).fetchall()
        assert q6[0] == ("Night", -1030443, -1030443, -1030443)
        assert q6[1] == ("Day", -27, -27, -27)
        assert c.execute(questions()[6][2]).fetchone() == (
            "Bengaluru",
            -257643,
            -257643,
            -257643,
        )


def answers(d, a):
    p = d[d.wk > 0]
    n = p[p.night]
    groups = [n, p[~p.night]]

    def ratio(x, y):
        return round(float(x) / int(y), 8)

    def cm(g, fixed):
        base = g.v.sum() - fixed * 10000
        return tuple(
            ratio(base - k * g.refund.sum(), len(g) * 10000) for k in (0, 22, 100)
        )

    users = pd.read_csv(
        RAW / "experiment_assignment.csv"
    ).experiment_group.value_counts()
    counts = n.arm.value_counts()
    baseline = counts.control / users.control
    cities = p.groupby("city").net.sum().sort_values(ascending=False)
    bycity = {city: cm(g, 224 * 2300) for city, g in n.groupby("city")}
    worst = min(bycity, key=bycity.get)
    buyers = n.customer_id.value_counts()
    return [
        [(len(d),)],
        [
            (i, city, Decimal(int(x)) / 100)
            for i, (city, x) in enumerate(cities.items(), 1)
        ],
        [(ratio(100 * len(n), len(p)),)],
        [
            (
                g.period.iloc[0],
                ratio(g.gmv.sum(), 100 * len(g)),
                ratio(g.net.sum(), 100 * len(g)),
            )
            for g in groups
        ],
        [
            (
                g.period.iloc[0],
                ratio(100 * (g.delivered_minutes <= g.promised_minutes).sum(), len(g)),
            )
            for g in groups
        ],
        [(g.period.iloc[0], *cm(g, f)) for g, f in zip(groups, [2300 * 896, 0])],
        [(worst, *bycity[worst])],
        [
            (
                len(buyers),
                (buyers >= 2).sum(),
                ratio(100 * (buyers >= 2).sum(), len(buyers)),
            )
        ],
        [(g.period.iloc[0], ratio(100 * g.refund.sum(), g.gmv.sum())) for g in groups],
        [(a.order_id.duplicated().sum(),)],
        [(a.created_at.str.endswith("Z").sum(),)],
        [
            (
                k,
                users[k],
                counts[k],
                ratio(counts[k], users[k]),
                ratio(counts[k], n[n.arm == k].customer_id.nunique()),
                round(100 * (counts[k] / users[k] / baseline - 1), 8),
            )
            for k in ["free_delivery", "control"]
        ],
    ]


@pytest.fixture(scope="session")
def expected(panel, raw):
    return answers(panel, raw)


@pytest.mark.parametrize("i", range(12), ids=[f"Q{i}" for i in range(1, 13)])
def test_answer(i, db, expected):
    assert len(questions()) == 12
    num, title, sql = questions()[i]
    assert int(num) == i + 1
    assert (
        num + ". " + title
        in (RAW / "questions.md").read_text(encoding="utf8").splitlines()
    )
    assert db.execute(sql).fetchall() == expected[i]
    snapshot = json.loads((OUT / "metrics_snapshot.json").read_text())
    actual = [tuple(row.values()) for row in snapshot["answers"][num]]
    assert actual == [
        tuple(str(v) if isinstance(v, Decimal) else v for v in row)
        for row in expected[i]
    ]


@pytest.mark.parametrize(
    "grain,cols",
    [
        ("period", []),
        ("city", ["city"]),
        ("hour", ["hr"]),
        ("band", ["band"]),
        ("city_hour", ["city", "hr"]),
        ("city_band", ["city", "band"]),
        ("week", ["wk"]),
        ("arm", ["arm"]),
        ("city_arm", ["city", "arm"]),
        ("store", ["city", "store_id"]),
    ],
)
def test_margins(panel, db, grain, cols):
    keys = ["period"] + cols
    g = panel[panel.wk > 0].groupby(keys)
    variable = g.v.sum() / 10000
    refund = g.refund.sum() / 100
    fixed = g.charge.sum()
    n = g.size()
    result = pd.DataFrame(
        dict(
            n=n,
            variable_total=variable,
            store_cost=fixed,
            cm_per_order=(variable - fixed) / n,
            net_cm_per_order=(variable - fixed - 0.22 * refund) / n,
            full_cm_per_order=(variable - fixed - refund) / n,
        )
    )
    actual = (
        db.execute("select * from economics where grain=?", [grain])
        .df()
        .astype({k: panel[k].dtype for k in keys})
        .set_index(keys)
        .sort_index()
    )
    pd.testing.assert_frame_equal(
        result.round(8),
        actual[result.columns].round(8),
        check_dtype=False,
        check_exact=True,
    )


def test_unique_and_known_cities(raw, panel, db):
    unique = raw.drop_duplicates("order_id")
    assert len(unique) == unique.order_id.nunique()
    assert panel.city.notna().all()
    assert set(panel.city) == {"Mumbai", "Hyderabad", "Gurugram", "Bengaluru"}
    assert (
        panel.city
        == panel.customer_id.map(
            pd.read_csv(RAW / "customers.csv").set_index("customer_id").city
        )
    ).all()
    assert (
        panel.city
        == panel.rider_id.map(
            pd.read_csv(RAW / "riders.csv").set_index("rider_id").city
        )
    ).all()
    assert (
        panel.city
        != panel.assign(
            label=raw.drop_duplicates("order_id").set_index("order_id").city
        ).label
    ).sum() == 95247
    assert db.execute(
        "select count(*) from orders where night and not post"
    ).fetchone() == (0,)


def test_waterfall_components(db, panel):
    for period, g in panel[panel.wk > 0].groupby("period"):
        amounts = [
            g.gmv.sum() * 100,
            g.discount.sum() * 100,
            (g.gmv.sum() - g.discount.sum()) * 22,
            g.delivery_fee.sum() * 100,
            g.rider.sum() * 10000,
            len(g) * 70000,
            g.v.sum(),
        ]
        actual = db.execute(
            """select gross,discounts,goods_margin,fees,rider_cost,packaging,variable_total from economics where grain='period' and period=?""",
            [period],
        ).fetchone()
        assert [x * 10000 for x in actual] == list(map(int, amounts))
        assert g.v.sum() == amounts[2] + amounts[3] - amounts[4] - amounts[5]


def test_spine_has_every_date(db):
    assert db.execute(
        """select count(*) from (select store_id,service_date from store_nights group by all having count(*)<>1)"""
    ).fetchone() == (0,)
    assert db.execute(
        """select count(*) from (select store_id from store_nights group by store_id having count(*)<>56)"""
    ).fetchone() == (0,)
    assert db.execute(
        "select store_cost from economics where period='Night' and grain='period'"
    ).fetchone() == (2060800,)


def test_documented_queries():
    import re

    text = (SQL.parent / "docs/answers.md").read_text(encoding="utf8")
    assert re.findall(r"```sql\n([^;]+);\n```", text) == [q for _, _, q in questions()]


def test_processed_schema(db):
    for name in ["orders", "users", "store_nights"]:
        fields = {r[0] for r in db.execute("describe " + name).fetchall()}
        assert fields.isdisjoint(
            {"customer_id", "order_id", "rider_id", "created_at", "signup_date"}
        )
    assert db.execute(
        "select count(*) from orders where night and delivery_fee<>if(arm='control',25,0)"
    ).fetchone() == (0,)


@pytest.fixture(scope="session")
def study():
    return json.loads((OUT / "experiment_summary.json").read_text())


def test_user_panel_join(db):
    from src.experiment_and_bonus import panel

    users, frames = panel(db)
    assert len(users) == users.buyer.nunique() == 42000
    assert len(frames) == 24
    assert sum(x.trips.sum() for x in frames.values()) == 316981
    assert sum(x.trips.sum() for (night, _), x in frames.items() if night) == 29343
    assert sum(x.allocated.sum() for x in frames.values()) == pytest.approx(
        2060800, abs=1e-7
    )


def test_arm_and_weekly(study):
    u = pd.read_parquet(OUT / "users.parquet")
    a = pd.read_parquet(OUT / "deliveries.parquet").merge(
        u, on=["buyer", "arm", "city"], validate="many_to_one"
    )
    assert len(a) == 316981
    a = a[a.hr < 4].copy()
    assert len(a) == 29343
    a["v"] = (
        0.22 * (a.gmv.astype(float) - a.discount.astype(float))
        + a.delivery_fee.astype(float)
        - 65
    )
    a["charge"] = 2300 / a.groupby(["store_id", "service_date"]).buyer.transform("size")
    weekly = pd.read_parquet(OUT / "weekly_experiment.parquet")
    for arm, col in [("control", "control"), ("free_delivery", "free")]:
        n = u.arm.eq(arm).sum()
        group = a[a.arm == arm]
        for w in range(9):
            slice_ = group if w == 0 else group[group.wk == w]
            expected = dict(
                trips=len(slice_) / n,
                conversion_pct=100 * slice_.buyer.nunique() / n,
                variable=slice_.v.sum() / n,
                aov=slice_.gmv.astype(float).mean(),
            )
            if w == 0:
                expected.update(
                    cm=(group.v - group.charge).sum() / n,
                    gross=group.gmv.astype(float).sum() / n,
                )
            for k, val in expected.items():
                actual = (
                    study["outcomes"][k][col]
                    if not w
                    else weekly.query("week==@w and metric==@k")[col].item()
                )
                assert round(actual, 8) == round(val, 8)
    assert round(a.charge.sum(), 8) == 2060800
    assert round(study["outcomes"]["trips"]["lift"], 2) == 14.85


def test_halo_and_bridge(db, study):
    checks = db.execute(
        (SQL / "05_halo_and_backtest_checks.sql").read_text().split(";")[0]
    ).df()
    halo = pd.read_parquet(OUT / "halo_summary.parquet")
    trips = halo.query("source=='assignment' and metric=='trips'").set_index("window")
    for k, f in enumerate(["control", "free"]):
        assert round(checks.day_change[k], 8) == round(trips.loc["change", f], 8)
        assert round(checks.variable_per_user[k], 8) == round(
            study["outcomes"]["all_variable"][f], 8
        )
    for b in study["bridge"].values():
        assert b["impact"] == pytest.approx(
            b["incremental"] + b["fee"] + b["mix"], abs=1e-6
        )
        assert b["impact"] == pytest.approx(21098 * b["per_user"]["delta"], abs=1e-6)
    assert study["resamples"] == 10000
    assert len(study["interactions"]) == 9
    assert all(0 <= x["q"] <= 1 for x in study["subgroups"])


def test_origins_and_fit(db):
    from src.forecast import history, predict, backtest, MODELS

    h = history(db)
    stored = pd.read_parquet(OUT / "forecast_backtest.parquet")
    assert len(stored) == 4 * 21 * len(MODELS)
    assert (stored.origin < stored.date).all()
    assert stored.origin.nunique() == 3
    for (city, origin, model), part in stored.groupby(["city", "origin", "model"]):
        train = h.loc[:origin, city]
        assert train.index[-1] + pd.Timedelta(days=1) == part.date.min()
        assert len(train) in (35, 42, 49)
        np.testing.assert_allclose(
            predict(train.values, 7, model), part.prediction, rtol=0, atol=1e-9
        )
        np.testing.assert_array_equal(h.loc[part.date, city], part.actual)
    baseline = backtest(h)[0]
    keys = ["city", "model", "origin", "date"]
    pd.testing.assert_frame_equal(stored[keys], baseline[keys], check_dtype=False)
    np.testing.assert_allclose(
        baseline.prediction, stored.prediction, rtol=0, atol=1e-9
    )
    modified = h.copy()
    modified.iloc[35:] += 10000
    check = backtest(modified)[0]
    pd.testing.assert_frame_equal(stored[keys], check[keys], check_dtype=False)
    first = stored.origin == stored.origin.min()
    np.testing.assert_array_equal(baseline.actual[first] + 10000, check.actual[first])
    # Archived forecasts may differ by floating-point roundoff across runtimes.
    np.testing.assert_allclose(
        check.prediction[first], stored.prediction[first], rtol=0, atol=1e-9
    )
    # Within one runtime, the leakage check remains exact.
    np.testing.assert_array_equal(baseline.prediction[first], check.prediction[first])
    for city, part in stored.groupby("city"):
        scores = (part.prediction - part.actual).abs().groupby(part.model).mean()
        assert part[part.selected].model.unique().tolist() == [scores.idxmin()]


def test_forecast_horizons(db):
    daily, weekly, period = [
        pd.read_parquet(OUT / f"forecast_{k}.parquet")
        for k in ["daily", "weekly", "period"]
    ]
    for size, frame in [(1, daily), (7, weekly), (28, period)]:
        assert len(frame) == 5 * 28 // size
        assert not frame.duplicated(["date", "city"]).any()
        assert frame.date.min() == pd.Timestamp("2026-11-23")
        assert frame.end.max() == pd.Timestamp("2026-12-20")
        assert ((frame.end - frame.date).dt.days == size - 1).all()
        for name in ["orders", "cm", "paid_orders", "paid_cm"]:
            assert (frame[name + "_low95"] <= frame[name + "_low80"]).all()
            assert (frame[name + "_low80"] <= frame[name]).all()
            assert (frame[name] <= frame[name + "_high80"]).all()
            assert (frame[name + "_high80"] <= frame[name + "_high95"]).all()
            total = frame[frame.city != "Network"].groupby("date")[name].sum()
            np.testing.assert_allclose(total, frame.loc[frame.city == "Network", name])
            np.testing.assert_allclose(
                frame.groupby("city")[name].sum(), daily.groupby("city")[name].sum()
            )
    for city, sub in period[period.city != "Network"].groupby("city"):
        for regime, field, cm in [
            ("Observed", "orders", "cm"),
            ("control", "paid_orders", "paid_cm"),
        ]:
            v = db.execute(
                "select variable_per_order from breakeven where city=? and regime=?",
                [city, regime],
            ).fetchone()[0]
            assert sub[cm].item() == pytest.approx(sub[field].item() * v - 112 * 2300)


def test_interval_and_late_windows(study):
    from scipy.stats import norm
    p = pd.read_parquet(OUT / "forecast_period.parquet")
    assert (p.calibration_n == 15).all()
    for name in ["orders", "paid_orders", "cm", "paid_cm"]:
        ratio = (p[name+"_high95"]-p[name]) / (p[name+"_high80"]-p[name])
        np.testing.assert_allclose(ratio, norm.ppf(.975)/norm.ppf(.9))
    assert study["balance"]["omnibus"]["df"] == 10
    assert 0.00073 < study["balance"]["omnibus"]["p"] < 0.00075
    for key, value in study["late_bridges"].items():
        for b in value["bridge"].values():
            assert b["impact"] == pytest.approx(b["incremental"]+b["fee"]+b["mix"])
        assert round(value["bridge"]["base"]["impact"]) == {"W8":-45779,"W5–W8":-153561}[key]


def test_common_promise(panel):
    a = json.loads((OUT / "metrics_snapshot.json").read_text())["audit"]
    assert (panel.night & (panel.delivered_minutes <= 10)).sum() == a["night_10m"] == 8319
