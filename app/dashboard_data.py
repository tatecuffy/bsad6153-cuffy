"""Read-only queries and calculations for the public dashboard."""

import math
import os
from contextlib import contextmanager
from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal

import psycopg

CACHE_TTL_SECONDS = 600
DEFAULT_FRESHNESS_HOURS = 24
INFLATION = "FP.CPI.TOTL.ZG"
UNEMPLOYMENT = "SL.UEM.TOTL.ZS"

ANNUAL_SQL = """
    SELECT c.iso3_code, y.year, o.value,
           CASE WHEN o.observation_id IS NULL THEN 'No observation returned'
                WHEN o.value IS NULL THEN 'Reported without a value'
                ELSE 'Available' END,
           o.source_retrieved_at
    FROM public.countries AS c
    CROSS JOIN generate_series(%s::integer, %s::integer) AS y(year)
    JOIN public.indicators AS i ON i.indicator_code = %s
    LEFT JOIN public.observations AS o
      ON o.country_id = c.country_id
     AND o.indicator_id = i.indicator_id
     AND o.observation_year = y.year
    WHERE c.iso3_code = ANY(%s)
    ORDER BY c.iso3_code, y.year
"""


@dataclass(frozen=True)
class Observation:
    country: str
    year: int
    value: Decimal | None
    status: str
    retrieved_at: datetime | None


class DataUnavailable(Exception):
    """The dashboard cannot safely use the configured database connection."""


@contextmanager
def database_connection(variable, expected_role, *, read_only, connect_timeout=5,
                        statement_timeout_ms=5000):
    url = os.environ.get(variable)
    if not url:
        raise DataUnavailable()
    with psycopg.connect(url, connect_timeout=connect_timeout) as conn:
        conn.read_only = read_only
        conn.execute("SELECT set_config('statement_timeout', %s, true)",
                     (str(statement_timeout_ms),))
        role = conn.execute("SELECT current_user").fetchone()[0]
        if role != expected_role:
            raise DataUnavailable()
        yield conn


def reader():
    return database_connection("APP_DATABASE_URL", "app_reader", read_only=True)


def load_countries():
    with reader() as conn:
        return dict(conn.execute("""
            SELECT iso3_code, COALESCE(NULLIF(name, ''), iso3_code)
            FROM public.countries ORDER BY name NULLS LAST, iso3_code
        """).fetchall())


def load_last_success():
    with reader() as conn:
        return conn.execute("""
            SELECT max(finished_at) FROM public.sync_runs WHERE status = %s
        """, ("success",)).fetchone()[0]


def valid_selection(codes, countries, start, end, current_year):
    return (
        bool(codes)
        and len(set(codes)) == len(codes)
        and all(code in countries for code in codes)
        and 2010 <= start <= end <= current_year
    )


def load_annual(indicator, codes, start, end):
    with reader() as conn:
        rows = conn.execute(ANNUAL_SQL, (start, end, indicator, list(codes))).fetchall()
    return [Observation(*row) for row in rows]


def configured_freshness_hours():
    raw_value = os.environ.get("FRESHNESS_HOURS")
    if raw_value is None:
        return DEFAULT_FRESHNESS_HOURS
    try:
        hours = float(raw_value)
    except ValueError:
        return DEFAULT_FRESHNESS_HOURS
    return hours if math.isfinite(hours) and hours > 0 else DEFAULT_FRESHNESS_HOURS


def freshness_status(last_success, now, threshold_hours=DEFAULT_FRESHNESS_HOURS):
    if last_success is None:
        return "unknown", None
    hours = (now - last_success).total_seconds() / 3600
    if hours < 0:
        return "unknown", None
    return ("stale" if hours > threshold_hours else "current"), hours


def summarize_inflation(rows, first, second):
    values = {(row.country, row.year): row.value for row in rows if row.value is not None}
    shared = sorted(year for country, year in values if country == first and (second, year) in values)
    if len(shared) < 2:
        return shared, None
    first_mean = sum(values[first, year] for year in shared) / len(shared)
    second_mean = sum(values[second, year] for year in shared) / len(shared)
    return shared, (first_mean, second_mean, first_mean - second_mean)


def annual_changes(rows):
    values = {row.year: row.value for row in rows}
    changes = {}
    for year, value in values.items():
        previous = values.get(year - 1)
        changes[year] = value - previous if value is not None and previous is not None else None
    return changes
