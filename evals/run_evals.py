"""Collect ungraded chatbot evidence. Run from the root with -m evals.run_evals."""

import argparse
import csv
import json
import os
from datetime import datetime, timezone
from pathlib import Path
from time import sleep

import psycopg
from dotenv import load_dotenv

from app.chatbot import DEFAULT_MODEL, request_budget, run_chat_turn
from app.chatbot_answers import sources_text
from app.dashboard_data import DataUnavailable, reader
from evals.check_reference import load_questions

ROOT = Path(__file__).resolve().parents[1]
OUTPUT = ROOT / "evals/results/m5.csv"
PAUSE_SECONDS = 60
MAX_RATE_LIMIT_RETRIES = 2
MAX_RETRY_WAIT = 120
FIELDS = (
    "id", "question", "category", "source", "correct_behavior", "model", "question_started_utc",
    "reference_sql", "reference_status", "reference_timestamp_utc", "reference_result",
    "chatbot_answer", "chatbot_error", "freshness_notice", "sources", "tool_calls", "attempts",
    "provider_failures", "fallback_used", "final_fallback_used",
    "input_tokens", "output_tokens", "token_counts_complete", "cost_usd",
    "response_time_ms", "all_attempt_response_time_ms", "grade", "grading_reason",
)


def read_reference(question):
    sql = question["reference_sql"]
    if not sql:
        return "not_applicable", "", None
    try:
        with reader() as conn:
            timestamp = conn.execute("SELECT transaction_timestamp()").fetchone()[0]
            cursor = conn.execute(sql, prepare=True)
            result = {"columns": [column.name for column in cursor.description], "rows": cursor.fetchall()}
    except (DataUnavailable, psycopg.Error) as error:
        return "error", "", {"error": type(error).__name__, "sqlstate": getattr(error, "sqlstate", None)}
    return "ok", timestamp.astimezone(timezone.utc).isoformat(), result


def collect_attempts(api_key, model, question):
    attempts = []
    for attempt in range(MAX_RATE_LIMIT_RETRIES + 1):
        if not request_budget().reserve():
            attempts.append({
                "answer": None, "error": "The chatbot's shared request budget prevented a model request.",
                "notice": "", "trace": [], "elapsed_ms": 0,
            })
            return attempts, False
        turn = run_chat_turn(api_key, model, question)
        attempts.append(turn)
        rate_limits = [event for event in turn["trace"] if event.get("provider_error", {}).get("http_status") == 429]
        if not rate_limits:
            return attempts, False
        delay = max(PAUSE_SECONDS, *(event.get("retry_after_seconds", 0) for event in rate_limits))
        if delay > MAX_RETRY_WAIT:
            return attempts, True
        if attempt < MAX_RATE_LIMIT_RETRIES:
            sleep(delay)
        else:
            # Honor the final response's delay before the next question.
            sleep(delay)
    return attempts, False


def _json(value):
    return json.dumps(value, ensure_ascii=False, default=str)


def _fallback(turn):
    return any(event.get("kind") == "local lookup after provider error" for event in turn["trace"])


def result_row(question, model, started_at, reference, attempts):
    final = attempts[-1]
    events = [event for turn in attempts for event in turn["trace"] if "model" in event]
    counts = [[event.get(key) for event in events] for key in ("prompt_tokens", "completion_tokens")]
    token_totals = [
        sum(value for value in values if value is not None)
        if not values or any(value is not None for value in values) else ""
        for values in counts
    ]
    return {
        **question,
        "model": model,
        "question_started_utc": started_at,
        "reference_status": reference[0],
        "reference_timestamp_utc": reference[1],
        "reference_result": _json(reference[2]) if reference[2] is not None else "",
        "chatbot_answer": final["answer"],
        "chatbot_error": final["error"],
        "freshness_notice": final["notice"],
        "sources": sources_text(final["trace"]),
        "tool_calls": _json([{"attempt": number, **tool} for number, turn in enumerate(attempts, 1)
                             for event in turn["trace"] for tool in event["tools"]]),
        "attempts": _json(attempts),
        "provider_failures": _json([{"attempt": number, **event["provider_error"],
                                      "retry_after_seconds": event.get("retry_after_seconds")}
                                     for number, turn in enumerate(attempts, 1)
                                     for event in turn["trace"] if "provider_error" in event]),
        "fallback_used": any(_fallback(turn) for turn in attempts),
        "final_fallback_used": _fallback(final),
        "input_tokens": token_totals[0],
        "output_tokens": token_totals[1],
        "token_counts_complete": all(value is not None for values in counts for value in values),
        "cost_usd": "0.00",
        "response_time_ms": final["elapsed_ms"],
        "all_attempt_response_time_ms": round(sum(turn["elapsed_ms"] for turn in attempts), 1),
        "grade": "",
        "grading_reason": "",
    }


def run(questions, api_key, model, output):
    output.parent.mkdir(parents=True, exist_ok=True)
    with output.open("x", encoding="utf-8", newline="") as file:
        writer = csv.DictWriter(file, fieldnames=FIELDS)
        writer.writeheader()
        for index, question in enumerate(questions):
            if index:
                sleep(PAUSE_SECONDS)
            started_at = datetime.now(timezone.utc).isoformat()
            reference = read_reference(question)
            attempts, long_cooldown = collect_attempts(api_key, model, question["question"])
            writer.writerow(result_row(question, model, started_at, reference, attempts))
            file.flush()
            print(f"Recorded {question['id']}.", flush=True)
            if long_cooldown:
                print("Groq requested a cooldown over 120 seconds. Stopped with a partial CSV.")
                return False
    return True


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=OUTPUT,
                        help="New results CSV. Existing files are preserved.")
    output = parser.parse_args(argv).output
    load_dotenv(ROOT / ".env", interpolate=False)
    key = os.environ.get("GROQ_API_KEY", "").strip()
    model = os.environ.get("GROQ_MODEL", "").strip() or DEFAULT_MODEL
    if not key or not os.environ.get("APP_DATABASE_URL", "").strip():
        print("Configure GROQ_API_KEY and APP_DATABASE_URL privately before running the evaluation.")
        return 1
    try:
        questions = load_questions()
        if len(questions) != 15:
            raise ValueError("Expected the 15-question Milestone 5 set.")
        complete = run(questions, key, model, output)
    except FileExistsError:
        print(f"{output} already exists. Choose a new path with --output.")
        return 1
    except (OSError, ValueError, csv.Error) as error:
        print(f"Evaluation could not complete ({type(error).__name__}).")
        return 1
    print(f"{'Complete' if complete else 'Partial'} ungraded results saved to {output}.")
    return 0 if complete else 1


if __name__ == "__main__":
    raise SystemExit(main())
