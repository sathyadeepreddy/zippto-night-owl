import sys
from pathlib import Path

import streamlit as st

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from app.ledger import Scope, CITIES, BANDS, BASES, ARMS
from app.visuals import STYLE
from app.operations import overview, economics
from app.evidence import experiment, forecast
from app.explore import audit, chat

st.set_page_config(
    page_title="Night Owl · Zippto", layout="wide", initial_sidebar_state="expanded"
)
st.html(STYLE)
pages = {
    "Overview": overview,
    "City & store economics": economics,
    "Experiment & halo": experiment,
    "4-week forecast": forecast,
    "Audit & answers": audit,
    "Ask the data": chat,
}


def reset():
    st.session_state.update(
        cities=[], band="All hours", weeks=(9, 16), arm="All", basis="Cost sheet"
    )


def full():
    st.session_state.weeks = (1, 16)


with st.sidebar:
    st.html(
        '<div class="eyebrow">Zippto &nbsp; / &nbsp; Operations</div><div class="brand">Night Owl</div>'
    )
    page = st.radio("Sections", list(pages), label_visibility="collapsed")
    fn = pages[page]
    fixed = fn in (experiment, forecast, audit)
    st.divider()
    st.html('<div class="eyebrow">Explore deliveries</div>')
    if fixed:
        st.caption("This page has its own scope. Your delivery filters are saved.")
    cities = st.multiselect(
        "City", CITIES, key="cities", placeholder="All cities", disabled=fixed
    )
    band = st.selectbox("Hour band", list(BANDS), key="band", disabled=fixed)
    weeks = st.slider("Calendar weeks", 1, 16, (9, 16), key="weeks", disabled=fixed)
    st.button("Use all 16 weeks", on_click=full, disabled=fixed, width="stretch")
    arm = st.selectbox("Experiment group", ARMS, key="arm", disabled=fixed)
    basis = st.selectbox("Margin basis", list(BASES), key="basis", disabled=fixed)
    st.button("Reset filters", on_click=reset, width="stretch", disabled=fixed)
    st.caption("IST  ·  3 Aug – 22 Nov 2026  ·  v1.1")

scope = Scope(tuple(cities), band, weeks, arm, basis)
tag = {
    experiment: "Full trial  ·  42,000 assignees  ·  Launch weeks 1–8  ·  Cost sheet",
    forecast: "Planning scenario  ·  23 Nov – 20 Dec 2026  ·  Night only  ·  Cost sheet",
    audit: "Official scopes  ·  All cities  ·  All assigned users",
}.get(fn, scope.label())
st.title(page)
st.html(f'<div class="scope">{tag}</div>')
if fixed:
    fn()
else:
    fn(scope)
