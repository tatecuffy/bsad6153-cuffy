"""Offline coverage for the budget review workflow and its safeguards."""

import asyncio
import json
import os
import unittest
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from types import SimpleNamespace
from unittest.mock import Mock, patch
from uuid import UUID

import psycopg
from streamlit.testing.v1 import AppTest

from app import budget_agent as agent
from app import budget_agent_ui
from app.chatbot_tools import FRESHNESS_SQL, LATEST_SQL


SYNC_ID = UUID(int=7)


def draft_response(*choices, finish="stop"):
    return SimpleNamespace(
        usage=SimpleNamespace(prompt_tokens=500, completion_tokens=25),
        choices=[SimpleNamespace(message=SimpleNamespace(content=json.dumps({"topics": choices})),
                                 finish_reason=finish)],
    )


class WorkflowTests(unittest.TestCase):
    def setUp(self):
        self.now = datetime.now(timezone.utc)
        self.window = {"run_id": SYNC_ID, "started_at": self.now - timedelta(minutes=1),
                       "finished_at": self.now, "updated_count": 0}
        self.zero = {"observation_id": 10, "year": 2024, "value": Decimal("0"),
                     "indicator_code": agent.INDICATORS["inflation"], "iso3_code": "USA"}
        self.missing = {**self.zero, "observation_id": 11, "year": 2025, "value": None}
        self.updated = []
        self.validated = [self.zero, self.missing]
        self.writes = []
        self.writer = Mock()
        self.reader = Mock()
        self.enterContext(patch.dict(os.environ, GROQ_API_KEY="offline-key", GROQ_MODEL=agent.DEFAULT_MODEL))
        self.enterContext(patch.object(agent.BudgetRun, "connection", autospec=True,
                                       side_effect=lambda _, stack, writer=False: self.writer if writer else self.reader))
        self.enterContext(patch.object(agent.BudgetRun, "execute", autospec=True, side_effect=self.execute))
        self.provider = self.enterContext(patch.object(agent, "_groq"))
        self.provider.return_value = draft_response({"topic": "supplier_costs", "record_id": 10})
        self.shared = self.enterContext(patch.object(agent, "request_budget"))
        self.shared.return_value.reserve.return_value = True

    def execute(self, run, conn, sql, args=(), **kwargs):
        if "INSERT INTO public.agent_runs" in sql:
            return [{"run_id": 1}]
        if "UPDATE public.agent_runs" in sql:
            self.writes.append(("run", args[1]))
            return []
        if "INSERT INTO public.agent_proposals" in sql:
            self.writes.append(("proposal", args))
            return [{"proposal_id": 2}]
        if sql == FRESHNESS_SQL:
            return [self.window] if self.window else []
        if sql == agent.WINDOW:
            return [self.window] if self.window else []
        if sql == LATEST_SQL:
            return [{k: self.zero[k] for k in ("observation_id", "year", "value")}] if args[1] == self.zero["indicator_code"] else []
        if sql == agent.LATEST_STORED:
            return [self.missing]
        if sql == agent.UPDATES:
            return self.updated
        if "AS has_updates" in sql:
            return [{"has_updates": False}]
        if "o.observation_id = ANY" in sql:
            return self.validated
        self.fail(f"Unexpected SQL: {sql}")

    def run_current(self):
        return agent.run_budget_review("USA", agent.CURRENT)

    def assert_no_proposal(self, result, status):
        self.assertEqual(result["status"], status)
        self.assertIsNone(result["proposal_id"])
        self.assertFalse(any(kind == "proposal" for kind, _ in self.writes))
        self.assertEqual(self.writes[-1], ("run", status))

    def test_current_workflow_keeps_zero_and_missing_distinct_and_saves_citations(self):
        result = self.run_current()
        self.assertEqual(result["proposal_id"], 2)
        self.assertEqual(len(result["trace"]), 6)
        self.assertTrue(all(step["status"] == "ok" for step in result["trace"]))
        self.provider.assert_awaited_once()
        _, content, evidence = self.writes[-2][1]
        self.assertIn("2024: 0.00%", content)
        self.assertIn("2025: reported without a value", content)
        self.assertIn("Unemployment: no observation returned", content)
        self.assertIn("No verified observation updates", content)
        self.assertEqual(evidence.obj["record_ids"], [10, 11])
        self.assertIn("get_data_freshness", [event["tool"] for event in evidence.obj["tool_calls"]])

    def test_no_update_stops_before_model(self):
        result = agent.run_budget_review("USA", agent.CHANGES, SYNC_ID)
        self.assert_no_proposal(result, "stopped")
        self.assertIn("No verified observation updates", result["reason"])
        self.provider.assert_not_called()

    def test_update_does_not_claim_numeric_revision(self):
        self.updated = [self.zero]
        self.validated = self.updated
        result = agent.run_budget_review("USA", agent.CHANGES, SYNC_ID)
        self.assertEqual(result["status"], "completed")
        self.assertIn("do not establish a numeric revision", self.writes[-2][1][1])

    def test_stale_and_unknown_stop_before_model(self):
        for window in ({**self.window, "finished_at": self.now - timedelta(days=7)}, None):
            with self.subTest(window=window):
                self.window = window
                self.assert_no_proposal(self.run_current(), "stopped")
        self.provider.assert_not_called()

    def test_fabricated_unrelated_and_missing_citations_are_rejected(self):
        for topic, record_id in (("supplier_costs", 999), ("staffing", 10), ("supplier_costs", 11)):
            with self.subTest(topic=topic, record_id=record_id):
                self.provider.return_value = draft_response({"topic": topic, "record_id": record_id})
                result = self.run_current()
                self.assert_no_proposal(result, "failed")
                self.assertEqual(result["trace"][-1]["status"], "rejected")

    def test_changed_evidence_is_rejected(self):
        self.validated = [{**self.zero, "value": 1}, self.missing]
        self.assert_no_proposal(self.run_current(), "failed")

    def test_truncated_draft_and_timeout_do_not_save(self):
        self.provider.return_value = draft_response(finish="length")
        self.assert_no_proposal(self.run_current(), "failed")
        self.provider.side_effect = TimeoutError()
        self.assert_no_proposal(self.run_current(), "failed")
        self.assertEqual(self.provider.await_count, 2)

    def test_request_budget_denial_skips_provider(self):
        self.shared.return_value.reserve.return_value = False
        self.assert_no_proposal(self.run_current(), "stopped")
        self.provider.assert_not_called()

    def test_deadline_and_step_cap_block_additional_work(self):
        run = agent.BudgetRun("USA", agent.CURRENT, None, Mock())
        run.trace = [{}] * agent.MAX_STEPS
        action = Mock()
        with self.assertRaisesRegex(agent.StopRun, "step limit"):
            run.step("extra", action)
        run.trace = []
        run.deadline = 0
        with self.assertRaisesRegex(agent.StopRun, "time limit"):
            run.step("too late", action)
        action.assert_not_called()

    def test_input_cap_and_completion_cap_enforced(self):
        with patch.object(agent, "MAX_INPUT_TOKENS", 1):
            self.assert_no_proposal(self.run_current(), "stopped")
            self.provider.assert_not_called()
        self.provider.return_value.usage.completion_tokens = 513
        self.assert_no_proposal(self.run_current(), "failed")

    def test_save_failure_rolls_back_before_failed_trace_is_persisted(self):
        save = Mock(side_effect=psycopg.OperationalError())
        with patch.object(agent.BudgetRun, "save_proposal", save):
            self.assert_no_proposal(self.run_current(), "failed")
        self.writer.rollback.assert_called_once()

    def test_session_budget(self):
        state = {}
        self.assertIsNone(agent.start_session_run(state, 0))
        self.assertIn("already", agent.start_session_run(state, 1))
        state["agent_active"] = False
        self.assertIn("30 seconds", agent.start_session_run(state, 29))
        for now in (30, 60, 90, 120):
            self.assertIsNone(agent.start_session_run(state, now))
            state["agent_active"] = False
        self.assertIn("five-run", agent.start_session_run(state, 150))


