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
