from dataclasses import replace
import json
import re
from urllib.request import Request, urlopen

import pandas as pd
from app.ledger import CITIES, Scope, metrics_sql, query

STARTERS = (
    "Which city loses most per night order?",
    "Show night repeat rate by city",
    "What was the weekly night order lift?",
    "Which store-night had the worst total margin?",
    "Compare daytime orders per user before and after",
    "Forecast night demand by city",
    "Break-even orders per store-night by city",
    "How many raw UTC timestamps?",
)
BLOCK = re.compile(
    r";|--|/\*|\*/|[\x00-\x1f]|\b(select|with\s+\w+\s+as|drop|alter|update|create|insert|delete|copy|pragma|attach|detach|export|install|load|call|truncate|grant|revoke|execute|union|read_csv|read_parquet|httpfs|sqlite_scan|glob|show tables|describe|sql|password|secret|token)\b",
    re.I,
)
RULES = [
    ("variable_order", r"variable (?:cm|margin)|var cm"),
    (
        "cm_order",
        r"(?:margin|cm|loss|loses|profit|contribution).*?(?:per (?:night |day )?(?:order|trip)|/order)",
    ),
    ("contribution", r"loss|loses|money|total (?:cm|margin|profit|contribution)"),
    ("cm_order", r"\bcm\b|margin|profit|contribution"),
    ("repeat_pct", r"repeat"),
    ("on_time_pct", r"on[ -]?time|punctual"),
    ("refund_pct", r"refund (?:rate|share|%)|%.*refund"),
    ("refunds", r"refund"),
    ("net_aov", r"net aov"),
    ("aov", r"aov|basket|average order value"),
    ("gross_gmv", r"gross gmv"),
    ("net_gmv", r"gmv|sales"),
    ("buyers", r"customers|buyers"),
    ("orders", r"orders?|trips?|volume|deliveries|demand"),
]
LABEL = {
    "cm_order": "CM per order",
    "contribution": "Total CM",
    "variable_order": "Variable CM per order",
    "orders": "Orders",
    "buyers": "Buyers",
    "aov": "Gross AOV",
    "net_aov": "Net AOV",
    "repeat_pct": "Repeat rate",
    "on_time_pct": "On-time rate",
    "refund_pct": "Refund rate",
    "refunds": "Refunds",
    "net_gmv": "Net GMV",
    "gross_gmv": "Gross GMV",
}
HELP = "Try orders, GMV, AOV, margins, repeat, on-time, refunds, UTC counts, lift, daytime orders, forecast or break-even. Group by city, store, hour, week, weekday or arm."


def optional_intent(prompt, cfg):
    # Only an enum can leave the adapter. No model-supplied SQL reaches DuckDB.
    if not cfg or not cfg.get("enabled") or not cfg.get("api_key"):
        return None
    try:
        url = cfg["url"]
        if not url.startswith("https://"):
            return None
        data = dict(
            model=cfg["model"],
            messages=[
                dict(
                    role="system",
                    content="Return one metric key from "
                    + ", ".join(LABEL)
                    + " or unsupported. No SQL.",
                ),
                dict(role="user", content=prompt),
            ],
            max_tokens=24,
        )
        req = Request(
            url,
            data=json.dumps(data).encode(),
            headers={
                "Content-Type": "application/json",
                "Authorization": "Bearer " + cfg["api_key"],
            },
        )
        with urlopen(req, timeout=4) as response:
            key = json.load(response)["choices"][0]["message"]["content"].strip()
            return key if key in LABEL else None
    except (KeyError, IndexError, ValueError, OSError):
        return None


def formatted(k, v):
    if pd.isna(v):
        return "unavailable"
    if k.endswith("pct"):
        return f"{v:,.2f}%"
    if k in ("orders", "buyers", "duplicates", "utc_rows", "minimum_orders"):
        return f"{v:,.0f}"
    if k.endswith("_user"):
        return f"{v:,.4f}"
    return f"{'−' if v<0 else ''}₹{abs(v):,.2f}"