class BoundaryTests(unittest.TestCase):
    def test_live_usa_fixture_preserves_integer_ids_and_strict_evidence_checks(self):
        observations = [
            (290, "inflation", 2024, "2.94952520485207"),
            (289, "inflation", 2025, None),
            (609, "unemployment", 2025, "4.198"),
            (929, "gdp_growth", 2025, "2.16138195623856"),
        ]
        rows = [
            {"observation_id": obs_id, "indicator_code": agent.INDICATORS[indicator],
             "year": year, "value": Decimal(value) if value is not None else None}
            for obs_id, indicator, year, value in observations
        ]
        messages, _ = agent._draft_request(rows)
        facts = json.loads(messages[1]["content"])["observations"]
        self.assertIn("JSON integer without quotes", messages[0]["content"])
        self.assertEqual([fact["observation_id"] for fact in facts], [290, 609, 929])
        self.assertTrue(all(type(fact["observation_id"]) is int for fact in facts))

        run = agent.BudgetRun("USA", agent.CURRENT, None, Mock())
        run.lookup = Mock(return_value=rows)
        choices = [
            {"topic": "supplier_costs", "record_id": 290},
            {"topic": "staffing", "record_id": 609},
            {"topic": "sales", "record_id": 929},
        ]
        run.trace = [{}]
        verified, selected = run.validate_evidence(rows, json.dumps({"topics": choices}))
        self.assertEqual(selected, choices)
        self.assertIsNone(verified[289]["value"])
        for topic, record_id, reason in (
            ("supplier_costs", "290", "record_id_not_integer"),
            ("supplier_costs", True, "record_id_not_integer"),
            ("supplier_costs", 609, "indicator_mismatch"),
            ("supplier_costs", 289, "record_value_missing"),
            ("supplier_costs", 999, "record_id_not_retrieved"),
            ("unexpected model text", 290, "unknown_topic"),
        ):
            with self.subTest(reason=reason, record_id=record_id):
                run.trace = [{}]
                raw = json.dumps({"topics": [{"topic": topic, "record_id": record_id}]})
                with self.assertRaises(agent.InvalidEvidence):
                    run.validate_evidence(rows, raw)
                self.assertEqual(run.trace[-1], {"rejection_reason": reason})

    def test_groq_uses_one_request_with_pinned_model_timeout_and_token_cap(self):
        with patch.object(agent, "AsyncOpenAI") as client:
            completion = client.return_value.__aenter__.return_value.chat.completions.create
            async def answer(**kwargs):
                return "response"
            completion.side_effect = answer
            self.assertEqual(asyncio.run(agent._groq("offline-key", [], 1)), "response")
        self.assertEqual(client.call_args.kwargs["max_retries"], 0)
        self.assertEqual(client.call_args.kwargs["timeout"], 1)
        self.assertEqual(completion.call_count, 1)
        self.assertEqual(completion.call_args.kwargs["max_completion_tokens"], 512)
        self.assertEqual(completion.call_args.kwargs["model"], agent.DEFAULT_MODEL)

    def test_agent_panel_hides_data_and_actions_until_sign_in(self):
        app = AppTest.from_string(
            "from app.budget_agent_ui import render_budget_agent\n"
            'render_budget_agent({"USA": "United States"})'
        )
        with patch.dict(os.environ, APP_PASSWORD="offline-password"), patch.object(
            budget_agent_ui, "list_review_data", return_value=([], [])
        ) as load:
            app.run()
            self.assertFalse(app.button)
            load.assert_not_called()
            app.session_state["chat_authenticated"] = True
            app.run()
            self.assertEqual(app.button[0].label, "Run Agent")
            load.assert_called_once()
            app.session_state["chat_authenticated"] = False
            app.run()
            self.assertFalse(app.button)
            load.assert_called_once()

    def test_review_only_updates_allowed_fields_and_pending_proposal(self):
        with patch.object(agent, "database_connection") as connect:
            conn = connect.return_value.__enter__.return_value
            conn.execute.return_value.fetchone.side_effect = [(7,), None]
            self.assertTrue(agent.review_proposal(7, "accepted", "Review later"))
            self.assertFalse(agent.review_proposal(7, "rejected", "Already reviewed"))
            connect.assert_called_with("APP_DATABASE_URL", "app_reader",
                                       read_only=False, statement_timeout_ms=3000)
            sql, args = conn.execute.call_args.args
            self.assertIn("AND status = 'pending'", sql)
            self.assertEqual(args, ("rejected", "Already reviewed", 7))
            with self.assertRaises(ValueError):
                agent.review_proposal(7, "rejected", "")
