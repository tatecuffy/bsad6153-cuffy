"""Fixed, read-only database tools for the Milestone 5 chatbot."""

import json
import re
from datetime import datetime, timezone
from time import perf_counter

import psycopg
from psycopg.rows import dict_row

from app.dashboard_data import DataUnavailable, reader

MAX_ROWS = 50
MIN_OBSERVATION_YEAR = 2010
INDICATORS = {
    "inflation": "FP.CPI.TOTL.ZG",
    "unemployment": "SL.UEM.TOTL.ZS",
    "gdp_growth": "NY.GDP.MKTP.KD.ZG",
}
OPERATIONS = ("mean_ranking", "volatility_ranking", "growth_inflation_thresholds",
              "matched_year_means", "year_coverage")

ANNUAL_SQL = """
WITH annual AS (
    SELECT y.year, o.observation_id, o.value
    FROM public.countries c CROSS JOIN generate_series(%s::integer, %s::integer) y(year)
    JOIN public.indicators i ON i.indicator_code = %s
    LEFT JOIN public.observations o ON o.country_id = c.country_id
        AND o.indicator_id = i.indicator_id AND o.observation_year = y.year
    WHERE c.iso3_code = %s
)
SELECT year, observation_id, value, value - lag(value) OVER (ORDER BY year) AS annual_change_pp,
       CASE WHEN observation_id IS NULL THEN 'absent'
            WHEN value IS NULL THEN 'reported_null' ELSE 'numeric' END AS availability
FROM annual ORDER BY year LIMIT %s
"""
LATEST_SQL = """
SELECT o.observation_id, o.observation_year AS year, o.value, 'numeric' AS availability
FROM public.observations o JOIN public.countries c USING (country_id)
JOIN public.indicators i USING (indicator_id)
WHERE c.iso3_code = %s AND i.indicator_code = %s AND o.value IS NOT NULL
ORDER BY o.observation_year DESC LIMIT 1
"""
RANK_SQL = """
SELECT c.iso3_code, count(*) AS numeric_years,
       round(CASE WHEN %s = 'mean_ranking' THEN avg(o.value)
                  ELSE stddev_pop(o.value) END, 2) AS result,
       array_agg(o.observation_id ORDER BY o.observation_year) AS record_ids
FROM public.observations o JOIN public.countries c USING (country_id)
JOIN public.indicators i USING (indicator_id)
WHERE i.indicator_code = %s AND o.observation_year BETWEEN %s AND %s AND o.value IS NOT NULL
GROUP BY c.iso3_code HAVING count(*) = %s
ORDER BY CASE WHEN %s = 'mean_ranking' THEN avg(o.value)
              ELSE stddev_pop(o.value) END DESC, c.iso3_code LIMIT %s
"""
THRESHOLDS_SQL = """
SELECT c.iso3_code,
       round(avg(o.value) FILTER (WHERE i.indicator_code = %s), 2) AS average_growth_pct,
       round(avg(o.value) FILTER (WHERE i.indicator_code = %s), 2) AS average_inflation_pct,
       array_agg(o.observation_id ORDER BY i.indicator_code, o.observation_year) AS record_ids
FROM public.observations o JOIN public.countries c USING (country_id)
JOIN public.indicators i USING (indicator_id)
WHERE i.indicator_code IN (%s, %s) AND o.observation_year BETWEEN %s AND %s
  AND o.value IS NOT NULL
GROUP BY c.iso3_code
HAVING count(*) FILTER (WHERE i.indicator_code = %s) = %s
   AND count(*) FILTER (WHERE i.indicator_code = %s) = %s
   AND avg(o.value) FILTER (WHERE i.indicator_code = %s) > 3
   AND avg(o.value) FILTER (WHERE i.indicator_code = %s) < 5
ORDER BY avg(o.value) FILTER (WHERE i.indicator_code = %s) DESC, c.iso3_code LIMIT %s
"""
MATCHED_SQL = """
WITH paired AS (
    SELECT a.observation_year AS year, a.value AS first_value, b.value AS second_value,
           a.observation_id AS first_id, b.observation_id AS second_id
    FROM public.observations a
    JOIN public.observations b USING (indicator_id, observation_year)
    JOIN public.countries c ON c.country_id = a.country_id
    JOIN public.countries d ON d.country_id = b.country_id
    JOIN public.indicators i USING (indicator_id)
    WHERE c.iso3_code = %s AND d.iso3_code = %s AND i.indicator_code = %s
      AND a.observation_year BETWEEN %s AND %s AND a.value IS NOT NULL AND b.value IS NOT NULL
)
SELECT array_agg(year ORDER BY year) AS shared_years, count(*) AS numeric_years,
       round(avg(first_value), 2) AS first_average_pct,
       round(avg(second_value), 2) AS second_average_pct,
       round(avg(first_value - second_value), 2) AS gap_pp,
       array_agg(first_id ORDER BY year) || array_agg(second_id ORDER BY year) AS record_ids
FROM paired
"""
COVERAGE_SQL = """
SELECT i.indicator_code, count(c.country_id) AS expected_countries,
       count(o.value) AS numeric_values,
       count(o.observation_id) - count(o.value) AS explicit_nulls,
       count(c.country_id) - count(o.observation_id) AS absent,
       array_agg(o.observation_id ORDER BY c.iso3_code)
           FILTER (WHERE o.observation_id IS NOT NULL) AS record_ids
FROM public.indicators i CROSS JOIN public.countries c
LEFT JOIN public.observations o ON o.country_id = c.country_id
    AND o.indicator_id = i.indicator_id AND o.observation_year = %s
GROUP BY i.indicator_code ORDER BY i.indicator_code LIMIT %s
"""
FRESHNESS_SQL = """
SELECT run_id, finished_at, inserted_count, updated_count, unchanged_count
FROM public.sync_runs WHERE status = %s AND finished_at IS NOT NULL
ORDER BY finished_at DESC, run_id DESC LIMIT 1
"""


