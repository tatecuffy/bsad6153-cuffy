"""Offline checks for Milestone 5 evidence collection, without grading."""

import csv
import json
import tempfile
import unittest
from datetime import datetime, timezone
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from evals import run_evals as runner


def turn(answer=None, trace=(), error=None):
    return {"answer": answer, "trace": list(trace), "elapsed_ms": 125,
            "error": error, "notice": "Freshness checked.", "cost_usd": 0}


class EvalRunnerTests(unittest.TestCase):
    @patch.object(runner, "reader")
    def test_reference_executes_exact_sql_and_skips_declines(self, reader):
        conn = reader.return_value.__enter__.return_value
        now = datetime(2026, 12, 4, tzinfo=timezone.utc)
        conn.execute.return_value.fetchone.return_value = (now,)
        conn.execute.return_value.description = [SimpleNamespace(name="rate")]
        conn.execute.return_value.fetchall.return_value = [(0,)]
        self.assertEqual(runner.read_reference({"reference_sql": ""}), ("not_applicable", "", None))
        reader.assert_not_called()
        sql = "SELECT 0 AS rate"
        self.assertEqual(runner.read_reference({"reference_sql": sql}),
                         ("ok", now.isoformat(), {"columns": ["rate"], "rows": [(0,)]}))
        conn.execute.assert_called_with(sql, prepare=True)

    @patch.object(runner, "request_budget")
    @patch.object(runner, "run_chat_turn")
    @patch.object(runner, "sleep")
    def test_retry_records_attempts_and_honors_provider_delay(self, sleep, chat, budget):
        budget.return_value.reserve.return_value = True
        limited = {"model": "test", "tools": [], "prompt_tokens": None, "completion_tokens": None,
                   "provider_error": {"http_status": 429}, "retry_after_seconds": 75}
        fallback = {"kind": "local lookup after provider error", "tools": [
            {"tool": "get_year_availability", "arguments": {"year": 2024}, "row_count": 1,
             "record_ids": ["7"], "status": "ok"},
        ]}
        chat.side_effect = [turn(trace=[limited], error="rate limited"), turn("2.95%", [fallback])]
        attempts, stopped = runner.collect_attempts("test", "test", "A question")
        self.assertFalse(stopped)
        sleep.assert_called_once_with(75)
        self.assertEqual(budget.return_value.reserve.call_count, 2)
        row = runner.result_row({}, "test", "", ("ok", "", None), attempts)
        self.assertEqual(row["chatbot_answer"], "2.95%")
        self.assertEqual(row["input_tokens"], "")
        self.assertFalse(row["token_counts_complete"])
        self.assertTrue(row["final_fallback_used"])
        self.assertEqual(json.loads(row["provider_failures"])[0]["http_status"], 429)
        self.assertEqual(json.loads(row["tool_calls"])[0]["record_ids"], ["7"])
        self.assertEqual(row["all_attempt_response_time_ms"], 250)

    @patch.object(runner, "request_budget")
    @patch.object(runner, "run_chat_turn")
    @patch.object(runner, "sleep")
    def test_retry_count_is_bounded_and_excessive_cooldown_stops(self, sleep, chat, budget):
        budget.return_value.reserve.return_value = True
        failure = {"tools": [], "provider_error": {"http_status": 429}}
        chat.return_value = turn(trace=[failure], error="rate limited")
        attempts, stopped = runner.collect_attempts("test", "test", "A question")
        self.assertFalse(stopped)
        self.assertEqual(len(attempts), 3)
        self.assertEqual(chat.call_count, 3)
        chat.reset_mock()
        sleep.reset_mock()
        failure["retry_after_seconds"] = 121
        attempts, stopped = runner.collect_attempts("test", "test", "A question")
        self.assertTrue(stopped)
        self.assertEqual(len(attempts), 1)
        sleep.assert_not_called()

    @patch.object(runner, "read_reference", return_value=("ok", "", {"rows": [[0]]}))
    @patch.object(runner, "collect_attempts", return_value=([turn("Exact\nanswer")], False))
    @patch.object(runner, "sleep")
    def test_full_csv_records_all_existing_questions_without_grades(self, sleep, collect, reference):
        questions = runner.load_questions()
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "results" / "m5.csv"
            self.assertTrue(runner.run(questions, "test", "test", path))
            with path.open(encoding="utf-8", newline="") as file:
                results = list(csv.DictReader(file))
            with self.assertRaises(FileExistsError):
                runner.run(questions, "test", "test", path)
        self.assertEqual(len(results), 15)
        self.assertEqual([row["question"] for row in results], [question["question"] for question in questions])
        self.assertEqual(collect.call_count, 15)
        self.assertEqual(sleep.call_count, 14)
        self.assertTrue(all(row["grade"] == row["grading_reason"] == "" for row in results))
        self.assertTrue(all(row["cost_usd"] == "0.00" and row["chatbot_answer"] == "Exact\nanswer" for row in results))
