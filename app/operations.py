from dataclasses import replace
import plotly.graph_objects as go
import pandas as pd
import streamlit as st
from app.ledger import metrics, shifts, query, where, BASES
from app.visuals import (
    NAVY,
    TEAL,
    AMBER,
    RED,
    PALE,
    bridge,
    chart,
    section,
    money,
    cards,
    call,
    table,
)


def overview(s):
    call(
        "End the blanket waiver. Test paid nights in Bengaluru.",
        "Eight-week decision  ·  Reassess Mumbai after the pilot. Review staffing and coverage in Gurugram and Hyderabad.",
    )
    r = metrics(s).iloc[0]
    if not r.orders:
        st.info("No deliveries in this selection. Night service starts in week 9.")
        return
    cards(
        [
            ("Orders", f"{r.orders:,.0f}", f"{r.buyers:,.0f} buyers"),
            ("Net GMV", money(r.net_gmv, 0), "After refunds"),
            ("Gross AOV", money(r.aov), money(r.net_aov) + " net"),
            ("CM / order", money(r.cm_order), money(r.variable_order) + " variable"),
            ("Repeat rate", f"{r.repeat_pct:.2f}%", "2+ orders in view"),
            ("On time", f"{r.on_time_pct:.2f}%", "15 min night · 10 day"),
        ]
    )
    st.caption(
        f"Allocated night store cost {money(r.store_cost)} · CM includes each delivery’s original share of staffing. Repeat is the share of buyers with at least two deliveries in view. The longer night promise makes the two service rates hard to compare."
    )
    section(
        "Weekly performance",
        "Delivered orders and contribution per order  ·  Launch begins in week 9",
    )
    w = metrics(s, "week")
    x = ["W" + str(int(i)) for i in w.slice_key]
    fig = go.Figure(
        go.Bar(
            x=x,
            y=w.orders,
            marker_color=PALE,
            name="Orders",
            hovertemplate="%{x} · %{y:,.0f} orders<extra></extra>",
        )
    )
    fig.add_scatter(
        x=x,
        y=w.cm_order,
        mode="lines+markers",
        line_color=TEAL,
        yaxis="y2",
        name="CM / order",
        hovertemplate="%{x} · ₹%{y:,.2f}<extra></extra>",
    )
    fig.update_layout(
        yaxis2=dict(
            side="right",
            overlaying="y",
            showgrid=False,
            tickprefix="₹",
            zeroline=False,
            automargin=True,
        )
    )
    fig.update_layout(yaxis_tickformat=",.0f")
    chart(fig, 280)
    section(
        "Where each rupee goes",
        "Per delivery  ·  Goods earn 22% after discounts. Refunds follow the selected basis.",
    )
    d = metrics(s, "period").sort_values("slice_key", ascending=False)
    for col, (_, p) in zip(st.columns(len(d)), d.iterrows()):
        with col:
            st.markdown(
                f"**{p.slice_key}**　{p.orders:,.0f} orders　·　{money(p.cm_order)} per order"
            )
            labels = ["Goods", "Fee", "Rider", "Pack"]
            vals = [p.goods, p.fees, -p.rider, -p.pack]
            if BASES[s.basis]:
                labels.append("Refund")
                vals.append(-p.refunds * BASES[s.basis] / p.orders)
            if p.store_cost:
                labels.append("Store")
                vals.append(-p.store_cost / p.orders)
            bridge(labels, vals)
    section(
        "City results",
        "Loss share divides each negative city total by the sum of losses. Profitable cities contribute zero.",
    )
    c = metrics(s, "city").sort_values("contribution").copy()
    loss = -c.contribution.clip(upper=0)
    c["Loss share"] = 100 * loss / loss.sum() if loss.sum() else 0.0
    c = c.rename(
        columns={
            "slice_key": "City",
            "orders": "Orders",
            "net_gmv": "Net GMV",
            "aov": "AOV",
            "variable_order": "Variable / order",
            "cm_order": "CM / order",
            "contribution": "Total CM",
        }
    )
    cols = ["Net GMV", "AOV", "Variable / order", "CM / order", "Total CM"]
    table(c[["City", "Orders", *cols, "Loss share"]], cols, ["Orders"], ["Loss share"])


@st.cache_data(max_entries=64)
def heat(s):
    k = BASES[s.basis]
    return query(
        f"""select city,hr,count(*) as orders,avg(variable_cm-refund*{k}) as variable_order,
        avg(cm-refund*{k}) as cm_order from orders where {where(s)} group by all"""
    )


@st.cache_data
def stores():
    return query("select distinct store_id,city from orders order by 1")


@st.cache_data
def targets():
    return (
        query("select city,regime,minimum_orders from breakeven")
        .pivot(index="city", columns="regime", values="minimum_orders")
        .rename(
            columns={
                "Observed": "Current",
                "control": "₹25 paid",
                "free_delivery": "₹0 free",
            }
        )
    )


