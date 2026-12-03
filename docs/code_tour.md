# Milestone 4 code tour

Use this guide to verify the implementation personally. The source links were
checked against `main` at `492f3cb`, which includes PRs #7 and #8. The
[original approval of all nine claims](app_verification.md#local-code-tour-approval)
remains part of the verification record.

## Follow the data

| Claim to verify | Source | Personal check |
| --- | --- | --- |
| The dashboard uses the reader credential and a read-only transaction. | [Reader connection and role check](../app/dashboard_data.py#L48-L59) | Trace the credential lookup, read-only transaction, and role check. Privately confirm that the local and deployed settings use the intended reader. See the [completed reader checks](app_verification.md#december-2-personal-public-deployment-verification). |
| User filter values are validated and bound as SQL parameters. | [Validation and query call](../app/dashboard_data.py#L77-L89), [fixed SQL](../app/dashboard_data.py#L17-L32), and [comparison selectors](../app/streamlit_app.py#L167-L180) | Change the country and year range in each inflation mode and trace the parameters through the shared query. In **Two-country comparison**, choose the U.S. first and confirm that the second dropdown excludes it and replaces an invalid selection. The [validation test](../tests/test_dashboard.py#L58-L62) checks direct duplicate rejection. |
| The database distinguishes a stored NULL from a missing row and a numerical zero. | [Year grid, left join, and status](../app/dashboard_data.py#L17-L32), [single-country table](../app/streamlit_app.py#L160-L163), and [comparison table](../app/streamlit_app.py#L205-L209) | In **Single-country analysis**, check U.S. inflation for 2025–2026 against the recorded missing-data results. The table distinguishes a year reported without a value from a year with no observation returned. Use [Q11](../evals/golden_questions.csv#L12) to check 2025 availability and the [offline dashboard test](../tests/test_dashboard.py#L187-L203) to verify that a numeric zero is displayed. |
| Both inflation averages use exactly the same numeric years. | [Matched-year calculation](../app/dashboard_data.py#L112-L119) and [comparison cards and coverage](../app/streamlit_app.py#L183-L200) | Choose **Two-country comparison** and start with Argentina and the U.S. for 2018–2024. Extend the range and compare the excluded years in the explanation and table. Try a one-year period and confirm the averages and gap are withheld. |
| Unemployment changes use consecutive years and the latest card identifies its year. | [Shared year-over-year calculation](../app/dashboard_data.py#L122-L128), [unemployment view](../app/streamlit_app.py#L213-L239), and [single-country inflation metrics](../app/streamlit_app.py#L141-L159) | Compare Japan in 2020–2025 with [Q06](../evals/golden_questions.csv#L7). Confirm the first change is blank and the latest rate card matches the table. In **Single-country analysis**, confirm the inflation change also requires consecutive numeric years within the selection. |
| Charts preserve gaps and display annual rates with units. | [Chart encoding and rendering](../app/streamlit_app.py#L82-L102) and [retrieval-date caption](../app/streamlit_app.py#L105-L110) | In either inflation mode or unemployment, use a range with numeric observations to inspect chart units, tooltips, and gaps. Compare a point with its table row. An all-missing single-country range shows a message and observation statuses in the table. |
| Freshness comes from the newest successful sync and a 10-minute cache. | [TTL and default threshold](../app/dashboard_data.py#L12-L13), [sync query](../app/dashboard_data.py#L70-L74), [threshold and age logic](../app/dashboard_data.py#L92-L109), and [cache and banner](../app/streamlit_app.py#L33-L57) | Compare the banner timestamp with the latest successful finish in [the status query](../db/sync_status.sql). The stale warning uses `FRESHNESS_HOURS` when it is positive and finite, with a 24-hour fallback. Review [default and six-hour boundaries](../tests/test_dashboard.py#L58-L87) and the [warning text test](../tests/test_dashboard.py#L154-L167). Treat source-check time, observation year, and actual sync cadence separately. |
| Failed reads get a friendly message and can be retried. | [Shared view error handling](../app/streamlit_app.py#L71-L79) and [country loading](../app/streamlit_app.py#L247-L254) | Review or run the [simulated failure and recovery tests](../tests/test_dashboard.py#L229-L259). Both inflation modes use the shared view error handling. |
| The public app explains attribution, limits, and cold starts. | [About this data](../app/streamlit_app.py#L263-L282) | Open About in a signed-out session and inspect the World Bank links and hosting notice. See the [completed public deployment checks](app_verification.md#december-2-personal-public-deployment-verification), [public inflation checks after PR #8](app_verification.md#personal-public-checks-after-pr-8), and [observed sync timing](app_verification.md#sync-schedule-observations). |

## Verify three displayed numbers directly in Supabase

1. In **Inflation**, choose **Two-country comparison**. Leave its defaults at Argentina and the United States for
   2018–2024. In Supabase, use [Query 2](../db/queries.sql#L33-L52) to
   independently retrieve the Argentina and U.S. averages. Confirm both rows
   have seven numeric years. Compare each displayed average to its SQL result.
2. Leave the unemployment defaults at United States for 2020–2025. Use
   [Query 3](../db/queries.sql#L54-L91) to locate the displayed latest numeric
   year and compare its unemployment rate directly.
3. For each verification, record the selected inputs, SQL result, displayed
   number and units, observation years, rounding, timestamp, and exact commit.
   Keep credentials, connection URLs, and unrelated project details out of the
   submitted evidence.

## Verify deployed reader permissions

The [December 2 deployment verification](app_verification.md#december-2-personal-public-deployment-verification)
records the copied reader connection, four successful reads, and both
SQLSTATE `42501` denials. See also the [four-table privilege query](app_verification.md#database-privileges-for-app_reader).

Privately match the configured Render credential to the reader connection
used for your test. Follow the existing
[reader verification procedure](schema.md#milestone-3-part-a-access-verification).
Record the authenticated role, the successful SELECT tests, and the
`42501` permission denials from the existing zero-row, rollback-only probes
in [the checker](../scripts/check_db.py#L18-L48). An app-side read-only
transaction provides an extra layer of protection. The deployed-access
evidence should demonstrate database grants on the credential itself.

## Course evidence

Record only checks you personally perform. Add the dated verification results,
the review exchange, two timed website uses and the resulting improvement,
the separate ungrounded evaluation, and the final screencast as they occur.