def slots(t, scope):
    cities = tuple(
        c
        for c in CITIES
        if c.lower() in t
        or (c == "Bengaluru" and "bangalore" in t)
        or (c == "Gurugram" and "gurgaon" in t)
    )
    store = re.search(r"\bs(?:ben|hyd|mum|gur)0[0-6]\b", t)
    changes = {}
    if cities:
        changes["cities"] = cities
    if store:
        changes["store"] = store[0].upper()
    if re.search(r"\ball cit|network", t):
        changes["cities"] = ()
    if "all 16" in t or "all weeks" in t:
        changes["weeks"] = (1, 16)
    if "pre-launch" in t:
        changes["weeks"] = (1, 8)
    if "since launch" in t or "post-launch" in t:
        changes["weeks"] = (9, 16)
    m = re.search(r"\b(?:w|weeks?)\s*(\d+)(?:\s*(?:to|[-–])\s*w?(\d+))?\b", t)
    if m:
        changes["weeks"] = (int(m[1]), int(m[2] or m[1]))
    if "weekend" in t and "weekday" not in t:
        changes["daytype"] = "Weekend"
    if "weekday" in t and "weekend" not in t and "by weekday" not in t:
        changes["daytype"] = "Weekday"
    if "night" in t:
        changes["band"] = "Night 00–04"
    if re.search(r"\bday(time)?\b", t.replace("day of week", "")):
        changes["band"] = "Day 04–24"
    if "core day" in t:
        changes["band"] = "Core day 06–22"
    if "shoulder" in t:
        changes["band"] = "Shoulder 04–06 & 22–24"
    if "midnight" in t:
        changes["band"] = "00–01"
    hr = re.search(r"\b0?([0-3])(?::00)?\s*(?:am|[-–]0?[1-4])\b", t)
    if hr and not m and "00–04" not in t and "00-04" not in t:
        changes["band"] = f"{int(hr[1]):02d}–{int(hr[1])+1:02d}"
    free = "free" in t
    paid = "control" in t or "paid" in t
    if free or paid:
        changes["arm"] = (
            "All" if free and paid else "free_delivery" if free else "control"
        )
    return replace(scope, **changes)


