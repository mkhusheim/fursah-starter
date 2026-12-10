# Design

**English** | [العربية](DESIGN.ar.md)

Fill in this page as you build. Keep it to one page.

## Shape

**No agent.** Plain code in `workflow.py` (`discover`) calls the blocks in a fixed order. The model is used for exactly one job: reading the Arabic request into filters (`read_request`, one call per search). Everything that has a right answer (dates, fees, cities, who can still register, which results to show, what the reply says) is code. Why: a fixed pipeline is repeatable, every step can be tested without a model, and it is easy to trace. An agent would add choices (which tool next, when to stop) that this task does not need.

## Steps

From request to reply, in order:

1. **`read_request`** (model, `understanding/request_reading.py`): Arabic query to `SearchFilters` (topic, types, cities, modes, budget, duration, dates). Output is checked against a schema and the city list. The form's explicit values are merged in; a real contradiction goes to `conflicts`. The profile is not sent to the model.
2. **Conflict?** If `conflicts` is not empty: reply `needs_info` with `constraint_conflict`, naming the form fields. Nothing else runs.
3. **`find_candidates`** (code, `tools.py`): for each opportunity in the store, `availability` (open or unknown only) then `check_constraints` (drop "fails"), then `search` ranks by how much of the topic the title covers.
4. **`_choose`** (code): drop an unstated fee when a fee limit was set; keep only close topic matches; order surely-open first; at most 3. None left means `no_match`.
5. **`_recommend`** (code): every field and sentence is built from settled facts. Caveats list what is unknown, conflicting, or left to the user to check; eligibility is `confirmed` only with no caveats.
6. **`validate_recommendations`** (code): rejects invented IDs, foreign sources, facts that differ from the data, duplicates, more than 3, and unavailable candidates.

## Tools

No agent, so no tool permissions to assign. The three tools in `tools.py` (`search_opportunities`, `get_opportunity_details`, `check_deadline`) are written so an agent could use them later. The workflow calls the same code through `find_candidates`.

## Where it stops

It always ends after step 6; there is no loop. Limits: one model call (20 s, up to 2 retries on a 5xx or network error) and 90 s for the whole search, after which it raises `WorkflowTimeoutError`. A wrong key, a rate limit, a timeout, an invalid model answer, or a failed validation raises a typed error and the server returns `status: error` with a short message. Nothing unchecked is shown: a model answer that fails the schema is an error, never a guess.

## What I trace

Spans, nested under the server's `POST /api/v1/discover`:
- `read_request`: topic, cities, types, modes, budget, dates, conflicts.
  - `llm.generate`: model name, input, output, prompt and completion tokens (no key).
- `tool.search_opportunities`: input, `candidate_count`, `candidate_source_ids`.
- `selection.choose`: `chosen_source_ids`, `dropped_by_selection`.
- `validation`: `accepted`.

Graders read these (`evals/graders.py`): reading, recall, selection, uncertainty, validation.
