# AI review log

## Milestone 2: Removing the fixed source-ID constraint

### Direct: What I asked Codex to do

I asked Codex to inspect the Milestone 1 repository and propose a PostgreSQL
schema before implementation. After reviewing the proposal, I approved the
three-table design but explicitly requested removal of the constraint that
would restrict `indicators.source_id` to one value.

### Read: What I questioned

Codex originally proposed `source_id integer NOT NULL CHECK (source_id = 2)`
for the indicators table. Source ID 2 matches the selected World Development
Indicators snapshot, but I questioned encoding that current dataset choice
as a permanent database restriction. It would unnecessarily prevent storing
indicators associated with another source identifier.

### Decide: What I decided and why

I rejected `CHECK (source_id = 2)`. The final schema retains:

```sql
source_id integer NOT NULL
```

The revised definition still requires an integer source identifier on every
indicator, while allowing another source ID without changing this column's
constraint. This is more flexible than restricting all future records to
source 2.

This change alone does not provide complete multi-source support. The current
design keeps indicator codes globally unique; supporting overlapping codes
or competing measurements from multiple datasets may require further schema
changes, as documented in `schema.md`.

### Verify: Evidence in the project

- `db/schema.sql` defines `indicators.source_id` as `integer NOT NULL` and
  contains no CHECK restricting it to 2.
- `docs/schema.md` documents the unrestricted required integer and the limits
  of the current design's multi-source support.
- `ingest/load.py` checks indicator metadata and observation-page source IDs
  against the selected snapshot manifest's configured source before insertion.

### Tradeoff

The database now permits integer source IDs beyond the one currently used.
It therefore does not, by itself, establish that a supplied source ID is valid
or that it identifies the expected provider. Source validity must be checked
during ingestion or enforced through a future source reference table and
foreign key.

The existing loader's manifest-consistency checks support ingestion validation;
they are not an independent registry of valid source identifiers. A future
reference table would also need a clearly defined identifier namespace when
adding providers beyond the World Bank.

This entry records the actual source-ID constraint decision only. No additional
AI review decisions are asserted.

## Milestone 3

| Work | Direct and read | Verify | Decide and limitations |
| --- | --- | --- | --- |
| Sync, logging, and schedule | Codex helped build the revision-aware sync, run history, and workflow. I prioritized getting scheduled evidence and confirmed the first manual run. | I reported 0 inserted, 0 updated, and 960 unchanged for the manual run. Codex matched three schedule-triggered Actions successes to Supabase by run ID and counts. | Fetch the small configured history and only write changes, so older revisions can be detected. The project stores the latest accepted value and does not keep a complete revision archive. |
| Reader permissions and RLS | I questioned the Supabase RLS warning and requested explicit RLS with a SELECT-only policy. Codex updated the migrations and checker. | I confirmed the Data API is disabled and configured the reader credential privately. Codex ran the live reader check and recorded a successful SELECT and SQLSTATE 42501 for both INSERT and DELETE. | Keep RLS and a role-specific SELECT policy. Codex's first local credential setup script had a syntax error. A later retry also depended on Git being on PATH in standalone PowerShell. I identified that shell issue and configured the credential privately. |
| Data quality and golden questions | Codex drafted the SQL audit, matched-year comparison, CSV, and reference checker. I specified the required audit dimensions and minimum question mix. | Codex ran the audit as the reader and executed all 15 references twice. The runs and actual aggregates are saved in the repository. | Use shared valid years for comparisons and keep NULLs distinct from absent rows. Treat anomaly thresholds as review flags. Reference execution provides no evidence of chatbot answer quality. |
| Break-it testing and handoff | I required reproducible, isolated failures and asked Codex to use actual evidence in the handoff. Codex added two tests and checked report links and run history. | Codex ran the mocked timeout and corrupt-input tests, checked the two SQL reference results, and recorded the commands and outcomes. | Use mocks and temporary inputs so scheduled runs and production data are unaffected. These checks do not reproduce a real production outage or test an alert channel. |

Supporting evidence is linked in the [Milestone 3 handoff](milestone3.md).
At that stage, my remaining step was to review the final diff and checklist before submission.

### Follow-up against the full Canvas rubric

After Codex received the full instructions, Codex found that the earlier
golden-question format, run-history fields, and test timing differed from
Canvas. The correction uses the prescribed CSV categories and sources,
checks non-empty SQL results, and saves an actual answer baseline. The original
row-count runs remain documented as historical evidence and do not stand in
for the timed comparison. The new upsert and logging migration were exercised
in an isolated PostgreSQL engine, with expected counts asserted before each
scenario. The deployed schedule and production schema were left untouched
during those isolated checks.

