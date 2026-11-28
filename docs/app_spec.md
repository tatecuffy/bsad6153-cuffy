# Milestone 4 application specification

**Small Business Economic Data Assistant**

**Status:** Draft for Tate Cuffy’s review and approval. This document specifies proposed behavior. Approval is required before application code is generated.

## Purpose and audience

Build a public dashboard that helps small-business owners and managers decide whether changing economic conditions warrant reviewing their operating budget. Peers and prospective employers should be able to trace a dashboard result from the selected filters through the underlying SQL to the source data.

The inflation view supports a review of supplier, utility, and transportation cost assumptions. The unemployment view provides context for reviewing staffing plans and sales assumptions. Visitors make their own decisions using local conditions and actual business records. This milestone covers public data exploration. Chatbot, agent, forecasting, and budget-changing features are outside its scope.

## Data and filters

Use the existing Supabase PostgreSQL schema. `public.countries` supplies `country_id`, `iso3_code`, and `name`. `public.indicators` supplies `indicator_id`, `indicator_code`, and `measurement_unit`. Join to `public.observations` on `country_id` and `indicator_id`. Use `observation_year` and `value` for the series, `observation_id` to distinguish an absent row from a returned NULL, and `source_retrieved_at` for retrieval provenance. The unique country–indicator–year key supports one value per series and year.

Use country dropdowns populated from the project's covered countries and inclusive start and end year controls for each view. Proposed year bounds are 2010 through the current UTC year so an unpublished year can be selected and explained. Validate country codes and year bounds on the server before querying. Show a concise correction for an invalid range or duplicate country selection.

## View 1 — Compare annual inflation

**Question:** How did consumer-price inflation compare across two countries over the same years, and does it warrant checking expense assumptions?

- Compare two distinct countries. Default to **Argentina and the United States, 2018–2024**.
- Use World Development Indicators series `FP.CPI.TOTL.ZG`, annual consumer-price inflation in percent. Show two lines on one axis and leave visible gaps where an annual value is missing.
- Show KPI cards for both average annual rates, the difference in percentage points (first country minus second), and the number of shared numeric years. Compute both averages over the same shared years. Round for display after calculations. These are arithmetic averages of annual rates.
- Show both countries' annual rates and status in a supporting table and mark which years enter the comparison. Suppress the average and gap cards when fewer than **two** shared numeric years exist. Keep available annual figures visible and explain the coverage issue.
- Use [SQL Query 2](../db/queries.sql) and golden Q05 as the fixed-window benchmark. Use Q10 for shared-year logic, Q03 for the annual sequence, and Q11 for availability handling. [Golden questions](../evals/golden_questions.csv)

## View 2 — Explore historical unemployment

**Question:** How did modeled unemployment change in the selected country, and does the trend warrant checking staffing or sales assumptions?

- Select one country and a year range. Default to **United States, 2020–2025**.
- Use World Development Indicators series `SL.UEM.TOTL.ZS`, modeled unemployment as a percentage of the labor force. Show an annual line chart with gaps and a table with year, rate, observation status, and year-over-year change in percentage points.
- Show the latest numeric rate within the selected window and its year, the change for that year when the previous year is numeric and inside the window, and numeric-year coverage. Leave the first year's change and changes across gaps blank. Compute changes before display rounding.
- Use the year grid and missing-data distinctions in [SQL Query 3](../db/queries.sql). Check the Japan trend with Q06 and the Mexico point lookup with Q02. [Golden questions](../evals/golden_questions.csv)

## Dashboard design and data states

Use one responsive Streamlit dashboard with a clear title, decision-focused introduction, freshness banner, two named views, and an About section. In each view, place filters before KPI cards and the chart. Put the supporting table below the chart so readers can check exact values and coverage. Use readable type, consistent spacing, a restrained palette, clear legends and units, and text labels alongside status colors. Verify keyboard navigation and narrow-screen readability.

Distinguish numeric zero, a stored NULL, and an absent observation. Use clear labels such as “Reported without a value” and “No observation returned.” Keep chart gaps and show an empty state if the selection has no numeric results. If a query times out or the database is unavailable, show which section is affected and suggest trying again. Keep database errors and connection details out of the interface.

## Data access, caching, and freshness

Use fixed, schema-qualified SELECT queries with psycopg-bound parameters for selected country codes and years. Keep query structure and indicator codes under application control. Use bounded connection and query timeouts and close connections promptly. Read only through `APP_DATABASE_URL` as `app_reader`, with access limited to the project data and sync history needed by the site.

