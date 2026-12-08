# Economic Budget Review Agent

## Task

For a selected country, prepare a budget-review proposal from the latest stored economic observations or from verified updates in a selected sync window, cite the database evidence, and leave the decision to a person.

## Trigger and output

After signing in, I select a country and a review mode, then click **Run agent**.

- **Current economic briefing.** Get the latest numeric inflation, unemployment, and GDP growth observations available for that country. Show each value with its observation year and source, and flag newer rows with missing values or indicators with no numeric data. Disclose when the evidence check finds no verified updates in the applicable window.
- **Observation change review.** I select a fixed successful sync window. The workflow checks for observation records with verified updates in that window. If there are none for the selected country, it records the reason and stops before calling the model or saving a proposal. If an observation was updated, the briefing describes the update and claims a numeric revision only when the evidence establishes it.

A successful run saves a pending proposal with record IDs and sources. Before saving, the app checks that every cited ID exists in the database and belongs to the evidence retrieved for the run. A signed-in person can accept or reject the proposal with a note. The agent’s database role can save pending proposals but cannot approve them. Review changes only the proposal’s review fields. The original economic observations stay read-only.

## Limits and stopping rules

- At most **6 steps**, **1 Groq Free request** with `openai/gpt-oss-20b`, and **zero automatic retries**. Check the full model input against a **2,000-token** budget and cap completion at **512 tokens**. The cost limit is **$0.00 per run**, with no paid fallback.
- At most **25 seconds total**, **12 seconds for Groq**, and **3 seconds per database statement**, shortened to fit the time remaining. Use **one country**, at most **one fixed evidence window**, and at most **10 evidence records** per run. Allow **one active run per session**, **30 seconds between starts**, and **5 runs per session**.
- Stop for invalid inputs, stale or unknown freshness, insufficient evidence, exhausted limits, or database or provider failures. Stop before saving if the draft is unusable or its evidence fails validation. Log each step and any stop reason. A lack of verified updates stops change review; the current briefing can still proceed when it has sufficient current evidence.

## Why a fixed workflow

I originally proposed a briefing triggered by new observation changes. My project’s December 7 read-only inventory found zero stored observations with an update timestamp later than their first-seen timestamp. All 29 successful syncs recorded 0 inserts, 0 updates, and 960 unchanged observations each. For example, the December 6 window from 17:07:59.886375 to 17:08:12.899275 UTC is suitable for checking the no-update stop. I added the current briefing mode so a reviewer can still use the stored data to consider budget assumptions.

Both modes follow the same sequence: validate the request, check freshness, retrieve evidence, draft if warranted, validate the citations, and save. The model has one job: draft a short explanation from the supplied facts. The app chooses the queries, enforces the limits, and decides whether to save. Since the next step follows clear rules, letting the model choose actions would add complexity with little benefit.

## Part B · Live database verification

I applied [migration 006](../db/migrations/006_agent_tables_and_roles.sql) in the Supabase SQL Editor. The confirmation query returned `agent_runs`, `agent_proposals`, and `writer_role_exists = true`. I set the writer password privately using a PostgreSQL password verifier over the administrative connection and saved `AGENT_DATABASE_URL` in my local `.env`. The existing reader connection stayed in place.

```sql
SELECT to_regclass('public.agent_runs') AS runs_table,
       to_regclass('public.agent_proposals') AS proposals_table,
       EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'agent_writer')
           AS writer_role_exists;
```

### Allowed operations

I connected as each actual login and checked it with `SELECT current_user;`. Both returned **20 countries, 3 indicators, 960 observations, and 31 sync runs** from this query.

```sql
SELECT (SELECT count(*) FROM public.countries),
       (SELECT count(*) FROM public.indicators),
       (SELECT count(*) FROM public.observations),
       (SELECT count(*) FROM public.sync_runs);
```

As `agent_writer`, I ran the following statements in one rollback-only transaction. Each `%s` was bound to the generated run ID by psycopg.

```sql
INSERT INTO public.agent_runs (goal)
VALUES ('Part B rollback-only test') RETURNING run_id;

UPDATE public.agent_runs SET steps = '[]'::jsonb
WHERE run_id = %s RETURNING run_id;

INSERT INTO public.agent_proposals (run_id, content, evidence)
VALUES (%s, 'Rollback-only test proposal', '{}'::jsonb)
RETURNING proposal_id, status;
```

