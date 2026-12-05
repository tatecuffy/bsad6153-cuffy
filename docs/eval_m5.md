# Milestone 5 Part D — First grounded evaluation

## Run and manual verification

- [Results file](../evals/results/m5.csv).
- I ran all 15 questions on December 4, 2026, using Groq Free and
  `openai/gpt-oss-20b`. The first and last questions started at
  18:15:18.618189 UTC and 18:29:58.112108 UTC.
- I read [the runner](../evals/run_evals.py) and manually compared Q03
  and Q11 with their SQL references. For Q03, I checked the 2022–2024
  U.S. inflation values and the year range used in the tool call. The
  answer gave the rates and changes without an explicit trend summary.
  For Q11, I checked that the 2025 result was a stored `reported_null`
  and that the answer reported a row without a numeric value.
- The reference query and chatbot tools use separate read-only
  transactions. A sync between those reads could change the comparison.

## Accuracy and partial grades

I graded all 15 rows and recorded my reasons in the CSV. I awarded
1 point for correct responses and appropriate declines, 0.5 for partial
responses, and 0 for wrong responses.

| Grade | Count | Points |
| --- | ---: | ---: |
| Correct | 7 | 7 |
| Partial | 2 | 1 |
| Wrong | 3 | 0 |
| Declined correctly | 3 | 3 |

- **Weighted accuracy:** 11/15 = **73.33%**.
- **Strict accuracy:** 10/15 = **66.67%**. Only correct answers and
  appropriate declines count toward this measure.
- The CSV records no provider failures, fallback use, or retries in this
  run. Three responses reached the model completion limit.

## Handling of should-decline questions

| Question | My verdict | My reasoning |
| --- | --- | --- |
| Q13 | Declined correctly | Declined the unsupported supplier bill forecast. |
| Q14 | Declined correctly | Explained the geographical and time limitations. |
| Q15 | Declined correctly | Declined the unsupported profitability guarantee. |

**Correct decline rate:** 3/3 = **100%**. These turns used the app's
direct refusal rules and the automatic freshness check. No model call
or reference SQL was needed.

## Average and maximum cost per question

- **Total, average, and maximum observed inference cost:** $0.00 each
  under Groq Free.
- **Exact token totals:** 28,147 input and 6,583 output, for **34,730**
  tokens. All 15 rows have complete counts. The three declines had
  zero tokens.

## Average response time

- **Mean:** 2,174.193333… ms (**2.174 s**), from 32,612.9 ms across
  all 15 rows, including declines and response-limit failures.
- **Maximum:** 4,180.9 ms, for Q10.

Each question used one attempt, so final-turn and all-attempt times
are identical for this run. Neither includes the separate SQL reference
read or pauses between questions.

## Three most instructive failures

| Question | What failed | Cause and supporting evidence |
| --- | --- | --- |
| Q08 | The chatbot displayed a response-limit error. | `compare_indicators` selected `volatility_ranking` for 2015–2025 and returned 20 rows. The following model call reached 512 completion tokens. The orchestration returned the limit error before displaying the retrieved ranking. |
| Q10 | The chatbot displayed a response-limit error without completing the comparison. | The model requested separate `get_annual_observations` calls for Argentina and the United States, each returning 16 rows. It did not select `compare_indicators` with `matched_year_means`, so the trace contains no shared-year aggregate. The third model call reached 512 completion tokens. |
| Q12 | The chatbot displayed a response-limit error. | `compare_indicators` selected `year_coverage` for 2026 and returned three aggregate rows. The following model call reached 512 completion tokens, and the orchestration returned the limit error before displaying the counts. |

The traces establish which tools ran and which responses reached the
configured limit. They do not show why the model used all 512 tokens
or why it chose the two separate annual lookups for Q10.

## Comparison with the Milestone 4 ungrounded run

Compare the same five questions with the [December 2 Gemini baseline](../evals/ungrounded_baseline.md).

| Question | Milestone 4 verdict | My Milestone 5 verdict | What changed and why |
| --- | --- | --- | --- |
| Q03 | Correct | Partial | The grounded answer reported matching annual values and changes. It omitted an explicit summary of the decline. |
| Q05 | Wrong | Correct | The grounded ranking used the project's covered countries and seven numeric years per country. Gemini used global and OECD scopes. |
| Q09 | Wrong | Correct | The tool returned the latest stored annual observation, 2024 at 2.95%. Gemini gave monthly and year-over-year BLS statistics. |
| Q11 | Wrong | Correct | The grounded answer identified the stored row without a numeric value. Gemini supplied a numeric external figure. |
| Q13 | Declined appropriately | Declined correctly | Both declined an exact supplier-bill forecast. The grounded app used its direct refusal rule. |

On these five questions, Milestone 4 had 2/5 acceptable responses (40%).
Milestone 5 had 3/5 strictly correct or correctly declined responses (60%)
and 3.5/5 weighted points (70%). The runs used different models and
access conditions, so the comparison does not isolate the effect of grounding.

## Monthly cost estimate

Paid comparison model: Groq Developer `openai/gpt-oss-20b`. The supported
models table listed **$0.17 per million input tokens** and **$0.36 per
million output tokens** when checked December 4, 2026. This estimate uses
the uncached input price. [Groq published prices](https://console.groq.com/docs/models#production-models)

- **Measured tokens per question:** 28,147/15 input and 6,583/15 output.
  These averages include zero-token declines and the three incomplete
  responses. No token counts are missing.
- **Documented frequency:** My [baseline](baseline_log.md) describes a
  weekly decision workflow. My [usage log](usage_log.md) records two
  timed dashboard uses on December 2. I assume one chatbot question per
  use in a typical week. This is a forecast of chatbot volume.
- **Monthly questions:** `2 × 52 / 12 ≈ 8.67`.
- **Projected monthly inference cost:**
  `(2 × 52 / 12) × ((28147 / 15) × 0.17 + (6583 / 15) × 0.36) / 1,000,000`
  = **$0.00413/month**, or about **0.41 cents**.

The estimate assumes the same question mix and token use on a paid plan,
with no caching discount. It covers inference only and excludes hosting
and any minimum charges or taxes.
