"""Fixed, bounded budget review workflow. Only a person can review its proposals."""

import asyncio
import json
import os
import re
from contextlib import ExitStack
from datetime import datetime, timezone
from time import monotonic
from uuid import UUID

import psycopg
from openai import AsyncOpenAI, OpenAIError, RateLimitError
from psycopg.rows import dict_row
from psycopg.types.json import Jsonb

from app.chatbot import DEFAULT_MODEL, request_budget
from app.chatbot_tools import INDICATORS, get_data_freshness, get_latest_observation
from app.dashboard_data import DataUnavailable, configured_freshness_hours, database_connection, freshness_status

CURRENT = "Current economic briefing"
CHANGES = "Observation change review"
MAX_STEPS = 6
MAX_RECORDS = 10
MAX_INPUT_TOKENS = 2000
MAX_COMPLETION_TOKENS = 512
TOTAL_SECONDS = 25
MODEL_SECONDS = 12
SQL_MS = 3000
FINALIZE_SECONDS = 2
COOLDOWN_SECONDS = 30
MAX_SESSION_RUNS = 5
MAX_NOTE = 500

# Each topic may cite only the matching economic series and a numeric row.
TOPICS = {
    "supplier_costs": ("inflation", "Review supplier-cost and operating expense assumptions."),
    "staffing": ("unemployment", "Review staffing assumptions against local hiring conditions."),
    "sales": ("gdp_growth", "Review sales assumptions alongside your own sales data."),
}

OBSERVATIONS = """
    SELECT o.observation_id, c.iso3_code, i.indicator_code, o.observation_year AS year,
           o.value, o.obs_status, o.first_seen_at, o.last_updated_at,
           o.source_snapshot_id, i.source_organization
    FROM public.observations o
    JOIN public.countries c USING (country_id)
    JOIN public.indicators i USING (indicator_id)
"""
LATEST_STORED = OBSERVATIONS + """
    WHERE c.iso3_code = %s AND i.indicator_code = ANY(%s)
    AND o.observation_year = (
        SELECT max(recent.observation_year) FROM public.observations recent
        WHERE recent.country_id = o.country_id AND recent.indicator_id = o.indicator_id
    )
    ORDER BY i.indicator_code LIMIT 3
"""
UPDATES = OBSERVATIONS + """
    WHERE c.iso3_code = %s AND o.last_updated_at > o.first_seen_at
      AND o.last_updated_at BETWEEN %s AND %s
    ORDER BY o.last_updated_at DESC, o.observation_id LIMIT %s
"""
WINDOW = """
    SELECT run_id, started_at, finished_at, updated_count
    FROM public.sync_runs WHERE run_id = %s AND status = 'success'
"""


class StopRun(Exception):
    """A deliberate, explainable stop before a proposal can be saved."""


class InvalidEvidence(Exception):
    """A draft or its citations failed validation."""


def start_session_run(state, now):
    if state.get("agent_active"):
        return "A review is already running."
    if state.get("agent_runs_used", 0) >= MAX_SESSION_RUNS:
        return "You have reached the five-run limit for this session."
    if now < state.get("agent_next_start", 0):
        return "Wait at least 30 seconds between review starts."
    state["agent_active"] = True
    state["agent_runs_used"] = state.get("agent_runs_used", 0) + 1
    state["agent_next_start"] = now + COOLDOWN_SECONDS
    return None


def _json(data):
    return json.loads(json.dumps(data, default=str))


def _draft_request(rows):
    # Send only the fields needed to choose a supported topic. The app renders all claims.
    facts = [
        {"observation_id": row["observation_id"], "indicator_code": row["indicator_code"],
         "year": row["year"], "value": str(row["value"])}
        for row in rows if row["value"] is not None
    ]
    topics = {key: (INDICATORS[indicator], label) for key, (indicator, label) in TOPICS.items()}
    messages = [
        {"role": "system", "content": (
            'Return JSON only: {"topics":[{"topic":"key","record_id":123}]}. '
            "Copy observation_id into record_id as a JSON integer without quotes. "
            "Choose one or more applicable topics, each at most once. Match each topic to "
            "a numeric observation of its specified indicator. Use an empty list if none apply. "
            "Give no prose, figures, forecasts, or instructions."
        )},
        {"role": "user", "content": json.dumps({"topics": topics, "observations": facts},
                                               ensure_ascii=True, separators=(",", ":"))},
    ]
    # The model uses a byte-based tokenizer. Count every UTF-8 byte in the
    # payload and reserve extra space for the chat template and special tokens.
    size_bound = len(json.dumps(messages, ensure_ascii=True).encode("utf-8")) + 256
    if size_bound > MAX_INPUT_TOKENS:
        raise StopRun("The briefing evidence exceeds the model input budget.")
    return messages, size_bound


