import duckdb
import pandas as pd
import plotly.graph_objects as go
import streamlit as st
from app.assistant import ask, STARTERS, HELP, LABEL, formatted
from app.ledger import snapshot, official, query
from app.visuals import TEAL, NAVY, AMBER, section, table, chart


def results(d, key):
    display = d.copy()
    if key == "Q12":
        for k in ("orders_per_user", "orders_per_buyer"):
            display[k] = d[k].map("{:.8f}".format)
        display["lift_pct"] = d["lift_pct"].map("{:.2f}%".format)
    if key.startswith("answer"):
        for k in d:
            if (
                k in LABEL
                or k.endswith(("_pct", "_user"))
                or k
                in (
                    "utc_rows",
                    "duplicates",
                    "minimum_orders",
                    "cm",
                    "paid_cm",
                    "variable_per_order",
                    "orders_low95",
                    "orders_high95",
                )
            ):
                display[k] = d[k].map(
                    lambda v: formatted("orders" if k.startswith("orders_") else k, v)
                )
        display = display.rename(
            columns={k: LABEL.get(k, k.replace("_", " ").capitalize()) for k in d}
        )
    st.dataframe(
        display, hide_index=True, width="stretch", height=min(310, 39 + 35 * len(d))
    )
    st.download_button(
        "Download CSV",
        d.to_csv(index=False).encode("utf-8-sig"),
        file_name=key + ".csv",
        mime="text/csv",
        key=key,
    )


def audit():
    view = st.radio(
        "Evidence",
        ["Official answers", "Cleaning checks"],
        horizontal=True,
        label_visibility="collapsed",
    )
    if view == "Official answers":
        questions, doc = official()
        st.markdown(
            doc.split("The queries below")[0].replace(
                "(economics.md)",
                "(https://github.com/sathyadeepreddy/zippto-night-owl/blob/main/docs/economics.md)",
            )
        )
        section(
            "Run the official SQL", "Each query reads the published DuckDB catalog."
        )
        for n, title, q in questions:
            st.html(f'<div id="q{n}"></div>')
            with st.expander("Q" + n + " · " + title):
                st.code(q + ";", language="sql")
                if st.button("Run live against DuckDB", key="run" + n):
                    st.session_state["result" + n] = query(q)
                if "result" + n in st.session_state:
                    results(st.session_state["result" + n], "Q" + n)
        return
    a = snapshot("metrics_snapshot")["audit"]
    section(
        "From events to deliveries", "340,249 raw records  ·  316,981 unique deliveries"
    )
    losses = ["duplicates", "tests", "cancellations", "linked"]
    fig = go.Figure(
        go.Waterfall(
            x=["Raw", "Copies", "Tests", "Cancelled", "Refunds", "Delivered"],
            y=[a["raw_rows"]] + [-a[k] for k in losses] + [0],
            measure=["absolute"] + ["relative"] * 4 + ["total"],
            totals_marker_color=TEAL,
            decreasing_marker_color=AMBER,
            increasing_marker_color=NAVY,
            text=["340,249"] + [f"−{a[k]:,}" for k in losses] + ["316,981"],
            textposition="outside",
            hovertemplate="%{x} · %{text}<extra></extra>",
        )
    )
    fig.update_yaxes(range=[311000, 345000], tickformat=",.0f")
    chart(fig, 302)
    st.caption(
        "Expanded vertical scale. Counts remaining after each step are 336,547 → 335,647 → 326,986 → 316,981."
    )
    section(
        "Why identical-row deduplication misses copies",
        "One surviving event per ID. Retain the -R suffix until the refund has its own unique event.",
    )
    table(
        pd.DataFrame(a["copies"]).rename(
            columns={
                "systems": "Source systems",
                "labels": "City spellings",
                "pairs": "Duplicate pairs",
            }
        ),
        counts=["Duplicate pairs"],
    )
    st.write(
        "The store master resolves 102,359 city labels. Of 18,921 blank delivery times, 102 duplicate cancellations, 123 duplicate refunds and 30 test cancellations explain the 255-row gap. The remaining 8,661 cancellations and 10,005 refunds leave zero missing delivered times."
    )
    section(
        "NIGHT15 validates the local clock",
        "3,751 → 5,317 orders inside midnight to 04:00 after converting 102,224 raw UTC timestamps to IST.",
    )
    p = pd.DataFrame(a["promo_hours"])
    fig = go.Figure()
    for k, name, color in [
        ("raw_clock", "As stamped", AMBER),
        ("ist_clock", "IST", TEAL),
    ]:
        fig.add_bar(
            x=p.hr,
            y=p[k],
            name=name,
            marker_color=color,
            hovertemplate="%{x}:00 · %{y:,} orders<extra>" + name + "</extra>",
        )
    fig.update_xaxes(dtick=1)
    chart(fig)
    section("Refunds follow the original delivery")
    st.write(
        f"All {a['lag_6h']:,} refund IDs matched a single parent, customer and store exactly six hours earlier. Posting dates would move 33 refunds across launch and put 2,946 daytime orders in the night window. The last posting on 23 November adds no store-night."
    )
    st.write(
        "Binary floating point (IEEE 754) flagged 277 cases below discount. Two equalities were rounding noise. Exact decimal arithmetic leaves 275 cases, including 30 at night. Flooring those night goods margins would add just ₹231.34."
    )
    with st.expander("City mappings and checks"):
        table(pd.DataFrame(a["cities"]), counts=["rows"])
        st.json({k: v for k, v in a.items() if not isinstance(v, list)})


def chat(scope):
    section(
        "Ask about the ledger",
        "Pick a question or type your own. Explicit filters override the sidebar. Trial, forecast and audit questions use the scopes printed with each answer.",
    )
    try:
        cfg = st.secrets.get("intent_adapter", {})
    except FileNotFoundError:
        cfg = {}
    if cfg.get("enabled") and cfg.get("api_key"):
        if not st.checkbox(
            "Allow a configured external model to classify unrecognised prompts"
        ):
            cfg = {}
    prompt = None
    cols = st.columns(2)
    for i, p in enumerate(STARTERS):
        if cols[i % 2].button(p, key="chip" + str(i), width="stretch"):
            prompt = p
    st.caption(HELP + " Refund rate uses refunded value divided by gross GMV.")
    question = (
        st.chat_input("Try “Which city had the lowest night AOV?”", max_chars=240)
        or prompt
    )
    history = st.session_state.setdefault("history", [])
    if question:
        try:
            response = ask(question, scope, cfg)
        except ValueError:
            response = "That question is outside the supported queries. " + HELP
        except duckdb.Error:
            response = "Query stopped. Try a narrower scope or a starter question."
        history.insert(0, (question, response))
        del history[5:]
    if history and st.button("Clear history"):
        history.clear()
    for i, (q, r) in enumerate(history):
        with st.container(border=True):
            st.text(q)
            if isinstance(r, str):
                st.info(r)
                continue
            answer, label, sql, df = r
            st.markdown("**" + answer + "**")
            st.caption(label)
            with st.expander("Executed SQL"):
                st.code(sql, language="sql")
            results(df, "answer" + str(i))
