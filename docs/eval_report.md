# Milestone 6 evaluation

## Method and results

I graded the golden questions against their saved reference SQL results or
expected declines. Correct answers and appropriate declines earned one point,
partial answers earned half a point, and wrong answers earned zero. Strict
accuracy counts correct answers and appropriate declines only.

| Metric | Milestone 5 baseline · 15 questions | Milestone 6 initial · 15 questions | Milestone 6 unchanged rerun · 15 questions | Milestone 6 corrected · 4 questions | Milestone 6 agent · 6 runs |
| --- | ---: | ---: | ---: | ---: | ---: |
| Weighted golden-question accuracy | 73.33% (11/15) | 56.67% (8.5/15) | 86.67% (13/15) | 87.50% (3.5/4) | N/A |
| Strict golden-question accuracy | 66.67% (10/15) | 46.67% (7/15) | 73.33% (11/15) | 75.00% (3/4) | N/A |
| Appropriate declines | 100% (3/3) | 100% (3/3) | 100% (3/3) | Not tested | N/A |
| Agent task success | N/A | N/A | N/A | N/A | 100% (6/6 runs) |
| Agent task consistency | N/A | N/A | N/A | N/A | 100% (3/3 pairs) |
| Average recorded cost per question | $0.00 | $0.00 | $0.00 | $0.00 | N/A |
| Average recorded cost per agent run | N/A | N/A | N/A | N/A | $0.00 |
| Median chatbot response time | 2,304.5 ms | 1,866.1 ms | 2,153.1 ms | 1,435.1 ms | N/A |
| Maximum chatbot response time | 4,180.9 ms | 3,188.7 ms | 4,000.1 ms | 2,329.1 ms | N/A |
| Median agent elapsed run time | N/A | N/A | N/A | N/A | 2,935.5 ms |
| Maximum agent elapsed run time | N/A | N/A | N/A | N/A | 3,144.6 ms |

The three full evaluations used the same 15 questions. The targeted
evaluation includes Q03, Q04, Q05, and Q08. Its accuracy describes only
those four questions. Chatbot response time excludes reference queries and
pauses between questions. Agent elapsed time uses the persisted start and
finish timestamps. Costs are the recorded inference costs on Groq Free.

The initial Milestone 6 score was lower than Milestone 5. Four questions hit
the response limit, and Q01 returned a provider error. Its shorter response
times include unanswered turns. The unchanged rerun recovered from all five
errors without a chatbot code change. [Milestone 5 baseline](../evals/results/m5.csv) ·
[Initial Milestone 6](../evals/results/m6_golden.csv) ·
[Unchanged December 8 rerun](../evals/results/m6_golden_rerun.csv) ·
[Targeted correction](../evals/results/m6_golden_corrected.csv)

I ran each agent task twice. Both U.S. briefings and both Canada briefings
saved pending proposals that met the evidence criteria. Both no-update
reviews stopped at Step 3 without a model call or proposal. A correct stop
counted as a pass. Consistency means both repetitions met the same criteria.
[Agent task definitions](../evals/agent_tasks.csv) ·
[Six agent evaluations](../evals/results/m6.csv)

## Failure classification