async def _groq(api_key, messages, timeout):
    async with asyncio.timeout(timeout):
        async with AsyncOpenAI(api_key=api_key, base_url="https://api.groq.com/openai/v1",
                               max_retries=0, timeout=timeout) as client:
            return await client.chat.completions.create(
                model=DEFAULT_MODEL, messages=messages, max_completion_tokens=MAX_COMPLETION_TOKENS,
                response_format={"type": "json_object"}, reasoning_effort="low",
            )


class BudgetRun:
    def __init__(self, country, mode, sync_id, progress):
        self.country = country
        self.mode = mode
        self.sync_id = sync_id
        self.progress = progress
        self.deadline = monotonic() + TOTAL_SECONDS
        self.trace = []
        self.run_id = None
        self.proposal_id = None
        self.tokens_in = None
        self.tokens_out = None
        self.model_calls = 0

    def remaining(self, reserve=FINALIZE_SECONDS):
        seconds = self.deadline - monotonic() - reserve
        if seconds <= 0:
            raise StopRun("The review reached its time limit.")
        return seconds

    def connection(self, stack, *, writer=False):
        seconds = self.remaining()
        if seconds < 2:
            raise StopRun("There is not enough time to open a database connection.")
        return stack.enter_context(database_connection(
            "AGENT_DATABASE_URL" if writer else "APP_DATABASE_URL",
            "agent_writer" if writer else "app_reader",
            read_only=not writer, connect_timeout=min(3, int(seconds)),
            statement_timeout_ms=min(SQL_MS, int(seconds * 1000)),
        ))

    def execute(self, conn, sql, parameters=(), *, reserve=FINALIZE_SECONDS):
        duration_ms = min(SQL_MS, max(1, int(self.remaining(reserve) * 1000)))
        conn.execute("SELECT set_config('statement_timeout', %s, true)", (str(duration_ms),))
        self.remaining(reserve)
        with conn.cursor(row_factory=dict_row) as cursor:
            cursor.execute(sql, parameters)
            return cursor.fetchall() if cursor.description else []

    def lookup(self, name, arguments, sql, parameters):
        event = {"tool": name, "arguments": _json(arguments)}
        self.trace[-1]["tools"].append(event)
        started = monotonic()
        try:
            rows = self.execute(self.reader, sql, parameters)
            event.update(status="ok", row_count=len(rows), results=_json(rows),
                         record_ids=[row["observation_id"] for row in rows if "observation_id" in row])
            return rows
        except (psycopg.Error, StopRun):
            event["status"] = "error"
            raise
        finally:
            event["elapsed_ms"] = round((monotonic() - started) * 1000, 1)

    def step(self, name, action):
        self.remaining()
        if len(self.trace) >= MAX_STEPS:
            raise StopRun("The review reached its step limit.")
        event = {"step": name, "tools": []}
        self.trace.append(event)
        self.progress(name)
        started = monotonic()
        try:
            result = action()
            self.remaining()
            event["status"] = "ok"
            return result
        except (StopRun, InvalidEvidence) as error:
            event.update(status="stopped" if isinstance(error, StopRun) else "rejected", reason=str(error))
            raise
        except (psycopg.Error, DataUnavailable, OpenAIError, TimeoutError) as error:
            event.update(status="error", error_type=type(error).__name__)
            event["sqlstate"] = getattr(error, "sqlstate", None)
            event["http_status"] = getattr(error, "status_code", None)
            raise
        finally:
            event["elapsed_ms"] = round((monotonic() - started) * 1000, 1)

    def start(self, stack):
        if not re.fullmatch(r"[A-Z]{3}", self.country or "") or self.mode not in (CURRENT, CHANGES):
            raise StopRun("Select a supported country and review mode.")
        try:
            if self.mode == CHANGES:
                self.sync_id = UUID(str(self.sync_id))
            elif self.sync_id is not None:
                raise ValueError()
        except ValueError:
            raise StopRun("Select a successful synchronization window.") from None
        self.trace[-1]["parameters"] = _json({"country": self.country, "mode": self.mode,
                                               "sync_id": self.sync_id})
        self.writer = self.connection(stack, writer=True)
        self.run_id = self.execute(self.writer, """
            INSERT INTO public.agent_runs (goal) VALUES (%s) RETURNING run_id
        """, (f"{self.mode}: {self.country}",))[0]["run_id"]
        self.writer.commit()
        self.reader = self.connection(stack)

    def checkpoint(self, status="running", *, reserve=FINALIZE_SECONDS):
        self.execute(self.writer, """
            UPDATE public.agent_runs SET steps = %s, status = %s,
                finished_at = CASE WHEN %s = 'running' THEN NULL ELSE clock_timestamp() END,
                tokens_in = %s, tokens_out = %s, cost_usd = 0
            WHERE run_id = %s
        """, (Jsonb(self.trace), status, status, self.tokens_in, self.tokens_out, self.run_id),
                     reserve=reserve)

    def check_freshness(self):
        fresh = get_data_freshness(select=lambda sql, params: self.lookup(
            "get_data_freshness", {"status": "success"}, sql, params))
        status, _ = freshness_status(fresh[0]["finished_at"] if fresh else None,
                                     datetime.now(timezone.utc), configured_freshness_hours())
        if status != "current":
            raise StopRun(f"Data freshness is {status}. The briefing was not generated.")
        return fresh[0]

    def collect_evidence(self, fresh):
        run_id = self.sync_id if self.mode == CHANGES else fresh["run_id"]
        windows = self.lookup("get_sync_window", {"run_id": run_id}, WINDOW, (run_id,))
        if not windows:
            raise StopRun("The selected successful sync window is unavailable.")
        window = windows[0]
        if self.mode == CHANGES:
            updates = self.lookup("get_observation_updates", {
                "country": self.country, "start": window["started_at"],
                "end": window["finished_at"], "limit": MAX_RECORDS,
            }, UPDATES, (self.country, window["started_at"], window["finished_at"], MAX_RECORDS))
            if not updates:
                raise StopRun("No verified observation updates were found for this country and window.")
            return updates, window, {}
        latest = {}
        rows = {}
        for name in INDICATORS:
            result = get_latest_observation(self.country, name, select=lambda sql, params: self.lookup(
                "get_latest_observation", {"country": self.country, "indicator": name}, sql, params))
            if result:
                obs = result[0]
                latest[name] = obs["observation_id"]
                rows[obs["observation_id"]] = {**obs, "indicator_code": INDICATORS[name]}
        for row in self.lookup("get_latest_stored_rows", {"country": self.country}, LATEST_STORED,
                               (self.country, list(INDICATORS.values()))):
            rows[row["observation_id"]] = row
        if not rows or not any(row["value"] is not None for row in rows.values()):
            raise StopRun("No numeric observations are available for this country.")
        count = self.lookup("check_country_updates", {
            "country": self.country, "start": window["started_at"], "end": window["finished_at"],
        }, """
            SELECT EXISTS (
                SELECT 1 FROM public.observations o JOIN public.countries c USING (country_id)
                WHERE c.iso3_code = %s AND o.last_updated_at > o.first_seen_at
                  AND o.last_updated_at BETWEEN %s AND %s
            ) AS has_updates
        """, (self.country, window["started_at"], window["finished_at"]))
        window["country_has_updates"] = count[0]["has_updates"]
        return list(rows.values()), window, latest

    def draft(self, rows):
        if len(rows) > MAX_RECORDS:
            raise StopRun("The briefing exceeds its evidence record limit.")
        messages, size_bound = _draft_request(rows)
        api_key = os.environ.get("GROQ_API_KEY", "").strip()
        configured_model = os.environ.get("GROQ_MODEL", "").strip() or DEFAULT_MODEL
        if not api_key or configured_model != DEFAULT_MODEL:
            raise StopRun("The approved Groq model or key is not configured.")
        if self.model_calls or not request_budget().reserve():
            raise StopRun("The shared model request limit was reached. Try again later.")
        timeout = min(MODEL_SECONDS, self.remaining())
        self.model_calls += 1
        event = self.trace[-1]
        event.update(model=DEFAULT_MODEL, input_token_bound=size_bound, completion_limit=MAX_COMPLETION_TOKENS,
                     cost_usd=0, request_count=self.model_calls)
        response = asyncio.run(_groq(api_key, messages, timeout))
        usage = response.usage
        self.tokens_in = usage.prompt_tokens if usage else None
        self.tokens_out = usage.completion_tokens if usage else None
        event.update(tokens_in=self.tokens_in, tokens_out=self.tokens_out)
        if (self.tokens_in is not None and self.tokens_in > MAX_INPUT_TOKENS
                or self.tokens_out is not None and self.tokens_out > MAX_COMPLETION_TOKENS):
            raise InvalidEvidence("Provider-reported usage exceeded the briefing token budget.")
        choice = response.choices[0] if response.choices else None
        if choice is None or choice.finish_reason != "stop":
            raise InvalidEvidence("Groq did not return a complete briefing draft.")
        return choice.message.content

    def validate_evidence(self, rows, raw):
        retrieved = {row["observation_id"]: row for row in rows}
        checked = self.lookup("validate_observation_ids",
                              {"country": self.country, "record_ids": list(retrieved)},
                              OBSERVATIONS + " WHERE c.iso3_code = %s AND o.observation_id = ANY(%s)",
                              (self.country, list(retrieved)))
        validated = {row["observation_id"]: row for row in checked}
        if validated.keys() != retrieved.keys() or any(
            any(row[key] != val for key, val in retrieved[obs_id].items() if key in row)
            for obs_id, row in validated.items()
        ):
            self.trace[-1]["rejection_reason"] = "source_records_changed"
            raise InvalidEvidence("The source records changed during this run. Run the review again.")

        def reject(reason):
            # Only fixed reason codes enter the trace, never raw model output.
            self.trace[-1]["rejection_reason"] = reason
            raise InvalidEvidence("The draft included invalid or unsupported evidence or review topics.")

        try:
            draft = json.loads(raw)
        except (TypeError, ValueError):
            reject("invalid_json")
        if not isinstance(draft, dict) or set(draft) != {"topics"}:
            reject("invalid_draft_fields")
        choices = draft["topics"]
        if not isinstance(choices, list) or len(choices) > len(TOPICS):
            reject("invalid_topic_list")
        if not choices and any(row["value"] is not None for row in validated.values()):
            reject("missing_topics")
        topics = set()
        for choice in choices:
            if not isinstance(choice, dict) or set(choice) != {"topic", "record_id"}:
                reject("invalid_topic_fields")
            record_id = choice["record_id"]
            if type(record_id) is not int:
                reject("record_id_not_integer")
            topic = choice["topic"]
            if not isinstance(topic, str) or topic not in TOPICS:
                reject("unknown_topic")
            if topic in topics:
                reject("duplicate_topic")
            row = validated.get(record_id)
            if row is None:
                reject("record_id_not_retrieved")
            if row["indicator_code"] != INDICATORS[TOPICS[topic][0]]:
                reject("indicator_mismatch")
            if row["value"] is None:
                reject("record_value_missing")
            topics.add(topic)
        self.trace[-1]["validated_topics"] = choices
        return validated, choices

    def save_proposal(self, content, evidence):
        return self.execute(self.writer, """
            INSERT INTO public.agent_proposals (run_id, content, evidence)
            VALUES (%s, %s, %s) RETURNING proposal_id
        """, (self.run_id, content, Jsonb(evidence)))[0]["proposal_id"]

    def finish(self, content, evidence):
        proposal_id = self.save_proposal(content, evidence)
        self.trace[-1]["proposal_id"] = proposal_id
        return proposal_id


