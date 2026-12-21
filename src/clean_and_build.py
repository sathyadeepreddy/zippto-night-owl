from pathlib import Path
import csv
import json
import os
import re
import duckdb

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "data/processed"
RAW = ROOT / "data/raw"
SQL = ROOT / "sql"
DB = OUT / "night_owl.duckdb"
SCHEMAS = {
    "orders": "order_id customer_id store_id rider_id city created_at source_system status gmv discount delivery_fee promo_code promised_minutes delivered_minutes is_test",
    "customers": "customer_id city signup_date",
    "stores": "store_id city night_enabled",
    "riders": "rider_id city",
    "experiment_assignment": "customer_id experiment_group assigned_at",
    "cost_rider_by_hour": "hour rider_cost_per_order",
}


def validate():
    for name, fields in SCHEMAS.items():
        with (RAW / (name + ".csv")).open(encoding="utf-8-sig") as f:
            if next(csv.reader(f)) != fields.split():
                raise ValueError(f"Unexpected {name} schema")
    costs = json.loads((RAW / "cost_sheet.json").read_text())
    if [
        costs[k]
        for k in (
            "gross_margin_on_goods",
            "packaging_cost_per_order",
            "night_store_cost_per_store_per_night_inr",
        )
    ] != [0.22, 7, 2300]:
        raise ValueError("Cost assumptions differ from v1.1")


def rows(db, sql):
    result = db.execute(sql)
    return [
        dict(zip([c[0] for c in result.description], row)) for row in result.fetchall()
    ]


