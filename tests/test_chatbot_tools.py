"""Offline checks for database dispatch and bounded Groq orchestration."""

import json
import unittest
from decimal import Decimal
from types import SimpleNamespace
from unittest.mock import Mock, patch

from openai import BadRequestError

from app import chatbot, chatbot_tools as tools


class ToolTests(unittest.TestCase):
    @patch.object(tools, "_select")
    def test_rejects_unknown_tool_and_invalid_inputs(self, select):
        for name, args in [
            ("raw_sql", {"sql": "SELECT 1"}),
            ("get_latest_observation", {"country": "USA' --", "indicator": "inflation"}),
            ("get_year_availability", {"country": "USA", "indicator": "inflation", "year": True}),
            ("get_annual_observations", {"country": "USA", "indicator": "bad", "start_year": 2024, "end_year": 2020}),
            ("compare_indicators", {"operation": "matched_year_means", "start_year": 2020, "end_year": 2024,
                                    "first_country": "USA", "second_country": "USA", "indicator": "inflation"}),
            ("get_data_freshness", {"unexpected": "argument"}),
        ]:
            with self.subTest(tool=name, arguments=args):
                result, trace = tools.dispatch(name, json.dumps(args))
                self.assertIn("error", json.loads(result))
                self.assertEqual(trace["status"], "error")
        select.assert_not_called()

    @patch.object(tools, "reader")
    def test_reader_parameters_cap_statuses_and_ids(self, reader):
        cursor = reader.return_value.__enter__.return_value.cursor.return_value.__enter__.return_value
        cursor.execute.return_value.fetchmany.return_value = [
            {"observation_id": 1, "value": Decimal("0"), "availability": "numeric"},
            {"observation_id": 2, "value": None, "availability": "reported_null"},
            {"observation_id": None, "value": None, "availability": "absent"},
        ]
        result, trace = tools.dispatch("get_annual_observations", json.dumps({
            "country": "USA", "indicator": "inflation", "start_year": 2022, "end_year": 2024,
        }))
        rows = json.loads(result)["rows"]
        self.assertEqual([row["value"] for row in rows], ["0", None, None])
        self.assertEqual([row["availability"] for row in rows], ["numeric", "reported_null", "absent"])
        self.assertEqual(trace["record_ids"], ["1", "2"])
        self.assertEqual(trace["row_count"], 3)
        cursor.execute.assert_called_once_with(tools.ANNUAL_SQL, (2022, 2024, tools.INDICATORS["inflation"], "USA", 50))
        cursor.execute.return_value.fetchmany.assert_called_once_with(50)

    @patch.object(tools, "_select", return_value=[{"record_ids": [1, 2, 1]}])
    def test_comparison_modes_and_sync_source(self, select):
        for operation, extra, sql in [
            ("mean_ranking", {"indicator": "inflation", "end_year": 2024}, tools.RANK_SQL),
            ("volatility_ranking", {"indicator": "gdp_growth", "end_year": 2024}, tools.RANK_SQL),
            ("growth_inflation_thresholds", {"end_year": 2024}, tools.THRESHOLDS_SQL),
            ("matched_year_means", {"first_country": "ARG", "second_country": "USA",
                                    "indicator": "inflation", "end_year": 2024}, tools.MATCHED_SQL),
            ("year_coverage", {}, tools.COVERAGE_SQL),
        ]:
            with self.subTest(operation=operation):
                _, trace = tools.dispatch("compare_indicators", json.dumps({
                    "operation": operation, "start_year": 2020, **extra,
                }))
                self.assertEqual(select.call_args.args[0], sql)
                self.assertEqual(trace["record_ids"], ["1", "2"])
        tools.get_data_freshness()
        select.assert_called_with(tools.FRESHNESS_SQL, ("success",))
        self.assertIn("public.sync_runs", tools.FRESHNESS_SQL)


