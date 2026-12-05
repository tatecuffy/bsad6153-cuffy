"""Offline dashboard tests. All observations in this file are synthetic."""

import json
import os
import subprocess
import sys
import unittest
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from pathlib import Path
from unittest.mock import patch

import psycopg
import streamlit as st
from streamlit.testing.v1 import AppTest

from app import dashboard_data as data


NOW = datetime(2026, 11, 27, tzinfo=timezone.utc)
COUNTRIES = {"ARG": "Argentina", "USA": "United States", "JPN": "Japan"}


def row(country, year, value, status="Available"):
    return data.Observation(country, year, None if value is None else Decimal(value), status, None)


def synthetic_annual(indicator, codes, start, end):
    known = {
        (data.INFLATION, "ARG", 2018): "6", (data.INFLATION, "USA", 2018): "0",
        (data.INFLATION, "ARG", 2019): "12", (data.INFLATION, "USA", 2019): "3",
        (data.UNEMPLOYMENT, "USA", 2020): "4", (data.UNEMPLOYMENT, "USA", 2022): "5",
        (data.UNEMPLOYMENT, "USA", 2023): "6", (data.UNEMPLOYMENT, "JPN", 2020): "2",
    }
    return [
        row(code, year, known.get((indicator, code, year)),
            "Available" if (indicator, code, year) in known else
            "Reported without a value" if year == 2020 else "No observation returned")
        for code in sorted(codes) for year in range(start, end + 1)
    ]


class DashboardDataTests(unittest.TestCase):
    def test_matched_years_exclude_gaps_but_keep_zero(self):
        rows = synthetic_annual(data.INFLATION, ("ARG", "USA"), 2018, 2024)
        years, averages = data.summarize_inflation(rows, "ARG", "USA")
        self.assertEqual(years, [2018, 2019])
        self.assertEqual(averages, (Decimal("9"), Decimal("1.5"), Decimal("7.5")))
        self.assertEqual(data.summarize_inflation(rows[:1], "ARG", "USA"), ([], None))
        self.assertEqual(data.summarize_inflation(
            [row("ARG", 2018, "6"), row("USA", 2018, "0")], "ARG", "USA"
        ), ([2018], None))

    def test_unemployment_changes_only_when_consecutive_rates_exist(self):
        rows = synthetic_annual(data.UNEMPLOYMENT, ("USA",), 2020, 2024)
        self.assertEqual(data.annual_changes(rows), {
            2020: None, 2021: None, 2022: None, 2023: Decimal("1"), 2024: None,
        })

    def test_validation_and_stale_threshold(self):
        self.assertTrue(data.valid_selection(("ARG", "USA"), COUNTRIES, 2010, 2026, 2026))
        for codes, start, end in [(("ARG", "ARG"), 2010, 2026), (("ZZZ",), 2010, 2026),
                                  (("USA",), 2025, 2024), (("USA",), 2010, 2027)]:
            self.assertFalse(data.valid_selection(codes, COUNTRIES, start, end, 2026))
        self.assertEqual(data.freshness_status(None, NOW), ("unknown", None))
        self.assertEqual(data.freshness_status(NOW - timedelta(hours=24), NOW), ("current", 24))
        self.assertEqual(data.freshness_status(
            NOW - timedelta(hours=24, seconds=1), NOW
        )[0], "stale")
        self.assertEqual(data.freshness_status(NOW + timedelta(seconds=1), NOW)[0], "unknown")

    def test_configured_freshness_threshold(self):
        with patch.dict(os.environ):
            os.environ.pop("FRESHNESS_HOURS", None)
            self.assertEqual(data.configured_freshness_hours(), 24)
            for value in ("", "invalid", "0", "-1", "inf", "nan"):
                with self.subTest(value=value):
                    os.environ["FRESHNESS_HOURS"] = value
                    self.assertEqual(data.configured_freshness_hours(), 24)
            os.environ["FRESHNESS_HOURS"] = "6.5"
            self.assertEqual(data.configured_freshness_hours(), 6.5)
            os.environ["FRESHNESS_HOURS"] = "6"
            threshold = data.configured_freshness_hours()
            self.assertEqual(data.freshness_status(
                NOW - timedelta(hours=6), NOW, threshold
            ), ("current", 6))
            self.assertEqual(data.freshness_status(
                NOW - timedelta(hours=6, seconds=1), NOW, threshold
            )[0], "stale")

    @patch.dict("os.environ", {"APP_DATABASE_URL": "synthetic-test-dsn"})
    @patch.object(data.psycopg, "connect")
    def test_reader_rejects_other_roles_and_binds_annual_filters(self, connect):
        conn = connect.return_value.__enter__.return_value
        result = conn.execute.return_value
        result.fetchone.return_value = ("owner",)
        with self.assertRaises(data.DataUnavailable):
            data.load_annual(data.INFLATION, ("ARG", "USA"), 2018, 2024)
        self.assertTrue(conn.read_only)
        self.assertEqual(conn.execute.call_count, 2)
        conn.execute.reset_mock()
        result.fetchone.return_value = ("app_reader",)
        result.fetchall.return_value = [("ARG", 2018, Decimal("0"), "Available", None)]
        self.assertEqual(data.load_annual(data.INFLATION, ("ARG", "USA"), 2018, 2024)[0].value, 0)
        conn.execute.assert_called_with(data.ANNUAL_SQL, (2018, 2024, data.INFLATION, ["ARG", "USA"]))


