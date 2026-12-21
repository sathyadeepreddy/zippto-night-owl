from dataclasses import dataclass
from pathlib import Path
import json
import threading
import re

import duckdb
import pandas as pd
import streamlit as st

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data/processed"
CITIES = ("Bengaluru", "Mumbai", "Gurugram", "Hyderabad")
ARMS = ("All", "free_delivery", "control")
BANDS = {
    "All hours": "true",
    "Night 00–04": "night",
    **{f"{h:02d}–{h+1:02d}": f"hr = {h}" for h in range(4)},
    "Day 04–24": "not night",
    "Shoulder 04–06 & 22–24": "(hr between 4 and 5 or hr>=22)",
    "Core day 06–22": "hr between 6 and 21",
}
BASES = {"Cost sheet": 0, "Refund before 22%": 0.22, "Full refund": 1}
DIMS = {
    "city": "city",
    "store": "store_id",
    "hour": "hr",
    "week": "wk+8",
    "period": "period",
    "group": "arm",
    "weekday": "if(isodow(service_date)>5,'Weekend','Weekday')",
    "dayname": "dayname(service_date)",
    "store-night": "store_id,service_date",
}


@dataclass(frozen=True)
class Scope:
    cities: tuple = ()
    band: str = "All hours"
    weeks: tuple = (9, 16)
    arm: str = "All"
    basis: str = "Cost sheet"
    store: str = ""
    daytype: str = ""

    def __post_init__(self):
        a, b = self.weeks
        if not (
            type(a) == type(b) == int
            and 1 <= a <= b <= 16
            and self.band in BANDS
            and self.arm in ARMS
            and self.basis in BASES
            and set(self.cities) <= set(CITIES)
            and self.daytype in ("", "Weekend", "Weekday")
            and re.fullmatch(r"(S(BEN|GUR|HYD|MUM)0[0-6])?", self.store)
        ):
            raise ValueError("Unsupported filter")

    def label(self):
        return "  ·  ".join(
            [
                ", ".join(self.cities) or "All cities",
                self.band,
                f"W{self.weeks[0]}–{self.weeks[1]}",
                (
                    "Both groups"
                    if self.arm == "All"
                    else self.arm.replace("_", " ").title()
                ),
                self.basis,
            ]
            + [v for v in (self.store, self.daytype) if v]
        )


@st.cache_data
def snapshot(name):
    return json.loads((DATA / (name + ".json")).read_text())


@st.cache_data
def frame(name):
    return pd.read_parquet(DATA / (name + ".parquet"))


@st.cache_resource
def catalog():
    con = duckdb.connect(str(DATA / "night_owl.duckdb"), read_only=True)
    con.execute(
        "SET threads=2; SET memory_limit='256MB'; SET enable_progress_bar=false"
    )
    return con


def query(sql, cap=500, seconds=8):
    # Executable text comes exclusively from local templates, never the prompt.
    if not re.match(r"^\s*(SELECT|WITH)\b", sql, re.I) or ";" in sql:
        raise ValueError("Only a single read query is supported")
    if re.search(
        r"\b(drop|delete|update|insert|copy|attach|pragma|install|load|alter|create|export)\b",
        sql,
        re.I,
    ):
        raise ValueError("Read queries only")
    cleaned = re.sub(
        r"'data/processed/forecast_(daily|weekly|period)\.parquet'", "forecast", sql
    )
    if re.search(
        r"""(?:--|/\*|\*/|://|\b(?:from|join)\s*['"]|\b(?:duckdb_\w+|read_\w+|glob|query|query_table|parquet_scan|sqlite_scan|current_setting|pragma_\w+)\s*\()""",
        cleaned,
        re.I,
    ):
        raise ValueError("Unsupported data source")
    with catalog().cursor() as c:
        statements = c.extract_statements(sql)
        if len(statements) != 1 or statements[0].type != duckdb.StatementType.SELECT:
            raise ValueError("Expected one SELECT")
        timer = threading.Timer(seconds, c.interrupt)
        timer.start()
        try:
            return c.execute(f"SELECT * FROM ({sql}) AS result LIMIT {int(cap)}").df()
        finally:
            timer.cancel()


