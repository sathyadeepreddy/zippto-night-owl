import pandas as pd
import plotly.graph_objects as go
import streamlit as st
from app.ledger import frame, snapshot, CITIES
from app.visuals import (
    TEAL,
    NAVY,
    AMBER,
    PALE,
    chart,
    section,
    cards,
    call,
    money,
    bridge,
    line,
    table,
)


def estimates(rows):
    data = []
    for label, r in rows.items():
        fmt = money if "₹" in label else lambda v: f"{v:,.4f}"
        data.append(
            [
                label,
                fmt(r["control"]),
                fmt(r["free"]),
                fmt(r["delta"]),
                fmt(r["low"]) + " to " + fmt(r["high"]),
                f"{r['p']:.4f}" if r["p"] >= 0.0001 else "<0.0001",
            ]
        )
    st.dataframe(
        pd.DataFrame(
            data, columns=["Outcome", "Control", "Free", "Difference", "95% CI", "p"]
        ),
        hide_index=True,
        width="stretch",
    )


def experiment():
    s = snapshot("experiment_summary")
    o = s["outcomes"]
    b = s["balance"]
    cards(
        [
            ("Night orders / user", f"+{o['trips']['lift']:.2f}%", "Free vs control"),
            ("Night CM / user", money(o["variable"]["delta"]), "Variable · 8 weeks"),
            ("24h CM / user", money(o["all_variable"]["delta"]), "Includes daytime"),
        ]
    )
    section(
        "What the waiver cost",
        "Free minus control at the size of the free group. Hold staffing fixed. Weeks count from launch.",
    )
    period = st.radio(
        "Window",
        ["8 weeks", "W5–W8", "W8"],
        horizontal=True,
        label_visibility="collapsed",
    )
    pack = s if period == "8 weeks" else s["late_bridges"][period]
    r = pack["bridge"]["base"]
    lift = (o["trips"] if period == "8 weeks" else pack["frequency"])["lift"]
    call(
        f"{lift:+.2f}% order lift   ·   {money(r['impact'])} contribution change",
        "Waived fees apply to expected paid-arm trips. Extra trips are valued at the free-delivery group’s average contribution per trip before fixed staffing. Basket mix captures the remaining difference.",
    )
    bridge(
        ["Waived fees", "Extra orders", "Basket mix"],
        [r["fee"], r["incremental"], r["mix"]],
        "Change",
    )
    st.caption(
        "Week 8 is a late snapshot. A single week cannot establish the steady-state response."
    )
    section(
        "Intent to treat",
        "21,098 assigned free delivery and 20,902 control. Differences use all assignees for per-user measures. AOV describes delivered baskets. Conversion differences are percentage points.",
    )
    labels = {
        "conversion_pct": "Conversion %",
        "trips": "Night trips / user",
        "aov": "Gross AOV ₹",
        "net_aov": "Net AOV ₹",
        "variable": "Night variable CM / user ₹",
        "cm": "Night allocated CM / user ₹",
        "all_variable": "24h variable CM / user ₹",
        "per_buyer": "Trips / buyer",
    }
    estimates({v: o[k] for k, v in labels.items()})
    section(
        "The early lift faded",
        "Night trips per assignee  ·  Relative lift with pointwise 95% confidence intervals",
    )
    w = frame("weekly_experiment").query("metric=='trips'").sort_values("week")
    fig = go.Figure()
    line(
        fig,
        w.week,
        w.lift,
        "Lift",
        TEAL,
        ".2f",
        mode="lines+markers",
        error_y=dict(
            type="data",
            symmetric=False,
            array=w.lift_high - w.lift,
            arrayminus=w.lift - w.lift_low,
            color=PALE,
            thickness=2,
        ),
    )
    fig.update_yaxes(ticksuffix="%")
    fig.update_xaxes(tickprefix="W", dtick=1)
    chart(fig, 275)
    st.caption(
        "Among W1–2 buyers, 78.90% free and 78.57% control returned in W5–8. The offer can change who qualifies as an early buyer."
    )
    section(
        "Randomisation checks",
        f"Sample ratio test p = {b['srm'][1]:.3f}  ·  Baseline Wald χ²(10) = {b['omnibus']['chi2']:.2f}, p = {b['omnibus']['p']:.6f}",
    )
    left, right = st.columns(2)
    with left:
        m = pd.DataFrame(b["metrics"]).T.sort_values("smd")
        fig = go.Figure(
            go.Scatter(
                y=m.index.str.replace("_", " "),
                x=m.smd,
                mode="markers",
                marker=dict(color=TEAL, size=9),
                hovertemplate="%{y} · %{x:.4f}<extra></extra>",
            )
        )
        fig.update_xaxes(
            title="Standardised mean difference",
            range=[-0.04, 0.04],
            zeroline=True,
            zerolinecolor=NAVY,
        )
        chart(fig, 335)
    with right:
        st.markdown(
            "**Small gaps add up.** The free group had more previously active buyers and shorter tenure. The joint test flags imbalance. Adjusting for baseline characteristics leaves the direction unchanged."
        )
        a = s["adjusted"]
        for key, name in [
            ("orders", "Night trips"),
            ("night", "Night variable CM"),
            ("combined", "24h variable CM"),
        ]:
            fmt = money if key != "orders" else lambda x: f"{x:+.4f}"
            row = a[key]
            st.markdown(
                f"**{name}**　{fmt(row['delta'])}  \n95% CI　{fmt(row['low'])} to {fmt(row['high'])}"
            )
        st.caption("Per assigned customer · HC3 standard errors")
    section(
        "Does any segment justify free delivery?",
        "Differences per assignee with 95% intervals. Hover for false-discovery adjusted q and minimum detectable effect (MDE).",
    )
    metric = st.selectbox(
        "Segment outcome", ["Variable CM (₹)", "Orders", "Conversion (pp)"]
    )
    key = {
        "Variable CM (₹)": "variable",
        "Orders": "trips",
        "Conversion (pp)": "conversion_pct",
    }[metric]
    g = pd.DataFrame(s["subgroups"])
    g = g[g.metric == key].iloc[::-1]
    names = (
        g.segment.replace(
            {"city": "City", "tenure": "Tenure (days)", "prior_trips": "Prior trips"}
        )
        + " · "
        + g.level
    )
    fig = go.Figure(
        go.Scatter(
            x=g.delta,
            y=names,
            mode="markers",
            marker=dict(size=9, color=NAVY),
            error_x=dict(
                type="data",
                array=g.high - g.delta,
                arrayminus=g.delta - g.low,
                symmetric=False,
                color=TEAL,
            ),
            customdata=g[["q", "mde"]].values,
            hovertemplate="%{y}<br>Effect %{x:.3f}<br>q %{customdata[0]:.4f} · MDE %{customdata[1]:.3f}<extra></extra>",
        )
    )
    fig.update_xaxes(zeroline=True, zerolinecolor=NAVY, title=metric)
    chart(fig, 378)
    st.caption(
        f"Subgroup MDE ranges from {g.mde.min():.3f} to {g.mde.max():.3f} at 80% power. No interaction survives correction across nine tests (minimum q = 0.241)."
    )
    section(
        "Did people also buy more during the day?",
        "Pre-launch daytime trips per assigned user",
    )
    p = s["pretrend"]
    fig = go.Figure()
    for key, name, color in [("free", "Free", TEAL), ("control", "Control", NAVY)]:
        line(
            fig,
            list(range(1, 9)),
            [r[key] for r in p["pre_weeks"]],
            name,
            color,
            ".4f",
            mode="lines+markers",
        )
    fig.update_xaxes(tickprefix="W")
    chart(fig, 270)
    st.caption(
        f"Joint pre-trend p = {p['joint_p']:.3f}. The slope difference has p = {p['slope']['p']:.3f}, so treat differences in changes (DiD) cautiously. Prefer the randomised post-launch contrast."
    )
    h = frame("halo_summary")
    z = h[h.source == "assignment"].set_index(["metric", "window"])
    estimates(
        {
            name + " · " + window: z.loc[(k, t)]
            for k, name in [("trips", "Day trips"), ("variable", "Day CM ₹")]
            for t, window in [("post", "Post"), ("change", "DiD")]
        }
    )
    section(
        "Daytime gains cover part of the night loss",
        "Variable contribution per assignee, post-launch",
    )
    bridge(
        ["Night", "Day"],
        [o["variable"]["delta"], z.loc[("variable", "post"), "delta"]],
        "24 hours",
        247,
    )
    obs = h[
        (h.source == "self_selected") & (h.metric == "trips") & (h.window == "post")
    ].iloc[0]
    st.markdown(
        f"**Observational comparison**　Night buyers averaged {obs.free:.4f} daytime trips versus {obs.control:.4f} among non-buyers. People chose whether to buy at night. This comparison cannot identify a causal effect."
    )
    with st.expander("Could this result be wrong?"):
        st.write(
            "Shared riders and stores could transmit congestion across arms. Assignment counts look plausible but prior activity differs. Repeated weekly tests are exploratory. Basket metrics condition on ordering. Eight weeks of exposure give no evidence on behaviour after the waiver ends. This trial identifies the fee effect, leaving the effect of launching nights unresolved."
        )


