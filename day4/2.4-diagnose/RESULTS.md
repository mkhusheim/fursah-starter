# 2.4 Run, diagnose, fix, rerun: results

All numbers come from `python -m evals.run_eval` on the 24 shared cases (`dev_cases.jsonl`), run against the real model. Result files are in `backend/evals/results/`.

## Before / after

| Metric | Before | After | What changed |
|---|---|---|---|
| `e2e.source_evidence` | 0.79 (n=19) | **1.00** (n=17 to 51 over repeats) | An update's new deadline is read; an unstated fee is not recommended under a fee limit; "full" then "closed" is no longer a conflict |
| `e2e.status` | 0.92 (n=24) | **1.00** | Same fixes (DEV-20 and DEV-24 returned `ok` when `no_match` was expected) |
| `answer.uncertainty` (added in 2.3) | 0.44 (n=9) | **1.00** | "Deadline today with no time" and "open at the time of posting, no deadline" now carry a caveat and are `uncertain` |
| `reading.topic`, `retrieval.recall`, `selection.excluded`, `validation.coverage` | 1.00 | 1.00 | Unchanged |

Cases: first run 20 PASS and 4 FAIL; with the five new graders 19 PASS and 5 FAIL; after the fixes **24 PASS**, and **24 of 24 passed all three runs** with `--repeats 3`. Team cases (`team_cases.jsonl`): 2 of 2 pass (a conflict gives `needs_info`; a normal search gives `ok`). Details consistency: the details page matched the recommendation on title, location, deadline, delivery mode and sources for the 2 recommendations checked.

## Diagnosis log (one row per defect)

| Case | What failed | What I found | Hypothesis | Fix | Result |
|---|---|---|---|---|---|
| DEV-05 | Recommended SRC-0613/0614, labelled `deadline_passed` | The pipeline said `open` and had no deadline fact. SRC-0614 is an update whose new deadline (16 Oct) appears only in the sentence "مُدد آخر يوم للتقديم من 12 أكتوبر إلى 16 أكتوبر" | Extraction ignores that sentence on purpose (its old dates are not facts), so the new deadline was lost for the 7 updates that do not repeat it in the body | `extraction.py`: read the second date of that sentence as the deadline when the body has none | DEV-05 passes |
| DEV-17, DEV-20 | Recommended SRC-0568, SRC-0472, SRC-0319, labelled `fee_unknown` | Fee not stated, constraint verdict `unknown`, so the opportunity was kept and shown | The tool keeps unknown results by design, but the project rule says an unknown fee does not match a fee limit | `workflow._choose`: drop an unstated fee when a limit is set (a fee the posts disagree about stays, as uncertain) | Both pass; DEV-20 returns `no_match` |
| DEV-24 | `ok` where `no_match` was expected (SRC-0373/0374, labelled `status_closed`) | `registration_status` was a conflict between "full" and a later "closed", so availability said `unknown` | Both values mean nobody can register; that is not a real conflict | `grouping.py`: when every disagreeing status is closed, full or cancelled, the newest one stands | DEV-24 passes |
| DEV-04, 10, 15, 16, 18 | My `answer.uncertainty` grader: labelled-uncertain sources were `confirmed` with no caveat | Two situations: deadline today without a time (4 sources) and "open at the time of posting" with no deadline (3 sources; the same phrase with a future deadline is fine) | The date rule says "open", but a person should be told the open state is not established | `workflow._caveats`/`_open_doubts`: add a caveat, set `uncertain`, rank these after clean ones | All five pass |
| DEV-02 (not failing) | Found by checking why 2 acceptable sources came out `cancelled` | SRC-0465 says "تقرر العدول عن الإلغاء" (the cancellation was reversed); my pattern matched the word "إلغاء" | A keyword rule misses negation | `extraction.py`: a sentence with "العدول عن الإلغاء" is not a cancellation | The opportunity is no longer marked cancelled |

## Honest limits

- The first four diagnoses used the failing case and the data directly: Phoenix was not running then, so those traces were not saved. Tracing was added afterwards and checked on its own (see 2.2).
- I fixed rules for whole kinds of input, not single IDs, but the fixes were found with the same 24 cases they are scored on. I did not hold out a separate set, so 1.00 means "passes the cases we have". The two team cases are a small step toward new cases.