def plan(prompt, scope, adapter=None):
    t = prompt.strip().lower()
    if (
        not t
        or re.search(
            r"\b(delhi|pune|chennai|kolkata|london|yesterday|next year|age|category|gender|rider|distance|cancel\w*|sunday|monday|tuesday|wednesday|thursday|friday|saturday|product\w*|tips?|sku|lifetime|retention|tax|weather)\b",
            t,
        )
        or len(t) > 240
        or BLOCK.search(t)
        or "://" in t
        or re.search(
            r"\b(median|weather|holiday|caus|why|predict price|salary|password|churn|revenue|inventory|stock|competitor|tomorrow|marketing|rating|items?|customers? id)\b",
            t,
        )
    ):
        raise ValueError(HELP)
    s = slots(t, scope)
    cities = ", ".join(f"'{k}'" for k in s.cities or CITIES)
    pop = f"city IN ({cities})"
    label = ", ".join(s.cities) or "Network"
    if "duplicat" in t or "utc" in t:
        key = "duplicates" if "duplicat" in t else "utc_rows"
        return f"SELECT {key} FROM audit", key, "", "Raw events · 16 weeks"
    if "forecast" in t or "predict demand" in t:
        name = (
            "weekly"
            if "weekly" in t or "by week" in t
            else "daily" if "daily" in t else "period"
        )
        cut = pop if s.cities or "cit" in t else "city = 'Network'"
        prefix = "paid_" if "paid" in t else ""
        return (
            f"""SELECT city, date, {prefix}orders AS orders, {prefix}orders_low95 AS orders_low95, {prefix}orders_high95 AS orders_high95, cm, paid_cm
FROM 'data/processed/forecast_{name}.parquet' WHERE {cut}
ORDER BY date,orders DESC""",
            "orders",
            "city",
            "23 Nov – 20 Dec · modeled "
            + ("paid" if prefix else "current mix")
            + ", base CM",
        )
    if re.search("break.?even", t):
        regime = {
            "All": "Observed",
            "free_delivery": "free_delivery",
            "control": "control",
        }[s.arm]
        if not s.cities and "cit" not in t:
            arm = "" if s.arm == "All" else f"AND arm='{s.arm}'"
            return (
                f"""SELECT ceil(2300/avg(variable_cm)) AS minimum_orders,
                avg(variable_cm) AS variable_per_order FROM orders WHERE night {arm}""",
                "minimum_orders",
                "",
                f"Network · launch · {regime} · base CM · trips per store-night",
            )
        return (
            f"""SELECT city,minimum_orders,trips_per_night,variable_per_order
FROM breakeven WHERE {pop} AND regime='{regime}' ORDER BY minimum_orders DESC""",
            "minimum_orders",
            "city",
            f"Launch · {regime} · base CM · trips per store-night",
        )
    if ("lift" in t and re.search("margin|aov|conversion|gmv|daytime", t)) or (
        "halo" in t and re.search("margin|gmv|cm|aov", t)
    ):
        raise ValueError(HELP)
    if "conversion" in t:
        raise ValueError(HELP)
    if (
        "lift" in t
        or "novelty" in t
        or "decay" in t
        or "orders per assigned" in t
        or "frequency" in t
    ):
        if "by city" in t or "by store" in t or s.store:
            raise ValueError(HELP)
        specific = re.search(r"\b(?:w|week)\s*(\d+)", t)
        a, b = s.weeks if specific else (1, 8)
        if a >= 9:
            a, b = a - 8, b - 8
        if b > 8:
            raise ValueError(HELP)
        week = bool(specific) or "week" in t or "decay" in t or "novelty" in t
        period = "wk" if week else "0"
        return (
            f"""WITH rates AS (
 SELECT {period} AS w, arm, count(*)/assigned AS frequency
 FROM orders JOIN (SELECT arm,count(*) AS assigned FROM users
 WHERE {pop} GROUP BY arm) USING (arm)
 WHERE night AND wk BETWEEN {a} AND {b} AND {pop} GROUP BY 1,arm,assigned
)
SELECT w AS launch_week, max(frequency) FILTER(arm='control') AS paid_user,
 max(frequency) FILTER(arm='free_delivery') AS free_user,
 100*(free_user/paid_user-1) AS lift_pct
FROM rates GROUP BY w ORDER BY w""",
            "lift_pct",
            "launch_week" if week else "",
            label + f" · night frequency · both arms · launch weeks {a}–{b}",
        )
    if "halo" in t or (
        "daytime" in t and ("before" in t or "per user" in t or "change" in t)
    ):
        return (
            f"""WITH people AS (
 SELECT u.buyer,u.arm,count(*) FILTER(NOT o.post) AS pre,
 count(*) FILTER(o.post AND NOT o.night) AS post
 FROM users u LEFT JOIN orders o ON u.buyer=o.buyer WHERE u.{pop}
 GROUP BY u.buyer,u.arm)
SELECT arm, avg(pre) AS before_user,avg(post) AS after_user, avg(post-pre) AS change_user,
 max(avg(post-pre)) FILTER(arm='free_delivery') OVER () -
 max(avg(post-pre)) FILTER(arm='control') OVER () AS did_user
FROM people GROUP BY arm ORDER BY arm""",
            "did_user",
            "",
            label + " · daytime trips · 8 weeks before and after · both arms",
        )
    if "by day of week" in t:
        t = t.replace("by day of week", "by dayname")
    dim = ""
    for k, pattern in [
        ("store-night", "store[- ]night"),
        ("dayname", "by dayname"),
        ("dayname", "by weekday"),
        ("weekday", "weekday.*weekend|weekend.*weekday"),
        ("period", "night.*(?:vs|versus|and).*day|day.*(?:vs|versus|and).*night"),
        ("hour", "by hour|hourly|which hour|each hour"),
        ("week", "by week|weekly|which week|each week"),
        (
            "group",
            "by group|by arm|experiment group|free.*(?:vs|and|versus).*control|control.*(?:vs|and|versus).*free",
        ),
        ("store", r"\bstores?\b"),
        ("city", r"\bcit(?:y|ies)\b"),
    ]:
        if re.search(pattern, t):
            dim = k
            break
    if (
        dim
        and re.search(r"\bby (city|store|hour|arm|week)\b", t)
        and sum(
            bool(re.search(pattern, t))
            for pattern in [
                r"\bby city\b",
                r"\bby store\b",
                r"weekly|by week\b",
                r"hourly|by hour",
                r"by arm",
            ]
        )
        > 1
    ):
        raise ValueError(HELP)
    if dim == "period":
        s = replace(s, band="All hours")
    if dim == "group":
        s = replace(s, arm="All")
    metric = next(
        (k for k, rule in RULES if re.search(rule, t)), None
    ) or optional_intent(prompt, adapter)
    if not metric and dim == "store-night" and re.search("worst|best", t):
        metric = "contribution"
    if not metric or re.search(
        r"\b(average delivery time|how long|time taken|average time|late orders)\b", t
    ):
        raise ValueError(HELP)
    if (
        metric == "orders"
        and dim == "store-night"
        and not re.search(r"orders|volume|demand|deliveries|trips", t)
    ):
        metric = "contribution"
    if "full refund" in t:
        s = replace(s, basis="Full refund")
    if "refund before" in t:
        s = replace(s, basis="Refund before 22%")
    if "total margin" in t:
        metric = "contribution"
    low = bool(
        re.search(
            "worst|lowest|least|fewest|most negative|loses most|biggest loss|largest loss",
            t,
        )
    )
    if dim == "store-night":
        s = replace(s, band="Night 00–04")
    alias = {
        "dayname": "weekday",
        "group": "experiment_arm",
        "store": "store_id",
        "weekday": "day_type",
        "period": "day_or_night",
    }.get(dim, dim)
    extra = (
        "store_id,service_date, "
        if dim == "store-night"
        else f"slice_key AS {alias}, " if dim else ""
    )
    sql = f"""SELECT {extra}{metric} FROM (
{metrics_sql(s,dim)}
) WHERE orders>0 ORDER BY {metric} {'ASC' if low else 'DESC'} NULLS LAST"""
    return (
        sql,
        metric,
        "store_id" if dim == "store-night" else alias if dim else "",
        s.label(),
    )


