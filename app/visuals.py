from html import escape
import pandas as pd
import streamlit as st
import plotly.graph_objects as go

NAVY = "#173955"
TEAL = "#08766E"
AMBER = "#B77923"
RED = "#B44036"
PALE = "#AECAD4"
STYLE = """<style>
.stAppHeader{background:transparent}
[data-testid=stMainBlockContainer]{padding:2.9rem 3.6% 4rem;max-width:1590px}
[data-testid=stSidebarUserContent]{padding:.3rem 1.1rem}
[data-testid=stSidebar]{border-right:1px solid #dce4ea}
[data-testid=stSidebar] [data-testid=stVerticalBlock]{gap:.56rem}
[data-testid=stSidebar] [role=radiogroup]{gap:.35rem}
[data-testid=stSidebar] hr,hr{margin:.25rem 0}
h1,h2,h3{letter-spacing:-.035em;font-weight:650!important;padding:0!important}
h1{font-size:2rem!important}h3{font-size:1.17rem!important}
.stPlotlyChart{overflow:hidden;border-radius:10px}
.brand{font-size:23px;font-weight:780;letter-spacing:-1px;margin-bottom:12px}
.eyebrow{font-size:11px;font-weight:750;color:#08766e;letter-spacing:.14em;text-transform:uppercase}
.scope{background:#e2f1ef;border-radius:6px;color:#135955;padding:8px 13px;font-size:13px;font-weight:520;display:inline-block}
.call{background:#15354f;color:white;border-radius:11px;padding:17px 22px;border-left:5px solid #4ab6a4;font-size:15px;line-height:1.5}
.call strong{font-size:19px;letter-spacing:-.3px;display:block;margin-bottom:3px}
.cards{display:grid;grid-template-columns:repeat(var(--n),minmax(0,1fr));gap:10px}
.tile{padding:15px 13px;background:white;border:1px solid #dfe6ec;border-radius:10px}
.tile b{display:block;font-size:clamp(18px,1.5vw,27px);font-variant-numeric:tabular-nums;letter-spacing:-.04em;white-space:nowrap;margin:.2rem 0}
.tile small,.tile span{color:#536b7c;font-size:12px}.tile span{font-weight:650;font-size:13px}
@media(max-width:1380px){.cards{grid-template-columns:repeat(3,minmax(0,1fr))}}
@media(max-width:710px){.cards{grid-template-columns:repeat(2,minmax(0,1fr))}.tile{padding:10px 7px}}
</style>"""


def money(x, d=2):
    return "—" if pd.isna(x) else ("−" if x < 0 else "") + f"₹{abs(x):,.{d}f}"


def cards(items):
    cells = "".join(
        f'<div class="tile"><span>{escape(k)}</span><b style="color:{RED if v.startswith("−₹") else NAVY}">{v}</b><small>{escape(note)}</small></div>'
        for k, v, note in items
    )
    st.html(f'<div class="cards" style="--n:{len(items)}">{cells}</div>')


def call(title, note):
    st.html(f'<div class="call"><strong>{title}</strong>{note}</div>')


def section(title, note=""):
    st.subheader(title)
    if note:
        st.caption(note)


def chart(fig, h=315, key=None):
    fig.update_layout(
        height=h,
        margin=dict(l=14, r=18, b=14, t=22),
        paper_bgcolor="white",
        plot_bgcolor="white",
        font=dict(family="Arial, sans-serif", size=12, color=NAVY),
        colorway=[TEAL, NAVY, AMBER, PALE],
        hoverlabel=dict(bgcolor=NAVY, font_color="white"),
        legend=dict(orientation="h", y=-0.18, x=0),
        xaxis=dict(automargin=True, showgrid=False),
        yaxis=dict(automargin=True, gridcolor="#edf1f4", zerolinecolor="#adbdca"),
    )
    st.plotly_chart(
        fig,
        theme=None,
        width="stretch",
        config={"displayModeBar": False, "scrollZoom": False},
        key=key,
    )


def bridge(labels, values, total="CM", h=300):
    final = sum(values)
    fig = go.Figure(
        go.Waterfall(
            x=labels + [total],
            measure=["relative"] * len(labels) + ["total"],
            y=values + [0],
            connector_line_color=PALE,
            increasing_marker_color=TEAL,
            decreasing_marker_color=AMBER,
            totals_marker_color=RED if final < 0 else NAVY,
            text=[money(v, 0 if abs(v) > 999 else 2) for v in [*values, final]],
            textposition="outside",
            customdata=[money(v) for v in [*values, final]],
            hovertemplate="%{x}  %{customdata}<extra></extra>",
        )
    )
    fig.update_yaxes(tickprefix="₹")
    chart(fig, h)


def line(fig, x, y, name, color=TEAL, fmt=",.0f", **kw):
    fig.add_scatter(
        x=x,
        y=y,
        name=name,
        line_color=color,
        hovertemplate="%{x} · " + name + "  %{y:" + fmt + "}<extra></extra>",
        **kw,
    )


def table(df, amounts=(), counts=(), percents=(), height="auto"):
    styles = {k: money for k in amounts}
    styles.update({k: "{:,.0f}" for k in counts})
    styles.update({k: "{:.2f}%" for k in percents})
    for k in df.columns[df.isna().any()]:
        df = df.copy()
        fmt = styles.pop(k, "{:,.2f}")
        df[k] = df[k].map(
            lambda x: "—" if pd.isna(x) else fmt(x) if callable(fmt) else fmt.format(x)
        )
    st.dataframe(
        df.style.format(styles, na_rep="—", precision=2, thousands=","),
        width="stretch",
        hide_index=True,
        height=height,
    )
