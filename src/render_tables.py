import json
from pathlib import Path
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data/processed"
s = json.loads((DATA / "experiment_summary.json").read_text())


def frame(k):
    return pd.read_parquet(DATA / f"{k}.parquet")


def num(v, d=3):
    if v is None or pd.isna(v):
        return "—"
    return f"{v:,.{d}f}"


def pval(v):
    if v is None or pd.isna(v):
        return "—"
    return "<0.001" if v < 0.001 else f"{v:.3f}"


def ci(r, key=""):
    return f"{num(r[key+'low'])} to {num(r[key+'high'])}"


def table(head, rows):
    lines.append("| " + " | ".join(head) + " |")
    lines.append("|" + "|".join("---" for k in head) + "|")
    for row in rows:
        assert len(row) == len(head)
        lines.append("| " + " | ".join(map(str, row)) + " |")
    lines.append("")


def heading(t):
    lines.extend(["## " + t, ""])


names = dict(
    trips="Orders",
    gross="GMV",
    variable="Variable CM",
    cm="Allocated CM",
    conversion_pct="Conversion %",
    per_buyer="Orders per buyer",
    aov="Gross AOV",
    net_aov="Net AOV",
    discount="Discount",
    fee="Fee",
    variable_order="Variable CM per order",
    cm_order="Allocated CM per order",
    refund_pct="Refund %",
    on_time_pct="On time %",
    all_variable="24h variable CM",
    all_allocated="24h allocated CM",
    all_net_variable="24h CM, net goods",
    all_full_variable="24h CM, full loss",
    tenure_days="Tenure in days",
    net_variable="Night CM, net goods",
    day_trips="Day orders",
    day_variable="Day CM",
)


def effects(items, labels=("Control", "Free")):
    table(
        [
            "Outcome",
            *labels,
            "Δ",
            "95% CI",
            "Lift %",
            "95% CI (%)",
            "p",
            "MDE",
            "Test",
        ],
        [
            [
                label,
                num(r["control"]),
                num(r["free"]),
                num(r["delta"]),
                ci(r),
                num(r["lift"], 2),
                ci(r, "lift_"),
                pval(r["p"]),
                num(r["mde"]),
                r["test"],
            ]
            for label, r in items
        ],
    )


lines = [
    "# Fee experiment · estimates",
    "",
    "Eight weeks from 28 September 2026. Amounts are INR. Differences are free minus control. Percentage outcomes use percentage points for differences. Relative changes divide by the absolute control mean. A dash indicates an unstable reference or a fixed policy value. The MDE uses the observed standard error, 80% power and a two-sided 5% test. See [methods and interpretation](experiment.md).",
    "",
]
heading("Pre-launch balance")
table(
    ["Variable", "Control", "Free", "SMD", "p"],
    [
        [
            names.get(k, k + " %"),
            num(r["control"]),
            num(r["free"]),
            num(r["smd"], 4),
            pval(r["p"]),
        ]
        for k, r in s["balance"]["metrics"].items()
    ],
)
heading("Assigned customers")
itt = [
    "conversion_pct",
    "trips",
    "gross",
    "variable",
    "cm",
    "all_variable",
    "all_allocated",
    "all_net_variable",
    "all_full_variable",
]
effects([(names[k], s["outcomes"][k]) for k in itt])
heading("Conditional on purchase")
effects([(names[k], r) for k, r in s["outcomes"].items() if k not in itt])
heading("Customer bootstrap")
table(
    ["Outcome", "95% CI for Δ", "95% CI for lift (%)"],
    [[names[k], ci(r), ci(r, "lift_")] for k, r in s["bootstrap"].items()],
)
heading("Tail check")
table(
    ["Measure", "Arm", "Median", "P95", "P99", "Max"],
    [
        [names[k], arm, *[num(v, 2) for v in r[arm]]]
        for k, r in s["skew"].items()
        for arm in ["control", "free"]
    ],
)
effects([(names[k] + " winsorised", r["winsor"]) for k, r in s["skew"].items()])
heading("Pre-launch daytime trips by future assignment")
effects([(f"B{i}", r) for i, r in enumerate(s["pretrend"]["pre_weeks"], 1)])
for k, g in frame("weekly_experiment").groupby("metric"):
    heading("Weekly " + names[k])
    effects(
        [
            (f"W{r['week']} · calendar {r['calendar_week']}", r)
            for r in g.to_dict("records")
        ]
    )
