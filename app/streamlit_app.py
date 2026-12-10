"""Public Streamlit dashboard for annual World Bank economic indicators."""

import sys
from datetime import datetime, timezone
from pathlib import Path

import altair as alt
import psycopg
import streamlit as st
from dotenv import load_dotenv

REPO_ROOT = Path(__file__).resolve().parents[1]
# The Streamlit console command can add only the script directory to sys.path.
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from app.chatbot import render_chatbot
from app.budget_agent_ui import render_budget_agent
from app.dashboard_data import (
    CACHE_TTL_SECONDS,
    INFLATION,
    UNEMPLOYMENT,
    DataUnavailable,
    annual_changes,
    configured_freshness_hours,
    freshness_status,
    load_annual,
    load_countries,
    load_last_success,
    summarize_inflation,
    valid_selection,
)

load_dotenv(REPO_ROOT / ".env")
st.set_page_config(page_title="Small Business Economic Data Assistant", layout="wide")

current_year = datetime.now(timezone.utc).year
query_errors = (DataUnavailable, psycopg.Error, ValueError)
country_colors = ["#007C83", "#7866AC"]

cached_countries = st.cache_data(ttl=CACHE_TTL_SECONDS, show_spinner=False)(load_countries)
cached_last_success = st.cache_data(ttl=CACHE_TTL_SECONDS, show_spinner=False)(load_last_success)
cached_annual = st.cache_data(ttl=CACHE_TTL_SECONDS, show_spinner=False, max_entries=256)(load_annual)


def freshness_banner():
    try:
        last_success = cached_last_success()
    except query_errors:
        st.warning("We couldn’t confirm when the source was last checked. Try again shortly.")
        return
    threshold_hours = configured_freshness_hours()
    status, hours = freshness_status(last_success, datetime.now(timezone.utc), threshold_hours)
    if last_success is None:
        st.warning("No successful source check has been recorded yet.")
    elif status == "unknown":
        st.warning("The last source check time could not be verified.")
    else:
        utc = last_success.astimezone(timezone.utc)
        message = f"Last successful source check: **{utc:%b %d, %Y at %H:%M UTC}** · {hours:.1f} hours ago"
        if status == "stale":
            st.warning(f"{message}. Data may be stale. The last successful check was over {threshold_hours:g} hours ago.")
        else:
            st.info(message)
    st.caption("A source check can succeed even when newer annual observations are still unpublished.")


def default_index(codes, preferred, fallback=0):
    return codes.index(preferred) if preferred in codes else fallback


def years_for(view, start, end, panel):
    return panel.slider(
        "Observation years", min_value=2010, max_value=current_year,
        value=(start, end), key=f"{view}_years",
    )


def observations_for(indicator, codes, countries, start, end):
    if not valid_selection(codes, countries, start, end, current_year):
        st.warning("Choose valid years and a different country for each comparison selector.")
        return None
    try:
        return cached_annual(indicator, codes, start, end)
    except query_errors:
        st.error("This view couldn’t load its data. Try again in a moment.")
        return None


def chart(rows, countries, codes, axis_title):
    records = [
        {"Year": row.year, "Rate": float(row.value) if row.value is not None else None,
         "Country": f"{countries[row.country]} ({row.country})"}
        for row in rows
    ]
    labels = [f"{countries[code]} ({code})" for code in codes]
    base = alt.Chart(alt.Data(values=records)).encode(
        x=alt.X("Year:O", title="Observation year", sort="ascending", axis=alt.Axis(labelAngle=0)),
        y=alt.Y("Rate:Q", title=axis_title, scale=alt.Scale(zero=False)),
        color=alt.Color("Country:N", scale=alt.Scale(domain=labels, range=country_colors[:len(codes)]),
                        legend=alt.Legend(orient="top", title=None)),
        tooltip=["Country:N", "Year:O", alt.Tooltip("Rate:Q", title=axis_title, format=".2f")],
    )
    line = base.mark_line(invalid="break-paths-filter-domains", strokeWidth=2.5).encode(
        strokeDash=alt.StrokeDash("Country:N", legend=None,
                                 scale=alt.Scale(domain=labels, range=[[1, 0], [6, 3]][:len(codes)]))
    )
    points = base.mark_point(filled=True, size=60)
    plot = (line + points).properties(height=320).interactive(bind_x=False, bind_y=True)
    st.altair_chart(plot, width="stretch")