def _select(sql, params):
    with reader() as connection:
        with connection.cursor(row_factory=dict_row) as cursor:
            return cursor.execute(sql, params).fetchmany(MAX_ROWS)


def _country(code):
    if not isinstance(code, str) or not re.fullmatch(r"[A-Z]{3}", code):
        raise ValueError("Expected an uppercase three-letter country code.")
    return code


def _indicator(name):
    if not isinstance(name, str) or name not in INDICATORS:
        raise ValueError("Expected inflation, unemployment, or gdp_growth.")
    return INDICATORS[name]


def observation_year_bounds():
    return MIN_OBSERVATION_YEAR, datetime.now(timezone.utc).year


def _years(start, end):
    first_year, last_year = observation_year_bounds()
    if (type(start) is not int or type(end) is not int
            or not first_year <= start <= end <= last_year
            or end - start + 1 > MAX_ROWS):
        raise ValueError(f"Expected an ordered range of up to 50 years, from {first_year} through {last_year}.")
    return end - start + 1


def get_annual_observations(country, indicator, start_year, end_year):
    _years(start_year, end_year)
    return _select(ANNUAL_SQL, (start_year, end_year, _indicator(indicator), _country(country), MAX_ROWS))


def get_latest_observation(country, indicator, *, select=None):
    return (select or _select)(LATEST_SQL, (_country(country), _indicator(indicator)))


def get_year_availability(country, indicator, year):
    return get_annual_observations(country, indicator, year, year)


def compare_indicators(operation, start_year, end_year=None, indicator=None, first_country=None, second_country=None):
    if not isinstance(operation, str) or operation not in OPERATIONS:
        raise ValueError("Unknown comparison operation.")
    if operation == "year_coverage":
        if any(value is not None for value in (end_year, indicator, first_country, second_country)):
            raise ValueError("Year coverage requires start_year only.")
        _years(start_year, start_year)
        return _select(COVERAGE_SQL, (start_year, MAX_ROWS))
    years = _years(start_year, end_year)
    if operation == "matched_year_means":
        first, second = _country(first_country), _country(second_country)
        if first == second:
            raise ValueError("Choose two different countries.")
        return _select(MATCHED_SQL, (first, second, _indicator(indicator), start_year, end_year))
    if first_country is not None or second_country is not None:
        raise ValueError("This operation covers all project countries.")
    if operation == "growth_inflation_thresholds":
        if indicator is not None:
            raise ValueError("The threshold comparison uses both GDP growth and inflation.")
        growth, inflation = INDICATORS["gdp_growth"], INDICATORS["inflation"]
        return _select(THRESHOLDS_SQL, (growth, inflation, growth, inflation, start_year, end_year,
                                       growth, years, inflation, years, growth, inflation, growth, MAX_ROWS))
    return _select(RANK_SQL, (operation, _indicator(indicator), start_year, end_year, years, operation, MAX_ROWS))