class StreamlitStartupTests(unittest.TestCase):
    def test_script_imports_when_only_app_directory_is_on_path(self):
        entry = Path(__file__).resolve().parents[1] / "app" / "streamlit_app.py"
        probe = """
import runpy
import sys
from pathlib import Path
from unittest.mock import patch

entry = Path(sys.argv[1])
assert str(entry.parents[1]) not in sys.path
sys.path.insert(0, str(entry.parent))

class ImportsComplete(Exception):
    pass

try:
    with patch("dotenv.load_dotenv", side_effect=ImportsComplete):
        runpy.run_path(str(entry), run_name="__main__")
except ImportsComplete:
    assert "app.chatbot" in sys.modules
    assert "app.dashboard_data" in sys.modules
    assert "chatbot" not in sys.modules
    assert "dashboard_data" not in sys.modules
else:
    raise AssertionError("Startup did not reach environment initialization")
"""
        result = subprocess.run(
            [sys.executable, "-I", "-B", "-c", probe, str(entry)],
            capture_output=True, text=True, timeout=30,
        )
        self.assertEqual(result.returncode, 0, result.stderr)


class StreamlitDashboardTests(unittest.TestCase):
    def setUp(self):
        st.cache_data.clear()
        self.addCleanup(st.cache_data.clear)
        self.enterContext(patch("dotenv.load_dotenv"))
        self.enterContext(patch.object(data, "load_countries", lambda: COUNTRIES))
        self.enterContext(patch.object(data, "load_last_success", lambda: NOW - timedelta(days=30)))
        self.calls = []

        def annual(indicator, codes, start, end):
            self.calls.append((indicator, codes, start, end))
            return synthetic_annual(indicator, codes, start, end)

        self.enterContext(patch.object(data, "load_annual", annual))
        self.app = AppTest.from_file("../app/streamlit_app.py")

    def test_views_render_warn_about_coverage_and_reuse_cached_filters(self):
        app = self.app.run()
        self.assertFalse(app.exception)
        self.assertEqual(len(app.dataframe), 2)
        charts = app.get("vega_lite_chart")
        self.assertEqual(len(charts), 2)
        spec = json.loads(charts[0].proto.spec)
        self.assertEqual(spec["layer"][0]["mark"]["invalid"], "break-paths-filter-domains")
        self.assertTrue(any("Incomplete coverage" in message.value for message in app.warning))
        self.assertTrue(any("Data may be stale" in message.value for message in app.warning))
        self.assertIn("0.00%", app.dataframe[0].value["Inflation"].tolist())
        self.assertIn("Reported without a value", app.dataframe[0].value["Status"].tolist())
        self.assertIn("No observation returned", app.dataframe[0].value["Status"].tolist())
        self.assertEqual(len(self.calls), 2)
        app.run()
        self.assertEqual(len(self.calls), 2)
        app.selectbox[2].select("JPN").run()
        self.assertFalse(app.exception)
        self.assertEqual(self.calls[-1], (data.UNEMPLOYMENT, ("JPN",), 2020, 2025))
        self.assertEqual(len(self.calls), 3)
        app.slider(key="inflation_years").set_value((2018, 2018)).run()
        self.assertFalse(app.exception)
        self.assertFalse(any(metric.label.endswith("average") for metric in app.metric))
        self.assertEqual(self.calls[-1], (data.INFLATION, ("ARG", "USA"), 2018, 2018))
        self.assertEqual(len(self.calls), 4)

    def test_dashboard_without_unused_secrets_uses_configured_freshness_warning(self):
        checked_at = datetime.now(timezone.utc) - timedelta(hours=7)
        with patch.dict(os.environ, {"FRESHNESS_HOURS": "6"}):
            os.environ.pop("ANTHROPIC_API_KEY", None)
            os.environ.pop("APP_PASSWORD", None)
            with patch.object(data, "load_last_success", lambda: checked_at):
                app = self.app.run()
                self.assertFalse(app.exception)
                self.assertEqual(len(app.dataframe), 2)
                self.assertTrue(any("over 6 hours" in message.value for message in app.warning))
                os.environ["FRESHNESS_HOURS"] = "invalid"
                app.run()
                self.assertFalse(any("Data may be stale" in message.value for message in app.warning))
                self.assertTrue(any("Last successful source check" in message.value for message in app.info))

    def test_inflation_second_country_excludes_first_and_preserves_valid_selection(self):
        app = self.app.run()
        key = "inflation_second_country"
        self.assertEqual(app.selectbox[0].value, "ARG")
        self.assertEqual(app.selectbox(key=key).value, "USA")
        self.assertNotIn("Argentina (ARG)", app.selectbox(key=key).options)

        app.selectbox[0].select("JPN").run()
        self.assertEqual(app.selectbox(key=key).value, "USA")
        self.assertNotIn("Japan (JPN)", app.selectbox(key=key).options)

        app.selectbox[0].select("USA").run()
        self.assertFalse(app.exception)
        self.assertEqual(app.selectbox(key=key).value, "ARG")
        self.assertNotIn("United States (USA)", app.selectbox(key=key).options)
        self.assertFalse(any("different country" in message.value for message in app.warning))
        self.assertEqual(self.calls[-1], (data.INFLATION, ("USA", "ARG"), 2018, 2024))

    def test_single_country_inflation_shows_latest_consecutive_change_and_missing_years(self):
        app = self.app.run()
        app.radio(key="inflation_mode").set_value("Single-country analysis").run()
        self.assertFalse(app.exception)
        self.assertEqual(len(app.selectbox), 2)  # One inflation and one unemployment selector.
        self.assertEqual(self.calls[-1], (data.INFLATION, ("USA",), 2018, 2024))
        metrics = {metric.label: metric.value for metric in app.metric[:3]}
        self.assertEqual(metrics["Latest inflation rate · 2019"], "3.00%")
        self.assertEqual(metrics["Year-over-year change · 2019"], "+3.00 pp")
        self.assertEqual(metrics["Numeric years"], "2 / 7")
        self.assertTrue(any("2 of 7" in warning.value for warning in app.warning))
        self.assertEqual(len(app.get("vega_lite_chart")), 2)
        table = app.dataframe[0].value.set_index("Year")
        self.assertEqual(table.loc[2018, "Inflation"], "0.00%")
        self.assertEqual(table.loc[2020, "Status"], "Reported without a value")
        self.assertEqual(table.loc[2021, "Status"], "No observation returned")
        self.assertTrue(table["Annual change"].isna().loc[2020])

        app.radio(key="inflation_mode").set_value("Two-country comparison").run()
        self.assertFalse(app.exception)
        self.assertEqual(app.selectbox[0].value, "ARG")
        self.assertEqual(app.selectbox[1].value, "USA")
        self.assertTrue(any(metric.label == "Gap · first minus second" for metric in app.metric))

    def test_single_country_inflation_handles_unavailable_changes_and_empty_ranges(self):
        app = self.app.run()
        app.radio(key="inflation_mode").set_value("Single-country analysis").run()
        slider = "single_inflation_years"
        app.slider(key=slider).set_value((2019, 2020)).run()
        metrics = {metric.label: metric.value for metric in app.metric[:3]}
        self.assertEqual(metrics["Latest inflation rate · 2019"], "3.00%")
        self.assertEqual(metrics["Year-over-year change · 2019"], "Unavailable")

        app.slider(key=slider).set_value((2020, 2021)).run()
        self.assertFalse(app.exception)
        metrics = {metric.label: metric.value for metric in app.metric[:3]}
        self.assertEqual(metrics["Latest inflation rate"], "Unavailable")
        self.assertEqual(metrics["Numeric years"], "0 / 2")
        self.assertTrue(any("No numeric inflation rates" in message.value for message in app.info))
        self.assertEqual(len(app.get("vega_lite_chart")), 1)  # Unemployment only.
        self.assertEqual(len(app.dataframe[0].value), 2)

    def test_database_errors_are_friendly(self):
        def unavailable():
            raise psycopg.OperationalError("sensitive test detail")

        with patch.object(data, "load_countries", unavailable), patch.object(data, "load_last_success", unavailable):
            app = self.app.run()
        self.assertFalse(app.exception)
        self.assertTrue(any("Country data" in message.value for message in app.error))
        self.assertTrue(any("couldn’t confirm" in message.value for message in app.warning))
        self.assertNotIn("sensitive test detail", str(app))

    def test_view_error_does_not_hide_other_view_or_get_cached(self):
        attempts = []

        def intermittent(indicator, codes, start, end):
            if indicator == data.INFLATION:
                attempts.append(indicator)
                if len(attempts) == 1:
                    raise psycopg.OperationalError("sensitive test detail")
            return synthetic_annual(indicator, codes, start, end)

        with patch.object(data, "load_annual", intermittent), patch.object(data, "load_last_success", lambda: None):
            app = self.app.run()
            self.assertTrue(any("No successful source check" in message.value for message in app.warning))
            self.assertTrue(any("This view couldn’t load" in message.value for message in app.error))
            self.assertEqual(len(app.dataframe), 1)
            app.run()
        self.assertFalse(app.error)
        self.assertFalse(app.exception)
        self.assertEqual(len(app.dataframe), 2)
        self.assertEqual(len(attempts), 2)
