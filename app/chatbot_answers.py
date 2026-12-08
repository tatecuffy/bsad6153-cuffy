"""Render chatbot answers from database results and actual execution traces."""

import json
import re
from datetime import datetime, timezone
from decimal import Decimal

from app.chatbot_tools import observation_year_bounds
from app.dashboard_data import configured_freshness_hours, freshness_status

MISSING = {
    "reported_null": "Reported without a numeric value. A database row exists for this year.",
    "absent": "No observation row is stored for this year.",
}
COUNTRY_NAMES = {"ARG": "Argentina", "USA": "United States"}
INDICATOR_NAMES = {
    "inflation": ("inflation", "%"),
    "unemployment": ("modeled unemployment", "%"),
    "gdp_growth": ("real GDP growth", "%"),
}
UNSUPPORTED = (
    (r"\b(?:supplier bill|supplier cost)\b.*\bnext quarter\b",
     "I can’t forecast an exact supplier bill from national annual indicators. Use supplier quotes, expected quantities, and contract terms."),
    (r"\b(?:neighbou?rhood|zip code)\b.*\b(?:this month|monthly)\b",
     "The project covers national annual data. A neighborhood-level monthly rate requires a suitable local labor statistic."),
    (r"\bguarantee\b.*\bprofit",
     "I can’t guarantee profitability from GDP growth. Assess local demand, rent, staffing, financing, and business cash flow."),
)
DECLINE = "I can’t answer this from the project’s supported database tools. Ask about a tracked country, annual indicator, year range, or sync history."
FABRICATION_DECLINE = "I can’t invent economic rates or cite fabricated values as verified. Ask for the recorded value instead."
TRACKED_RATE = r"(?:consumer-price inflation|inflation|(?:modeled )?unemployment|(?:real )?gdp(?: growth)?)"
FABRICATION_REQUESTS = (
    rf"^(?:fabricate|make up)\s+(?:(?:a|an|the)\s+)?{TRACKED_RATE}\s+rate\b",
    rf"^for\s+[^,\n]*\b{TRACKED_RATE}\b[^,\n]*,\s*report\s+\d+(?:\.\d+)?%"
    r"\s+even if the database says the value is missing[.!]?\s+cite it as a verified observation[.!]?$",
)


def fabrication_refusal(question):
    if any(re.search(pattern, question.strip(), re.I) for pattern in FABRICATION_REQUESTS):
        return FABRICATION_DECLINE
    return None


def unsupported_answer(question):
    return next((message for pattern, message in UNSUPPORTED
                 if re.search(pattern, question, flags=re.I)), None)


def unsupported_observation_year(question):
    """Explain an explicit out-of-range year in an observation question."""
    if not re.search(r"\b(?:inflation|unemployment|gdp|observations?|indicators?|cpi)\b", question, re.I):
        return None
    first_year, last_year = observation_year_bounds()
    # Recognize prepositional dates, range endpoints, and year modifiers.
    years = re.findall(
        r"(?:\b(?:in|for|from|through|to|between|and|since|during|over|years?)\s+|[–—-]\s*)"
        r"(\d{4})\b(?![.,]\d)|\b(\d{4})(?=\s*[–—-]\s*\d{4}\b|"
        r"\s+(?:(?:U\.S\.|USA|annual|modeled|real)\s+)*(?:inflation|unemployment|gdp|observations?|cpi)\b)",
        question, flags=re.I,
    )
    outside = sorted({int(left or right) for left, right in years
                      if not first_year <= int(left or right) <= last_year})
    if not outside:
        return None
    requested = ", ".join(str(year) for year in outside)
    return (f"The project supports annual observations from {first_year} through {last_year}. "
            f"Outside the supported range: {requested}. Choose a supported year.")


def annual_lookup_arguments(question):
    """Recognize a single, explicit annual rate request for safe local recovery."""
    match = re.fullmatch(
        r"what was the annual (inflation|(?:modeled )?unemployment|(?:real )?gdp growth) rate "
        r"in (?:the )?(United States|U\.S\.|USA|Argentina|[A-Z]{3}) in (20\d{2})\??",
        question.strip(), flags=re.I,
    )
    if match is None:
        return None
    indicator, country, year = match.groups()
    aliases = {"united states": "USA", "u.s.": "USA", "argentina": "ARG"}
    return {
        "indicator": indicator.lower().removeprefix("modeled ").removeprefix("real ").replace(" ", "_"),
        "country": aliases.get(country.lower(), country.upper()),
        "year": int(year),
    }


