# Usage Log (Weeks 4&ndash;8)

Every time you use your own website for your real decision, add a row, using the same columns as
your baseline log plus two more. Time yourself again so you can compare with your baseline.

| Date | What I was deciding | What I looked at | What I wished I knew | What I used on the site | Did it help? Why or why not? | Time (min) | Confidence (1&ndash;5) |
|---|---|---|---|---|---|---|---|
| November 23, 2026 (pre-website database test) | How did average annual consumer-price inflation in Argentina and the United States compare from 2018 through 2024? | Seven-year Argentina–U.S. inflation results from Question 2 in `db/queries.sql`. | I wanted an easier way to retrieve the comparison without troubleshooting Python or running a technical command. | No website used. I ran a read-only database check and SQL query. | Yes. I retrieved the seven-year comparison: Argentina averaged 86.29% and the United States averaged 3.61%. | Approximately 8, including troubleshooting | 4/5 |
| December 2, 2026 | Should a U.S. small business review its operating expense assumptions based on recent inflation trends? | U.S. inflation was 8.00% in 2022, 4.12% in 2023, and 2.95% in 2024. The 2025 value was unavailable. | Actual supplier costs, utilities, transportation expenses, wages, and budgeted versus actual expenses. I wanted to review one country's inflation without selecting a second country. | Inflation dashboard with United States and Canada filters, 2022–2025, summary metrics, trend chart, and observation table. | Yes. I would review operating expense assumptions because falling inflation does not necessarily mean falling prices. | 3 | 5/5 |
| December 2, 2026 | Should a U.S. small business review staffing and sales assumptions based on recent unemployment trends? | U.S. unemployment was 3.64% in 2023, 4.02% in 2024, and 4.20% in 2025. | Local hiring conditions, customer demand, actual sales, labor costs, and staffing requirements. | Unemployment dashboard with the United States filter, 2023–2025, summary metrics, trend chart, and observation table. | Yes. I would review staffing and sales assumptions before making adjustments. | 1.5 | 5/5 |

**Notes on anything that went wrong, or that I didn't trust:**

The first attempt, `python scripts/check_db.py --app`, failed because `psycopg` was unavailable in the Python environment I was using. I reran the check with the virtual environment's Python executable. The read-only connection returned counts of 20 countries, 3 indicators, 960 observations, and 10 sync runs. I then ran Question 2 to retrieve the inflation comparison. A simple website or interface would make this information easier for nontechnical users to access.

**Comparison with the October 31 baseline**

In my [baseline log](baseline_log.md), I spent 10 minutes reviewing U.S. inflation to decide whether a small business should revisit its operating expenses. I rated my confidence 4/5. The November 23 comparison took approximately 8 minutes, including troubleshooting, and I rated my confidence 4/5 again. The tasks differed, so this test does not establish that the assistant is faster.

For the two December 2 website uses, I personally operated the public site,
measured the times, rated my confidence, and interpreted the results.

| Decision | Baseline time | Website time | Time saved | Time reduction | Baseline confidence | Website confidence |
|---|---:|---:|---:|---:|---|---|
| Inflation and operating expenses | 10 min | 3 min | 7 min | 70% | 4/5 | 5/5 |
| Unemployment and staffing | 10 min | 1 min 30 sec | 8 min 30 sec | 85% | 4/5 | 5/5 |
| **Combined** | **20 min** | **4 min 30 sec** | **15 min 30 sec** | **77.5%** | **4/5 each** | **5/5 each** |

The 77.5% reduction is preliminary evidence from my two December 2 uses.
This comparison does not establish how much of the time savings came from
the website itself. The November 23 database test is excluded from the
website timings above.

### Improvement from the inflation use

I wanted a single-country option because my decision concerned U.S.
inflation and the public dashboard required a second country. A
single-country mode was implemented locally with a country and year
selector, latest rate, annual change, numeric-year coverage, a trend chart,
and an observation table. I personally verified the feature locally and on
the public site in Microsoft Edge InPrivate on December 2, 2026, after
Render automatically deployed commit `492f3cb`. All four public
functionality checks passed. The times above reflect the two uses of the
public site before this improvement. [Public verification](app_verification.md#personal-public-checks-after-pr-8)
