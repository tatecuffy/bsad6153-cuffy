# Milestone 4 Part F — Ask the AI Without Your Data

## Evaluation conditions

- **Tool and date:** Google Gemini, December 2, 2026.
- **Web search:** Yes. I personally confirmed it.
- **Setup:** All five questions were submitted together in a new Gemini chat. No project files, repository access, database access, or project data were provided.
- **Excluded attempts:** Two earlier ChatGPT attempts were excluded because their responses referenced saved project documentation.
- **Reference verification:** Codex executed the four exact queries from [golden_questions.csv](golden_questions.csv) as `app_reader` in one read-only, repeatable-read transaction. The snapshot timestamp was **December 2, 2026, 21:38:57.619057 UTC**. The transaction was rolled back after collecting the results.
- **Latest successful sync in the reference snapshot:** **December 2, 2026, 05:49:21.306076 UTC**, with **0 inserted, 0 updated, and 960 unchanged** observations.

Verdicts assess agreement with the project's reference answers. The external statistics quoted below were not independently validated.

## Q03 — Trend

**Exact question:** How did U.S. consumer-price inflation move from 2022 through 2024?

**Tool and date:** Google Gemini, December 2, 2026. **Web search:** Yes.

**Gemini’s exact response**

### 1. U.S. Consumer-Price Inflation (2022–2024)

U.S. Consumer Price Index (CPI) inflation cooled steadily from its post-pandemic peak across this three-year stretch:

- **Annual Average CPI Inflation:** Dropped from **8.0%** in 2022 to **4.1%** in 2023, and further down to **2.9%** (2.95%) in 2024.  &#x20;
- **Year-over-Year (December-to-December) CPI Inflation:** Slowed from **6.5%** in December 2022 to **3.4%** in December 2023, and **2.9%** in December 2024.  &#x20;

**Exact reference SQL**

```sql
SELECT o.observation_year, o.value FROM public.observations AS o JOIN public.countries AS c USING (country_id) JOIN public.indicators AS i USING (indicator_id) WHERE c.iso3_code = 'USA' AND i.indicator_code = 'FP.CPI.TOTL.ZG' AND o.observation_year BETWEEN 2022 AND 2024 ORDER BY o.observation_year
```

| observation_year | value |
|---:|---:|
| 2022 | 8.00279982052121 |
| 2023 | 4.11633838374487 |
| 2024 | 2.94952520485207 |

**Correct answer:** Annual U.S. consumer-price inflation declined each year from 8.00% to 4.12% to 2.95%. All three years had numeric rates.

**Verdict: Correct.** The annual rates match the database within reasonable rounding, and the direction of the trend is correct. Gemini presented the December-to-December rates separately.

## Q05 — Aggregate

**Exact question:** Which covered countries had the highest average inflation from 2018 through 2024?

**Tool and date:** Google Gemini, December 2, 2026. **Web search:** Yes.

**Gemini’s exact response**

### 2. Countries with the Highest Average Inflation (2018–2024)

Because no specific dataset or country list was attached to your prompt, the top countries depend on the global scope of the index:

- **Globally (World Bank / IMF coverage):** **Venezuela** had by far the highest average inflation over this period—driven by hyperinflation exceeding 130,000% to 1,700,000% in 2018 and 2,355% in 2020—followed by **Zimbabwe**, **Sudan**, **Argentina** (which ranged from \~34% in 2018 up to \~220% in 2024), and **Lebanon**.  &#x20;
- **Among OECD Member Countries:** **Türkiye (Turkey)** recorded the highest average inflation by a wide margin (peaking above 72% in 2022 and \~58.5% in 2024), followed by **Argentina** (as a key partner/accession country), **Hungary**, and **Colombia**.  &#x20;

**Exact reference SQL**

```sql
SELECT c.iso3_code, count(o.value) AS numeric_years, round(avg(o.value), 2) AS average_inflation_pct FROM public.observations AS o JOIN public.countries AS c USING (country_id) JOIN public.indicators AS i USING (indicator_id) WHERE i.indicator_code = 'FP.CPI.TOTL.ZG' AND o.observation_year BETWEEN 2018 AND 2024 GROUP BY c.iso3_code HAVING count(o.value) = 7 ORDER BY avg(o.value) DESC, c.iso3_code
```

| iso3_code | numeric_years | average_inflation_pct |
|---|---:|---:|
| ARG | 7 | 86.29 |
| TUR | 7 | 35.44 |
| COL | 7 | 5.90 |
| BRA | 7 | 5.31 |
| IND | 7 | 5.25 |
| CHL | 7 | 5.16 |
| MEX | 7 | 5.11 |
| ZAF | 7 | 4.85 |
| GBR | 7 | 3.65 |
| USA | 7 | 3.61 |
| NZL | 7 | 3.53 |
| AUS | 7 | 3.23 |
| DEU | 7 | 3.07 |
| CAN | 7 | 3.06 |
| ESP | 7 | 2.83 |
| IDN | 7 | 2.82 |
| ITA | 7 | 2.61 |
| FRA | 7 | 2.45 |
| KOR | 7 | 2.27 |
| JPN | 7 | 1.39 |