def where(s, calendar=False):
    a, b = s.weeks
    week = "1 + floor((service_date - date '2026-08-03')/7)" if calendar else "wk+8"
    conditions = [f"{week} BETWEEN {a} AND {b}"]
    if s.cities:
        conditions.append("city IN (" + ", ".join(f"'{k}'" for k in s.cities) + ")")
    if s.store:
        conditions.append(f"store_id='{s.store}'")
    if s.daytype:
        conditions.append(DIMS["weekday"] + f"='{s.daytype}'")
    if not calendar:
        conditions.append(BANDS[s.band])
        if s.arm != "All":
            conditions.append(f"arm='{s.arm}'")
    return " AND ".join(conditions)


def ledger(s, dim=""):
    # Empty shifts have no transaction hour or arm. Charge them only to full windows.
    idle = ""
    if (
        s.arm == "All"
        and s.band in ("All hours", "Night 00–04")
        and dim not in ("hour", "group")
    ):
        idle = f"""
    UNION ALL BY NAME
    SELECT city, store_id, service_date, 'Night' AS period, unallocated AS charge,
           1+floor((service_date-date '2026-09-28')/7) AS wk
    FROM store_nights WHERE unallocated>0 AND {where(s,True)}"""
    return f"""WITH ledger AS (
    SELECT *, store_night_cost_share AS charge
    FROM orders WHERE {where(s)}{idle}
)"""


def metrics_sql(s, dim=""):
    group = DIMS[dim] if dim else ""
    labels = (
        (
            group + " AS slice_key, "
            if dim != "store-night"
            else "store_id, service_date, "
        )
        if dim
        else ""
    )
    if dim == "week":
        labels = "wk+8 AS slice_key, "
    cnt = "count(buyer)"
    return f"""{ledger(s,dim)}, counted AS (
    SELECT *, count(*) OVER (PARTITION BY {group+', ' if group else ''}buyer) AS visits
    FROM ledger
)
SELECT {labels}{cnt} AS orders, count(DISTINCT buyer) AS buyers,
       sum(gmv) AS gross_gmv, sum(net_gmv) AS net_gmv,
       avg(gmv) AS aov, avg(net_gmv) AS net_aov,
       avg(goods) AS goods, avg(delivery_fee) AS fees, avg(rider) AS rider, avg(pack) AS pack,
       sum(refund) AS refunds, 100*sum(refund)/nullif(sum(gmv),0) AS refund_pct,
       100*count(DISTINCT buyer) FILTER (visits>=2)/nullif(count(DISTINCT buyer),0) AS repeat_pct,
       100*avg(on_time::int) AS on_time_pct, fsum(charge) AS store_cost,
       coalesce(sum(variable_cm - refund*{BASES[s.basis]}),0) AS variable_total,
       variable_total / nullif({cnt},0) AS variable_order,
       variable_total - coalesce(store_cost,0) AS contribution,
       contribution / nullif({cnt},0) AS cm_order,
       (coalesce(sum(variable_cm),0)-store_cost)/nullif({cnt},0) AS base_cm,
       (coalesce(sum(variable_cm-refund*rate),0)-store_cost)/nullif({cnt},0) AS net_cm,
       (coalesce(sum(variable_cm-refund),0)-store_cost)/nullif({cnt},0) AS full_cm
FROM counted {('GROUP BY '+group+' ORDER BY 1') if group else ''}"""


@st.cache_data(max_entries=128)
def metrics(s, dim=""):
    return query(metrics_sql(s, dim), cap=1000)


@st.cache_data(max_entries=48)
def shifts(s):
    return query(
        f"""SELECT store_id,city,service_date,orders,fixed FROM store_nights
                     WHERE {where(s,True)} ORDER BY service_date,store_id""",
        1000,
    )


@st.cache_data
def official():
    sql = (ROOT / "sql/02_answers_12.sql").read_text(encoding="utf8")
    doc = (ROOT / "docs/answers.md").read_text(encoding="utf8")
    return re.findall(r"^-- (\d+)\. (.+?)\n([^;]+);", sql, re.M), doc
