**English** | [العربية](audit_template.ar.md)

# Evaluability audit: team FURSAH (one learner)

Design (no agent, one agent or several) and framework or SDK used: **no agent**; plain Python, one model call through `httpx` (my own `ModelClient`), no framework. Instrumentor setting: `none`, with my own spans.

| Component | Output | Kind of check | Missing signal |
|---|---|---|---|
| `extract_announcement` | `Announcement.facts`: each `Fact(value, quote)`, plus `warnings` | **Deterministic** on the 30 labelled samples (value and exact quote). **Verifiable** for the rest: no labels for the other 970 | Which of the 1,000 rows lost a fact the text states. I only found the missed update deadline and the reversed cancellation by hunting through the data |
| `group_announcements` | `Opportunity` list: settled `facts`, `conflicts`, `conflict_values` | **Verifiable**: 27 labelled pairs. Wrong merges beyond them are invisible | Why two posts were merged or kept apart; which posts were treated as an "update" |
| `read_request` (model) | `SearchFilters`: topic, types, cities, modes, budget, duration, dates, `conflicts`, `readable` | **Deterministic** where the form states the same thing (`reading.topic`). **Verifiable** otherwise | The query-only reading before the merge with the form: the span shows only the merged result, so a model mistake the form hides is invisible |
| `ModelClient.complete` | the parsed JSON dict, or a typed error | **Deterministic**: fake-server checks for each error path | Real-world retries and 429s are not recorded; only the final call shows in `llm.generate` |
| `availability` | `Availability(state, reason, field)` | **Deterministic** against the eval labels (deadline, status) | Per candidate, why it was removed: only survivors are in `tool.search_opportunities` |
| `check_constraints` | `ConstraintResult(verdict, reasons, unknowns)` | **Deterministic** (44 checks) | The reasons for each failing candidate are not logged |
| `search` | candidates ranked, `score` 0 to 100 | **Verifiable**: needs labelled relevant sources (`retrieval.recall`) | The score breakdown: which topic words matched which title |
| `_choose` | up to 3 candidates | **Deterministic**: no excluded source may remain (`selection.excluded`) | Which candidates were dropped and by which rule (fee unknown, weak match, over the limit of 3) |
| `_recommend` | `Recommendation`: facts, `reason`, `caveats`, `eligibility_status`, `evidence_version` | **Deterministic**: uncertain sources must be `uncertain` with a caveat (`answer.uncertainty`) | Whether a person would act on the caveat wording |
| `validate_recommendations` | recommendations unchanged, or `EvidenceValidationError` | **Deterministic** (26 checks); coverage grader on the span | It never rejects in practice, so a rejection path is only seen in unit checks |
| `repository.get_details` | `OpportunityDetailsResponse` | **Deterministic**: must equal the recommendation's title, location, deadline, sources | None for this check (done by hand on one case) |
| `discover` end to end | `DiscoveryResponse`: status, recommendations | **Deterministic** (`e2e.status`, `e2e.source_evidence`) | Nobody confirms later whether a recommendation was right for the person |

**Subjective rows:** for each, what would an LLM judge need to see to grade it?

- **The wording of `reason` and `caveats`** (is it clear and useful?). Today it is a fixed template built from facts, so factual correctness is deterministic. A judge for clarity would need: the user's query, the recommendation text, and the facts with their quotes, to check that nothing is claimed that the facts do not support.
- **Whether `readable` (the "what we understood" lines) matches what the person meant.** A judge would need the original Arabic query and the lines shown.

**One label we changed after review, and why:**

- `TEAM-02` (my own case): I first labelled only SRC-0081 as acceptable. The guide's own answer for the same request says SRC-0370 may appear with a caveat because its registration status is unknown, so I moved SRC-0370 to `uncertain_source_ids`. The change came from the guide's text, not from my app's output.
