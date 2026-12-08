"""Check the configured PostgreSQL login without displaying credentials."""

import argparse
import os
from pathlib import Path

import psycopg
from dotenv import load_dotenv


SELECT_COUNTS = """
    SELECT (SELECT count(*) FROM public.countries),
           (SELECT count(*) FROM public.indicators),
           (SELECT count(*) FROM public.observations),
           (SELECT count(*) FROM public.sync_runs)
"""

WRITE_PROBES = (
    ("INSERT on public.observations", "INSERT INTO public.observations (value) SELECT NULL::numeric WHERE FALSE"),
    ("DELETE on public.observations", "DELETE FROM public.observations WHERE FALSE"),
)

AGENT_WRITER_PROBES = (
    ("DELETE observations", "DELETE FROM public.observations WHERE FALSE"),
    ("Approve existing proposal", """
        UPDATE public.agent_proposals
        SET status = 'accepted', reviewed_at = now()
        WHERE FALSE
    """),
    ("Insert accepted proposal", """
        INSERT INTO public.agent_proposals (run_id, content, evidence, status)
        SELECT run_id, 'Permission probe', '{}'::jsonb, 'accepted'
        FROM public.agent_runs
        WHERE FALSE
    """),
)

AGENT_REVIEWER_PROBES = (
    ("Edit proposal content", """
        UPDATE public.agent_proposals
        SET content = 'Permission probe'
        WHERE FALSE
    """),
)


def check_write_denials(conn, probes):
    passed = True
    for operation, statement in probes:
        try:
            # Verify permissions in a read-write transaction. Each probe targets
            # zero rows and rolls back even if PostgreSQL allows the statement.
            with conn.transaction(force_rollback=True):
                conn.execute("SET TRANSACTION READ WRITE")
                conn.execute(statement)
        except psycopg.errors.InsufficientPrivilege as error:
            print(f"[ok] {operation}: {error.diag.message_primary} (SQLSTATE {error.sqlstate})")
        else:
            print(f"[FAIL] {operation} was allowed. The probe was rolled back.")
            passed = False
    return passed


def check_agent_role(variable, role, probes):
    url = os.environ.get(variable)
    if not url:
        print(f"[FAIL] {variable} is not set.")
        return False
    with psycopg.connect(url, autocommit=True, connect_timeout=10) as conn:
        if conn.execute("SELECT current_user").fetchone()[0] != role:
            print(f"[FAIL] Expected database user {role}.")
            return False
        print(f"     Database user: {role}")
        return check_write_denials(conn, probes)


def check_reader(conn, verify_permissions=False):
    user = conn.execute("SELECT current_user").fetchone()[0]
    if user != "app_reader":
        print("[FAIL] Expected database user app_reader.")
        return False

    print("     Database user: app_reader")
    countries, indicators, observations, runs = conn.execute(SELECT_COUNTS).fetchone()
    print(f"[ok] SELECT succeeded: countries={countries}, indicators={indicators}, "
          f"observations={observations}, sync_runs={runs}")

    return not verify_permissions or check_write_denials(conn, WRITE_PROBES)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--app", action="store_true", help="Connect using APP_DATABASE_URL.")
    mode.add_argument("--verify-agent-permissions", action="store_true",
                      help="Run four rollback-only checks using both agent and reviewer logins.")
    parser.add_argument("--verify-permissions", action="store_true",
                        help="With --app, verify that zero-row INSERT and DELETE probes are denied.")
    args = parser.parse_args(argv)
    if args.verify_permissions and not args.app:
        parser.error("--verify-permissions requires --app")

    load_dotenv(Path(__file__).resolve().parents[1] / ".env")
    if args.verify_agent_permissions:
        try:
            writer_ok = check_agent_role("AGENT_DATABASE_URL", "agent_writer", AGENT_WRITER_PROBES)
            reviewer_ok = check_agent_role("APP_DATABASE_URL", "app_reader", AGENT_REVIEWER_PROBES)
            return 0 if writer_ok and reviewer_ok else 1
        except (psycopg.Error, ValueError) as error:
            print(f"[FAIL] Agent permission check: {type(error).__name__}.")
            return 1

    variable = "APP_DATABASE_URL" if args.app else "DATABASE_URL"
    url = os.environ.get(variable)
    if not url:
        print(f"[FAIL] {variable} is not set. Configure it privately using .env.example.")
        return 1

    try:
        with psycopg.connect(url, autocommit=True, connect_timeout=10) as conn:
            print(f"[ok] Connected using {variable}")
            if args.app:
                return 0 if check_reader(conn, args.verify_permissions) else 1
            version, user = conn.execute("SELECT version(), current_user").fetchone()
            print(f"     Database user: {user}")
            print(f"     Server: {version.split(',')[0]}")
    except (psycopg.Error, ValueError) as error:
        # Driver errors can contain sensitive connection details.
        print(f"[FAIL] Database check using {variable}: {type(error).__name__}.")
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