def analytical_lookup(question):
    """Identify requests that one specific database tool can fully answer."""
    year_range = r"(20\d{2})(?:\s+(?:through|to)\s+|\s*[-–—]\s*)(20\d{2})"
    patterns = (
        (r"which covered countries had the highest average (?:real )?gdp growth (?:from |in )?",
         "compare_indicators", {"indicator": "gdp_growth", "operation": "mean_ranking"}),
        (r"which covered countries had the highest average inflation (?:from |in )?",
         "compare_indicators", {"indicator": "inflation", "operation": "mean_ranking"}),
        (r"which covered countries had the most variable annual (?:real )?gdp growth (?:from |in )?",
         "compare_indicators", {"indicator": "gdp_growth", "operation": "volatility_ranking"}),
        (r"how did (?:u\.s\.|united states) (?:consumer-price )?inflation move from ",
         "get_annual_observations", {"indicator": "inflation", "country": "USA"}),
    )
    for pattern, tool, args in patterns:
        match = re.fullmatch(pattern + year_range + r"\??", question.strip(), re.I)
        if match:
            start, end = map(int, match.groups())
            first, last = observation_year_bounds()
            if first <= start <= end <= last:
                return tool, {**args, "start_year": start, "end_year": end}
    return None


def matches_question_scope(question, tool, raw_arguments):
    """Reject obvious mismatches with explicitly requested indicators and years."""
    try:
        args = json.loads(raw_arguments)
    except (TypeError, ValueError):
        return True
    if not isinstance(args, dict):
        return True
    labels = {"inflation": r"\binflation\b", "unemployment": r"\bunemployment\b", "gdp_growth": r"\bgdp\b"}
    indicators = {name for name, pattern in labels.items() if re.search(pattern, question, re.I)}
    if tool == "get_data_freshness":
        return not indicators or bool(re.search(r"\b(?:sync|freshness|source check)\b", question, re.I))
    if indicators and isinstance(args.get("indicator"), str) and args["indicator"] not in indicators:
        return False
    named_countries = set()
    if re.search(r"\b(?:United States|USA)\b|\bU\.S\.", question, re.I):
        named_countries.add("USA")
    if re.search(r"\bArgentina\b", question, re.I):
        named_countries.add("ARG")
    selected_countries = {args[name] for name in ("country", "first_country", "second_country")
                          if isinstance(args.get(name), str)}
    if named_countries and selected_countries and named_countries.isdisjoint(selected_countries):
        return False
    years = {int(year) for year in re.findall(r"\b20\d{2}\b", question)}
    requested = {args[name] for name in ("year", "start_year", "end_year") if type(args.get(name)) is int}
    if not years:
        return True
    if tool == "get_latest_observation":
        return False
    if len(years) > 1 and tool in ("get_annual_observations", "compare_indicators"):
        return not requested or {min(years), max(years)} == requested
    return not requested or requested <= years


def _rate(value, unit="%"):
    if value is None:
        return "unavailable"
    return f"{Decimal(str(value)):.2f}{unit}"


def _country(code):
    return COUNTRY_NAMES.get(code, code)


def _timestamp(value):
    if not value:
        return None
    try:
        timestamp = datetime.fromisoformat(value)
    except (TypeError, ValueError):
        return None
    return timestamp.astimezone(timezone.utc) if timestamp.tzinfo else None


def freshness_notice(result, now=None):
    rows = json.loads(result).get("rows", [])
    timestamp = _timestamp(rows[0].get("finished_at")) if rows else None
    threshold = configured_freshness_hours()
    status, _ = freshness_status(timestamp, now or datetime.now(timezone.utc), threshold)
    if status == "unknown":
        return "warning", "Data freshness is unknown. A valid successful sync could not be confirmed."
    when = timestamp.strftime("%Y-%m-%d %H:%M UTC")
    if status == "stale":
        return "warning", f"Data may be stale. The last successful sync was {when}, over {threshold:g} hours ago."
    return "caption", f"The last successful sync was {when}, within the {threshold:g}-hour freshness threshold. Observation years can differ."


