# Milestone 4 application verification

**Verifier:** Tate Cuffy

**Supabase numerical verification date:** November 28, 2026

**Build:** The local Streamlit implementation included in the Milestone 4 pull request. The [specification](app_spec.md) was committed first as `c5cfbc5`.

This record reflects results reported by Tate. The dashboard values below were checked directly in the Supabase SQL Editor. The local login check was a separate check of the dashboard reader credentials.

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

## Local verification reported by Tate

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

On November 28, 2026, Tate ran this SELECT-only privilege query in the Supabase SQL Editor:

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
all four project tables. **Deployed credential verification is pending.**
The Render credential's identity and permissions still need to be verified.

## Freshness timestamp

On November 28, 2026, Tate ran the first SELECT in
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

Tate approved all nine [code-tour claims](code_tour.md) as sufficiently
supported by the combined local evidence: personal dashboard testing, code
inspection, independent Supabase queries, and automated tests. Local
code-tour verification is complete. The approval covers the reader connection
and transaction, parameter binding, missing-data handling, matched-year
inflation, consecutive-year unemployment changes, chart behavior, freshness
and caching, error recovery, and the local About section. The dated results
above record the specific activities Tate reported performing.

## Remaining Milestone 4 evidence

- Public deployment from `main`, HTTPS and custom-domain status, signed-out
  website checks, and deployed Render credential verification.
- Peer review with Antonia Henao Trujillo and responses to feedback.
- Two genuine timed website uses, baseline comparison, and an improvement
  based on those uses.
- The separate ungrounded golden-question evaluation, screencast, and final
  Canvas submission.

See the [code tour](code_tour.md) for the relevant code and the [existing reader permission procedure](schema.md#milestone-3-part-a-access-verification).
