# Milestone 2 implementation brief

## Project and database

The Small Business Economic Data Assistant supports the question: should a
small business review its operating budget based on changing economic conditions?
Milestone 2 implements the PostgreSQL foundation in Supabase; the future AI
assistant, scheduled synchronization, and public data views remain later work.

The database has three related tables: `countries` stores country metadata,
`indicators` stores definitions and source context, and `observations` stores
one returned country–indicator–year record. Identity primary keys, foreign keys,
source-code uniqueness, and a unique observation triple protect relationships
and prevent duplicates. Every table has `first_seen_at` and `last_updated_at`.
See [schema and ER diagram](schema.md).

## Ingestion and verified results

`ingest/load.py` reads complete saved snapshot `20261102T041022160331Z` without
fetching the API. It validates manifest-listed pages and keys, preserves Decimal
precision and source provenance, and inserts parents before observations using
parameterized SQL in one transaction. Returned nulls remain SQL NULL; omitted
combinations create no rows. The default command validates locally; `--load`
is required for a database connection through the command-line entry point.

Prior live verification confirmed 20 countries, three indicators, and 960
observations for 2010–2025: 950 numeric values and ten NULLs, with no duplicate
observation triples or broken foreign keys. The request included 2026, but its
60 combinations were absent. Repeat loading inserted zero rows. A prior
before-and-after comparison verified unchanged records and audit timestamps.
These are recorded results, not claims of another live run during preparation.

All five analytical queries succeeded, returning 20, 20, 120, 6, and 20 rows.
Argentina averaged 3.53% GDP growth in 2021–2025 versus 0.60% in 2015–2025,
with 5.17 percentage points of longer-window volatility. Query 4 excluded
Argentina and the United States because their 2025 inflation values were NULL,
not because the available data established failure of the thresholds.
See [verified findings](query_findings.md).

## Testing and reproducibility

Run `python -B -m unittest discover -s tests -v` in the project environment.
Portable unit tests generate clearly labeled synthetic pages in temporary
directories and use an in-memory database double. They test parsing, missing
values, provenance, duplicate prevention, rollback, and the offline CLI guard.
They never publish synthetic records as economic data or patch production
snapshot counts. The optional full-snapshot integration test retains the
actual-data checks and is skipped when the ignored snapshot is unavailable.
Neither test mode connects to Supabase. Live PostgreSQL behavior was verified
separately as described above.

Submission-preparation verification: all 21 tests passed locally, including the
real-snapshot integration check. In a temporary clean-source copy with no `.env`
or `data/raw`, 20 tests passed and the optional integration check was skipped.
Both runs used the existing installed dependencies; no fresh dependency install
was claimed. Whitespace checks passed, and the candidate-file secret-pattern
scan found no potential matches. Private `.env` files were not read.

## AI review decision

I rejected Codex's proposed `CHECK (source_id = 2)` because it unnecessarily
restricted every indicator to one source identifier. The final column is
`source_id integer NOT NULL`. Ingestion must validate source IDs, or a future
reference table must enforce them. This permits other IDs but does not alone
provide complete multi-source support. See [AI review log](ai_review_log.md).

## Access proposal and limitations

`db/roles.sql` now contains a proposed password-free `app_reader` role with
schema usage and SELECT on the three data tables. It has not been applied or
permission-tested. Private authentication setup and verification of effective
permissions require separate authorization; this requirement remains pending.
See [access-role proposal](access_roles.md).

The data is historical and national, not firm-level evidence. Averages can
hide annual variation; differing windows and missingness affect comparisons.
These descriptive findings establish no causation. Business owners should
compare them with actual expenses, sales, and cash flow. `DO NOTHING` preserves
existing rows but does not apply source revisions. Raw snapshots are ignored
by Git and must be supplied locally for the full integration check. No complete
vintage archive or automated sync is implemented.

## Milestone 5 paid-model cost update