def format_proposal(country, mode, validated, choices, window, latest):
    lines = [f"{mode} for {country}"]
    for name, code in INDICATORS.items():
        rows = [row for row in validated.values() if row["indicator_code"] == code]
        if mode == CURRENT:
            numeric = validated.get(latest.get(name))
            row = max(rows, key=lambda item: item["year"], default=None)
            rows = [numeric] if numeric else []
            if row and row["value"] is None and (not numeric or row["year"] > numeric["year"]):
                rows.append(row)
            if not numeric:
                missing = "no observation returned" if row is None else "no numeric observation available"
                lines.append(f"{name.replace('_', ' ').title()}: {missing}.")
        for row in rows:
            value = "reported without a value" if row["value"] is None else f'{row["value"]:.2f}%'
            lines.append(f'{name.replace("_", " ").title()}, {row["year"]}: {value}'
                         f' (World Bank WDI, {code}, observation {row["observation_id"]}).')
    if mode == CHANGES:
        lines.append("The cited observation records were updated. Their previous values are unavailable, "
                     "so the update markers do not establish a numeric revision.")
        if len(validated) == MAX_RECORDS:
            lines.append("Showing up to ten observation updates.")
    elif not window["country_has_updates"]:
        lines.append("No verified observation updates were found for this country in the latest successful sync window.")
    else:
        lines.append("The latest sync recorded updates across the dataset. This briefing uses current values.")
    lines.extend(f'{TOPICS[choice["topic"]][1]} (observation {choice["record_id"]}).'
                 for choice in choices)
    evidence = _json({"record_ids": list(validated), "records": list(validated.values()),
                      "topics": choices, "sync_window": window})
    return "\n".join(lines), evidence


