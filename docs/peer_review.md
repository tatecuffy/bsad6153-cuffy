# Milestone 4 — Peer Code Review

- **Reviewer:** Tate Cuffy
- **Assigned peer:** Antonia Henao Trujillo
- **Review submitted:** December 1, 2026, at 7:42 p.m. Central
- **Reviewed commit:** `d8aef65`
- **GitHub evidence:** [Antonia’s PR #6](https://github.com/Antoniahenaot/bsad6153-henao/pull/6) · [Published review](https://github.com/Antoniahenaot/bsad6153-henao/pull/6#pullrequestreview-6143235873)

## Original Codex findings and my assessment

Codex reviewed the PR source and documentation through GitHub CLI. I assessed the findings and personally submitted the overall review and four inline comments. The assessments below are based on the code and documented evidence. This review records no personal execution of Antonia’s tests or SQL, mobile-device testing, or inspection of her live Render settings.

| ID | Original Codex finding | My assessment and reasoning |
|---|---|---|
| C1 | **Confirmed, Medium.** The historical snapshot and sync history are fetched together. A sync-history query failure can prevent both views from loading. Separate the reads and show a freshness warning while preserving the historical views. `app/streamlit_app.py:73–97, 179–192` | **Agree.** Both views depend on the combined call. If the freshness lookup fails on its own, users should still be able to see the historical data when it is available. I posted this as an inline comment. |
| C2 | **Confirmed, Low.** The About section hardcodes the `milestone-4` pilot notice. Remove the branch-specific wording or derive it from verified deployment metadata. `app/streamlit_app.py:156–165` | **Agree.** A deployment from `main` would still display the pilot-branch wording if the caption stays as written. I kept this in my assessment record. |
| C3 | **Confirmed, Low.** The consistency check compares totals. Category counts could be wrong while the overall total still matches. Verify exact category counts after a block change. `app/streamlit_app.py:123–130` | **Agree.** Total reconciliation is useful, and a category-by-category comparison would catch a different class of error. I posted this as an inline comment. |
| P1 | **Potential, Medium.** The Render reader connection’s TLS policy depends on the privately configured `APP_DATABASE_URL`. Verify the deployed reader and TLS policy using sanitized evidence. `app/streamlit_app.py:57–70`, `render.yaml:12–18` | **Partially agree.** The local reader and TLS evidence support the development configuration. Production security remains unverified, including the deployed connection’s TLS settings. The evidence establishes a gap in verification. |
| P2 | **Potential, Low.** The freshness query selects the most recent qualifying GitHub run across municipalities. A newer run for another municipality could drive the Pasto banner if the pipeline expands. `app/streamlit_app.py:89–96, 145–153` | **Partially agree.** The query makes this possible if another municipality is added. It is a future concern, and the review found no instance in the current Pasto pilot. |
| P3 | **Potential, Low.** The app sets a ten-minute cache TTL, but actual expiry had not been observed in the documented checks. Verify a fresh read after expiry and recovery after a temporary database failure. `app/streamlit_app.py:73–74, 108–109, 175` | **Agree.** The TTL is visible in the code. Checking the next interaction after expiry and after a temporary failure would provide stronger evidence of how the app behaves for users. I posted this as an inline comment. |

## My additional finding

**Potential, Low — Mobile chart readability.** In `app/streamlit_app.py:21–25`, the category chart is generated as a fixed-size 900 × 440 image with labels drawn into it. At `app/streamlit_app.py:208`, the app displays the image at the available width. On a narrow screen, scaling may make the category labels difficult to read. I identified this additional concern, which was absent from the original Codex review, and recommended checking the chart on a mobile device. This finding is based on code inspection. I did not reproduce a readability problem on a device. [Published comment](https://github.com/Antoniahenaot/bsad6153-henao/pull/6#discussion_r4763519781)

## Published overall review and inline comments

> Great work, Antonia! I particularly liked your read-only database implementation and the verification you completed for your dashboard. My comments focus on improving application reliability, data validation, caching, and mobile readability. Overall, I think you have a well-structured project.

[Overall review](https://github.com/Antoniahenaot/bsad6153-henao/pull/6#pullrequestreview-6143235873)

1. **C1 — Freshness query failure** (`app/streamlit_app.py:97`). [Published comment](https://github.com/Antoniahenaot/bsad6153-henao/pull/6#discussion_r4763470219)

   > I noticed that the freshness information and historical data are retrieved within the same function. If the sync-history query fails, could this prevent both dashboard views from loading even when the historical data is still available? I would recommend retrieving the freshness information separately so users can still access the historical data with a warning that freshness information is unavailable.

2. **C3 — Exact category counts** (`app/streamlit_app.py:130`). [Published comment](https://github.com/Antoniahenaot/bsad6153-henao/pull/6#discussion_r4763485116)

   > The consistency check is useful for confirming that the total number of records matches. However, the total could still be correct if records were assigned to the wrong categories. I would recommend adding a test that compares the individual category counts after changing the selected block to strengthen the data validation.

3. **P3 — Cache expiry and recovery** (`app/streamlit_app.py:175`). [Published comment](https://github.com/Antoniahenaot/bsad6153-henao/pull/6#discussion_r4763500482)

   > I like that you implemented a 10-minute cache to reduce unnecessary database queries. I would recommend testing whether the application retrieves updated information after the cache expires and whether it recovers after a temporary database connection failure. This would provide stronger evidence that the caching behavior works as intended.

4. **Additional finding — Mobile chart readability** (`app/streamlit_app.py:23`). [Published comment](https://github.com/Antoniahenaot/bsad6153-henao/pull/6#discussion_r4763519781)

   > I noticed that the category chart is generated as a fixed-size image. On smaller screens, users may have difficulty reading all the category labels. I would recommend testing the chart on a mobile device to ensure all categories remain visible and readable.

## My assessment of Antonia’s personal verification

The PR records that Antonia personally read all 13 changed files. Her strongest hands-on evidence was the Safari check after the chart correction. She verified that the table and chart agreed when moving from All blocks (`995/223`) to the selected block (`62/6`) and back to All blocks (`995/223`). The documentation separately attributes the offline tests and SQL checks to Codex. The Safari sequence supports the specific filter correction she checked. [Code tour and verification evidence](https://github.com/Antoniahenaot/bsad6153-henao/blob/d8aef65/docs/code_tour.md#L179-L213)

## My responses to Antonia’s feedback on my PR

I agreed with all three findings and approved the local changes on December 2,
2026. The decisions below are recorded for [my Milestone 4 PR #7](https://github.com/tatecuffy/bsad6153-cuffy/pull/7).
The changes were pushed in [`d5b53be`](https://github.com/tatecuffy/bsad6153-cuffy/commit/d5b53be).
I published three separate replies in the PR conversation, each linked to
Antonia's corresponding comment.

| Feedback | Published reply |
|---|---|
| Freshness threshold configuration | [Reply](https://github.com/tatecuffy/bsad6153-cuffy/pull/7#issuecomment-7340333560) |
| Unused Render secret prompts | [Reply](https://github.com/tatecuffy/bsad6153-cuffy/pull/7#issuecomment-7340333945) |
| Duplicate country choices | [Reply](https://github.com/tatecuffy/bsad6153-cuffy/pull/7#issuecomment-7340334358) |

| Antonia’s feedback | My response and decision | Evidence or follow-up |
|---|---|---|
| [Freshness threshold configuration](https://github.com/tatecuffy/bsad6153-cuffy/pull/7#issuecomment-7259071205) | Agree. The dashboard reads a positive, finite `FRESHNESS_HOURS` setting and defaults to 24 hours. The calculation and warning use the same value. | Codex verified the six-hour boundary, fractional settings, invalid and missing values, and the rendered warning. |
| [Unused Render secret prompts](https://github.com/tatecuffy/bsad6153-cuffy/pull/7#issuecomment-7259077414) | Agree. Removed `ANTHROPIC_API_KEY` and `APP_PASSWORD` from the blueprint and kept the private `APP_DATABASE_URL` prompt. | Codex parsed the YAML and confirmed that the reader URL is the only secret prompt. Both views rendered in offline tests with the unused variables unset. Tate copied the existing reader connection into Render and personally verified both deployed views. |
| [Duplicate country choices](https://github.com/tatecuffy/bsad6153-cuffy/pull/7#issuecomment-7259081154) | Agree. The second selector excludes the first country, keeps a valid selection, and chooses an eligible fallback when needed. The default pair is Argentina and the U.S. Duplicate validation remains in place. | Codex verified the defaults, filtered choices, selection preservation, fallback without a duplicate warning, and direct duplicate rejection. |

On December 2, Codex ran the complete offline Python suite. All 42 tests
passed, including 10 dashboard tests. The isolated PGlite sync check also
passed. The final six-file commit passed the staged whitespace check and
review for unrelated changes and common credential patterns. These results
are Codex verification.

PR #7 was merged into `main` at `dae04a3`, the commit deployed on Render.
Tate personally verified the default freshness display against Supabase and
observed the second inflation selection change to Argentina after choosing
the United States first. He verified both deployed views and the reader
permissions using the same connection configured on Render. The six-hour
override was covered by the Codex offline tests. See the
[personal deployment verification](app_verification.md#december-2-personal-public-deployment-verification).
