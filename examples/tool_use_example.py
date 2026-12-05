"""Run the Groq tool example with python -m examples.tool_use_example."""

import json
import os
import sys
from pathlib import Path

from dotenv import load_dotenv

from app.chatbot import DEFAULT_MODEL, MAX_QUESTION_CHARS, request_budget, run_chat_turn
from app.chatbot_answers import sources_text


def main():
    load_dotenv(Path(__file__).resolve().parents[1] / ".env")
    key = os.environ.get("GROQ_API_KEY", "").strip()
    if not key:
        sys.exit("Set GROQ_API_KEY privately in .env.")
    model = os.environ.get("GROQ_MODEL", "").strip() or DEFAULT_MODEL
    question = " ".join(sys.argv[1:]).strip() or "When did the data last sync successfully?"
    if len(question) > MAX_QUESTION_CHARS:
        sys.exit("Use a question of at most 1,000 characters.")
    if not request_budget().reserve():
        sys.exit("The shared request limit has been reached.")
    turn = run_chat_turn(key, model, question)
    print(turn["notice"])
    print(turn["error"] or turn["answer"])
    print(sources_text(turn["trace"]))
    print(json.dumps({key: turn[key] for key in ("trace", "elapsed_ms", "cost_usd")}, indent=2))
    if turn["error"]:
        sys.exit(1)


if __name__ == "__main__":
    main()