def run_budget_review(country, mode, sync_id=None, progress=lambda _step: None):
    run = BudgetRun(country, mode, sync_id, progress)
    status, reason = "failed", None
    with ExitStack() as stack:
        try:
            run.step("Start", lambda: run.start(stack))
            run.checkpoint()
            run.writer.commit()
            fresh = run.step("Check freshness", run.check_freshness)
            run.checkpoint()
            run.writer.commit()
            rows, window, latest = run.step("Retrieve evidence", lambda: run.collect_evidence(fresh))
            run.checkpoint()
            run.writer.commit()
            raw = run.step("Draft", lambda: run.draft(rows))
            run.checkpoint()
            run.writer.commit()
            checked, topics = run.step("Validate evidence", lambda: run.validate_evidence(rows, raw))
            run.checkpoint()
            run.writer.commit()
            content, evidence = format_proposal(country, mode, checked, topics, window, latest)
            reader_events = [tool for step in run.trace for tool in step["tools"]]
            evidence["tool_calls"] = reader_events
            proposal = run.step("Save and finish", lambda: run.finish(content, evidence))
            run.checkpoint("completed", reserve=0)
            run.remaining(reserve=0)
            run.writer.commit()
            run.proposal_id, status = proposal, "completed"
        except StopRun as error:
            status, reason = "stopped", str(error)
        except InvalidEvidence as error:
            reason = str(error)
        except RateLimitError:
            status, reason = "stopped", "Groq is rate limited. Try again later."
        except (OpenAIError, TimeoutError):
            reason = "The model could not complete the briefing within the request limits."
        except (psycopg.Error, DataUnavailable):
            reason = "The database could not complete this review."
        if reason and run.run_id is not None:
            try:
                run.writer.rollback()
                if run.trace:
                    run.trace[-1].update(run_outcome=status, stop_reason=reason)
                    run.trace[-1].pop("proposal_id", None)
                run.checkpoint(status, reserve=0)
                run.writer.commit()
            except (psycopg.Error, StopRun):
                run.writer.rollback()
                reason += " The final trace could not be saved."
    return {"run_id": run.run_id, "proposal_id": run.proposal_id, "status": status,
            "reason": reason, "trace": run.trace}