def provenance(rows):
    dates = sorted({row.retrieved_at.astimezone(timezone.utc).date()
                    for row in rows if row.retrieved_at is not None})
    if dates:
        span = str(dates[0]) if len(dates) == 1 else f"{dates[0]} to {dates[-1]}"
        st.caption(f"Stored World Bank retrieval dates for this selection: {span} (UTC).")


def percent(value):
    return None if value is None else f"{value:.2f}%"


def points(value):
    return None if value is None else f"{value:+.2f} pp"


def inflation_view(countries, codes):
    st.header("Explore annual inflation")
    st.caption("Review consumer-price trends before revisiting supplier, utility, and transport cost assumptions.")
    modes = ("Two-country comparison", "Single-country analysis")
    mode = st.radio("Inflation analysis mode", modes, index=0 if len(codes) >= 2 else 1,
                    horizontal=True, key="inflation_mode")
    if mode == "Single-country analysis":
        single_country_inflation(countries, codes)
    else:
        compare_inflation(countries, codes)


def single_country_inflation(countries, codes):
    left, period = st.columns([1, 2])
    country = left.selectbox("Inflation country", codes, index=default_index(codes, "USA"),
                             format_func=lambda code: f"{countries[code]} ({code})")
    start, end = years_for("single_inflation", 2018, 2024, period)
    rows = observations_for(INFLATION, (country,), countries, start, end)
    if rows is None:
        return
    changes = annual_changes(rows)
    numeric = [row for row in rows if row.value is not None]
    latest = numeric[-1] if numeric else None
    requested = end - start + 1
    cards = st.columns(3)
    cards[0].metric(f"Latest inflation rate · {latest.year}" if latest else "Latest inflation rate",
                    percent(latest.value) if latest else "Unavailable", border=True)
    cards[1].metric(f"Year-over-year change · {latest.year}" if latest else "Year-over-year change",
                    (points(changes[latest.year]) or "Unavailable") if latest else "Unavailable",
                    border=True)
    cards[2].metric("Numeric years", f"{len(numeric)} / {requested}", border=True)
    if numeric:
        if len(numeric) < requested:
            st.warning(f"Incomplete coverage: {len(numeric)} of {requested} selected years have a numeric inflation rate.")
        chart(rows, countries, (country,), "Consumer-price inflation (%)")
    else:
        st.info("No numeric inflation rates are available for this country and year range.")
    st.caption("Annual changes are in percentage points and require numeric rates for two consecutive selected years. "
               "The table distinguishes missing observations from observations reported without a value.")
    st.dataframe([
        {"Year": row.year, "Inflation": percent(row.value), "Annual change": points(changes[row.year]),
         "Status": row.status} for row in rows
    ], hide_index=True, width="stretch")
    provenance(rows)


def compare_inflation(countries, codes):
    if len(codes) < 2:
        st.info("Inflation comparison requires at least two covered countries.")
        return
    left, right, period = st.columns([1, 1, 2])
    label = lambda code: f"{countries[code]} ({code})"
    first = left.selectbox("First country", codes, index=default_index(codes, "ARG"), format_func=label)
    second_codes = [code for code in codes if code != first]
    second_key = "inflation_second_country"
    if st.session_state.get(second_key) not in second_codes:
        st.session_state[second_key] = second_codes[default_index(second_codes, "USA")]
    second = right.selectbox("Second country", second_codes, key=second_key, format_func=label)
    start, end = years_for("inflation", 2018, 2024, period)
    rows = observations_for(INFLATION, (first, second), countries, start, end)
    if rows is None:
        return
    shared, summary = summarize_inflation(rows, first, second)
    requested = end - start + 1
    if summary is None:
        st.info(f"Only {len(shared)} of {requested} selected years have rates for both countries. "
                "At least two shared years are needed to show averages and a gap.")
    else:
        first_mean, second_mean, gap = summary
        cards = st.columns(4)
        cards[0].metric(f"{countries[first]} average", percent(first_mean), border=True)
        cards[1].metric(f"{countries[second]} average", percent(second_mean), border=True)
        cards[2].metric("Gap · first minus second", points(gap), border=True)
        cards[3].metric("Shared numeric years", f"{len(shared)} / {requested}", border=True)
        if len(shared) < requested:
            excluded = ", ".join(str(year) for year in range(start, end + 1) if year not in shared)
            st.warning(f"Incomplete coverage: averages use {len(shared)} of {requested} selected years. "
                       f"Excluded from both averages: {excluded}.")
        st.caption("Averages use the same numeric years for both countries. "
                   "Each is an average annual rate. The gap is in percentage points (pp).")
    if any(row.value is not None for row in rows):
        chart(rows, countries, (first, second), "Consumer-price inflation (%)")
    else:
        st.info("No numeric inflation rates are available for these countries and years.")
    st.dataframe([
        {"Country": countries[row.country], "Year": row.year, "Inflation": percent(row.value),
         "Status": row.status, "Shared numeric year": "Yes" if row.year in shared else "No"}
        for row in rows
    ], hide_index=True, width="stretch")
    provenance(rows)


