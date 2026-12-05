# BSAD 6153 Project: Small Business Economic Data Assistant

**Student:** Tate Cuffy
**My decision:** Should a small business review its operating budget based on changing economic conditions?
**Website:** [Small Business Economic Data Assistant](https://bsad6153-project-oks8.onrender.com)

This eight-week project is building toward a complete AI system. Milestone 3
adds scheduled World Bank sync, read-only database access, run history, a data
quality audit, and golden-question SQL references. Milestone 4 adds an
interactive inflation comparison and historical unemployment dashboard with
a freshness banner.

---

## Setting up your computer (Week 1 Setup)

You need a **Windows 10/11 or macOS computer where you can install software**, Git, Python 3.12, and your AI
coding agent (Claude Code, Codex, Antigravity, or Copilot). Let your agent help with the installs, but read
every command before you approve it, and keep auto-approve off.

1. **Clone this repository** into a short folder path that isn't synced by OneDrive or Dropbox, for example
   `C:\dev\bsad6153` on Windows or `~/dev/bsad6153` on macOS.
2. **Create and activate a virtual environment** from the project folder:

   | | Windows (PowerShell) | macOS (Terminal) |
   |---|---|---|
   | Create | `py -3.12 -m venv .venv` | `python3.12 -m venv .venv` |
   | Activate | `.venv\Scripts\Activate.ps1` | `source .venv/bin/activate` |

   You'll see `(.venv)` at the start of your prompt when it's active. Activate it every time you open a new terminal.
3. **Install the packages:** `pip install -r requirements.txt`
4. **Create your secrets file:** copy `.env.example` to `.env`, and put a fake value on the `TEST_SECRET=` line.
5. **Check everything:** `python scripts/check_setup.py` should end with `Setup OK`.
6. **Try the website:** Follow the Milestone 4 instructions below to connect the dashboard to Supabase.

### Working with your AI agent

- **You approve every command.** Read it first, and if you don't understand it, ask the agent what it does.
- **Ask for a plan before code:** "Before writing anything, tell me your plan."
- **Never paste a real key into the chat,** and never ask the agent to print your `.env` file.
- **The agent never gets the owner database password or deploy tokens.** That's how agents delete databases.
- **Record what you directed, read, verified, and decided** in each pull request's AI review log.

---

## Project layout

| Folder | What goes there | When |
|---|---|---|
| `ingest/` | Fetch, load, and sync code | Weeks 1&ndash;3 |
| `db/` | `schema.sql`, `roles.sql`, `queries.sql` | Weeks 2&ndash;6 |
| `docs/` | Data dictionary, logs, reports (see `docs/README.md`) | Every week |
| `evals/` | Golden questions and evaluation runs | Weeks 3&ndash;7 |
| `app/` | Your website (Streamlit) | Weeks 4&ndash;6 |
| `examples/` | A reference tool-using chatbot loop | Week 5 |
| `scripts/` | Setup and database checks | Weeks 0&ndash;2 |
| `data/sample/` | A small sample of raw API data (large downloads go in `data/raw/`, which Git ignores) | Week 1 |

## Secrets: where each one lives

| Secret | On your computer | On Render (website) | In GitHub Actions (sync) |
|---|---|---|---|
| `DATABASE_URL` (owner) | `.env` | **never** | Actions secret |
| `APP_DATABASE_URL` (read-only) | `.env` | environment setting | if your checks need it |
| `AGENT_DATABASE_URL` | `.env` | no for Milestone 4 | no |
| LLM key, `APP_PASSWORD` | `.env` | no for Milestone 4 | no |
| Data API key | `.env` | no | Actions secret |

`.env.example` lists the names only. If a secret ever leaks, revoke or rotate it first, then tell the instructor.

---

## Deploying on Render (Week 4)

On December 2, 2026, I verified the initial [public Render deployment](https://bsad6153-project-oks8.onrender.com)
on the Free plan, from `main` at `dae04a3`. The deployment took 1 minute
22 seconds. I accessed and tested the public HTTPS site while signed
out using Microsoft Edge InPrivate. The site uses Render's free
`onrender.com` subdomain, with no custom domain configured.
See the [deployment and reader checks](docs/app_verification.md#december-2-personal-public-deployment-verification).

Later on December 2, Render automatically deployed `main` at `492f3cb`
after [PR #8](https://github.com/tatecuffy/bsad6153-cuffy/pull/8) merged.
The deploy started at 2:40 p.m. and went live at 2:41 p.m. Central.
I verified both inflation modes on the public site using Edge InPrivate.
See the [four public checks](docs/app_verification.md#personal-public-checks-after-pr-8).

1. Claim your free domain through the GitHub Student Developer Pack.
2. In Render, choose **New &gt; Blueprint**, pick this repository and its `main`
   branch, and configure the dashboard's reader credential privately.
   (`render.yaml` describes the service.) Or create a **Web Service** by hand with:
   - Build command: `pip install -r requirements.txt`
   - Start command: `streamlit run app/streamlit_app.py --server.port $PORT --server.address 0.0.0.0 --server.headless true`
   - Environment variables for the dashboard: `PYTHON_VERSION=3.12.4`, `FRESHNESS_HOURS=24`, and the private `APP_DATABASE_URL` for `app_reader`
3. Under **Settings &gt; Custom Domains**, add your domain, then add the DNS records Render shows you at your
   registrar. Ask your agent to explain each record before you add it. HTTPS turns on automatically.
4. Free services can sleep when idle. The dashboard explains the possible cold start.

The sync workflow targets 00:17, 08:17, and 16:17 UTC. Recent recorded runs
were farther apart, with gaps near 23 hours. The cause of the irregular
timing remains unconfirmed. See the [operational evidence](docs/app_verification.md#sync-schedule-observations).

---

## Troubleshooting

- **`pip install` fails with "No such file or directory" on Windows:** the folder path is too long. Move the
  project to a short path such as `C:\dev\bsad6153` and recreate `.venv`.
- **PowerShell says running scripts is disabled when you activate:** use Command Prompt instead and run
  `.venv\Scripts\activate.bat`, or ask the instructor. Don't change system security settings without asking.
- **`python` opens the Microsoft Store or isn't found:** use `py -3.12` on Windows or `python3.12` on macOS.
- **The database check can't connect:** use Supabase's Session pooler string, check the password, and check
  that your Supabase project isn't paused.

---

## Project proposal (Week 1)

My Small Business Economic Data Assistant will help answer: should a small
business review its operating budget based on changing economic conditions?
The primary source is the [World Bank Indicators API v2](https://datahelpdesk.worldbank.org/knowledgebase/articles/889392).
The project retrieves annual consumer-price inflation, modeled unemployment,
and GDP growth for 20 countries, requesting 2010–2026 where available. Country
and indicator metadata provide definitions and context. International data
support comparisons; they do not measure a particular firm's expenses.

My [baseline log](docs/baseline_log.md) describes a weekly decision workflow.
On October 23, 2026, I spent 20 minutes reviewing information about inflation
and its possible effects on supplies, transportation, utilities, and other
expenses. I wanted to know which expenses had risen most, how costs compared
with previous months, and whether revenue covered increases. I recommended
reviewing the budget but wanted actual business expenses before proposing
changes. Finding reliable, relevant information and connecting it to operating
expenses were documented difficulties.

The backup is the [BLS Public Data API](https://www.bls.gov/developers/api_FAQs.htm),
using U.S. CPI, unemployment, and potentially earnings data. Its narrower scope
would support U.S. price and labor analysis rather than replace this international
dataset or GDP coverage. BLS requests must be batched by series and year ranges;
its [documented signatures](https://www.bls.gov/developers/api_signature_v2.htm)
do not provide World Bank-style page/per_page pagination. This fallback is
proposed, not implemented.

A future agent could prepare a budget-review briefing when newly retrieved
values change, citing years, sources, missing values, and possible revisions.
It would request human review rather than adjust budgets or financial records.

Risks include delayed or revised data, missing observations, API outages, and
misinterpreting national averages. Annual data cannot provide real-time weekly
economic alerts. Timestamped snapshots, completeness checks, and source
citations help expose these limits. Published licensing and attribution
requirements must be respected, including exceptions for future indicators.
Success would mean reducing information-gathering time while keeping budget
decisions grounded in evidence and actual business costs.

## How to run this project

<!-- Keep this current: how to run the sync, the website, and the evaluations. -->

### Milestone 4 dashboard preview

From the repository root, install the pinned dependencies in your Python 3.12
virtual environment. In the ignored local `.env`, privately set
`APP_DATABASE_URL` to your Supabase session-pooler connection for `app_reader`.
The dashboard expects that role. The local preview requires neither an LLM key
nor a website password.

```powershell
.venv/Scripts/python.exe -m pip install -r requirements.txt
.venv/Scripts/python.exe -B -m streamlit run app/streamlit_app.py --server.address 127.0.0.1
```

Open the local URL printed in the terminal. In **Inflation**, choose an analysis mode.

- **Single-country analysis** takes one country and an inclusive year range. It shows
  the latest available rate and observation year, consecutive-year change, numeric-year
  coverage, a trend chart, and an observation table with missing-data statuses.
- **Two-country comparison** is the default when two countries are available.
  Select two distinct countries and a year range to see matched-year averages,
  the percentage-point gap, and shared-year coverage.

In **Unemployment trends**, select a country and period to inspect the chart
and percentage-point changes. Press Ctrl+C to stop the preview. Both
inflation modes are available on the public site.

Run the offline tests with `.venv/Scripts/python.exe -B -m unittest discover -s tests -v`.
See the [approved specification](docs/app_spec.md) and
[code tour and personal verification steps](docs/code_tour.md).

For the password-protected Milestone 5 database chatbot, see the
[provider setup, tools, and limits](docs/chatbot_rules.md).

### Milestone 1 — World Bank Indicators API v2

The current ingestion source is World Development Indicators, using annual
consumer-price inflation, modeled unemployment, and real GDP growth for 20
countries from 2010 through 2026 where available. These indicators provide broad
economic context for deciding whether to review a small-business operating
budget; actual business expenses are still needed before recommending changes.

Run `.venv\Scripts\python.exe ingest/fetch.py` from the repository root.
No API credentials are needed. See [ingestion instructions](ingest/README.md)
for tests, outputs, pagination, retries, and important functions, and the
[data dictionary](docs/data_dictionary.md) for definitions and limitations.
Raw downloads stay in ignored `data/raw/`. A small authentic sample is saved in
`data/sample/world_bank_sample.json`. Milestone 2 covers loading a saved
snapshot, and Milestone 3 covers scheduled sync.

### Milestone 2 — PostgreSQL database and SQL analysis

The deployed schema has `countries`, `indicators`, and `observations` tables.
The verified load contains 20 countries, three indicators, and 960 unique annual
observations for 2010–2025: 950 numeric values and ten NULLs. All five analytical
queries succeeded. Repeat loading inserted zero rows; a prior comparison also
confirmed unchanged records and audit timestamps.

**Setup:** complete the Python 3.12 environment and dependency installation
above. Offline unit tests require neither `.env` nor a database. For separately
authorized live loading, privately configure `DATABASE_URL` with the intended
Supabase Session pooler connection in the ignored local `.env`; never paste or
print it. The existing schema is already deployed. Do not reapply `schema.sql`
as part of routine loading. The Milestone 3 reader is covered by the
[live access verification](docs/schema.md#milestone-3-part-a-access-verification).

From the repository root in PowerShell, run the offline suite:

```powershell
.venv\Scripts\python.exe -B -m unittest discover -s tests -v
```

Unit tests generate synthetic JSON fixtures in temporary directories and use a
database double. They run from a clean checkout after installing requirements.
An optional actual-data integration test runs when the approved snapshot is
present and is skipped otherwise; no tests connect to Supabase. Synthetic
fixtures are test inputs, not economic observations.

**Local snapshot prerequisite:** the production loader expects
`data/raw/world_bank/20261102T041022160331Z/manifest.json` and all listed pages.
Raw files are deliberately absent from Git. Restore that approved snapshot
locally from your saved files to run its integration test or production loader.
The small portable sample is not a substitute, and a fresh API fetch would
produce a different snapshot. Do not commit raw downloads or credentials.

To validate the saved snapshot without reading credentials or connecting:

```powershell
.venv\Scripts\python.exe -B ingest/load.py
```

Only after explicit approval for a live load, use:

```powershell
.venv\Scripts\python.exe -B ingest/load.py --load
```

The loader uses parameterized inserts in one transaction, inserts parents first,
and preserves NULLs, numeric precision, and source provenance. Conflicting
keys are skipped with `ON CONFLICT DO NOTHING`; existing values and audit times
are preserved, so this loader does not apply later source revisions. For the
already-loaded snapshot, the expected committed insertion counts are zero for
all three tables. Errors are not automatically retried.

Project evidence:

- [Implementation brief](docs/implementation_brief.md)
- [Schema, ER diagram, and rationale](docs/schema.md)
- [Five SQL queries](db/queries.sql) and [verified findings](docs/query_findings.md)
- [Data quality assessment](docs/data_quality.md) and [AI review log](docs/ai_review_log.md)
- [Milestone 2 Loom screencast](https://www.loom.com/share/8d7ebcd1a555424c8294d346c0a7cfa7)

### Milestone 3 — Automated sync and data quality

The deployed World Bank workflow on `main` runs at 00:17, 08:17, and
16:17 UTC and supports manual runs. This branch keeps the same workflow
under the rubric filename [sync.yml](.github/workflows/sync.yml).
Three checks a day give the maintainer another opportunity within the
24-hour freshness threshold if one run is delayed or fails. This is a
small, paginated annual dataset, so an eight-hour cadence avoids hourly
requests while still catching revisions. The World Bank's year filter
selects observation years. Its source-level update date cannot identify
which historical rows changed, so the sync rechecks the configured range,
then writes only new or changed rows.

- [Data lineage, freshness policy, responsibilities, and submission checklist](docs/milestone3.md)
- [Schema and live reader permission checks](docs/schema.md#milestone-3-part-a-access-verification)
- [Data-quality audit results](docs/data_quality.md#milestone-3-part-e--live-audit-on-november-22-2026) and [audit SQL](db/quality_checks.sql)
- [Break-it tests](docs/sync_tests.md#milestone-3-part-g--break-it-tests-on-november-22-2026), [scheduled-run evidence](docs/sync_tests.md#scheduled-evidence), and [automated test files](tests/)
- [Last successful sync and seven-day status SQL](db/sync_status.sql)
- [Golden questions](evals/golden_questions.csv), [reference checker](evals/check_reference.py), and [two live SQL validation runs](evals/README.md#live-results-on-november-22-2026)
- [Milestone 4 Part F Gemini baseline](evals/ungrounded_baseline.md) with five exact responses and the dated database references
- [AI review decisions](docs/ai_review_log.md#milestone-3)

## Credits

The World Bank: World Development Indicators: IMF; ILO/ILOSTAT; national
statistical organizations/central banks; OECD; World Bank estimates.
The selected indicators are labeled CC BY 4.0. See the
[license](https://datacatalog.worldbank.org/public-licenses) and
[dataset terms](https://www.worldbank.org/ext/en/legal/terms-conditions/datasets).
Retrieval dates are recorded with the data. The local sample is a subset
with original API field values preserved. No provider endorsement is implied.

<!-- Your data API's required attribution, plus any open-source code or samples you used. -->
