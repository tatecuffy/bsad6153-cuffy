# Final Business Case | Small Business Economic Data Assistant

## 1. Executive summary

Small-business managers need a quick way to check whether economic trends warrant reviewing costs, staffing, or sales assumptions. I built a public dashboard, a signed-in chatbot that cites database records, and an agent that drafts budget-review briefings for human approval. In two coursework exercises, the dashboard median was 2 minutes 15 seconds versus a 10-minute baseline, while the additional decision-making value of the chatbot and agent remains unmeasured. I paid $0 for project services, recorded inference cost was $0.00 on Groq Free, and an assumed paid workload projects about $0.44 per month for 100 users before labor and other operating costs. I recommend continuing a controlled, dashboard-first pilot and expanding AI use only if it improves decisions compared with the dashboard alone.

## 2. Problem and workflow

My original workflow involved finding World Bank figures, aligning reporting years, and checking gaps before deciding whether to review business assumptions. The dashboard brings those checks together for inflation and unemployment. The chatbot supports follow-up questions across tracked indicators, and the agent drafts briefings covering inflation, unemployment, and GDP growth. Before acting, a manager still needs actual business costs, sales, and local conditions. [Original brief at `ce0bff5`](https://github.com/tatecuffy/bsad6153-cuffy/blob/ce0bff5/docs/implementation_brief.md#L5-L26) · [Usage log](usage_log.md) · [Agent design](agent_design.md)

## 3. Should this use AI? Revisited

Manual research remains viable and supplied the baseline. The SQL dashboard made comparable figures and missing years easier to find in the timed exercises. The chatbot adds plain-language follow-ups and cited answers. In a hosted check, it recovered the correct inflation figure through a database fallback after a provider error. The agent adds a structured briefing and approval record. These AI capabilities worked in testing, but their incremental decision value remains unmeasured. [Usage log](usage_log.md) · [Hosted verification](https://github.com/tatecuffy/bsad6153-cuffy/blob/1646c15/docs/implementation_brief.md#L142-L148)

## 4. Measured results

| Evaluation | Weighted / strict accuracy or task result | Declines or stops | Median / max time |
| --- | --- | --- | ---: |
| M5 baseline · 15 questions | 73.33% / 66.67% | 3/3 declines | 2.30 / 4.18 s |
| M6 initial · 15 questions | 56.67% / 46.67% | 3/3 declines | 1.87 / 3.19 s |
| M6 unchanged rerun · 15 questions | 86.67% / 73.33% | 3/3 declines | 2.15 / 4.00 s |
| M6 targeted correction · 4 questions | 87.50% / 75.00% | Untested | 1.44 / 2.33 s |
| M6 agent · 6 runs | 6/6 passed, 3/3 task pairs consistent | Two correct no-update stops | 2.94 / 3.14 s |

I graded chatbot answers against saved SQL results or expected declines. Weighted scoring gives partial answers half credit. The initial M6 run had four response-limit failures and one provider error. All five recovered on the unchanged full rerun. A separate four-question evaluation after the correction revisited the questions that had hit the limit. It matched their rerun grades and reduced model calls from eight to three, though one answer still omitted an explicit trend summary. That retest provides no new full-set accuracy score. Agent timings exclude human review. In a separate hosted check, I accepted proposal **#14** and Codex verified the saved decision for run **#18**. [Evaluation and commits](eval_report.md) · [Hosted verification](https://github.com/tatecuffy/bsad6153-cuffy/blob/1646c15/docs/implementation_brief.md#L142-L148)

The dashboard beat its **6-minute** target in the two recorded exercises. The LLM target of reducing a combined review from **12 minutes to 8 minutes or less** and beating a matched dashboard review remains untested. Professor Garcia excused the classmate test, so independent first-time user evidence is unavailable. [Original targets](https://github.com/tatecuffy/bsad6153-cuffy/blob/ce0bff5/docs/implementation_brief.md#L21-L26) · [Part C exemption](https://github.com/tatecuffy/bsad6153-cuffy/blob/1646c15/docs/user_test.md)

## 5. Measured cost

I paid **$0** for Groq, Render, Supabase, GitHub Actions, and World Bank API access during the project. Separately, the evaluation recorded **$0.00 per chatbot question and $0.00 per agent run** on Groq Free. The original brief budgeted **$0** for Render Free, Supabase Free, GitHub Actions within quota, and public World Bank API access. Those were planning assumptions. The amounts I paid are self-reported, and the repository documents the Render Free deployment. [Recorded inference costs](eval_report.md#method-and-results) · [Original service budget](https://github.com/tatecuffy/bsad6153-cuffy/blob/ce0bff5/docs/implementation_brief.md#L28-L34) · [Render verification](app_verification.md#december-2-personal-public-deployment-verification)

At an assumed two chatbot questions and one agent run per user per week, observed token averages and historical Groq Developer rates for `openai/gpt-oss-20b` project **$0.0044 per user per month** or **$0.44 for 100 users** in paid inference. The agent average includes no-update stops. The original **$0.90/month** projection used Claude Haiku 4.5 prices and assumed 100 monthly interactions at 4,000 input and 1,000 output tokens each. The estimates differ in provider, pricing, workload, and tokens per turn. I did not measure actual monthly AI decision-use frequency or formally track development, maintenance, or review time, so total operating cost remains unknown. [Paid rates and chatbot tokens](eval_m5.md#monthly-cost-estimate) · [Agent results](../evals/results/m6.csv) · [Original estimate](https://github.com/tatecuffy/bsad6153-cuffy/blob/ce0bff5/docs/implementation_brief.md#L28-L34)

## 6. Risks and monitoring

Stale figures or unsupported recommendations could lead managers to misjudge costs or demand, affecting employee hours and supplier orders. Database tests denied source deletion, writer approval, insertion of an accepted proposal, and reviewer edits to proposal content. Shared sign-in limits individual accountability. Ten red-team tests passed under their documented conditions, with an offline input-length pass after an inconclusive browser attempt. A narrow guard reduced three fabrication requests from **2,883 model tokens to zero** while preserving safe refusals. The freshness check and budget reservation still run. [7.3 permissions and risks](https://github.com/tatecuffy/bsad6153-cuffy/blob/1646c15/docs/implementation_brief.md#L104-L148) · [Permission tests](agent_design.md#required-denial-tests) · [Red-team results](red_team.md)

| Proposed pilot alert | Threshold | Recipient and response |
| --- | --- | --- |
| Stale data | Over 24 hours since last successful sync | Maintainer checks the sync and pauses current-data briefings. |
| Unsupported figure or citation | One confirmed case | Maintainer pauses the affected AI feature and checks SQL. |
| Unauthorized access or write | One confirmed incident | Maintainer and database administrator suspend affected access and investigate. |
| Provider failures or spend | Three failures in a day or projected spend above budget | Maintainer and budget owner review and pause model calls as needed. |

## 7. Adoption plan

Start with owner-managers or operations leads who review expenses, staffing, and sales. Keep sources, years, gaps, and freshness visible. Observe where first-time users get stuck and time them through a checked decision. Then compare matched chatbot and agent exercises, with human review of every proposal. This would help address the evidence gap left by the excused classmate test. [7.3 adoption evidence](https://github.com/tatecuffy/bsad6153-cuffy/blob/1646c15/docs/implementation_brief.md#L175-L192)

## 8. Measured verdict

I recorded five manual baseline exercises and two coursework dashboard uses. The dashboard exercises took **3 minutes** for inflation and **1 minute 30 seconds** for unemployment. Median time went from **10 minutes to 2 minutes 15 seconds**, a preliminary reduction of **7 minutes 45 seconds (77.5%)**. Confidence rose from **4/5 to 5/5** on both matched tasks. My recommendations remained broadly the same, and I recorded no actual budget or staffing change. I have no timed chatbot or agent decision exercise. I intend to keep using the system after the course to identify improvements and determine whether the chatbot and agent add value beyond the dashboard. [Baseline log](baseline_log.md#L11-L15) · [Usage log](usage_log.md) · [7.3 usage analysis](https://github.com/tatecuffy/bsad6153-cuffy/blob/1646c15/docs/implementation_brief.md#L150-L173)

## 9. Final scorecard

| Factor | 4.3 | 7.3 | Final | Evidence |
| --- | --- | --- | --- | --- |
| Real user and workflow | Green | Green | Green | Defined decision and timed coursework exercises. |
| Data access | Green | Green | Green | Verified ingestion and restricted reads. |
| Data understanding | Green | Green | Green | Documented definitions, coverage, and missing values. |
| Freshness and monitoring | Yellow | Yellow | Yellow | Visible sync status and irregular cadence. |
| Grounding | Yellow | Yellow | Yellow | Database sources and checks, with incomplete answers. |
| Bounded autonomy | Yellow | Green | Green | Fixed limits, restricted writes, and human review. |
| Evaluation | Red | Green | Green | Repeatable SQL-based grading and retests despite variable accuracy. |
| Measured value and cost | Yellow | Yellow | Yellow | Preliminary dashboard savings and unmeasured incremental AI value. |
| Adoption | Red | Red | Red | No documented use outside coursework or independent first-time test. |
| Governance and accountability | Yellow | Yellow | Yellow | Tested permissions, shared reviewer sign-in, and unverified account spending cap. |

I retained all ten 7.3 ratings. **Measured value and cost is my biggest concern** because I have yet to measure whether the AI features improve decisions enough to justify their added time and oversight. [Original scorecard](https://github.com/tatecuffy/bsad6153-cuffy/blob/ce0bff5/docs/implementation_brief.md#L40-L53) · [7.3 scorecard](https://github.com/tatecuffy/bsad6153-cuffy/blob/1646c15/docs/implementation_brief.md#L175-L192)

## 10. Recommendation

Continue a controlled, dashboard-first pilot. Before widening access, gather independent first-time user evidence, agree on freshness and spending limits, verify operating costs, and assign accountable reviewers. Expand chatbot or agent use only if matched exercises show better checked decisions or meaningful time savings after retries, evidence checks, and human review.