heading("Heterogeneity")
table(
    ["Segment", "Outcome", "Wald χ²", "df", "p", "BH q"],
    [
        [
            r["segment"],
            names[r["metric"]],
            num(r["chi2"]),
            r["df"],
            pval(r["p"]),
            pval(r["q"]),
        ]
        for r in s["interactions"]
    ],
)
for k, g in pd.DataFrame(s["subgroups"]).groupby("metric"):
    heading(names[k] + " by baseline group")
    table(
        [
            "Group",
            "Level",
            "Paid n",
            "Free n",
            "Control",
            "Free",
            "Δ",
            "95% CI",
            "p",
            "BH q",
            "MDE",
        ],
        [
            [
                r["segment"],
                r["level"],
                num(r["n_control"], 0),
                num(r["n_free"], 0),
                num(r["control"]),
                num(r["free"]),
                num(r["delta"]),
                ci(r),
                pval(r["p"]),
                pval(r["q"]),
                num(r["mde"]),
            ]
            for r in g.to_dict("records")
        ],
    )
heading("Hour and weekday mix")
lines.extend(
    [
        "Volumes are totals. All margin columns are per purchased order. Weekend means Saturday or Sunday. Counts cover 40 weekdays and 16 weekend days. These are selected orders, not randomised hour assignments.",
        "",
    ]
)
table(
    [
        "Arm",
        "IST hour",
        "Day type",
        "Orders",
        "Variable",
        "Allocated",
        "Net goods",
        "Full loss",
    ],
    [
        [
            r["arm"],
            f"{r['hr']:02d}:00",
            r["day_type"],
            num(r["trips"], 0),
            *[
                num(r[k], 2)
                for k in ["variable_order", "cm_order", "net_cm_order", "full_cm_order"]
            ],
        ]
        for r in s["splits"]
    ],
)
for key, g in frame("halo_summary").groupby("source"):
    heading("Daytime outcomes · " + key.replace("_", " "))
    if key == "self_selected":
        lines.extend(
            [
                "The comparison is descriptive. Night use is determined after launch.",
                "",
            ]
        )
    effects(
        [(names[r["metric"]] + " · " + r["window"], r) for r in g.to_dict("records")],
        (
            ("No night use", "Night buyers")
            if key == "self_selected"
            else ("Control", "Free")
        ),
    )
heading("Forecast validation")
lines.extend(["Mean7 repeats the trailing seven-day daily average at every future date. That gives identical weekly totals of 1,223 in Bengaluru, 1,111 in Mumbai and 619 in Gurugram. Intervals use a normal approximation with rolling forecast RMSE.", ""])
table(
    ["City", "Model", "Daily MAE", "RMSE", "WAPE %", "MAPE %"],
    [
        [
            r["city"],
            r["model"],
            *[num(r[k], 2) for k in ["mae", "rmse", "wape", "mape"]],
        ]
        for r in s["forecast"]["scores"]
    ],
)
for key in ["period", "weekly", "daily"]:
    heading("Demand · " + key)
    table(
        [
            "Start",
            "City",
            "Orders",
            "80% range",
            "95% range",
            "Per store-night",
            "Paid per store-night",
        ],
        [
            [
                r.date.strftime("%d %b"),
                r.city,
                num(r.orders, 1),
                f"{r.orders_low80:,.1f} to {r.orders_high80:,.1f}",
                f"{r.orders_low95:,.1f} to {r.orders_high95:,.1f}",
                num(r.density, 2),
                num(r.paid_density, 2),
            ]
            for r in frame("forecast_" + key).itertuples()
        ],
    )
(ROOT / "docs/estimates.md").write_text("\n".join(lines).rstrip() + "\n", encoding="utf8")
