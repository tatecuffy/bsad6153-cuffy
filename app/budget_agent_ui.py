"""Streamlit controls for the signed-in budget review workflow."""

from time import monotonic

import psycopg
import streamlit as st

from app.budget_agent import (
    CHANGES, CURRENT, MAX_NOTE, list_review_data, review_proposal, run_budget_review, start_session_run,
)
from app.chatbot import signed_in
from app.dashboard_data import DataUnavailable


def render_budget_agent(countries):
    st.header("Economic Budget Review Agent")
    state = st.session_state
    if not signed_in():
        st.info("Sign in under Chatbot to run or review budget proposals.")
        return
    if not countries:
        st.info("Country coverage is unavailable.")
        return

    try:
        windows, proposals = list_review_data()
    except (psycopg.Error, DataUnavailable):
        st.error("The agent tables could not be read. Check the server configuration.")
        return

    with st.form("agent_run"):
        country = st.selectbox("Country", list(countries), format_func=countries.get)
        mode = st.radio("Review mode", (CURRENT, CHANGES))
        labels = {row["run_id"]: f'{row["started_at"]:%Y-%m-%d %H:%M:%S %Z} to '
                                  f'{row["finished_at"]:%H:%M:%S %Z}' for row in windows}
        sync_id = st.selectbox("Sync window for change review only", labels, format_func=labels.get)
        submitted = st.form_submit_button("Run Agent")

    if submitted:
        limit = start_session_run(state, monotonic())
        if limit:
            st.warning(limit)
        else:
            progress = st.empty()
            try:
                state["agent_last_run"] = run_budget_review(
                    country, mode, sync_id if mode == CHANGES else None,
                    progress=lambda step: progress.status(step, state="running"),
                )
            finally:
                state["agent_active"] = False
                progress.empty()
            st.rerun()

    latest = state.get("agent_last_run")
    if latest:
        if latest["proposal_id"]:
            st.success(f'Pending proposal #{latest["proposal_id"]} created.')
        elif latest["reason"]:
            st.info(latest["reason"])
        with st.expander("Latest run trace"):
            st.json(latest["trace"])

    if error := state.pop("agent_review_message", None):
        st.info(error)

    for proposal in proposals:
        proposal_id = proposal["proposal_id"]
        with st.expander(f'Proposal #{proposal_id} · {proposal["status"]}'):
            st.text(proposal["content"])
            st.write("Supporting evidence")
            st.json(proposal["evidence"])
            st.write(f'Execution trace for run #{proposal["run_id"]}')
            st.json(proposal["steps"])
            if proposal["status"] != "pending":
                st.text(proposal["reviewer_note"] or "")
                st.caption(str(proposal["reviewed_at"]))
                continue
            with st.form(f"review_proposal_{proposal_id}"):
                note = st.text_area("Reviewer note", max_chars=MAX_NOTE)
                accept = st.form_submit_button("Accept")
                reject = st.form_submit_button("Reject")
            if accept or reject:
                try:
                    decision = "accepted" if accept else "rejected"
                    changed = review_proposal(proposal_id, decision, note)
                    state["agent_review_message"] = (
                        f"Proposal #{proposal_id} {decision}." if changed
                        else "This proposal has already been reviewed."
                    )
                    st.rerun()
                except ValueError as error:
                    st.warning(str(error))
                except (psycopg.Error, DataUnavailable):
                    st.error("The review could not be saved. Try again later.")