Cache successful data reads with `st.cache_data` for **600 seconds (10 minutes)**. Key view results by the validated filters and keep credentials out of cached values. Allow failed queries to retry on a later request.

Label the banner **Last successful source check** and read the latest `public.sync_runs.finished_at` where `status = 'success'`. Display the timestamp with its time zone and its age. Calculate the age when Streamlit renders and warn when it exceeds **24 hours**. Show separate messages for no recorded success and an unavailable freshness lookup. GitHub Actions targets 00:17, 08:17, and 16:17 UTC, an eight-hour cadence. The banner reports a successful source check. Display observation years and provenance separately so visitors can tell how recent the annual figures are. [Milestone 3 freshness policy](milestone3.md#freshness-and-scheduled-sync)

## Attribution, ethics, and deployment

Credit **The World Bank: World Development Indicators: IMF; ILO/ILOSTAT; national statistical organizations/central banks; OECD; World Bank estimates.** Link the two indicator pages, the [World Bank public license](https://datacatalog.worldbank.org/public-licenses), and [dataset terms](https://www.worldbank.org/ext/en/legal/terms-conditions/datasets). Explain the matched-year averaging and percentage-point calculations. Identify the stored retrieval date or range when presenting data provenance.

Explain in About that the data covers selected countries and annual national estimates. Publication lags, revisions, missing years, and methodological differences affect comparisons. Modeled unemployment and national inflation do not measure local labor conditions or a firm's own costs. Collect no personal or business financial inputs. [Data dictionary and ethics](data_dictionary.md) · [Coverage and fairness audit](data_quality.md)

After approval and review, deploy the public Streamlit service to Render from GitHub `main` using [the existing blueprint](../render.yaml). Verify both views over HTTPS without signing in. Add the Student Developer Pack custom domain when available, or document actual pending approval and provide the working Render HTTPS URL. Include a free-tier cold-start notice and document local setup, launch instructions, configuration variable names, and the deployed URL in the README.

Store `APP_DATABASE_URL` in Render environment settings and in an ignored local environment file where needed. Keep owner and sync-writer credentials outside the web service. This milestone needs no LLM key or website password for public views. Keep secrets out of code, logs, screenshots, recordings, and repository history.

## Acceptance and verification

| Area | Evidence required |
| --- | --- |
| Filters and calculations | Verify both defaults and change country and year inputs. Compare output with the existing SQL and golden questions. Exercise reversed or invalid years and duplicate inflation selections. |
| Coverage and errors | Test shared years, too little overlap, stored NULL, absent rows, numeric zero, nonconsecutive unemployment values, empty results, and a simulated database failure. Verify no gap is filled with zero and no raw error appears. |
| Cache and freshness | Check repeat requests and different filter combinations. Verify the 600-second TTL, a timestamp just before and just after 24 hours, no recorded success, and a failed freshness lookup. Use controlled test inputs. |
| Code tour and Supabase | Tate verifies each claim against file and line references at the reviewed commit. Check the two default inflation averages and one displayed annual unemployment rate directly in Supabase. Record SQL, filter values, result, rounding, timestamp, and commit. Verify the role used by Render can read the required data and that the existing zero-row, rollback-only write probes return permission denied. Record sanitized evidence. |
| Release and course evidence | Rerun the existing automated suite and exercise the dashboard in a signed-out browser at desktop and narrow widths. Verify HTTPS, deployed commit, cold-start notice, attribution, and README instructions. Record the AI review decisions, peer review and responses, two genuine timed website uses and one resulting improvement, separate ungrounded golden-question evidence, and a 4–6 minute screencast. Tate records personal usage and verification evidence as it occurs. |

## Decisions for approval

- Confirm the defaults and **two shared numeric years** as the minimum for inflation summary cards. Query 2 and Q05 require full coverage of their fixed window. The proposed interactive comparison follows Q10 and discloses excluded years.
- Confirm the year controls may include the current UTC year even when observations are unpublished. The database year constraint is broader than the proposed dashboard range.
- Confirm a single-page dashboard with two views and no public assistant placeholder. The starter includes an Assistant section, and the blueprint lists future password and LLM settings. Neither is required to use the proposed views.
- Confirm the custom-domain status before deployment. The README still has a placeholder, and the blueprint's service name does not establish a live URL.
