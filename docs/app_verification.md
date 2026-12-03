# Milestone 4 application verification

**Verifier:** Tate Cuffy

**Supabase numerical verification date:** November 28, 2026

**Build:** The local Streamlit implementation included in the Milestone 4 pull request. The [specification](app_spec.md) was committed first as `c5cfbc5`.

This record reflects the results I reported. The dashboard values below were checked directly in the Supabase SQL Editor. The local login check was a separate check of the dashboard reader credentials.

## Three independent Supabase comparisons

The first two queries use annual consumer-price inflation for the years in which both Argentina and the United States have numeric values. The average card requires at least two shared numeric years. Numeric zero is included. The app computes the averages before formatting them to two decimal places. [Matched-year calculation](../app/dashboard_data.py#L100-L107)

### 1. Argentina average annual inflation, 2018–2024

- **Expected from dashboard:** 86.29%, with seven shared numeric years from 2018 through 2024.
- **Actual in Supabase:** 86.29%, with seven shared numeric years from 2018 through 2024.
- **Comparison:** Matched at displayed precision.

```sql
WITH shared_years AS (
    SELECT
        o.observation_year,
        MAX(o.value) FILTER (WHERE c.iso3_code = 'ARG') AS argentina_rate,
        MAX(o.value) FILTER (WHERE c.iso3_code = 'USA') AS us_rate
    FROM public.observations AS o
    JOIN public.countries AS c ON c.country_id = o.country_id
    JOIN public.indicators AS i ON i.indicator_id = o.indicator_id
    WHERE i.indicator_code = 'FP.CPI.TOTL.ZG'
      AND c.iso3_code IN ('ARG', 'USA')
      AND o.observation_year BETWEEN 2018 AND 2024
      AND o.value IS NOT NULL
    GROUP BY o.observation_year
    HAVING COUNT(DISTINCT c.iso3_code) = 2
)
SELECT
    COUNT(*) AS shared_numeric_years,
    ARRAY_AGG(observation_year ORDER BY observation_year) AS years_used,
    CASE WHEN COUNT(*) >= 2 THEN ROUND(AVG(argentina_rate), 2) END
        AS argentina_average_annual_inflation_pct
FROM shared_years;
```

### 2. United States average annual inflation, 2018–2024

- **Expected from dashboard:** 3.61%, with seven shared numeric years from 2018 through 2024.
- **Actual in Supabase:** 3.61%, with the same seven years.
- **Comparison:** Matched at displayed precision.

```sql
WITH shared_years AS (
    SELECT
        o.observation_year,
        MAX(o.value) FILTER (WHERE c.iso3_code = 'USA') AS us_rate
    FROM public.observations AS o
    JOIN public.countries AS c ON c.country_id = o.country_id
    JOIN public.indicators AS i ON i.indicator_id = o.indicator_id
    WHERE i.indicator_code = 'FP.CPI.TOTL.ZG'
      AND c.iso3_code IN ('ARG', 'USA')
      AND o.observation_year BETWEEN 2018 AND 2024
      AND o.value IS NOT NULL
    GROUP BY o.observation_year
    HAVING COUNT(DISTINCT c.iso3_code) = 2
)
SELECT
    COUNT(*) AS shared_numeric_years,
    ARRAY_AGG(observation_year ORDER BY observation_year) AS years_used,
    CASE WHEN COUNT(*) >= 2 THEN ROUND(AVG(us_rate), 2) END
        AS us_average_annual_inflation_pct
FROM shared_years;
```

### 3. Japan modeled unemployment, 2025

- **Expected from dashboard:** 2.45% of the labor force for 2025.
- **Actual in Supabase:** Stored value of 2.451%, rounded to 2.45%.
- **Comparison:** Matched at displayed precision.

```sql
SELECT
    c.iso3_code,
    o.observation_year,
    o.value AS stored_unemployment_rate,
    ROUND(o.value, 2) AS displayed_unemployment_pct
FROM public.observations AS o
JOIN public.countries AS c ON c.country_id = o.country_id
JOIN public.indicators AS i ON i.indicator_id = o.indicator_id
WHERE c.iso3_code = 'JPN'
  AND i.indicator_code = 'SL.UEM.TOTL.ZS'
  AND o.observation_year = 2025;
```

## My local verification

| Check | Observed result |
| --- | --- |
| Authentication and project reads | `scripts/check_db.py --app` authenticated as `app_reader`. Successful SELECT queries returned counts of 20 countries, 3 indicators, 960 observations, and 18 sync runs. |
| Country and year-range filters | Both controls responded. Switching the inflation comparison from Argentina–U.S. to Canada–U.S. for 2018–2024 changed the first average to 3.06%, with the U.S. at 3.61% and a gap of −0.55 percentage points. The Argentina–U.S. gap displayed 82.69 percentage points. |
| Duplicate country validation | Selecting the same country twice displayed the validation warning. |
| Incomplete coverage | Canada–U.S., 2018–2026, displayed 7 of 9 shared numeric years. The warning listed 2025 and 2026 as excluded. |
| Zero shared numeric years | Canada–U.S., 2025–2026, displayed 0 of 2 shared numeric years and withheld both averages and the inflation gap. |
| Unemployment country selection | For 2020–2025, the U.S. showed 4.20%, +0.18 percentage points, and 6 of 6 numeric years. Japan showed 2.45%, −0.05 percentage points, and 6 of 6 numeric years. |
| Visual inspection | The charts, KPI cards, and About section displayed and responded as expected. |
| Latest local dashboard test run | Seven tests passed in 3.822 seconds. |

## Database privileges for `app_reader`

On November 28, 2026, I ran this SELECT-only privilege query in the Supabase SQL Editor:

```sql
SELECT
    relation,
    has_table_privilege('app_reader', relation, 'SELECT') AS can_select,
    has_any_column_privilege('app_reader', relation, 'INSERT') AS can_insert,
    has_any_column_privilege('app_reader', relation, 'UPDATE') AS can_update,
    has_table_privilege('app_reader', relation, 'DELETE') AS can_delete,
    has_table_privilege('app_reader', relation, 'TRUNCATE') AS can_truncate
FROM (VALUES
    ('public.countries'),
    ('public.indicators'),
    ('public.observations'),
    ('public.sync_runs')
) AS project_tables(relation)
ORDER BY relation;
```

| Relation | can_select | can_insert | can_update | can_delete | can_truncate |
| --- | --- | --- | --- | --- | --- |
| `public.countries` | true | false | false | false | false |
| `public.indicators` | true | false | false | false | false |
| `public.observations` | true | false | false | false | false |
| `public.sync_runs` | true | false | false | false | false |

These results confirm the inspected database privileges for `app_reader` on
all four project tables at the November 28 checkpoint. The December 2
repeat checks are recorded below.

## Freshness timestamp

On November 28, 2026, I ran the first SELECT in
[the sync status query](../db/sync_status.sql#L2-L8) in the Supabase SQL Editor
and compared the result with the local Streamlit banner.

| Source | Observed result |
| --- | --- |
| Supabase last successful update | `2026-11-28 16:55:25.838855+00` |
| Supabase activity in the previous seven days | 13 runs, 0 inserted observations, 0 updated observations |
| Local dashboard | Last successful source check: Nov 28, 2026 at 16:55 UTC, 3.1 hours ago |

The two timestamps matched at the dashboard's displayed minute precision.
The 3.1-hour label is the age displayed during the local check.

## Local code-tour approval

I approved all nine [code-tour claims](code_tour.md) as sufficiently
supported by the combined local evidence: personal dashboard testing, code
inspection, independent Supabase queries, and automated tests. Local
code-tour verification is complete. The approval covers the reader connection
and transaction, parameter binding, missing-data handling, matched-year
inflation, consecutive-year unemployment changes, chart behavior, freshness
and caching, error recovery, and the local About section. The dated results
above record the specific activities I reported performing.

## December 2 personal public deployment verification

I personally verified the [public Render site](https://bsad6153-project-oks8.onrender.com)
on December 2, 2026. The Free service deployed from `main` at
[`dae04a3`](https://github.com/tatecuffy/bsad6153-cuffy/commit/dae04a3)
in 1 minute 22 seconds. I copied the existing local `APP_DATABASE_URL`
directly into Render and ran the reader checks below against that same
connection locally.

| Deployed website check | My observed result |
| --- | --- |
| Argentina vs. United States inflation, 2018–2024 | 86.29% vs. 3.61%, +82.69 pp, 7/7 shared years. |
| Canada vs. United States inflation, 2018–2024 | 3.06% vs. 3.61%, −0.55 pp, 7/7 shared years. |
| Canada vs. United States inflation, 2018–2026 | Same averages, 7/9 shared years. The coverage warning excluded 2025 and 2026. |
| Canada vs. United States inflation, 2025–2026 | 0/2 shared years. The site withheld the averages and gap. |
| United States unemployment, 2020–2025 | 4.20%, +0.18 pp, 6/6 numeric years. |
| Japan unemployment, 2020–2025 | 2.45%, −0.05 pp, 6/6 numeric years. |
| Duplicate country prevention | Selecting the United States first changed the second selection to Argentina. The United States was absent from the visible end of the second dropdown. |
| About | Displayed source attribution, licensing, limitations, and hosting information. |
| Mobile emulation | The unemployment controls were readable and the metrics stacked vertically. |
| Keyboard | Changed the country without using a mouse. |
| Freshness | The site displayed December 2 at 05:49 UTC. Supabase recorded success at 05:49:21.306076 UTC with 0 inserted, 0 updated, and 960 unchanged observations. |

| Reader check | My observed result |
| --- | --- |
| `check_db.py --app` | Authenticated as `app_reader` and selected from all four tables. Counts were 20 countries, 3 indicators, 960 observations, and 23 sync runs. |
| `check_db.py --app --verify-permissions` | Both guarded zero-row probes on `public.observations`, INSERT and DELETE, were denied with SQLSTATE `42501`. |
| Supabase SELECT-only privilege query above | `countries`, `indicators`, `observations`, and `sync_runs` all allowed SELECT and denied INSERT, UPDATE, DELETE, and TRUNCATE for `app_reader`. |

I personally accessed and tested the public HTTPS site while signed
out using Microsoft Edge InPrivate. The site uses Render's free
`onrender.com` subdomain, with no custom domain configured.

The peer-review fixes’ 42 offline Python tests, YAML
validation, and isolated PGlite checks were performed by Codex and are
recorded in the [AI review log](ai_review_log.md#peer-review-follow-up--december-2-2026).

## Sync schedule observations

Codex inspected the active GitHub Actions workflow and its recorded run
history. The workflow targets 00:17, 08:17, and 16:17 UTC on `main`. Recent
scheduled successes started at Nov 29 16:56, Nov 30 08:19, Dec 1 06:52,
and Dec 2 05:47 UTC. The gaps were about 15 h 23 min, 22 h 33 min, and
22 h 55 min. Those runs completed in under three minutes, and no
intervening scheduled failures were visible in that window. The timing
gap is visible in Actions before Supabase records completion. GitHub
documents that schedule events can be delayed or dropped. The cause of
these specific gaps and the cron slots associated with off-schedule runs
remain unconfirmed. The eight-hour cadence is a target.
[Actions history](https://github.com/tatecuffy/bsad6153-cuffy/actions/workflows/sync.yml)
· [GitHub scheduling documentation](https://docs.github.com/en/actions/how-tos/troubleshoot-workflows#scheduled-workflows-running-at-unexpected-times)

## Part E single-country inflation improvement

On December 2, I reported that my timed operating-expense task required
a second country even though my decision concerned only U.S. inflation.
I requested a single-country mode while keeping the existing comparison.

The local implementation adds a single-country selector and year range.
It shows the latest numeric rate within the range, its observation year,
the change from the immediately preceding selected year when both are
numeric, and numeric-year coverage. The chart and observation table retain
missing-data distinctions. Two-country comparison remains the default when
two countries are available.

Codex ran the full offline Python suite on December 2. All 44 tests passed,
including 12 dashboard tests. Streamlit AppTest with synthetic data checked
the single-country query arguments, latest rate and year, change from zero,
partial and zero coverage, missing statuses, chart and table rendering, and
switching back to comparison. The existing suite continued to cover
matched-year calculations, duplicate prevention, reader checks, parameter
binding, and freshness.

### Personal local checks on December 2

I personally ran all four checks below and reported that each passed.

| Check | My observed result |
| --- | --- |
| Single-country analysis, United States, 2022–2025 | One country selector. Latest rate 2.95% in 2024, year-over-year change −1.17 pp, and 3/4 numeric years. The incomplete coverage warning, chart, and table displayed correctly. 2025 was reported without a value. |
| Missing numeric data, United States, 2025–2026 | Latest rate and annual change were unavailable. Coverage was 0/2, and the missing-data message displayed. 2025 was reported without a value. 2026 had no observation returned. |
| Two-country comparison, Argentina and United States, 2018–2024 | 86.29% and 3.61%, respectively, with a +82.69 pp gap and 7/7 shared years. The chart and observation table displayed correctly. |
| Duplicate-country prevention | Changing the first country from Argentina to the United States automatically changed the second selection. The United States was excluded from the second dropdown. |

### Unrounded calculation check

Codex read the two stored World Bank observations through the existing
`app_reader` connection and ran the application’s annual-change calculation.
The 2023 U.S. change is `4.11633838374487 − 8.00279982052121 =
−3.88646143677634` percentage points. The app rounds the change to
**−3.89 pp** for display. The input rates are 2023 and 2022, respectively.

### Personal public checks after PR #8

On December 2, 2026, I confirmed that Render automatically
deployed `main` at [`492f3cb`](https://github.com/tatecuffy/bsad6153-cuffy/commit/492f3cb)
after [PR #8](https://github.com/tatecuffy/bsad6153-cuffy/pull/8) merged.
The deployment started at 2:40 p.m. Central and went live at 2:41 p.m.
Central. I personally tested the [public HTTPS site](https://bsad6153-project-oks8.onrender.com)
using Microsoft Edge InPrivate and reported all four checks passed.

| Public check | Result |
| --- | --- |
| Single-country U.S. inflation, 2022–2025 | Pass |
| Single-country U.S. inflation with missing numeric data, 2025–2026 | Pass |
| Argentina and U.S. inflation comparison, 2018–2024 | Pass |
| Duplicate-country prevention | Pass |

## Milestone 4 screencast

I completed my four-minute [Milestone 4 Loom screencast](https://www.loom.com/share/88e8f871b2b44b6aaac7ada800bff84d).

## Remaining Milestone 4 evidence

- Confirm the Canvas discussion contains the repository and PR links.
  The [GitHub peer review and replies](peer_review.md) are recorded.
- Verify Loom viewer access and evidence links, then submit the required
  materials in Canvas.

See the [code tour](code_tour.md) for the relevant code and the [existing reader permission procedure](schema.md#milestone-3-part-a-access-verification).