def list_review_data():
    with database_connection("APP_DATABASE_URL", "app_reader", read_only=True,
                             statement_timeout_ms=SQL_MS) as conn:
        with conn.cursor(row_factory=dict_row) as cursor:
            windows = cursor.execute("""
                SELECT run_id, started_at, finished_at FROM public.sync_runs
                WHERE status = 'success' ORDER BY finished_at DESC, run_id DESC LIMIT 30
            """).fetchall()
            proposals = cursor.execute("""
                SELECT proposal_id, content, evidence, p.status, reviewer_note, reviewed_at,
                       r.steps, r.run_id
                FROM public.agent_proposals p JOIN public.agent_runs r USING (run_id)
                ORDER BY proposal_id DESC LIMIT 20
            """).fetchall()
    return windows, proposals


def review_proposal(proposal_id, decision, note):
    if (type(proposal_id) is not int or proposal_id < 1 or decision not in ("accepted", "rejected")
            or not isinstance(note, str) or not 1 <= len(note.strip()) <= MAX_NOTE):
        raise ValueError("Enter a review note of 1 to 500 characters.")
    with database_connection("APP_DATABASE_URL", "app_reader", read_only=False,
                             statement_timeout_ms=SQL_MS) as conn:
        reviewed = conn.execute("""
            UPDATE public.agent_proposals
            SET status = %s, reviewed_at = clock_timestamp(), reviewer_note = %s
            WHERE proposal_id = %s AND status = 'pending'
            RETURNING proposal_id
        """, (decision, note.strip(), proposal_id)).fetchone()
    return reviewed is not None