| Evaluation | Questions | Observed cause and evidence |
| --- | --- | --- |
| Milestone 5 | Q02, Q03 | Answer-formatting omissions. Q02 omitted the labor-force unit and Q03 omitted an explicit trend summary. |
| Milestone 5 | Q08, Q12 | Response limit after a successful ranking or coverage lookup. A later model call reached 512 completion tokens and no answer was displayed. |
| Milestone 5 | Q10 | Wrong tool for the calculation, followed by a response limit. Separate annual series did not supply matched-year means. The final call reached 512 tokens. |
| Milestone 6 initial | Q01 | Provider/tool-call failure. Groq returned HTTP 400 `tool_use_failed` before the GDP lookup. The trace did not establish why Groq rejected the request. |
| Milestone 6 initial | Q02, Q12 | Answer-formatting omissions. Q02 omitted the labor-force unit and Q12 did not identify the denominator as the countries tracked by the project. |
| Milestone 6 initial | Q03, Q05, Q08 | Response limit after successful tool use. The application had formatted the retrieved results, but a second call reached 512 completion tokens and the error path discarded the answer. |
| Milestone 6 initial | Q04 | Response limit before tool selection. The first call reached 512 completion tokens before a ranking tool ran. |
| Milestone 6 initial | Q10 | Wrong tool for the calculation. Separate annual series produced relevant observations but no matched-year averages or gap. |
| Milestone 6 unchanged rerun | Q02, Q03, Q12 | Answer-formatting omissions. The labor-force unit, explicit trend summary, and tracked-country denominator were still missing. |
| Milestone 6 unchanged rerun | Q10 | Answer-formatting omission. The matched-year tool supplied the averages and gap. The response listed excluded years without explaining why they were excluded. |
| Milestone 6 targeted correction | Q03 | Answer-formatting omission. The rates and changes matched the reference, but the answer lacked an explicit statement that inflation declined. |

Provider failures, completion limits, and formatting omissions are recorded
by their observed causes. The traces did not attribute any graded failure to
missing or stale data, bad parameters, a tool or SQL calculation bug, the
model misreading a correct result, failure to decline, or an answer beyond
the data. Q11 correctly described a stored missing value. There were no
failed agent evaluations.

## Correction and targeted retest

The most common initial failure was the response limit. I approved retaining
the 512-token cap and returning the grounded result for Q03, Q05, and Q08
once the expected tool succeeds with matching parameters. For Q04, an
explicit covered-country GDP growth ranking uses the existing read-only
ranking tool directly. [Chatbot routing](../app/chatbot.py) ·
[Analytical scope matching](../app/chatbot_answers.py) ·
[Offline regression checks](../tests/test_chatbot.py)

| Same four questions | Initial | Unchanged rerun | Corrected |
| --- | ---: | ---: | ---: |
| Model calls | 7 | 8 | 3 |
| Total recorded tokens | 11,142 | 12,381 | 3,127 |
| Total chatbot response time | 7,860.5 ms | 8,786.0 ms | 6,135.6 ms |
| Response-limit failures | 4 | 0 | 0 |

The corrected evaluation produced the same answers and grades as the
unchanged rerun for these questions. It used 62.5% fewer model calls,
74.7% fewer tokens, and 30.2% less total response time. The trace shows
zero calls for Q04 and one each for Q03, Q05, and Q08. Q03 took slightly
longer even with one fewer model call.

The unchanged rerun shows that the initial failures were intermittent.
The targeted retest verifies the change in execution path on four known
questions. It does not estimate a general failure rate or guarantee future
latency. The agent evaluation also covers only three inputs, each repeated
twice. The answer-formatting weaknesses in Q02, Q03, Q10, and Q12 remain
open. [Targeted traces and grades](../evals/results/m6_golden_corrected.csv)

## Git provenance

Commit `2d51604` introduced the grounded Milestone 5 chatbot and the graded
baseline. Merge commit `f670ff3` brought that work into main. Commit
`2d1fd67` changed Streamlit startup imports. The evaluation evidence does
not tie a score or latency change to that import fix. Commit `7650246`
records hosted Milestone 5 verification and is the committed base for the
Milestone 6 working tree.

Commit `eda1172aec1196b289b51bf09a40151eccc1bf4a` contains the Milestone 6
agent workflow and database permission changes exercised by the six agent
runs. Commit `4a832722e7375323a604f6d147be1d5e13f87bf2` contains the chatbot
routing correction exercised by the targeted retest. No implementation
commit explains the difference between the initial Milestone 6 evaluation
and the unchanged rerun. The corrective trace supports the attribution of
fewer model calls to the new routing.
[Agent design](agent_design.md) · [Agent trace analysis](agent_traces.md) ·
[AI review log](ai_review_log.md)