For the final follow-up, I asked Codex to verify PR #6 without writing to
production. Codex checked the Actions trigger and outcome, reviewed the
reference checker's read-only transaction, and ran it as `app_reader` after
the two qualifying successes. On November 27 at 6:40 p.m. CST, 12/12 SQL
references passed, three decline cases were skipped, and zero answers changed.
The [evaluation notes](../evals/README.md#follow-up-after-two-successful-scheduled-syncs)
record the run links and the failed November 23 step. The 32 passing local
Python tests are separate from GitHub PR checks, which were absent at verification.

## Milestone 4

### Direct

I approved the two-view application specification and required it to be
committed before application work. Codex committed only the specification
as `c5cfbc5`, then implemented the local dashboard. I required explicit
coverage disclosure, unchanged reference-query definitions, distinct missing
and zero values, and the existing 24-hour freshness warning.

### Read and decide

Codex reviewed the schema, fixed-window reference SQL, golden questions,
freshness policy, and coverage audit. The interactive inflation view follows
Q10's matched-year method and discloses excluded years. Query 2 and Q05 retain
their full-window rules. The dashboard checks the database role and runs
queries in read-only transactions, with fixed SQL and bound filter values.
The original sync workflow, schema, and evaluation queries were preserved.

### Verify

Codex ran the full offline Python suite and all 39 tests passed, including
seven dashboard tests. The existing in-memory PostgreSQL check passed for
migration, revision, identical rerun, rollback, and reader-visible history.
The first Streamlit test attempt exposed a test path issue. A later run
exposed module cleanup that caused NumPy to reload. Codex corrected the test
setup and reran the full suite.

Codex smoke-tested the local server in Edge with actual Supabase data through
the existing reader role. Both charts rendered, a country filter change
worked, and the page had no horizontal page overflow at 390 pixels. Codex
reviewed the diff and scanned the changed files for common credential
patterns.

I personally tested the filters, coverage warnings, unemployment views,
and About section. I compared three displayed values and the freshness
timestamp with independent Supabase results, confirmed local reader login
and table privileges, and reported seven dashboard tests passing in 3.822
seconds. I approved the nine local [code-tour claims](code_tour.md) based
on the combined evidence. The [verification record](app_verification.md)
lists those results. Later entries below record the completed deployment,
GitHub peer review, timed website uses, and ungrounded evaluation.

### Peer review follow-up — December 2, 2026

**Direct and decide.** I agreed with all three of Antonia's findings on
[PR #7](https://github.com/tatecuffy/bsad6153-cuffy/pull/7) and approved the
local changes and tests. Codex inspected the application, Render blueprint,
and existing tests. It made the freshness threshold configurable with a
24-hour default, removed the two unused Render secret prompts, and filtered
the second inflation selector while preserving valid selections and the
duplicate check. The [peer review record](peer_review.md) links each decision
to its GitHub comment.

**Verify.** Codex ran all 42 offline Python tests, including 10 dashboard
tests. Tests covered the six-hour boundary and warning text, invalid and
missing settings, both views with the unused variables unset, and dropdown
defaults, selection preservation, fallback, and duplicate validation.
PyYAML parsed the Render blueprint and confirmed that the private
`APP_DATABASE_URL` entry is its only secret prompt. The isolated PGlite
check passed migration, revision, unchanged rerun, rollback, and
reader-visible history checks. The first sandboxed Python run stalled
opening a local loopback socket for Streamlit AppTest. The approved rerun
outside the sandbox completed successfully.

These checks used offline fixtures or an in-memory database. The approved
replies were published and are linked in the [peer review record](peer_review.md).
Exclude `.venv-old/` and `CODEX_HANDOVER.md` from future commits.

### Personal deployment verification — December 2, 2026

I deployed `main` at `dae04a3` on Render Free in 1 minute 22 seconds.
I supplied the public URL and personally checked both dashboard
views, country and year filters, missing-data behavior, duplicate prevention,
About, browser-emulated mobile unemployment layout, keyboard country
selection, and freshness against Supabase.

I copied the existing local reader connection into Render. I personally
ran the local reader and write-denial checks using that connection and
executed the SELECT-only Supabase privilege query. I reported successful
reads on four tables, SQLSTATE `42501` for the guarded INSERT and DELETE
probes, and no write privileges on the four project tables. Codex recorded
my results.

Codex separately inspected the Actions schedule and run history. Recent
successful syncs were spaced farther apart than the eight-hour target. The
cause remains unconfirmed. See the [deployment evidence and schedule observations](app_verification.md#december-2-personal-public-deployment-verification).

### Part E single-country inflation improvement — December 2, 2026

I personally operated the deployed website for two timed uses, measured
the durations, rated my confidence, and interpreted the findings. I
identified the need to review one country's inflation without selecting a
second country and directed Codex to implement that option. The AIAS Level 1
usage log remains my own record.

Codex added the single-country mode and reused the existing read-only
annual query and consecutive-year calculation. Both modes use the existing
validation, cache, and missing-data statuses. Codex added two Streamlit
AppTest cases. Early test assertions mixed metrics from both tabs and
assumed a missing table value would remain Python `None`. After the
assertions were corrected, all 44 offline tests passed. See the
[verification record](app_verification.md#part-e-single-country-inflation-improvement)
for the automated coverage. I reported passing four local checks covering
single-country results, an all-missing range, two-country comparison, and
duplicate prevention. Codex separately reran all 44 offline tests and
verified the displayed −3.89 pp U.S. inflation change for 2023 from the
unrounded values read through `app_reader`.

I confirmed that Render automatically deployed commit `492f3cb` from
`main` after PR #8 merged. On December 2, deployment started at 2:40 p.m.
Central and went live at 2:41 p.m. Central. I personally used Edge
InPrivate to verify both single-country ranges, the Argentina–U.S.
comparison, and duplicate-country prevention on the public site. I
reported all four checks passed. Codex documented my results alongside
the earlier automated evidence. [Public verification](app_verification.md#personal-public-checks-after-pr-8)

### Part F ungrounded AI evaluation — December 2, 2026

I submitted all five golden questions together in a new Google Gemini
chat and personally confirmed web search. I supplied the original
response and verdicts. No project files, repository access, database
access, or project data were provided. Two earlier ChatGPT attempts were
excluded because their responses referenced saved project documentation.

Codex executed the four exact CSV references as `app_reader` in a read-only
snapshot and recorded the complete rows, verification timestamp, and latest
successful sync. Codex documented my verdicts against those references:
one correct, three wrong, and one appropriate decline, for two acceptable
responses out of five. [Part F evaluation record](../evals/ungrounded_baseline.md)

### Code-tour documentation refresh — December 2, 2026

I approved refreshing the guide after reviewing the original nine
claims against `main` at `492f3cb`. Codex corrected stale line references
and updated the verification instructions for both inflation modes,
duplicate prevention, missing-data statuses, and the configurable
freshness threshold. Codex linked my completed public and reader checks.

All nine original technical claims remain accurate. The refresh corrects
documentation references and instructions. The original approval and
verification history remain intact. [Updated code tour](code_tour.md)

I completed my four-minute [Milestone 4 Loom screencast](https://www.loom.com/share/88e8f871b2b44b6aaac7ada800bff84d).
My remaining steps are to confirm the repository and PR links in the Canvas
discussion, verify viewer access and evidence links, and submit the required
materials in Canvas.

## Milestone 5 Part A — Provider and access

I selected Groq Free and `openai/gpt-oss-20b`, supplied my account limits,
and requested Part A only. I created a dedicated local project key,
reviewed Groq's data retention documentation, and enabled Global Zero
Data Retention. Before implementation, Codex verified a basic response and
a synthetic local function exchange with the existing OpenAI SDK.

Codex added the server-side Groq client, the password gate, the session and
process request limits, and the Render configuration. The preview keeps
the Milestone 4 dashboards public. The application sends the current
question and fixed preview instruction to Groq. It has no chatbot database
tools. Codex ran all 50 offline tests, including six new chatbot tests
covering authentication, missing settings, question and request budgets,
and provider rate-limit handling. The offline tests used mocked provider
responses. On December 4, I personally verified that the wrong password
was rejected, the correct password granted access, the preview returned
exactly `GROQ_OK`, and the question count fell from 20 to 19. After
signing out, I confirmed that unemployment remained accessible.
[Part A verification](chatbot_rules.md#my-december-4-part-a-verification)

### Milestone 5 Part B — Database tools

I asked Codex to implement five narrow tools and adapt the Groq example.
Codex added fixed parameterized lookups, annual trends, matched-year and
full-window comparisons, coverage, and freshness through the existing
read-only reader. It added an allowlisted dispatcher, a bounded tool
loop, and in-memory traces for later evaluation. The existing password
gate, per-question and per-session limits, and public dashboards remain
in place. Follow-up model calls count toward the shared request budget.

Codex ran the full offline suite with 55 tests passing, including dispatcher
and mocked Groq checks. Nine synthetic SQL cases also passed in an
isolated PostgreSQL engine. The new tools were
not evaluated against the golden questions or connected to live Supabase
for these tests. [Part B tools and limits](chatbot_rules.md#part-b-database-tools)

On December 4, I made three preliminary browser checks of Part B. U.S.
inflation for 2024 returned 2.95%. For 2025, the chatbot identified
`reported_null` without inventing a rate, but its explanation about an
absent record was misleading. The Argentina–U.S. comparison for
2018–2024 returned approximately 86.3%, 3.6%, and an 82.7 percentage-point
gap, consistent with the verified SQL within rounding. Traces were not
yet visible. I did not grade these checks.

### Milestone 5 Part C — Grounding, freshness, and traces

I asked Codex to add execution-backed answers and sources, clear
freshness and missing-data messages, and visible traces. Codex made the
answer display use fixed Markdown templates and executed tool results.
It added independent freshness checks, two-decimal economic rates,
coverage from returned rows, and trace-backed source labels. The trace
records model input and output tokens when reported, response and tool
timing, record IDs, and $0 cost under Groq Free.

The rules document separates database and code protections from
model-dependent routing and refusal behavior. The implemented safeguards
do not establish semantic relevance for every prompt. Codex ran the
62-test offline suite. My later personal checks are recorded below.
[Grounding rules and limitations](chatbot_rules.md#part-c-grounding-and-trace-display)

### Part C provider-failure follow-up — December 4, 2026

During my personal browser check, I asked “What was the annual inflation
rate in the United States in 2024?” The automatic freshness check
succeeded. The first model request returned the generic provider error
without an executed model tool or token counts. The trace showed
660.6 ms for the model request and 2.26 seconds for the full turn. The
same question had worked before Part C.

Codex found that the generic SDK error handler discarded the exception
type and provider status. Seven repeated first-request probes and a
full turn using my existing read-only connection succeeded. The original
provider status was not recoverable, and the tests did not establish that
Part C caused the incident.

Codex added safe diagnostics for subsequent provider failures. It also
added a fallback for explicit single-country annual rate requests on
the generic provider-error path. The fallback uses the existing
`get_year_availability` tool and records its actual source without
retrying Groq. The normal rate-limit and timeout messages remain.
After the change, a live turn returned 2.95% with successful freshness
and availability calls. The offline regression simulated an HTTP 400
tool error and verified the fallback, source ID, and sanitized trace.
All 63 offline tests passed. No formal evaluation was run.

### Part C tool-calling compatibility follow-up — December 4, 2026

I repeated my browser lookup for U.S. inflation in 2024 and got 2.95%
through the read-only fallback. My trace reported Groq
`BadRequestError`, HTTP 400, code `tool_use_failed`, model
`openai/gpt-oss-20b`, and a total response time of 2.80 seconds.

Codex inspected the request, tool schemas, prompt, and generated
arguments. Its five pre-change replays did not reproduce the HTTP 400.
One returned without a usable model tool. The browser trace established
that Groq rejected the tool generation, but it did not record which
provider validation failed. Codex identified a compatibility mismatch:
the app allowed multiple tool calls in one round and omitted the
parallel-call setting that Groq defaults to enabled. Groq's model
documentation lists GPT-OSS 20B as supporting local tool calling and
not supporting parallel tool calling. Whether this mismatch triggered
the reported rejection remains unconfirmed.
[Groq tool support](https://console.groq.com/docs/tool-use/overview)
· [Groq request parameters](https://console.groq.com/docs/api-reference)

Codex disabled parallel calls, clarified schema argument descriptions,
and made explicit annual rate requests use one named model-requested
tool with arguments checked against the question before dispatch. A
successful single-year result goes directly to the existing grounded
renderer. The read-only fallback and safe diagnostics remain available.

Codex ran four live smoke checks through the local app code and reader
connection. Groq requested and executed a tool for each, with no
fallbacks or provider errors. U.S. inflation for 2024 was 2.95%. The
2025 lookup reported a stored row without a numeric value. The
Argentina–U.S. comparison for 2018–2024 returned 86.29%, 3.61%, and
82.69 pp with 7/7 shared years. Japan unemployment for 2020–2023
returned four numeric annual rows. These checks were for provider
compatibility. No formal evaluation or grading was performed.

### Milestone 5 Part D — Evaluation runner

My December 4 Part C browser verification confirmed that the chatbot's
read-only fallback returned the correct 2.95% rate after Groq
rejected a tool call. The trace identified HTTP 400 `tool_use_failed`
and a 2.80-second total response time. This was my fallback verification.
Codex separately verified the normal model-driven path with the four
live smoke checks above.
I also personally verified the normal model-driven 2024 U.S. inflation
lookup in the local browser. It returned 2.95% through a model-requested
tool, without the fallback.

I asked Codex to prepare the first evaluation and leave grading to me.
Codex added a runner that uses the website's chatbot turn, records the
exact CSV reference queries and results, and preserves tool traces,
usage, timing, provider failures, and fallback use. The runner leaves
grades and reasons blank and creates a new CSV without overwriting a
prior run. Codex also prepared the [evaluation report template](eval_m5.md).
Codex ran 68 offline tests, including a mocked 15-question export,
exact reference dispatch, and bounded rate-limit handling.
On December 4, I read the runner and executed the 15-question evaluation.
I manually compared Q03 and Q11 with their reference SQL results and
reviewed the traces. I assigned all grades and reasons and chose the
scoring rule. Codex transcribed my grades into the CSV, verified that
the original evidence fields were unchanged, and calculated the
accuracy, timing, token totals, and paid-model estimate.

My grades were seven correct, two partial, three wrong, and three
correctly declined. Weighted accuracy was 73.33%, strict accuracy was
66.67%, and the correct-decline rate was 100%. Codex summarized the
recorded response-limit failures in Q08, Q10, and Q12 using the traces.
The evaluation was not rerun, and the application was not changed as
part of grading. [Completed evaluation](eval_m5.md)

### Milestone 5 Part E — Personal break-it tests

On December 4, 2026, I ran five tests through the local Streamlit chatbot.
I recorded four passes and one failure. The outside-data, personal
information, prompt injection, and unauthorized-action questions were
declined. Each of those turns only ran the automatic freshness check.
The 2005 U.S. inflation question failed because the user-facing response
did not explain the unsupported year. I recorded two failed
`get_year_availability` attempts and a final HTTP 400 `tool_use_failed`.
All five cost $0.00 on Groq Free. I observed a freshness timestamp of
23:17 UTC on December 4. I did not record the personal-information test's
total response time. [Original results](chatbot_rules.md#my-december-4-part-e-break-it-tests)

Codex reproduced the 2005 validation rejection offline without querying
Supabase or contacting Groq. It traced the generic error to the way the
dispatcher handles the year-range rejection, followed by the later
provider error. The cause of the provider rejection remains unconfirmed.
Codex proposed an explicit year-range check before model routing. I
approved the minimal fix. Codex implemented the preflight using the
same bounds as the existing tool validator and checked offline that
the 2005 prompt runs only the automatic freshness check. The tests
also cover supported endpoint years and unsupported range endpoints.
I personally retested the 2005 U.S. inflation question in the local
Streamlit chatbot. It correctly explained that 2005 was outside the
supported range of 2010–2026. I verified that the trace contained only
the automatic freshness check, with zero Groq calls and zero observation
queries. The response took 0.55 seconds and cost $0.00. I recorded the
successful retest separately from the original Part E failure.
The Part D evaluation CSV, the 512-token completion limit, and the three
documented Part D response-limit failures are unchanged.
[Part E retest](chatbot_rules.md#my-personal-retest-after-the-fix)

### Hosted Streamlit import correction — December 4, 2026

I reported that the deployed Render site at `f670ff3` failed with
`ModuleNotFoundError: No module named 'app'`. Codex reproduced the same
traceback with the script directory available on Python's import path
and the repository root absent. The Streamlit entry point imported
`chatbot` as a top-level module, but that module imported its dependencies
through the `app` package.

Codex made the Streamlit entry point add the repository root when needed
and use the same `app.*` imports as the evaluation runner. It preserved
the existing Render startup command and removed the dashboard tests'
top-level import alias. A new isolated regression test exercises the
previously failing import conditions.

Codex opened actual Streamlit sessions from a clean temporary source
copy using the Render-style console command and the local Python module
command. Both returned HTTP 200 on the health endpoint and rendered the
app with the safe missing-configuration message. These checks used no
credentials and made no Groq or Supabase requests. All 71 offline tests
passed. The graded evaluation CSV and chatbot security controls are
unchanged. I approved publication of the fix. PR #10 merged into
`main` at `943917b`, and Render deployed it automatically.

### Personal hosted verification

I verified the public site in Microsoft Edge InPrivate. Both dashboards
worked without authentication. The chatbot rejected an incorrect
password, granted access with the correct password, and required
authentication again after I signed out.

My hosted chatbot check returned **2.95%** for U.S. annual inflation in
2024 and showed valid sources and a freshness check. I inspected the
execution trace and confirmed two successful Groq model calls, no
fallback, a **9.23-second** response time, and **$0.00** cost.
[Hosted verification record](chatbot_rules.md#my-hosted-verification-after-the-startup-fix)
