"""Offline checks for deterministic answers and freshness notices."""

import json
import unittest
from datetime import datetime, timezone
from unittest.mock import patch

from app import chatbot
from app import chatbot_answers as answers
from app import chatbot_tools as tools


class GroundedAnswerTests(unittest.TestCase):
    @patch.object(tools, "_select", return_value=[])
    @patch("openai.OpenAI")
    def test_unsupported_observation_year_runs_only_automatic_freshness(self, sdk, select):
        turn = chatbot.run_chat_turn("fake", "demo", "What was the U.S. inflation rate in 2005?")
        self.assertIsNone(turn["error"])
        self.assertIn("Outside the supported range: 2005", turn["answer"])
        first_year, last_year = tools.observation_year_bounds()
        self.assertIn(f"{first_year} through {last_year}", turn["answer"])
        sdk.assert_not_called()
        select.assert_called_once_with(tools.FRESHNESS_SQL, ("success",))
        self.assertEqual([tool["tool"] for event in turn["trace"] for tool in event["tools"]],
                         ["get_data_freshness"])

    def test_observation_year_boundaries_and_explicit_ranges(self):
        with patch.object(answers, "observation_year_bounds", return_value=(2010, 2026)):
            for question in ("What was the U.S. inflation rate in 2010?",
                             "Show inflation from 2010 through 2026.",
                             "What GDP growth was reported in 2024?"):
                self.assertIsNone(answers.unsupported_observation_year(question), question)
            for question, year in [
                ("Compare inflation for 2005–2024.", "2005"),
                ("1999–2024: compare annual inflation.", "1999"),
                ("What was inflation in 2027?", "2027"),
            ]:
                self.assertIn(year, answers.unsupported_observation_year(question))

    def test_missing_zero_and_actual_coverage(self):
        result = json.dumps({"rows": [
            {"year": 2023, "value": "0", "availability": "numeric"},
            {"year": 2024, "value": None, "availability": "reported_null"},
            {"year": 2025, "value": None, "availability": "absent"},
        ]})
        text = answers.render_tool_result("get_annual_observations", {
            "country": "USA", "indicator": "inflation", "start_year": 2023, "end_year": 2025,
        }, result)
        self.assertIn("2023** — 0.00%", text)
        self.assertIn("2024** — Reported without a numeric value. A database row exists", text)
        self.assertIn("2025** — No observation row", text)
        self.assertIn("1/3", text)

    def test_comparison_precision_and_shared_coverage(self):
        text = answers.render_tool_result("compare_indicators", {
            "operation": "matched_year_means", "start_year": 2018, "end_year": 2020,
            "first_country": "ARG", "second_country": "USA",
        }, json.dumps({"rows": [{"shared_years": [2018, 2019], "first_average_pct": "86.29",
                                "second_average_pct": "3.61", "gap_pp": "82.69"}]}))
        self.assertIn("86.29%", text)
        self.assertIn("3.61%", text)
        self.assertIn("82.69 pp", text)
        self.assertIn("2/3", text)
        self.assertIn("Excluded years: 2020", text)

    def test_tool_failure_and_no_matching_rows_are_distinct(self):
        failed = answers.render_tool_result("get_latest_observation", None, '{"error":"example"}')
        empty = answers.render_tool_result("get_latest_observation", {}, '{"rows":[]}')
        self.assertIn("could not be determined", failed)
        self.assertIn("no matching results", empty)

    def test_freshness_distinguishes_fresh_stale_and_unknown(self):
        now = datetime(2026, 12, 4, 18, tzinfo=timezone.utc)
        with patch.dict("os.environ", {"FRESHNESS_HOURS": "6"}):
            for finish, level, words in [
                ("2026-12-04T12:00:00+00:00", "caption", "within the 6-hour"),
                ("2026-12-04T11:59:59+00:00", "warning", "may be stale"),
                ("2026-12-05T00:00:00+00:00", "warning", "unknown"),
            ]:
                self.assertEqual(answers.freshness_notice(json.dumps({"rows": [{"finished_at": finish}]}), now)[0], level)
                self.assertIn(words, answers.freshness_notice(json.dumps({"rows": [{"finished_at": finish}]}), now)[1])
            self.assertIn("unknown", answers.freshness_notice('{"error":"failed"}', now)[1])

    def test_sources_only_use_actual_trace_fields(self):
        trace = [{"tools": [{"tool": "get_year_availability", "arguments": {"year": 2025},
                             "row_count": 1, "record_ids": ["12"], "status": "ok"}]}]
        text = answers.sources_text(trace)
        self.assertIn('`get_year_availability`', text)
        self.assertIn('{"year": 2025}', text)
        self.assertIn("1 rows", text)
        self.assertIn("1 record IDs", text)
        self.assertIn("No database tool", answers.sources_text([]))

    def test_rejects_obviously_unrelated_tool_arguments(self):
        question = "What was U.S. inflation in 2024?"
        for tool, args in [
            ("get_data_freshness", {}),
            ("get_latest_observation", {"indicator": "inflation"}),
            ("get_year_availability", {"year": 2025, "indicator": "inflation"}),
            ("get_year_availability", {"year": 2024, "indicator": "unemployment"}),
            ("get_year_availability", {"year": 2024, "indicator": "inflation", "country": "CAN"}),
        ]:
            self.assertFalse(answers.matches_question_scope(question, tool, json.dumps(args)))
        self.assertTrue(answers.matches_question_scope(question, "get_year_availability",
                                                       '{"year":2024,"indicator":"inflation"}'))

    @patch("openai.OpenAI")
    def test_explicitly_unsupported_request_declines_without_api_call(self, sdk):
        answer, error = chatbot.request_answer("fake", "demo", "How much will my supplier bill rise next quarter?")
        self.assertIsNone(error)
        self.assertIn("supplier quotes", answer)
        sdk.assert_not_called()
