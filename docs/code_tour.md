# Milestone 4 code tour

Use this guide to verify the implementation personally. The links refer to
the current implementation. Recheck the line numbers against the commit you
submit and record your own observations in `docs/app_verification.md`.

## Follow the data

| Claim to verify | Source | Personal check |
| --- | --- | --- |
| The dashboard uses the reader credential and a read-only transaction. | [Reader connection and role check, lines 47–58](../app/dashboard_data.py#L47-L58) | Trace where the URL is read, when the transaction becomes read-only, and where the app refuses a role other than `app_reader`. Check privately that your local and deployed settings use the intended role. |
| User filter values are validated and bound as SQL parameters. | [Validation and query call, lines 76–88](../app/dashboard_data.py#L76-L88) and [fixed SQL, lines 16–31](../app/dashboard_data.py#L16-L31) | Change a country and date window. Follow the controls to the parameter tuple. Check that a duplicate country selection is rejected before the annual query runs. |
| The database distinguishes a stored NULL from a missing row and a numerical zero. | [Year grid, left join, and status, lines 16–31](../app/dashboard_data.py#L16-L31) and [inflation table, lines 157–162](../app/streamlit_app.py#L157-L162) | Compare the coverage shown in the table with the applicable Supabase rows. Use [Q11](../evals/golden_questions.csv#L12) to check availability for U.S. inflation in 2025. |
| Both inflation averages use exactly the same numeric years. | [Matched-year calculation, lines 100–107](../app/dashboard_data.py#L100-L107) and [coverage and cards, lines 132–152](../app/streamlit_app.py#L132-L152) | Start with Argentina and the U.S. for 2018–2024. Extend the range and identify any omitted years. Check that the explanation and table agree. Try a one-year period to confirm the averages and gap are withheld. |
| Unemployment changes use consecutive years and the latest card identifies its year. | [Year-over-year calculation, lines 110–116](../app/dashboard_data.py#L110-L116) and [unemployment view, lines 165–192](../app/streamlit_app.py#L165-L192) | Compare Japan in 2020–2025 with [Q06](../evals/golden_questions.csv#L7). Confirm the first change is blank and the latest rate card matches the table. |
| Charts preserve gaps and display annual rates with units. | [Chart encoding, lines 81–101](../app/streamlit_app.py#L81-L101) and [retrieval dates, lines 104–109](../app/streamlit_app.py#L104-L109) | Inspect chart tooltips, line gaps, and visible date labels. Compare a chart point and its table entry. |
| Freshness comes from the newest successful sync and a 10-minute cache. | [TTL and threshold, lines 11–12](../app/dashboard_data.py#L11-L12), [sync query, lines 69–73](../app/dashboard_data.py#L69-L73), [age calculation, lines 91–97](../app/dashboard_data.py#L91-L97), and [cache and banner, lines 33–56](../app/streamlit_app.py#L33-L56) | Compare the banner time with the latest successful finish from [the status query](../db/sync_status.sql). Read the tests for cases at and just above 24 hours. Keep source-check time and observation year distinct. |
| Failed reads get a friendly message and can be retried. | [View error handling, lines 70–78](../app/streamlit_app.py#L70-L78) and [country loading, lines 199–206](../app/streamlit_app.py#L199-L206) | Run the dashboard tests to observe simulated failures and recovery without changing production settings. |
| The public app explains attribution, limits, and cold starts. | [About this data, lines 215–233](../app/streamlit_app.py#L215-L233) | Open About in a signed-out session and follow the World Bank links. Resize the browser and check that filters, chart, and table remain usable. Repeat against Render after deployment. |

## Verify three displayed numbers directly in Supabase

1. Leave the inflation defaults at Argentina and the United States for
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

## Confirm deployed permissions after deployment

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