def forecast():
    s = snapshot("experiment_summary")["forecast"]
    a, b = st.columns(2)
    city = a.selectbox("Market", ["Network", *CITIES])
    mode = b.radio("Interval", ["Weekly", "Daily"], horizontal=True)
    weekly = mode == "Weekly"

    def chosen(d):
        return d if city == "Network" else d[d.city == city]

    def path(d, k):
        d = d.copy()
        d["date"] = pd.to_datetime(d.date)
        if weekly:
            d["date"] -= pd.to_timedelta(d.date.dt.weekday, unit="D")
        return d.groupby("date")[k].sum()

    d = frame("forecast_" + mode.lower())
    f = d[d.city == city].sort_values("date")
    allp = frame("forecast_period")
    r = allp[allp.city == city].iloc[0]
    target = 48 if city == "Network" else int(r.target)
    cards(
        [
            (
                "Orders · 28 days",
                f"{r.orders:,.0f}",
                f"95%  {r.orders_low95:,.0f} – {r.orders_high95:,.0f}",
            ),
            (
                "Orders / store-night",
                f"{r.density:.2f}",
                f"{target} needed at current mix",
            ),
            ("Current mix CM", money(r.cm, 0), "28 days · 23 Nov – 20 Dec"),
        ]
    )
    section(
        "Night demand",
        "Actuals from 28 September 2026. The backtest covers three held-out weeks. The projection starts 23 November.",
    )
    hist = path(
        chosen(frame("store_nights")).rename(columns={"service_date": "date"}), "orders"
    )
    back = path(chosen(frame("forecast_backtest").query("selected")), "prediction")
    fig = go.Figure()
    for q, color in [(95, "#DFE9F0"), (80, "#A7D5D0")]:
        fig.add_scatter(
            x=f.date,
            y=f[f"orders_low{q}"],
            mode="lines",
            line_width=0,
            showlegend=False,
            hoverinfo="skip",
        )
        fig.add_scatter(
            x=f.date,
            y=f[f"orders_high{q}"],
            line_width=0,
            mode="lines",
            fill="tonexty",
            fillcolor=color,
            name=f"{q}% range",
            customdata=f[f"orders_low{q}"],
            hovertemplate="%{x|%d %b}<br>%{customdata:,.0f} – %{y:,.0f}<extra>"
            + str(q)
            + "%</extra>",
        )
    line(
        fig,
        hist.index,
        hist,
        "Actual",
        NAVY,
        mode="lines+markers" if weekly else "lines",
    )
    line(fig, back.index, back, "Backtest", AMBER, line_dash="dot")
    line(fig, f.date, f.orders, "Forecast", TEAL, mode="lines+markers")
    count = (7 if weekly else 1) * (16 if city == "Network" else 4)
    for t, name, color in [
        (target, "Current", NAVY),
        (38 if city == "Network" else r.paid_target, "Paid", AMBER),
    ]:
        fig.add_hline(
            y=t * count,
            line_dash="dot",
            line_color=color,
            annotation_text=f"{name} break-even · {t*count:,.0f}",
            annotation_position="top left",
            annotation_bgcolor="white",
        )
    fig.update_xaxes(tickformat="%d %b", tick0="2026-09-28", dtick=604800000)
    fig.update_yaxes(tickformat=",.0f", rangemode="normal")
    chart(fig, 398)
    st.caption(
        f"28-day demand  ·  80% range {r.orders_low80:,.0f}–{r.orders_high80:,.0f}  ·  95% range {r.orders_low95:,.0f}–{r.orders_high95:,.0f}. The wider band extends beyond observed errors. Only 15 overlapping four-week windows inform the normal approximation. Coverage is unverified."
    )
    section(
        "What if every customer paid ₹25?",
        "Modeled scenarios only. Demand scales by the historical paid-to-pooled frequency ratio. Staffing and unit margins stay fixed. Ranges reflect demand error alone.",
    )
    scenarios = []
    for p in allp.itertuples():
        for k, label in [("", "Current mix"), ("paid_", "₹25 paid")]:
            val = lambda x: getattr(p, k + x)
            scenarios.append(
                [
                    p.city,
                    label,
                    val("orders"),
                    val("cm"),
                    val("cm_low95"),
                    val("cm_high95"),
                ]
            )
    df = pd.DataFrame(
        scenarios, columns=["Market", "Scenario", "Orders", "CM", "95% low", "95% high"]
    )
    table(
        df if city == "Network" else df[df.Market == city],
        ["CM", "95% low", "95% high"],
        ["Orders"],
    )
    section(
        "Model selection",
        "Lowest weighted absolute percentage error (WAPE) wins each city. Error levels are in daily orders.",
    )
    scores = chosen(pd.DataFrame(s["scores"])).copy()
    scores["Pick"] = scores.apply(
        lambda x: "Selected" if s["models"].get(x.city) == x.model else "", axis=1
    )
    scores.columns = [
        k.upper() if k in ["mae", "rmse", "wape", "mape"] else k.title()
        for k in scores.columns
    ]
    scores = scores.sort_values(["City", "WAPE"])
    st.dataframe(
        scores.style.format({"WAPE": "{:.2f}%", "MAPE": "{:.2f}%"}, precision=2).map(
            lambda v: "background-color:#d6f0ea;color:#08534c" if v else "",
            subset=["Pick"],
        ),
        hide_index=True,
        width="stretch",
    )
    st.caption(
        "Mean7 carries the last seven-day average forward. That gives identical weekly totals of 1,223 in Bengaluru, 1,111 in Mumbai and 619 in Gurugram. Hyderabad uses ridge regression. Model selection and evaluation share the same three weeks."
    )