class ToolLoopTests(unittest.TestCase):
    def reply(self, text=None, calls=None):
        return SimpleNamespace(
            choices=[SimpleNamespace(finish_reason="tool_calls" if calls else "stop",
                                     message=SimpleNamespace(content=text, tool_calls=calls))],
            usage=SimpleNamespace(prompt_tokens=10, completion_tokens=5),
        )

    @patch.object(chatbot, "request_budget")
    @patch.object(tools, "_select", return_value=[{
        "run_id": "synthetic-run", "finished_at": "2026-12-04T10:00:00+00:00",
    }])
    @patch("openai.OpenAI")
    def test_exchange_records_ids_tokens_and_timing(self, sdk, select, budget):
        call = SimpleNamespace(id="call_1", function=SimpleNamespace(name="get_data_freshness", arguments="{}"))
        create = sdk.return_value.__enter__.return_value.chat.completions.create
        create.side_effect = [self.reply(calls=[call]), self.reply(text="Demo answer")]
        trace = []
        answer, error = chatbot.request_answer("fake", "demo", "When?", trace)
        self.assertIsNone(error)
        self.assertIn("2026-12-04 10:00 UTC", answer)
        self.assertNotIn("Demo answer", answer)
        budget.return_value.reserve.assert_called_once()
        self.assertEqual(create.call_args.kwargs["messages"][-1]["tool_call_id"], "call_1")
        self.assertEqual(trace[0]["tools"][0]["record_ids"], ["synthetic-run"])
        self.assertEqual(trace[0]["tools"][0]["row_count"], 1)
        self.assertEqual(trace[1]["completion_tokens"], 5)
        self.assertGreaterEqual(trace[0]["elapsed_ms"], 0)

    @patch.object(chatbot, "request_budget")
    @patch.object(tools, "_select", return_value=[])
    @patch("openai.OpenAI")
    def test_loop_stops_at_three_calls(self, sdk, select, budget):
        call = SimpleNamespace(id="call_1", function=SimpleNamespace(name="get_data_freshness", arguments="{}"))
        create = sdk.return_value.__enter__.return_value.chat.completions.create
        create.side_effect = [self.reply(calls=[call]) for _ in range(3)]
        answer, error = chatbot.request_answer("fake", "demo", "When?")
        self.assertIsNone(answer)
        self.assertIn("tool limit", error)
        self.assertEqual(create.call_count, 3)
        self.assertEqual(create.call_args.kwargs["tool_choice"], "none")
        self.assertEqual(select.call_count, 2)
        self.assertEqual(budget.return_value.reserve.call_count, 2)

    @patch.object(tools, "_select", return_value=[
        {"year": 2024, "value": "2.94952520485207", "availability": "numeric", "observation_id": 290}
    ])
    @patch("openai.OpenAI")
    def test_first_provider_failure_falls_back_to_fixed_lookup_and_safe_trace(self, sdk, select):
        create = sdk.return_value.__enter__.return_value.chat.completions.create
        create.side_effect = BadRequestError(
            "raw message should stay private",
            response=Mock(status_code=400),
            body={"code": "tool_use_failed", "failed_generation": "private payload"},
        )
        trace = []
        answer, error = chatbot.request_answer(
            "fake", "demo", "What was the annual inflation rate in the United States in 2024?", trace
        )
        self.assertIsNone(error)
        self.assertIn("2.95%", answer)
        self.assertEqual(trace[0]["provider_error"], {
            "type": "BadRequestError", "http_status": 400, "code": "tool_use_failed",
        })
        self.assertIsNone(trace[0]["completion_tokens"])
        self.assertNotIn("private", json.dumps(trace))
        self.assertEqual(trace[1]["tools"][0]["record_ids"], ["290"])
        self.assertEqual(trace[1]["tools"][0]["arguments"], {
            "country": "USA", "indicator": "inflation", "year": 2024,
        })
        select.assert_called_once()
        create.assert_called_once()

    @patch.object(chatbot, "request_budget")
    @patch.object(tools, "_select", return_value=[
        {"year": 2024, "value": "2.94952520485207", "availability": "numeric", "observation_id": 290}
    ])
    @patch("openai.OpenAI")
    def test_explicit_lookup_requires_single_named_tool_and_matching_arguments(self, sdk, select, budget):
        create = sdk.return_value.__enter__.return_value.chat.completions.create
        create.side_effect = [
            self.reply(calls=[SimpleNamespace(id=f"call_{year}", function=SimpleNamespace(
                name="get_year_availability",
                arguments=json.dumps({"country": "USA", "indicator": "inflation", "year": year}),
            ))]) for year in (2025, 2024)
        ]
        trace = []
        answer, error = chatbot.request_answer(
            "fake", "demo", "What was the annual inflation rate in the United States in 2024?", trace
        )
        self.assertIsNone(error)
        self.assertIn("2.95%", answer)
        self.assertEqual(create.call_count, 2)
        self.assertEqual(create.call_args.kwargs["tool_choice"], {
            "type": "function", "function": {"name": "get_year_availability"},
        })
        self.assertIs(create.call_args.kwargs["parallel_tool_calls"], False)
        select.assert_called_once_with(tools.ANNUAL_SQL, (2024, 2024, tools.INDICATORS["inflation"], "USA", 50))
        self.assertEqual(trace[0]["tools"], [])
        self.assertEqual(trace[1]["tools"][0]["record_ids"], ["290"])