def get_data_freshness(*, select=None):
    return (select or _select)(FRESHNESS_SQL, ("success",))


COUNTRY = {"type": "string", "pattern": "^[A-Z]{3}$",
           "description": "Uppercase ISO3 country code, such as USA or ARG."}
INDICATOR = {"type": "string", "enum": list(INDICATORS),
             "description": "Use the exact short indicator name from the enum."}
YEAR = {"type": "integer", "description": "Calendar year as an integer, for example 2024."}


def _definition(function, description, properties, required):
    return {"type": "function", "function": {
        "name": function.__name__, "description": description,
        "parameters": {"type": "object", "properties": properties,
                       "required": required, "additionalProperties": False},
    }}


TOOLS = [
    _definition(get_annual_observations, "Annual rates and adjacent-year changes in percentage points. Includes missing years.",
                {"country": COUNTRY, "indicator": INDICATOR, "start_year": YEAR, "end_year": YEAR},
                ["country", "indicator", "start_year", "end_year"]),
    _definition(get_latest_observation, "Latest stored numeric annual rate and observation year.",
                {"country": COUNTRY, "indicator": INDICATOR}, ["country", "indicator"]),
    _definition(get_year_availability, "Use for a rate or its availability in one specified year. Returns numeric, reported NULL, or absent.",
                {"country": COUNTRY, "indicator": INDICATOR, "year": YEAR}, ["country", "indicator", "year"]),
    _definition(compare_indicators,
                "Rank complete-year means or population standard deviations using start_year, end_year, indicator. "
                "growth_inflation_thresholds uses only start_year and end_year and tests complete-year GDP growth >3% and inflation <5%. "
                "matched_year_means also requires first_country and second_country and uses shared numeric years. "
                "year_coverage uses only start_year and counts numeric, reported NULL, and absent rows across all tracked indicators.",
                {"operation": {"type": "string", "enum": list(OPERATIONS)}, "start_year": YEAR, "end_year": YEAR,
                 "indicator": INDICATOR, "first_country": COUNTRY, "second_country": COUNTRY},
                ["operation", "start_year"]),
    _definition(get_data_freshness, "Latest successful source check from sync_runs, with the finish time and observation counts.",
                {}, []),
]
FUNCTIONS = {function.__name__: function for function in (
    get_annual_observations, get_latest_observation, get_year_availability, compare_indicators, get_data_freshness
)}


def dispatch(name, raw_arguments):
    started = perf_counter()
    trace = {"tool": name if name in FUNCTIONS else "unknown", "arguments": None, "record_ids": [], "row_count": 0}
    try:
        if name not in FUNCTIONS or len(raw_arguments) > 2000:
            raise ValueError
        arguments = json.loads(raw_arguments)
        if not isinstance(arguments, dict):
            raise ValueError
        rows = FUNCTIONS[name](**arguments)
        record_ids = dict.fromkeys(
            str(record_id) for row in rows
            for record_id in (row.get("record_ids") or [row.get("observation_id") or row.get("run_id")])
            if record_id is not None
        )
        trace.update(arguments=arguments, record_ids=list(record_ids), row_count=len(rows))
        result = {"rows": rows}
    except (ValueError, TypeError):
        result = {"error": "Invalid tool name or arguments."}
    except (DataUnavailable, psycopg.Error):
        result = {"error": "The project database is unavailable."}
    trace["elapsed_ms"] = round((perf_counter() - started) * 1000, 1)
    trace["status"] = "error" if "error" in result else "ok"
    return json.dumps(result, default=str), trace