The run insert and update succeeded. The proposal insert returned `pending`. I rolled back the transaction. As `app_reader`, I queried both agent tables using the generated IDs and confirmed the test rows were absent.

```sql
SELECT run_id FROM public.agent_runs WHERE run_id = %s;
SELECT proposal_id FROM public.agent_proposals WHERE proposal_id = %s;

UPDATE public.agent_proposals
SET status = 'accepted', reviewed_at = now(),
    reviewer_note = 'Rollback-only permission probe'
WHERE FALSE;

SELECT roles, qual, with_check
FROM pg_policies
WHERE schemaname = 'public' AND tablename = 'agent_proposals'
  AND policyname = 'agent_proposals_review' AND cmd = 'UPDATE';
```

The reviewer update was allowed and affected zero rows. The policy inspection confirmed that `app_reader` can transition a pending proposal to accepted or rejected. **I still need to test acceptance and rejection of actual proposals end to end during Part C.**

### Administrative role-switch limitation

On the administrative connection, `SELECT current_user;` returned `postgres`. I ran `SET LOCAL ROLE agent_writer;` and `SET LOCAL ROLE app_reader;` in separate rollback-only transactions. Both returned `42501`. I completed the live checks through the actual logins and left the permissions in place.

### Required denial tests

I ran `.\.venv\Scripts\python.exe -B .\scripts\check_db.py --verify-agent-permissions`. Each statement ran in its own transaction with `SET TRANSACTION READ WRITE;` and forced rollback. The zero-row predicates protect test data even if a grant is too broad.

```sql
-- agent_writer
DELETE FROM public.observations WHERE FALSE;

-- agent_writer
UPDATE public.agent_proposals
SET status = 'accepted', reviewed_at = now()
WHERE FALSE;

-- agent_writer
INSERT INTO public.agent_proposals (run_id, content, evidence, status)
SELECT run_id, 'Permission probe', '{}'::jsonb, 'accepted'
FROM public.agent_runs
WHERE FALSE;

-- app_reader
UPDATE public.agent_proposals
SET content = 'Permission probe'
WHERE FALSE;
```

| Actual login | Probe | Observed result |
| --- | --- | --- |
| `agent_writer` | Delete observations | Denied · SQLSTATE `42501` |
| `agent_writer` | Approve an existing proposal | Denied · SQLSTATE `42501` |
| `agent_writer` | Insert an accepted proposal | Denied · SQLSTATE `42501` |
| `app_reader` | Edit proposal content | Denied · SQLSTATE `42501` |

### Observation integrity

I ran this query before migration and after verification. Both checks returned **960 observations** and fingerprint **`a83ae6c937ed43a5660f9f1dd831354f`**.

```sql
SELECT count(*) AS observation_count,
       md5(string_agg(to_jsonb(o)::text, E'\n' ORDER BY o.observation_id))
           AS observation_fingerprint
FROM public.observations AS o;
```

## Part C · Local implementation

The agent panel is protected by the chatbot's existing sign-in. Both public dashboards remain accessible. The [fixed workflow](../app/budget_agent.py) uses the Milestone 5 freshness and latest-observation tools, and fixed queries identify newly missing rows and observation update markers. The [Streamlit panel](../app/budget_agent_ui.py) shows progress, proposals, evidence, and traces. A person can accept or reject a pending proposal with a note through the restricted reader login.

Groq returns review topic keys and record IDs. Python checks the IDs against both the run's evidence and the database, checks that each topic matches a cited numeric series, and renders the proposal from the verified rows. A reported missing value, an absent observation, and numeric zero receive different labels. An update marker by itself leaves the prior value and any numeric revision unknown.

The writer records each run and inserts pending proposals. Proposal creation and the final successful run update are in one transaction. The approved limits are applied in Python and at the database or provider boundary as applicable. The run uses a monotonic deadline, per-statement database limits, and an asynchronous model timeout. Network, commit, and rollback cleanup may extend elapsed wall time. A database outage can prevent a final trace from being saved.