def economics(s):
    section(
        "When orders pay for delivery",
        "Hour of placement in IST  ·  Blank cells have no matching deliveries.",
    )
    options = {
        "Orders": "orders",
        "Variable CM / order": "variable_order",
        "Allocated CM / order": "cm_order",
    }
    choice = st.radio(
        "Heatmap", options.keys(), horizontal=True, label_visibility="collapsed"
    )
    data = heat(s)
    if len(data):
        z = data.pivot(index="city", columns="hr", values=options[choice]).reindex(
            columns=range(24)
        )
        vol = choice == "Orders"
        fig = go.Figure(
            go.Heatmap(
                z=z.values,
                x=[f"{i:02d}h" for i in range(24)],
                y=z.index,
                colorscale=["#e0f2ef", TEAL, NAVY] if vol else [RED, "#f4f5ef", TEAL],
                zmid=None if vol else 0,
                xgap=2,
                ygap=3,
                hoverongaps=False,
                colorbar=dict(thickness=11, tickprefix="" if vol else "₹"),
                hovertemplate="%{y} · %{x}<br>"
                + choice
                + (" %{z:,.0f}" if vol else " ₹%{z:,.2f}")
                + "<extra></extra>",
            )
        )
        fig.update_xaxes(type="category", dtick=1)
        chart(fig, 228)
        section(
            "How refund treatment changes margin",
            "Contribution per order across the same deliveries",
        )
        city = metrics(s, "city")
        fig = go.Figure()
        for key, label, color in zip(
            ["base_cm", "net_cm", "full_cm"], BASES, [NAVY, TEAL, AMBER]
        ):
            fig.add_bar(
                x=city.slice_key,
                y=city[key],
                name=label,
                marker_color=color,
                hovertemplate="%{x} · ₹%{y:,.2f}<extra>" + label + "</extra>",
            )
        chart(fig)
    else:
        st.info("No orders match these filters.")
    section(
        "Store ledger",
        "All stores in selected cities. Orders and margins follow the filters. Night volume uses both groups and all four night hours for the selected weeks. Targets use city launch economics on the cost sheet.",
    )
    allstores = stores()
    if s.cities:
        allstores = allstores[allstores.city.isin(s.cities)]
    cal = shifts(s)
    d = allstores.merge(
        metrics(s, "store"), left_on="store_id", right_on="slice_key", how="left"
    )
    d = d.join(
        cal.groupby("store_id").orders.mean().rename("Per night"), on="store_id"
    ).join(targets(), on="city")
    goals = ["Current", "₹25 paid", "₹0 free"]
    d.loc[d["Per night"].isna(), goals] = float("nan")
    d["orders"] = d.orders.fillna(0)
    cols = ["Store", "City", "Orders", "CM / order", "Total CM", "Per night", *goals]
    view = d[
        ["store_id", "city", "orders", "cm_order", "contribution", "Per night", *goals]
    ].copy()
    view.columns = cols
    table(view, ["CM / order", "Total CM"], ["Orders", *goals], height=320)
    store = st.selectbox("Inspect a store", ["All stores", *d.store_id])
    if store != "All stores":
        pick = metrics(replace(s, store=store), "week")
        if len(pick):
            table(
                pick[
                    [
                        "slice_key",
                        "orders",
                        "store_cost",
                        "variable_order",
                        "cm_order",
                        "contribution",
                    ]
                ].rename(columns={"slice_key": "Week"}),
                ["store_cost", "variable_order", "cm_order", "contribution"],
                ["Week", "orders"],
            )
        else:
            st.info("No deliveries for this store in the selection.")
        cal = cal[cal.store_id == store]
    if len(cal):
        section(
            "Orders per open night",
            f"{len(cal):,} store-nights  ·  {cal.orders.min()} to {cal.orders.max()} deliveries  ·  All arms and night hours",
        )
        sub = d[d.store_id.isin(cal.store_id)].sort_values("Per night", ascending=False)
        fig = go.Figure(
            go.Bar(
                x=sub.store_id,
                y=sub["Per night"],
                name="Actual",
                marker_color=PALE,
                hovertemplate="%{x} · %{y:.2f}<extra>Actual</extra>",
            )
        )
        for label, color, symbol in zip(
            goals, [NAVY, TEAL, AMBER], ["diamond", "circle", "x"]
        ):
            fig.add_scatter(
                x=sub.store_id,
                y=sub[label],
                mode="markers",
                marker=dict(color=color, symbol=symbol, size=10),
                name=label,
                hovertemplate="%{x} · %{y}<extra>" + label + "</extra>",
            )
        chart(fig, 350)
        fig = go.Figure(
            go.Histogram(
                x=cal.orders,
                xbins=dict(size=3),
                marker_color=TEAL,
                hovertemplate="%{x} orders · %{y} nights<extra></extra>",
            )
        )
        fig.update_layout(
            bargap=0.08,
            xaxis_title="Deliveries per store-night",
            yaxis_title="Store-nights",
        )
        chart(fig, 245)
    loss = d[d.contribution < 0].sort_values("contribution")
    section(
        "Where losses accumulate",
        "All loss-making stores in the sidebar selection, ranked by total shortfall",
    )
    if loss.empty:
        st.caption(
            "No store has negative contribution in this selection. Select Night 00–04 to isolate the midnight shift."
        )
    else:
        fig = go.Figure(
            go.Bar(
                x=loss.store_id,
                y=-loss.contribution,
                marker_color=RED,
                name="Loss · ₹",
                hovertemplate="%{x} · −₹%{y:,.2f}<extra></extra>",
            )
        )
        fig.add_scatter(
            x=loss.store_id,
            y=100 * loss.contribution.cumsum() / loss.contribution.sum(),
            yaxis="y2",
            name="Cumulative share",
            line_color=NAVY,
            hovertemplate="%{x} · %{y:.1f}%<extra></extra>",
        )
        fig.update_layout(
            yaxis2=dict(
                overlaying="y",
                side="right",
                range=[0, 105],
                ticksuffix="%",
                showgrid=False,
                automargin=True,
            )
        )
        chart(fig, 345)