def unemployment_view(countries, codes):
    st.header("Explore historical unemployment")
    st.caption("Use national labor-market trends as context for reviewing staffing and sales assumptions.")
    left, period = st.columns([1, 2])
    country = left.selectbox("Country", codes, index=default_index(codes, "USA"),
                             format_func=lambda code: f"{countries[code]} ({code})")
    start, end = years_for("unemployment", 2020, 2025, period)
    rows = observations_for(UNEMPLOYMENT, (country,), countries, start, end)
    if rows is None:
        return
    changes = annual_changes(rows)
    numeric = [row for row in rows if row.value is not None]
    if numeric:
        latest = numeric[-1]
        cards = st.columns(3)
        cards[0].metric(f"Latest rate in selection · {latest.year}", percent(latest.value), border=True)
        cards[1].metric(f"Year-over-year change · {latest.year}",
                        points(changes[latest.year]) or "Unavailable", border=True)
        cards[2].metric("Numeric years", f"{len(numeric)} / {end - start + 1}", border=True)
        chart(rows, countries, (country,), "Unemployment (% of labor force)")
    else:
        st.info("No numeric unemployment rates are available for this country and year range.")
    st.caption("Annual changes are in percentage points and require two consecutive numeric years.")
    st.dataframe([
        {"Year": row.year, "Unemployment": percent(row.value), "Annual change": points(changes[row.year]),
         "Status": row.status} for row in rows
    ], hide_index=True, width="stretch")
    provenance(rows)


st.title("Small Business Economic Data Assistant")
st.write("Compare annual inflation and unemployment to decide which operating-budget assumptions to review.")
freshness_banner()

try:
    countries = cached_countries()
except query_errors:
    countries = {}
    st.error("Country data couldn’t load. Try again in a moment.")
else:
    if not countries:
        st.info("No covered countries are available yet.")

if countries:
    inflation_tab, unemployment_tab = st.tabs(["Inflation", "Unemployment trends"])
    with inflation_tab:
        inflation_view(countries, list(countries))
    with unemployment_tab:
        unemployment_view(countries, list(countries))

with st.expander("About this data"):
    st.markdown(
        """
**Source:** The World Bank: World Development Indicators: IMF; ILO/ILOSTAT;
national statistical organizations/central banks; OECD; World Bank estimates.

[Consumer-price inflation](https://data.worldbank.org/indicator/FP.CPI.TOTL.ZG) ·
[Modeled unemployment](https://data.worldbank.org/indicator/SL.UEM.TOTL.ZS) ·
[CC BY 4.0 and World Bank license terms](https://datacatalog.worldbank.org/public-licenses) ·
[Dataset terms and third-party exceptions](https://www.worldbank.org/ext/en/legal/terms-conditions/datasets)

These are annual national figures for selected countries. Publication lags, revisions,
missing years, and differences in measurement can affect comparisons. Use your actual
expenses, local hiring conditions, and sales data before changing a business plan.
The World Bank and original providers do not endorse this project.

The source check is scheduled about every eight hours. On Render’s free tier, the
service can sleep when idle, so the first visit may take about a minute.
"""
    )

with st.expander("Chatbot"):
    render_chatbot()

with st.expander("Economic Budget Review Agent"):
    render_budget_agent(countries)