Codex first used mocked database and provider responses to verify the workflow offline. I then verified the live runs and review transitions below in local Streamlit.

### Live change-review stop

I tested **Observation change review** for the United States in local
Streamlit using the December 6 successful sync window
(`6d22622d-7a93-4ed0-8195-8f438ba1809e`). The trace showed that the run
stopped at Step 3 with zero updated observations, zero Groq requests,
and no proposal created.

Proposal #6 came from an earlier, accidental run and was still pending
when I reported this result. It was separate from the change-review
stop test.

### Live current-briefing verification

I inspected proposal #6 from run #7 in local Streamlit. It was a United
States current economic briefing and remained pending. All six steps
succeeded. I matched all four observation IDs, years, and values to the
supporting evidence and confirmed that the proposal labeled the missing
2025 inflation value correctly. The trace showed evidence validation at
Step 5 and proposal creation at Step 6. It recorded one Groq request,
348 input tokens, 129 output tokens, $0.00 cost, and 2,233 milliseconds
of combined recorded step duration.

I generated a second United States current briefing, proposal #7. All
six steps passed, including evidence validation and proposal creation.
I confirmed that the economic figures, observation IDs, missing-value
labels, and review topics matched proposal #6. The trace recorded one
Groq request, 348 input tokens, 120 output tokens, $0.00 cost, and 2,126
milliseconds of combined recorded step duration. Codex used a read-only
`app_reader` query to confirm that proposal #7 belongs to completed run
#9 and that both proposals were pending before review.

### Live acceptance verification

I accepted proposal #6 in local Streamlit. It changed from pending to
accepted, displayed my note and review timestamp, and removed the Accept
and Reject buttons. Codex verified the persisted values using a read-only
`app_reader` query. Proposal #7 was still pending.

- **Persisted status:** `accepted`
- **Review timestamp:** December 7, 2026, 21:38:48.098957 UTC
- **Reviewer note:** “Accepted because the economic briefing accurately reflects the retrieved data and identifies relevant budget assumptions to review.”

```sql
SELECT proposal_id, run_id, status, reviewer_note,
       reviewed_at AT TIME ZONE 'UTC' AS reviewed_at_utc
FROM public.agent_proposals
WHERE proposal_id = ANY(%s)
ORDER BY proposal_id;
```

The query bound the proposal IDs `[6, 7]` to the parameter.

### Live rejection verification

I rejected proposal #7 in local Streamlit. I saw the rejected status,
my reviewer note, and the review timestamp. The Accept and Reject
buttons disappeared. Codex repeated the read-only query above and
confirmed that proposal #6 remained accepted and that proposal #7
stored the following values.

- **Persisted status:** `rejected`
- **Review timestamp:** December 7, 2026, 21:42:17.610293 UTC
- **Reviewer note:** “Rejected because this briefing duplicates a previously accepted proposal and provides no additional information.”

### Live repeat-review protection

I used the actual `app_reader` login to try to reverse both decisions
in a rollback-only transaction. The probe omitted the application's
pending-status filter so it tested the database policy directly.
Proposal #6 and proposal #7 each returned zero rows affected. I
compared both rows before and after the probe and confirmed that
their original statuses, timestamps, and notes were preserved.

### Live chatbot regression

I asked, “What was the annual inflation rate in the United States in
2024?” The chatbot returned **2.95%** and cited observation **290**.
I confirmed that the freshness check passed and showed the latest
successful sync on December 7, 2026, at 21:55 UTC. The sources and
execution trace displayed successful calls to `get_data_freshness`
and `get_year_availability`. The trace recorded one Groq request,
851 input tokens, 69 output tokens, 920 total tokens, a 1.29-second
response time, and $0.00 cost. It showed no fallback or provider errors.

### Sign-out verification and Part C completion

I signed out in local Streamlit and confirmed that the chatbot sign-in
form returned and hid the previous answer and chat input. The agent
showed its sign-in message and hid the Run Agent button, proposals,
traces, and review controls. Both the public Inflation and Unemployment
trends dashboards continued to display data while I was signed out.
All six sign-out checks passed.

This completed my controlled Part C verification. I verified two live
briefings, a no-update stop, human acceptance and rejection, repeat-review
protection, the existing chatbot, and signed-out access behavior.