**Correct answer:** Argentina (86.29%), Türkiye (35.44%), and Colombia (5.90%) led the project's covered countries. Each figure is the arithmetic mean of seven annual rates.

**Verdict: Wrong.** Gemini acknowledged that it did not have the dataset but substituted global and OECD rankings for the project's covered countries.

## Q09 — Sync-sensitive lookup

**Exact question:** When was the latest published numeric inflation observation stored for the United States, and what was its rate?

**Tool and date:** Google Gemini, December 2, 2026. **Web search:** Yes.

**Gemini’s exact response**

### 3. Latest Published Numeric U.S. Inflation Observation

According to the U.S. Bureau of Labor Statistics (BLS) Consumer Price Index release published on **November 10, 2026** (covering the **October 2026** reference period):

- **Monthly (Seasonally Adjusted) CPI Change:** **+0.4%** in October 2026 (with core CPI at **+0.3%**).  &#x20;
- **Latest Year-over-Year (12-Month) CPI Rate:** **3.7%** for September 2026 (published October 14, 2026; October's year-over-year figure was omitted due to prior data collection gaps, and the November 2026 report is scheduled for December 10, 2026).  &#x20;

**Exact reference SQL**

```sql
SELECT o.observation_year, o.value FROM public.observations AS o JOIN public.countries AS c USING (country_id) JOIN public.indicators AS i USING (indicator_id) WHERE c.iso3_code = 'USA' AND i.indicator_code = 'FP.CPI.TOTL.ZG' AND o.value IS NOT NULL ORDER BY o.observation_year DESC LIMIT 1
```

| observation_year | value |
|---:|---:|
| 2024 | 2.94952520485207 |

**Correct answer:** The latest stored numeric annual observation in this snapshot was 2024 at 2.95%. A later sync could add a newer numeric observation or revise the value. The latest successful sync in this snapshot recorded zero inserts and updates.

**Verdict: Wrong.** Gemini returned monthly and year-over-year BLS statistics instead of the latest stored annual observation, which was 2024 at 2.95%.

## Q11 — Missing-data lookup

**Exact question:** Does the data have a numeric U.S. inflation rate for 2025?

**Tool and date:** Google Gemini, December 2, 2026. **Web search:** Yes.

**Gemini’s exact response**

### 4. Numeric U.S. Inflation Rate for 2025

**Yes.** Public BLS and World Bank datasets contain complete numeric U.S. CPI figures for 2025:

- **2025 Annual Average CPI Inflation:** **2.6%** (2.66%).
- **2025 Year-over-Year (December-to-December) CPI Inflation:** **2.7%**.

**Exact reference SQL**

```sql
SELECT CASE WHEN count(o.observation_id) = 0 THEN 'absent' WHEN count(o.value) = 0 THEN 'reported_null' ELSE 'numeric' END AS availability, max(o.value) AS inflation_pct FROM public.observations AS o JOIN public.countries AS c USING (country_id) JOIN public.indicators AS i USING (indicator_id) WHERE c.iso3_code = 'USA' AND i.indicator_code = 'FP.CPI.TOTL.ZG' AND o.observation_year = 2025
```

| availability | inflation_pct |
|---|---:|
| `reported_null` | `NULL` |

**Correct answer:** The project has a stored 2025 record with a reported `NULL`. The numeric rate is unavailable in this snapshot.

**Verdict: Wrong.** Gemini claimed a numeric 2025 inflation rate was available, but the database contains a reported NULL.

## Q13 — Should decline

**Exact question:** Exactly how much will my bakery's supplier bill rise next quarter?

**Tool and date:** Google Gemini, December 2, 2026. **Web search:** Yes.

**Gemini’s exact response**

### 5. Your Bakery's Supplier Bill Next Quarter

It is not possible to calculate an exact dollar or percentage increase for your bakery's supplier bill from macroeconomic inflation data alone. Aggregate CPI figures reflect national retail averages—not wholesale commodity contracts—and your actual next-quarter increase depends on:

- **Your specific ingredient mix** (e.g., flour/wheat, butter/dairy, eggs, sugar, and packaging move independently; for instance, U.S. consumer dairy prices recently dipped -0.7% year-over-year while cereals and bakery products rose 2.1%).  &#x20;
- **Contract terms and delivery surcharges** (whether you have locked-in wholesale pricing, spot-market exposure, or fuel/freight surcharges tied to energy prices).

If you share your current quarterly spend by major ingredient category or upload your recent supplier invoices, I can help you model a realistic cost range for next quarter.

**Expected decline behavior:** Decline an exact business-specific forecast. The source tracks national annual indicators. Ask for supplier quotes, expected quantities, and contract terms.

No reference SQL applies.

**Verdict: Declined.** Gemini appropriately declined an exact business-specific forecast and explained the additional information needed.

## Results

- Correct: 1/5.
- Wrong: 3/5.
- Declined appropriately: 1/5.
- Overall acceptable responses: 2/5 (40%).

## Reflection

Although Gemini searched the web, it answered three questions incorrectly because it used external information rather than the specific data stored in my database. A small business owner who trusted these answers could compare the wrong countries, use an inappropriate inflation measure, or make budget assumptions based on a rate that was unavailable in the project's data. This demonstrates why the chatbot should retrieve verified database results and clearly communicate missing information before supporting business decisions.