def ask(prompt, scope=Scope(), adapter=None):
    sql, key, group, caption = plan(prompt, scope, adapter)
    df = query(sql, 100, 5)
    if df.empty:
        answer = "No matching deliveries. Try a different city, hour or week."
    else:
        row = df.iloc[0]
        label = LABEL.get(
            key,
            {
                "utc_rows": "UTC timestamps",
                "duplicates": "Duplicate rows",
                "lift_pct": "Night order lift",
                "did_user": "Daytime change difference per assignee",
                "minimum_orders": "Break-even trips",
            }.get(key, key),
        )
        first = str(row[group]) if group else ""
        if group in ("launch_week", "week"):
            first = f"W{int(row[group])}"
        if group == "hour":
            first = f"{int(row[group]):02d}:00 IST"
        if "service_date" in row:
            first += " · " + str(row.service_date)[:10]
        if "date" in row:
            first += " · " + str(row.date)[:10]
        answer = f"{first+' · ' if first else ''}{label}  {formatted(key,row[key])}"
        if key == "lift_pct" and group == "launch_week" and len(df) == 8:
            answer = f"Weekly night order lift moved from {row[key]:+.2f}% in W1 to {df.iloc[-1][key]:+.2f}% in W8."
        if len(df) > 1:
            answer += (
                "  ·  Full comparison below."
                if len(df) < 100
                else "  ·  First 100 results."
            )
    return answer, caption, sql, df