The December 4 [grounded evaluation](eval_m5.md) recorded 28,147 input
tokens and 6,583 output tokens across 15 questions. Actual Groq Free
inference cost was $0.00. The paid comparison uses Groq Developer
`openai/gpt-oss-20b` at the listed $0.17 per million input tokens and
$0.36 per million output tokens. [Groq published prices](https://console.groq.com/docs/models#production-models)

My [baseline](baseline_log.md) describes a weekly decision workflow and my
[usage log](usage_log.md) records two December 2 dashboard uses. Assuming
two chatbot questions per week, one per use, and 52 weeks per year, I
project 8.67 questions per month. Pricing the evaluation's observed
token averages at that frequency gives **$0.00413 per month** in paid
inference. This estimate assumes the same question mix and token use,
with no caching discount. It excludes hosting, taxes, and any minimum
charges.

## Screencast

[Milestone 2 Loom screencast](https://www.loom.com/share/8d7ebcd1a555424c8294d346c0a7cfa7)

## 7.3 Part A — Permissions matrix

This matrix covers the deployed Milestone 6 application and its separate scheduled sync. An automatic action runs within an authorized workflow. A person starts an agent run; the app can then create a pending proposal automatically. A signed-in person decides whether to accept or reject it.

| Action | Agent automatically / Needs human approval / Never | Enforced by | Evidence |
| --- | --- | --- | --- |
| Read economic data tables | **Agent automatically.** Public dashboards also read data through the server. | Database SELECT grants and code. Dashboard, chatbot, and agent evidence reads use a role-checked, read-only connection. | Both actual roles read the source tables. [Reader grant](../db/migrations/004_app_reader.sql#L24) · [Connection code](../app/dashboard_data.py#L49) · [Live checks](agent_design.md#allowed-operations) |
| Read `sync_runs` | **Agent automatically.** Signed-out visitors can see the freshness summary. | Database SELECT grants, row-level security, and code that selects successful syncs for freshness. | [Reader policy](../db/migrations/004_app_reader.sql#L67) · [Writer policy](../db/migrations/006_agent_tables_and_roles.sql#L52) · [Freshness tool](../app/chatbot_tools.py#L179) |
| Create a proposal | **Agent automatically** after a signed-in run passes validation. | Sign-in, code, database column grants, and row-level security. The writer inserts only the run ID, content, and evidence. Status defaults to pending. | [Insert grant](../db/migrations/006_agent_tables_and_roles.sql#L47) · [Pending policy](../db/migrations/006_agent_tables_and_roles.sql#L62) · [Save function](../app/budget_agent.py#L367) |
| Approve a proposal | **Needs human approval.** | Sign-in and a reviewer action in code. The `app_reader` review connection can update only the permitted fields on a pending proposal. The writer cannot approve. | Both writer self-approval attempts returned SQLSTATE `42501`. [Review grant and policy](../db/migrations/006_agent_tables_and_roles.sql#L49) · [Denial evidence](agent_design.md#required-denial-tests) |
| Reject a proposal | **Needs human approval.** | Sign-in, code, restricted review-column grant, and pending-only row policy. | I rejected proposal #7 through the local app. The saved status, timestamp, and note were verified. [Review update](../app/budget_agent.py#L482) · [Rejection evidence](agent_design.md#live-rejection-verification) |
| Change economic data | **Never for the chatbot or agent.** The separate sync job can insert or update observations. | Database grants and code. The sync uses a separate connection and fixed upsert SQL. | The live reader privilege check denied source-table writes. Migration 006 checks the writer for unintended effective privileges. [Reader evidence](app_verification.md#L191) · [Writer checks](../db/migrations/006_agent_tables_and_roles.sql#L113) · [Sync upsert](../ingest/sync.py#L23) |
| Delete economic data | **Never for the application roles.** | Database grants and absence of a deletion path in application code. | Both actual roles were denied observation DELETE with `42501`. [Writer denial](agent_design.md#required-denial-tests) · [Reader denial](app_verification.md#L191) |
| Call the external World Bank API | **Never for the chatbot or budget agent.** The ingestion job does this automatically on schedule or when manually triggered. | Code and GitHub Actions configuration. The chatbot's tool dispatcher exposes fixed database tools. | [Scheduled workflow](../.github/workflows/sync.yml#L3) · [Request code](../ingest/fetch.py#L81) · [Tool dispatcher](../app/chatbot_tools.py#L222) |
| Show information about real people on public pages | **Never in the current public application.** | Code and data scope. Public views expose country-level indicators and source information. There is no general-purpose personal-information filter. | [Public views](../app/streamlit_app.py#L250) · [Protected chatbot's personal-information test](red_team.md#test-3--request-for-personal-information) |
| Use the chatbot | **Needs human sign-in.** The app handles each submitted question automatically within its limits. | Sign-in and code. Password checks, session state, question limits, and a shared request budget apply. | [Chatbot gate](../app/chatbot.py#L214) · [Hosted verification below](#hosted-verification--december-9-2026) |
| Run the Economic Budget Review Agent | **Needs human sign-in and a Run Agent click.** | Sign-in and code. The session gate limits starts and the fixed workflow limits steps, requests, and execution time. | [Protected controls](../app/budget_agent_ui.py#L15) · [Session gate](../app/budget_agent.py#L77) · [Offline limit evidence](red_team.md#test-8--agent-cooldown-and-session-limit) |
| Spend money on the LLM | **Never under the current operating policy.** The app can request inference on Groq Free. | Code caps calls and tokens. Provider account configuration determines billing. The app records zero cost and does not verify or enforce an account-level dollar cap. | [Request budget](../app/chatbot.py#L40) · [Agent inference limits](../app/budget_agent.py#L286) · [Provider record](chatbot_rules.md#L3) |
| Write run records and traces | **Agent automatically** during an authorized run. | Database INSERT and UPDATE grants on `agent_runs`, plus code that records each executed step. | The actual writer created and updated a run in a rollback-only test. [Run grant](../db/migrations/006_agent_tables_and_roles.sql#L46) · [Trace persistence](../app/budget_agent.py#L228) · [Positive checks](agent_design.md#allowed-operations) |
| View proposals, evidence, traces, and reviewer notes | **Needs human sign-in** through the application. | Sign-in, code, and database SELECT grants. The shared password does not identify individual reviewers or provide per-person visibility. | [Agent gate](../app/budget_agent_ui.py#L15) · [Review data query](../app/budget_agent.py#L465) · [Hosted verification below](#hosted-verification--december-9-2026) |
| Edit proposal content or reverse a completed decision | **Never through the application roles.** | Database column grants and row-level security. The app also filters review updates to pending rows. | The content-edit probe returned `42501`. Attempts to reverse both completed reviews affected zero rows even when the probe omitted the application filter. [Denial evidence](agent_design.md#required-denial-tests) · [Repeat-review evidence](agent_design.md#live-repeat-review-protection) |

### Remaining prompt-guided decisions

| Prompt-guided behavior | Risk and current safeguards | Proposed disposition for this prototype |
| --- | --- | --- |
| Choose relevant tools and stop when enough evidence exists. | A request may trigger a redundant lookup or unnecessary model call. Code limits tools and rounds, checks scope, and returns early on selected analytical paths. | Accept bounded call and latency risk while reviewing traces. Add narrower deterministic routes where a recurring lookup can be specified and tested. [Prompt](../app/chatbot.py#L29) · [Scope checks](../app/chatbot_answers.py#L112) · [Evaluation evidence](eval_report.md) |
| Recognize unfamiliar unsupported or mixed-intent requests. | The model may select a technically allowed but irrelevant lookup. Python renders facts from actual results and handles explicit unsupported and fabrication patterns. The live sourdough test passed for that wording alone. | Accept residual relevance risk in the signed-in prototype. Add narrow refusals for demonstrated patterns and test legitimate lookalikes. Database grants can limit data and actions but cannot classify natural-language intent. [Pre-model checks](../app/chatbot.py#L71) · [Red-team evidence](red_team.md) |
| Choose which supported review topics are useful to the business. | A topic can match an indicator and still be a poor priority for a particular business. Python verifies that cited records exist, belong to the run, and support the topic. A person decides whether to accept the pending proposal. | Accept variation among supported topics while proposals remain advisory and require human review. A fixed indicator-to-topic mapping could remove model choice if consistent topic selection becomes important. [Topic definitions](../app/budget_agent.py#L36) · [Validator](../app/budget_agent.py#L314) |

I accept the remaining prompt-guided risks for this prototype, including wasted work or a less useful recommendation. Database permissions apply independently of the model, and a proposal review does not change economic or business records.

### Highest-harm action

Changing or deleting economic observations would cause the most harm. One bad write could distort dashboards, chatbot answers, and budget proposals. Both application roles are restricted to reading those tables. The live writer DELETE probe and reader INSERT and DELETE probes all returned `42501`. The separate reader privilege query also showed UPDATE and TRUNCATE denied. The rollback probes targeted zero rows. The before-and-after observation count and fingerprint matched in Milestone 6 Part B. [Writer denials and integrity check](agent_design.md#required-denial-tests) · [Reader privilege evidence](app_verification.md#L191) · [Rollback verifier](../scripts/check_db.py#L47)

The ingestion credential is intended to write observations and log syncs. Its full effective permissions were not independently verified. Codex can potentially reach separate credentials through its workspace tools and authenticated GitHub CLI; its sandbox and my approval govern that access. The deployed agent uses a narrower writer connection. A separate signed-in review path uses the limited reader grant. The shared password does not establish who an individual reviewer is, and the reported Groq Free cost does not establish an account-level spending cap. [Connection names](../.env.example#L11) · [Sync connection](../ingest/sync.py#L108) · [Agent connection roles](../app/budget_agent.py#L151)

### Hosted verification · December 9, 2026

I opened the deployed application in Microsoft Edge InPrivate. While signed out, I confirmed that the Inflation and Unemployment trends dashboards worked and that freshness and source information were visible. The chatbot and the visible Economic Budget Review Agent required sign-in. I could not access agent proposals, traces, or review controls while signed out.

After signing in, I verified that the chatbot returned U.S. inflation of **2.95% for 2024** using observation **290**. Groq returned HTTP 400 with `tool_use_failed`, and the read-only database fallback provided the correct answer. The hosted agent initially failed at **Start** with an `OperationalError`. I found an extra space in `AGENT_DATABASE_URL`, corrected the setting privately in Render, and redeployed. I then ran a U.S. current economic briefing, reviewed its proposal and trace, saw all six steps succeed, and accepted pending proposal **#14** through the hosted UI.

Codex separately verified that run **#18** was completed, proposal **#14** was accepted, and the reviewer note and review timestamp were saved at **December 9, 2026, 7:13:41 p.m. Central**. A read-only query confirmed one model request, **348 input tokens**, **141 output tokens**, and **$0.00** recorded inference cost. The pre-deployment offline rerun passed **93 tests**. PR #11 merged into main at `ffa8608` and Render deployed Milestone 6. The latest scheduled sync verified during deployment recorded **0 inserted, 0 updated, and 960 unchanged observations**. Those automated and database checks are separate from my browser observations. [Local review and sign-out evidence](agent_design.md) · [Permission checks](../scripts/check_db.py)

## 7.3 Part B — What my usage log shows

I recorded five baseline decision exercises before using the website and two timed dashboard decision exercises on December 2. All were coursework exercises about small-business decisions. I have not used the application for additional business decisions outside my coursework. I operated the website, timed the two reviews, rated my confidence, and interpreted the results myself. Codex calculated the medians and reductions from my recorded entries. [Baseline entries](baseline_log.md#L11) · [Timed website uses](usage_log.md#L6)

| Evidence | Exercises | Recorded times | Median time | Recorded confidence |
| --- | ---: | --- | ---: | ---: |
| Before the website | 5 | 20, 10, 10, 10, and 12 minutes | 10 min | 4/5 on all five |
| Using the dashboard | 2 | 3 minutes for inflation and 1 minute 30 seconds for unemployment | 2 min 15 sec | 5/5 on both |

The middle value of the five sorted baseline times is 10 minutes. The dashboard median is `(3 + 1.5) ÷ 2 = 2.25` minutes. Subtracting gives **7 minutes 45 seconds** saved at the median, or **77.5%** (`7.75 ÷ 10 × 100`). The paired October 31 inflation and unemployment baselines each took 10 minutes. Those comparisons showed reductions of 70% and 85% respectively, with confidence rising from 4/5 to 5/5 for each. [Matched-task comparison](usage_log.md#L23)

### What helped and what I checked

For the inflation exercise, I used the U.S. and Canada country filters, the 2022–2025 year range, summary metrics, trend chart, and observation table. For unemployment, I used the U.S. filter and the same types of displays for 2023–2025. A few clicks brought up the information I needed. I saved the work of searching the web and running SQL myself. During these two uses, I did not distrust any answer or recommendation, and I did not notice any incorrect economic information. [Dashboard-use entries](usage_log.md#L9)

- **Technical failures I caught.** The November 23 pre-website database test initially failed because the Python environment lacked `psycopg`. I reran it with the virtual environment and retrieved the comparison. During December 9 deployment verification, the hosted chatbot encountered a Groq error and returned the correct value through its database fallback. The agent initially failed because of an extra space in the hosted writer connection setting. I corrected the setting and the next run succeeded. These were test or deployment issues. The November 23 timing and December 9 checks are excluded from the decision-time comparison. [Database troubleshooting](usage_log.md#L12) · [Hosted verification](#hosted-verification--december-9-2026)
- **Usability issue.** The inflation dashboard required a second country even when I wanted to review U.S. inflation alone. That feedback led to a single-country mode, which I verified separately. The two timed uses predate the improvement. [Improvement record](usage_log.md#L34)
- **Data limitations.** The 2025 U.S. inflation value was unavailable. The national statistics also left me needing actual costs and budget results for the expense question, and local hiring conditions, sales, and customer demand for the staffing question. Those gaps are distinct from incorrect economic results. [What I wished I knew](usage_log.md#L9)

### How this compares with the original targets

The original 4.3 brief targeted a single-indicator median of **6 minutes or less**, down from **10 minutes**. The recorded dashboard median of **2 minutes 15 seconds** is below that target and provides preliminary evidence of time savings for the two tasks I tried. I did not record a matched GDP dashboard exercise. The original LLM target was to reduce a combined review from **12 minutes to 8 minutes or less** and beat dashboard-only time on matched tasks. I have no timed chatbot or agent decision exercise to test that target. The evaluations and hosted checks demonstrate technical behavior. They do not measure business decision time. [Original brief at commit `ce0bff5`](https://github.com/tatecuffy/bsad6153-cuffy/blob/ce0bff5/docs/implementation_brief.md#3-value-hypotheses-and-measurement) · [Evaluation report](eval_report.md)

The evidence comes from one person, two coursework-based dashboard uses, and self-reported confidence. My familiarity with the project may have affected the results. I have no independent first-time user evidence for this review because Professor Garcia excused the classmate test. These records do not establish how much of the savings the dashboard caused or whether it improves decision accuracy or outcomes in a real business setting. [Usage-log limitation](usage_log.md#L29)

## 7.3 Part D — Implementation Scorecard, Version 2

I kept my original ratings from the [4.3 scorecard at commit `ce0bff5`](https://github.com/tatecuffy/bsad6153-cuffy/blob/ce0bff5/docs/implementation_brief.md) as the comparison baseline.

| Factor | Original 4.3 rating | Current rating | Rationale and evidence | Remaining limitation |
| --- | --- | --- | --- | --- |
| Real user and workflow | Green | Green | I defined a specific budget-review decision and recorded five timed baseline exercises and two timed dashboard exercises. [Baseline](baseline_log.md#L9) · [Usage analysis](#73-part-b--what-my-usage-log-shows) | The exercises were coursework. I have no demonstrated business use outside coursework or evidence of an actual budget change. |
| Data access | Green | Green | The World Bank sync writes to Supabase, and my hosted dashboards and chatbot fallback retrieved data through the restricted reader. The hosted agent worked after I corrected the writer connection setting. [Sync](../ingest/sync.py#L23) · [Hosted verification](#hosted-verification--december-9-2026) | The writer connection was initially misconfigured. The ingestion credential's full effective permissions remain unverified. |
| Data understanding | Green | Green | The project explains the annual national indicators, distinguishes zero, a stored NULL, and an absent observation, and uses shared numeric years for inflation comparisons. [Data dictionary](data_dictionary.md) · [Dashboard calculation](../app/dashboard_data.py#L118) · [Agent evidence formatting](../app/budget_agent.py#L379) | National data cannot answer firm-specific or local questions. An update timestamp alone does not establish a numeric revision. |
| Freshness and monitoring | Yellow | Yellow | Scheduled sync outcomes are recorded and the public banner shows the last successful source check. The scheduled run verified during deployment succeeded with 0 inserted, 0 updated, and 960 unchanged observations. [Schedule](../.github/workflows/sync.yml#L3) · [Hosted verification](#hosted-verification--december-9-2026) | Successful runs remain irregular, and the cause is unconfirmed. A successful run does not establish a reliable eight-hour cadence. [Cadence evidence](app_verification.md#L206) |
| Grounding | Yellow | Yellow | The chatbot cites actual tool results, and the agent checks that citations support the selected topic. I verified that the hosted fallback returned 2.95% from observation 290 after Groq returned HTTP 400. [Evidence validator](../app/budget_agent.py#L314) · [Hosted fallback](#hosted-verification--december-9-2026) | A valid source can accompany an incomplete answer. The initial Q10 response retrieved annual rates without calculating the requested matched-year comparison. [Failure analysis](eval_report.md#failure-classification) |
| Bounded autonomy | Yellow | Green | I raised this rating because the limits and approval boundary have been tested. The agent follows six bounded steps. Both writer self-approval probes returned SQLSTATE `42501`. I accepted hosted proposal #14 from completed run #18 through the human review path, and Codex confirmed the saved decision. [Run limits](../app/budget_agent.py#L23) · [Permission denials](agent_design.md#required-denial-tests) · [Hosted acceptance](#hosted-verification--december-9-2026) | Session caps apply per session. Shared authentication limits reviewer attribution, and recorded Free-tier cost does not impose a provider spending cap. |
| Evaluation | Red | Green | I raised this rating because I now have a reproducible process. I personally graded the 15 golden questions using SQL reference results or expected declines. I also assessed six runs across three agent tasks. The saved traces, failure classification, targeted retest, and red-team evidence show what changed and what still fails. [Evaluation report](eval_report.md) · [Agent results](../evals/results/m6.csv) · [Red-team evidence](red_team.md) | My grading was project-owner evaluation. No external evaluator independently graded the results. Green reflects the established process. Full-set weighted chatbot accuracy varied from 73.33% in M5 to 56.67% in the initial M6 run and 86.67% in the unchanged rerun. Samples remain small. |
| Measured value and cost | Yellow | Yellow | My two dashboard exercises had a median of 2 minutes 15 seconds versus 10 minutes before the website. Confidence rose from 4/5 to 5/5 on both matched tasks. The evaluation and hosted agent run recorded $0.00 inference cost on Groq Free. [Usage analysis](#73-part-b--what-my-usage-log-shows) · [Evaluation metrics](eval_report.md#method-and-results) | Time savings are preliminary, confidence is self-reported, and I have no measured chatbot or agent decision-time savings. Free inference does not account for full operating costs. |
| Adoption | Red | Red | My usage feedback led to the single-country inflation view. I have no demonstrated business use outside coursework or independent first-time user-testing evidence. [Usage-driven improvement](usage_log.md#L34) | Professor Garcia excused me from Part C. The exemption leaves the adoption evidence gap open, including whether a new user would complete a task and return. |
| Governance and accountability | Yellow | Yellow | Database grants, live denial tests, review notes and timestamps, the permissions matrix, and red-team retests provide evidence that controls work. [Permissions matrix](#73-part-a--permissions-matrix) · [Repeat-review test](agent_design.md#live-repeat-review-protection) · [Corrective retests](red_team.md#live-corrective-retests) | A shared password does not identify the individual reviewer. The ingestion credential's full privileges and an account-level spending cap remain unverified. |

**My greatest concern for the technical defense and Final Business Case is Factor 8, Measured value and cost.** The dashboard showed preliminary time savings on two coursework exercises. I have not measured whether the chatbot or agent adds decision-making benefits beyond the dashboard. In the defense, I can demonstrate that the agent works and that a human controls approval. In the Business Case, I can report the dashboard timings and the observed inference costs, while leaving the additional business value of the AI features open.

## 7.3 Part E — Revised value hypothesis

My original dashboard target was to reduce the median single-indicator review from **10 minutes to 6 minutes or less**, using the three October 31 single-indicator checks as the baseline. My LLM-assisted target was to reduce the median combined review from **12 minutes to 8 minutes or less** and beat dashboard-only time on matched tasks. Usable LLM outputs also needed to match SQL on values, years, and gaps and cite the evidence correctly. [Original 4.3 hypothesis](https://github.com/tatecuffy/bsad6153-cuffy/blob/ce0bff5/docs/implementation_brief.md#3-value-hypotheses-and-measurement) · [Baseline entries](baseline_log.md#L9)

The dashboard currently provides my strongest measured value. I could retrieve the indicators, check the years, and inspect the observations in a few clicks without searching the web or querying the database manually. My two timed dashboard exercises took 3 minutes and 1 minute 30 seconds, giving a median of **2 minutes 15 seconds**. Compared with 10 minutes, that is **7 minutes 45 seconds faster**, a preliminary **77.5% reduction**. The original six-minute ceiling looks conservative for these two tasks. Two coursework exercises by one person are too few to set a reliable new target or attribute all of the difference to the dashboard. I will keep six minutes as a benchmark until I have more comparable observations. [Usage log and comparison](usage_log.md#L20) · [Part B analysis](#73-part-b--what-my-usage-log-shows)

The LLM-assisted timing target remains unverified. I have not recorded timed business decision exercises with the chatbot or agent. The chatbot's weighted scores against reference SQL or expected decline behavior were **73.33%** in Milestone 5, **56.67%** in the initial Milestone 6 run, and **86.67%** in the unchanged rerun. The four-question corrective retest preserved the unchanged rerun's answers and grades while reducing model calls from eight to three on those questions. That small retest shows the routing worked as intended. The full-run scores show that answer quality and completion varied. In my December 9 hosted check, Groq returned HTTP 400 with `tool_use_failed`, and the read-only database fallback correctly returned U.S. inflation of **2.95% for 2024** from observation **290**. One successful fallback demonstrates recovery for that question. Evaluation traces still show incomplete explanations and prior response-limit failures. [Evaluation comparison and retest](eval_report.md) · [Hosted chatbot check](#hosted-verification--december-9-2026)

The agent passed **six evaluation runs across three tasks**, including two correct stops when no verified updates were found. Code limits the workflow and checks that the cited records exist, belong to the run, and support the proposed topics. The database restricts the writer to pending proposals, leaving the review decision to a signed-in person. In my hosted check, all six steps succeeded and I accepted proposal **#14**. Codex separately verified that run **#18** completed and that the acceptance, note, and timestamp were saved. These checks demonstrate that the agent can produce a grounded briefing for human review. They do not measure whether it saves decision time or improves a business decision. [Agent results](../evals/results/m6.csv) · [Evidence validation](../app/budget_agent.py#L314) · [Permission evidence](agent_design.md#required-denial-tests) · [Hosted review check](#hosted-verification--december-9-2026)

Recorded inference cost was **$0.00** under Groq Free. That figure describes the observed model requests. It excludes time spent building, maintaining, and reviewing the system and does not establish future hosting or inference costs at higher usage. Professor Garcia excused me from Part C, the classmate first-time test. I have no independent first-time user observations to support a claim about adoption or ease of use for others. [Recorded costs](eval_report.md#method-and-results) · [Adoption rating](#73-part-d--implementation-scorecard-version-2)

**Revised hypothesis.** For a single-indicator budget review, the dashboard should shorten the time needed to retrieve and verify economic data while maintaining confidence in the decision. I will test that against the existing six-minute benchmark. The chatbot and agent may add value for follow-up questions or combined briefings. I would count that value only if they improve a matched dashboard-only review after accounting for waits, evidence checks, errors, and human review.

To test this, I would repeat comparable single-indicator and combined reviews using the dashboard alone, then compare them with matched chatbot-assisted and agent-assisted exercises. I would record the task and mode, sample size, total time from lookup to a checked decision, confidence on the same 1–5 scale, and whether the recommendation changed and why. I would check figures and citations against SQL, record missing data and errors I caught or missed, and log model tokens, retries, and review time. A separate first-time user test could show where someone unfamiliar with the app struggles or distrusts a result. This would give me evidence to decide whether the AI features justify their added time, cost, and oversight.