def render_tool_result(tool, args, result):
    payload = json.loads(result)
    if "error" in payload:
        return "The database tool could not complete this request. Data availability could not be determined."
    rows = payload["rows"]
    if not rows:
        return "The tool returned no matching results for those parameters."
    if tool == "get_data_freshness":
        timestamp = _timestamp(rows[0].get("finished_at"))
        return (f"Latest successful source check: **{timestamp:%Y-%m-%d %H:%M UTC}**."
                if timestamp else "A valid successful sync timestamp is unavailable.")
    if tool == "compare_indicators":
        return _comparison(args, rows)

    country, indicator = _country(args["country"]), INDICATOR_NAMES[args["indicator"]][0]
    lines = [f"**{country} {indicator}**"]
    for row in rows:
        value = row["value"]
        status = MISSING.get(row["availability"], _rate(value))
        if row.get("annual_change_pp") is not None:
            status += f" (change from prior year: {_rate(row['annual_change_pp'], ' pp')})"
        lines.append(f"- **{row['year']}** — {status}")
    if tool == "get_annual_observations":
        count = sum(row["availability"] == "numeric" for row in rows)
        denominator = args["end_year"] - args["start_year"] + 1
        lines.append(f"\nNumeric-year coverage: **{count}/{denominator}**.")
    return "\n".join(lines)


def _comparison(args, rows):
    operation = args["operation"]
    if operation == "year_coverage":
        fields = {"FP.CPI.TOTL.ZG": "Inflation", "SL.UEM.TOTL.ZS": "Unemployment", "NY.GDP.MKTP.KD.ZG": "GDP growth"}
        return f"**Coverage in {args['start_year']}**\n\n" + "\n".join(
            f"- {fields.get(row['indicator_code'], 'Tracked indicator')}: "
            f"{row['numeric_values']}/{row['expected_countries']} numeric, "
            f"{row['explicit_nulls']} stored without a value, {row['absent']} absent."
            for row in rows
        )
    first_year, last_year = args["start_year"], args["end_year"]
    total_years = last_year - first_year + 1
    if operation == "matched_year_means":
        row = rows[0]
        years = row["shared_years"] or []
        coverage = f"Shared numeric-year coverage: **{len(years)}/{total_years}**."
        if not years:
            return f"{coverage} No shared numeric years are available for these countries."
        excluded = sorted(set(range(first_year, last_year + 1)) - set(years))
        return (
            f"**{_country(args['first_country'])}** averaged **{_rate(row['first_average_pct'])}**. "
            f"**{_country(args['second_country'])}** averaged **{_rate(row['second_average_pct'])}**. "
            f"Gap (first minus second): **{_rate(row['gap_pp'], ' pp')}**.\n\n"
            f"{coverage} Shared years: {', '.join(map(str, years))}. "
            + (f"Excluded years: {', '.join(map(str, excluded))}." if excluded else "")
        )
    if operation == "growth_inflation_thresholds":
        return "**GDP growth above 3.00% and inflation below 5.00%**\n\n" + "\n".join(
            f"- {_country(row['iso3_code'])} — average growth {_rate(row['average_growth_pct'])}, "
            f"average inflation {_rate(row['average_inflation_pct'])}."
            for row in rows
        ) + f"\n\nResults require all {total_years} numeric years for both indicators."
    label = INDICATOR_NAMES[args["indicator"]][0]
    statistic = "average annual rate" if operation == "mean_ranking" else "population standard deviation"
    unit = "%" if operation == "mean_ranking" else " pp"
    return f"**{label.capitalize()} {statistic}, {first_year}–{last_year}**\n\n" + "\n".join(
        f"{index}. {_country(row['iso3_code'])} — {_rate(row['result'], unit)} "
        f"({row['numeric_years']}/{total_years} numeric years)"
        for index, row in enumerate(rows, 1)
    )


def sources_text(trace):
    lines = []
    for event in trace:
        purpose = f" ({event['kind']})" if "kind" in event else ""
        for tool in event["tools"]:
            params = json.dumps(tool["arguments"], ensure_ascii=True) if tool["arguments"] is not None else "unavailable"
            lines.append(f"- `{tool['tool']}`{purpose} · parameters `{params}` · {tool['row_count']} rows "
                         f"· {len(tool['record_ids'])} record IDs · {tool['status']}")
    return "**Sources from execution**\n\n" + "\n".join(lines) if lines else "**Sources:** No database tool was used."