def audit(db):
    for table in ["raw", "customers", "stores", "riders", "assignment", "rates"]:
        fields = [
            x[0]
            for x in db.execute(f"describe {table}").fetchall()
            if x[0] not in ("promo_code", "delivered_minutes")
        ]
        if db.execute(
            f"select count(*) from {table} where "
            + " or ".join(f"{x} is null" for x in fields)
        ).fetchone()[0]:
            raise ValueError(f"Incomplete {table}")
    for table, key in [
        ("stores", "store_id"),
        ("riders", "rider_id"),
        ("customers", "customer_id"),
        ("assignment", "customer_id"),
        ("rates", "hour"),
        ("refunds", "parent"),
        ("delivered", "order_id"),
    ]:
        if db.execute(
            f"select count(*)!=count(distinct {key}) from {table}"
        ).fetchone()[0]:
            raise ValueError(f"Duplicate {table} key")
    checks = {
        "bad timestamps": """select * from raw where (source_system='legacy_pos')<>ends_with(created_at,'Z') or source_system not in ('app','legacy_pos')""",
        "conflicting copies": """select order_id from (select distinct * exclude(seq,label,source_system,created_at,wall) from stamped) group by 1 having count(*)>1""",
        "unknown status": "select * from events where status not in ('DELIVERED','CANCELLED','REFUNDED')",
        "invalid city": """select * from stamped e left join riders r using(rider_id) left join customers c using(customer_id)
 where e.city is null or e.city is distinct from r.city or (not e.is_test and e.city is distinct from c.city)""",
        "assignment": """select * from customers full join assignment using(customer_id) where signup_date is null or assigned_at is distinct from date '2026-09-28' or experiment_group not in ('control','free_delivery')""",
        "invalid refund": """select * from events where status='REFUNDED' and (not ends_with(order_id,'-R') or gmv>=0 or discount<>0 or delivery_fee<>0)""",
        "unmatched refund": """select * from refunds f anti join delivered d on f.parent=d.order_id and f.customer_id=d.customer_id and f.store_id=d.store_id""",
        "invalid delivery": """select * from delivered where buyer is null or rider is null or delivered_minutes is null or refund>gmv or gmv<discount or (night and (not post or not night_enabled)) or wk not between -7 and 8""",
    }
    for label, query in checks.items():
        if db.execute(query + " limit 1").fetchone():
            raise ValueError(label)
    result = rows(db, "from audit")[0]
    for query in [
        """select count(*) unique_events, count(*) filter(is_test) tests,
 count(*) filter(not is_test and status='CANCELLED') cancellations,
 count(*) filter(not is_test and status='REFUNDED') linked,
 count(*) filter(is_test and status='CANCELLED') cancelled_tests,
 count(*) filter(not is_test and ends_with(created_at,'Z') and status='DELIVERED') delivered_utc from events""",
        """select count(*) deliveries, count(*) filter(promo_code='NIGHT15' and hour(wall)<4) promo_before,
 count(*) filter(promo_code='NIGHT15' and night) promo_after,
 count(*) filter(hour(wall)>=4 and night) moved_in, count(*) filter(hour(wall)<4 and not night) moved_out,
 count(*) filter(posted is not null and launched(posted) and not post) crossing_launch,
 count(*) filter(not night and is_night(posted)) day_posted_at_night,
 count(*) filter(not night_enabled and is_night(posted)) disabled_postings,
 count(*) filter(refund=gmv) full_refunds, count(*) filter(refund>0 and refund<gmv) partial_refunds,
 count(*) filter(gmv-refund<discount) below_discount, max(ist) last_delivery from delivered""",
        """select count(*) filter(status='DELIVERED' and not is_test)-count(distinct order_id) filter(status='DELIVERED' and not is_test) production_delivery_copies,
 count(*) filter(not is_test)-count(distinct order_id) filter(not is_test) production_copies,
 count(*) filter(status='CANCELLED')-count(distinct order_id) filter(status='CANCELLED') cancelled_copies,
 count(*) filter(status='REFUNDED')-count(distinct order_id) filter(status='REFUNDED') refund_copies from raw""",
        """select count(*) store_nights,sum(fixed) fixed_cost,sum(unallocated) idle_cost from calendar""",
    ]:
        result.update(rows(db, query)[0])
    result["promo_hours"] = rows(
        db,
        """
        select h as hr, count(*) filter(hour(wall)=h) as raw_clock,
               count(*) filter(hour(ist)=h) as ist_clock
        from delivered cross join range(24) hours(h)
        where promo_code='NIGHT15' group by h order by h""",
    )
    result["night_10m"] = db.execute(
        "select count(*) from delivered where night and delivered_minutes<=10"
    ).fetchone()[0]
    result["lag_6h"] = db.execute(
        "select count(*) from delivered where posted=ist+interval '6 hours'"
    ).fetchone()[0]
    result["copies"] = rows(
        db,
        """select systems, labels, count(*) pairs from
 (select order_id,count(distinct source_system) systems,count(distinct label) labels
 from stamped group by 1 having count(*)>1) group by all order by 1,2""",
    )
    result["cities"] = rows(
        db,
        "select label,city,count(*) as rows from stamped group by all order by city,label",
    )
    result["floor"] = rows(
        db,
        """select post,period,count(*) filter(floor_delta>0) affected,
 sum(floor_delta) extra_inr from orders group by all order by post,period""",
    )
    return result


def questions():
    source = (SQL / "02_answers_12.sql").read_text(encoding="utf8")
    return re.findall(r"^-- (\d+)\. (.+?)\n([^;]+);", source, re.M)


def build():
    os.chdir(ROOT)
    validate()
    OUT.mkdir(parents=True, exist_ok=True)
    staging = OUT / "build.tmp"
    staging.unlink(missing_ok=True)
    with duckdb.connect(str(staging)) as db:
        db.execute((SQL / "01_clean.sql").read_text(encoding="utf8"))
        snapshot = {"audit": audit(db)}
        if (SQL / "02_answers_12.sql").exists():
            snapshot["answers"] = {n: rows(db, q) for n, _, q in questions()}
            db.execute((SQL / "03_unit_economics.sql").read_text(encoding="utf8"))
            snapshot["economics"] = rows(
                db, "select * from economics where grain='period' order by period"
            )
    staging.replace(DB)
    (OUT / "metrics_snapshot.json").write_text(
        json.dumps(snapshot, indent=2, default=str) + "\n"
    )
    print("Verified", snapshot["audit"]["deliveries"], "deliveries")


if __name__ == "__main__":
    build()
