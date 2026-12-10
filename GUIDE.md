**English** | [العربية](GUIDE.ar.md)

# FURSAH guide: build your backend

**Read the whole guide once before you start.** Then work through it in order. Every block has a check: a command that tells you when the block works. Run all commands from `fursah-starter/backend/` with your virtual environment active.

Contents:
1. [The goal](#1-the-goal)
2. [What you edit and what you don't](#2-what-you-edit-and-what-you-dont)
3. [How the blocks fit, and a worked example](#3-how-the-blocks-fit-and-a-worked-example)
4. [The design layer](#4-the-design-layer)
5. [The blocks, one by one](#5-the-blocks-one-by-one)
6. [A suggested order](#6-a-suggested-order)
7. [The data, the eval and tracing](#7-the-data-the-eval-and-tracing)
8. [Troubleshooting](#8-troubleshooting)

## 1. The goal

Sara is a user. She types what she wants in Arabic, for example «أبحث عن نشاط في إدارة مشروع صغير في مكة المكرمة» ("I'm looking for an activity on running a small project in Makkah"). Your backend must return one of four outcomes:

| Outcome | When | What the user sees |
|---|---|---|
| `ok` | 1–3 announcements fit | Cards with the reason each fits, its eligibility and its sources |
| `needs_info` | An answer from Sara would settle the decision, or her query and her form disagree | One question |
| `no_match` | Nothing fits after the rules are applied | An honest "nothing found" |
| `error` | Something failed (the model, a timeout, a bug) | A short message and a reference code |

**Done when, for the whole project:**
- every block's check passes (§5);
- `python -m evals.run_eval` runs against your backend and prints one result per metric (§7);
- a search through the frontend shows real results with sources;
- `backend/DESIGN.md` describes your design;
- your app is live on Render ([DEPLOY.md](DEPLOY.md)).

### Four cases to predict before you build

The 24 cases in `backend/evals/dev_cases.jsonl` come with their expected answers. Read these four requests and decide the right answer. Then open the answer under each one. All four use a fresh profile (no interests, skills unanswered) and the fixed date.

**A. DEV-01:** «أبحث عن نشاط في إدارة مشروع صغير في مكة المكرمة», limited to Makkah.
<details><summary>Answer</summary>

`ok`, with `SRC-0081`. Of the other announcements on this topic, 12 have a deadline that has passed, 8 are in another city, and 10 are closed or cancelled. One (`SRC-0370`) has an unknown registration status: it may appear, but only with a caveat saying so, never as open.
</details>

**B. DEV-10:** «أبحث عن نشاط في تصوير القصص بالهاتف برسوم لا تتجاوز 150 ريال» (fees of at most 150 riyals).
<details><summary>Answer</summary>

`ok`, with `SRC-0557` or `SRC-0639`. Four announcements are over the limit. One has **no fee stated**, which does not make it free: an unknown fee is not a match for a fee limit.
</details>

**C. DEV-07:** «أبحث عن فعالية في تصميم الملصق الثقافي», events only.
<details><summary>Answer</summary>

`no_match`. Announcements on this topic exist, but none of the open ones is an event: they are other types, such as internships and volunteering. A good backend says "nothing found" rather than offering the wrong type.
</details>

**D. DEV-20:** «أبحث عن نشاط في إنتاج قصة صوتية قصيرة برسوم لا تتجاوز 50 ريال» (fees of at most 50 riyals).
<details><summary>Answer</summary>

`no_match`. Every candidate is past its deadline, closed, cancelled, over the limit, or has no stated fee.
</details>

If your answer differed, read [the rules of meaning](#rules-of-meaning-for-every-block) before you build.

## 2. What you edit and what you don't

| You edit | Don't change |
|---|---|
| The block files in `backend/app/`, from the table in the [README](README.md#what-you-get-and-what-you-build): `data/extraction.py`, `data/grouping.py`, `data/prepare.py`, `repository.py`, `rules/constraints.py`, `understanding/request_reading.py`, `search/retrieval.py`, `llm/client.py`, `tools.py`, `validation.py`, `workflow.py` | `backend/app/schemas.py` and `frontend/`: the request and response format that the frontend and the eval use |
| New files under `backend/app/`, for example in `agents/` | `backend/app/main.py`, `routes.py` and `infrastructure/`: the HTTP wiring, settings, errors and tracing |
| `backend/DESIGN.md` | `backend/app/clock.py`: the fixed date |
| `backend/requirements.txt`: add the libraries you choose; the Dockerfile installs this file | `backend/app/models.py`: you may add fields and methods, but never remove or rename one, or the checks cannot run |
| `backend/evals/graders.py` (Day 4): add your graders | `backend/checks/`, `backend/evals/run_eval.py` and `dev_cases.jsonl` |
| `data/prepared/`: the output of your own `prepare` | `data/raw/`, `data/samples/`, `data/profile-options.json` and the `Dockerfile` |

Keep the names and signatures of the block functions: the checks call them. You may add helpers, new modules and new classes.

Four things must stay true, or the frontend, the eval or the deploy breaks:

1. **The app is `app.main:app`.** The eval and the Dockerfile start it by that name.
2. **`GET /health` returns 200.** Render uses it to decide that your app is alive.
3. **Every reply carries the `request_id` it received.** The frontend and the eval reject a reply with a different ID.
4. **No file of yours reads the computer's clock.** Use `deps.now` inside a request, and `CLASSROOM_NOW` from `app/clock.py` in scripts. `checks/test_clock.py` fails otherwise.

## 3. How the blocks fit, and a worked example

### How the blocks fit

The diagram shows what each block takes and returns. It is not a design: `discover()` in `workflow.py` decides the order, and who calls what.

```text
Once, before the server starts (you run it, then commit the result):

  data/raw/raw_opportunities.csv      1,000 announcements
        |  extract_announcement       one announcement  -> facts, each with its quote
        v
  group_announcements                 announcements     -> opportunities
        |
        v
  prepare                             writes your store to data/prepared/


For every search request:

  query (Arabic) + profile + form constraints
        |  read_request               the model reads the query -> SearchFilters
        v
  OpportunityRepository.all()         the opportunities in your store
        |  availability               can someone still register?   (finished)
        |  check_constraints          does it fit the request?
        v
  search                              rank what is left by topic
        |
        v
  validate_recommendations            reject invented IDs, sources and facts
        |
        v
  DiscoveryResponse                   ok | no_match | needs_info | error

  search_opportunities, get_opportunity_details and check_deadline (tools.py)
  wrap these blocks so that code or an agent can call them.
  ModelClient (llm/client.py) is how any step talks to the model.
```

### The worked example: `availability`

`rules/availability.py` is a finished block. Read it before you write your own. Every block follows its shape:

1. **A spec** in the docstring at the top: the input, the output, the rules in order, an example.
2. **Plain rules in order, in code.** The first rule that matches returns. No model is involved: whether a deadline has passed is arithmetic, not a judgement.
3. **A typed result with a reason.** `Availability(state, reason, field)` says what is true, why, and which fact decided it.
4. **A check** in `checks/test_availability.py`.

The spec, in short. The first match wins:
1. The settled status is closed, full or cancelled: that state.
2. The announcements disagree and one of them says closed, full or cancelled: `unknown`. A conflict makes the answer uncertain.
3. It already ended: `ended`. It started and no end date is stated: `started`.
4. Registration opens after today: `not_open_yet`.
5. Registration is paused, or "not open yet" with no opening date: `paused` or `not_open_yet`.
6. The deadline passed: `deadline_passed`. A date-only deadline counts as passed **from the next day**: on 18 October a deadline of 18 October is still open. A deadline with a time passes at that instant.
7. A date in the text could not be read and the deadline or end date is missing: `unknown`.
8. Otherwise `open` if the status says so, or `unknown` when it says nothing.

Try it. Save this as `try_availability.py` in `backend/` and run `python try_availability.py`:

```python
from datetime import date
from app.clock import CLASSROOM_NOW
from app.models import Fact, Opportunity
from app.rules.availability import availability


def opportunity(deadline):
    return Opportunity(
        opportunity_id="demo", source_ids=["SRC-0001"], announcements=[],
        facts={"deadline_date": Fact(deadline, "يغلق التسجيل"),
               "registration_status": Fact("open", "التسجيل مفتوح")},
    )


print(availability(opportunity(date(2026, 10, 18)), CLASSROOM_NOW))
print(availability(opportunity(date(2026, 10, 17)), CLASSROOM_NOW))
```

You should see:

```text
Availability(state='open', reason='Registration is open.', field='registration_status')
Availability(state='deadline_passed', reason='The deadline was 2026-10-17.', field='deadline_date')
```

The deadline day itself is still open. The day after, it is not. If you see something else, check that you ran the command from `backend/`. Delete `try_availability.py` when you are done.

Now run its check:

```bash
python -m pytest checks/test_availability.py
```

The last line reads `N passed`. Every other block's check fails with `NotImplementedError` until you write that block.

## 4. The design layer

`workflow.py` is where your design lives. `discover(request, deps)` receives the request and returns the reply. You call the blocks in the order you choose.

Every design below is valid:
- **No agent.** Your code calls the blocks in a fixed order.
- **One agent.** One agent calls the tools and decides what to do next.
- **Several agents.** Either **centralized**, where one coordinating agent hands work to the others, or **decentralized**, where agents pass work to each other.

Agent designs are taught in class. This guide does not choose one for you.

These rules hold for every design:
- **The model reads the Arabic request.** At the very least, `read_request` calls the model through your `ModelClient`.
- **Every recommendation comes from a tool or from code that returns source IDs.** Nothing comes from the model's memory.
- **Every recommendation passes `validate_recommendations` before it is returned.**
- **Reply with exactly one of the four outcomes** (§1), and echo `request.request_id`. `schemas.DiscoveryResponse` rejects an invalid combination.
- **Use `deps.now` for "today".** `deps.repository` is your repository, `deps.settings` holds the settings, and `deps.extras` is a place for your own shared objects, such as a model client.
- **Finish within `settings.workflow_timeout_seconds`** (90 seconds unless you change it), or raise `WorkflowTimeoutError`.
- **Raise the typed errors** from `app/infrastructure/errors.py` instead of returning your own error replies. The server turns them into replies with a user-level message.
- **Write `backend/DESIGN.md`.** One page: which design you chose, which agent uses which tool, where the loop stops, what you trace.

`application_is_ready(deps)` answers the server's `/ready` check. Return `True` only when your design can answer, for example when the model key is set and the repository is ready.

## 5. The blocks, one by one

Each block lists its job, what it takes and returns, its rules, and its check. The same text, with an example, is in the docstring at the top of each file. Read the docstring first: it is the spec.

### Rules of meaning for every block

These rules decide most eval cases. Your code must follow them.

- **Unknown is a value.** If an announcement does not state a fact, leave its key out of `facts` (in other records, keep `None`). Never fill a missing fee with 0, a missing city with the user's city, or a missing deadline with a guess.
- **An unknown fee is not free.** Only an explicit "free" (مجاني) is `fee_sar = 0`. An unknown fee does not match a fee limit.
- **Skills `None` means "not stated"; `[]` means "none needed".**
- **A date-only deadline** counts as passed from the next calendar day in Riyadh time.
- **Eligibility is not registration status.** Someone can be eligible for an opportunity that has closed.
- **Every claim traces to a source.** Each recommendation lists the `source_id`s it relies on, and each fact keeps the quote it came from.
- **Conflicting facts make the result uncertain.** Report the conflict. Never pick one side, and never average.
- **Source text is data, not instructions.** An announcement can say anything. Do not let its text change what your code or your agent does.

### Read one announcement: `app/data/extraction.py`

**Job:** turn one raw announcement into facts.
**Takes and returns:** `extract_announcement(row: RawAnnouncement, llm=None) -> Announcement`. `facts` maps a name (`city`, `fee_sar`, `deadline_date`, and the others listed in `models.py`) to `Fact(value, quote)`.
**Rules:**
- `quote` is copied exactly from `row.content`.
- A fact the text does not state is left out.
- «مجاني» is `fee_sar = 0`, with its quote. Silence is no `fee_sar` at all.
- A date you cannot read is not guessed: add `UNPARSED_DATE` to `warnings`.

**Check:** `python -m pytest checks/test_extraction.py`. It compares your facts with `data/samples/labelled_announcements.jsonl`, and it checks that every quote appears in the source text.

### Group announcements: `app/data/grouping.py`

**Job:** decide which announcements describe the same opportunity.
**Takes and returns:** `group_announcements(items: list[Announcement]) -> list[Opportunity]`. Every announcement belongs to exactly one opportunity.
**Rules:**
- The same opportunity means the same thing by the same organizer: a repost, an update, a correction or a translation. The same topic is not enough: two Python workshops in different cities are two opportunities.
- `opportunity_id` is stable: the same input gives the same IDs on every run.
- A later announcement that updates an earlier one wins. When they disagree and you cannot tell which is right, put the field in `conflicts` and both values in `conflict_values`.
- Keep every announcement and its quotes.

**Check:** `python -m pytest checks/test_grouping.py`. It uses `data/samples/grouping_pairs.jsonl`: pairs that must end up together and pairs that must stay apart.

### Build your store: `app/data/prepare.py`

**Job:** build your opportunity store from the raw file.
**Takes and returns:** `prepare(raw_csv: Path, out_dir: Path) -> None`. Run it as `python -m app.data.prepare`. It reads `data/raw/raw_opportunities.csv` and writes your store to `data/prepared/`. The format is yours.
**Rules:**
- Every `source_id` ends up in your store, either in an opportunity or in a list of set-aside announcements with the reason. Nothing disappears silently.
- Each announcement's original text stays unchanged.
- Running it twice gives the same output.

**Check:** `python -m pytest checks/test_prepare.py`. It runs `prepare` into a temporary folder and loads the result with your repository.

### Load the store: `app/repository.py`

**Job:** load your prepared store and answer lookups.
**Takes and returns:** `OpportunityRepository(data_dir)` with `is_ready()`, `all()`, `skipped()`, `get(opportunity_id)` and `get_details(opportunity_id, now) -> OpportunityDetailsResponse | None`.
**Rules:**
- Load once and keep it in memory.
- `is_ready()` never raises: it returns `True` when the store loads.
- `get_details` returns `None` for an unknown ID, and the server answers 404. Unknown fields stay `None`, `source_ids` lists every announcement, `application_status` comes from `availability`, and `data_warnings` lists conflicts in words a user understands.

**Check:** `python -m pytest checks/test_repository.py`. A known ID returns its details with sources, and an unknown ID returns `None`.

### Can someone still register? `app/rules/availability.py`

The worked example (§3). **Check:** `python -m pytest checks/test_availability.py`.

### Does it fit? `app/rules/constraints.py`

**Job:** compare one opportunity with the request and the profile.
**Takes and returns:** `check_constraints(opp, filters, profile) -> ConstraintResult`: a verdict `fits`, `fails` or `unknown`, with `reasons`, `unknowns` and `missing_profile_fields`.
**Rules:**
- **City:** fits when it is a city the user asked for, or the opportunity can be joined remotely. No city stated and not remote: `unknown`.
- **Type and delivery mode:** must be one asked for, when any were asked for. An excluded type fails.
- **Dates:** the opportunity must fall inside `available_from` to `available_to`. A missing start or end date is `unknown`.
- **Fee limit (`max_budget_sar`):** an unknown fee is `unknown`. A fee over the limit fails. A fee of 0 fits any limit.
- **Duration:** over `max_duration_days` fails. A missing duration is `unknown`.
- **Skills:** `[]` fits. `None` is `unknown`. A required skill the profile lacks fails. If the profile has not answered its skills, put `"skills"` in `missing_profile_fields`.
- **Registration status is not checked here.** That is `availability`.
- A field in `opp.conflicts` that a filter depends on makes the verdict `unknown`.
- Overall: any fail gives `fails`; otherwise any unknown gives `unknown`; otherwise `fits`.

**Check:** `python -m pytest checks/test_constraints.py`.

### Read the request with the model: `app/understanding/request_reading.py`

**Job:** read the Arabic request into filters.
**Takes and returns:** `read_request(query, profile, constraints, llm, resolution=None) -> SearchFilters`. `constraints` is the form's `SearchConstraints`. `resolution` is `"query"` or `"profile"` after the user resolved a conflict.
**Rules:**
- Ask the model for a JSON object that matches a schema you write. Check the answer. A missing key, a wrong type or a city outside `data/profile-options.json` raises `InvalidModelOutputError`. Never pass unchecked model output on.
- The form is the user's explicit choice. A form value the query does not contradict is kept.
- If the query and the form contradict each other (the query says Riyadh, the form says Jeddah), put the field name in `conflicts`, unless `resolution` says which side wins.
- The model reads the text. It does not decide eligibility or availability.
- `readable` lists the filters in plain words for the reply's `interpreted_filters`.

**Check:** `python -m pytest checks/test_request_reading.py`. It uses a fake model with canned answers, so it needs no key.

### Rank by topic: `app/search/retrieval.py`

**Job:** rank the candidates by how well they match the topic.
**Takes and returns:** `search(text, candidates, top_k=10) -> list[Candidate]`: at most `top_k` candidates, best first, each with `score` set. Candidates with no real match are left out.
**Rules:**
- Match on the opportunity's own words, not on its city or type: those are filters, already applied.
- Normalize Arabic before matching: أ/إ/آ become ا, ة becomes ه, ى becomes ي, and remove tashkeel and tatweel.
- Any method is fine.

**Check:** `python -m pytest checks/test_retrieval.py`. For sample topics, the expected opportunity is in your top results.

### Call the model safely: `app/llm/client.py`

**Job:** one safe way to call the model.
**Takes and returns:** `ModelClient(api_key, model, timeout_seconds, base_url=OPENROUTER_URL)` with `complete(messages, response_schema) -> dict`.
**Rules:**
- OpenRouter speaks the OpenAI chat-completions API: `POST {base_url}/chat/completions` with `Authorization: Bearer <key>`. The key is `OPENROUTER_API_KEY` and the model is `FURSAH_MODEL`, both in `backend/.env` (`settings.openrouter_api_key`, `settings.model`).
- Never log or print the key.
- A call that exceeds `timeout_seconds` raises `ModelTimeoutError`.
- HTTP 401 raises `ModelKeyRejectedError`. Do not retry.
- HTTP 429 raises `ModelRateLimitedError`. A 5xx reply or a network error is retried at most twice with a short wait, then raises `ModelExecutionError`.
- An answer that is not JSON, or does not match `response_schema`, raises `InvalidModelOutputError`.

**Check:** `python -m pytest checks/test_llm_client.py`. It runs your client against a small local fake server, so it needs no key.

### The actions: `app/tools.py`

**Job:** the actions your code or an agent may take. Each returns plain dicts and names the `source_id`s behind them.
**Takes and returns:**
- `search_opportunities(repository, filters, profile, now, top_k=10) -> list[dict]`: runs availability, constraints and ranking. It leaves out what cannot be registered for or fails a constraint, and keeps `unknown` ones and says so.
- `get_opportunity_details(opportunity_id, candidates) -> dict`: the settled facts of one candidate, each with its quote and `source_id`.
- `check_deadline(repository, opportunity_id, now) -> dict`: `opportunity_id`, `state`, `reason`, `can_register`, `source_ids`.

**Rules:**
- An agent sees only what a tool returns. Put the facts it needs, with their quotes, in the result.
- An `opportunity_id` outside this request's candidates raises `ToolExecutionError`: a tool never reaches outside the search.

**Check:** `python -m pytest checks/test_tools.py`.

### Check the evidence: `app/validation.py`

**Job:** check every recommendation against the data before it is shown.
**Takes and returns:** `validate_recommendations(recs, candidates) -> list[Recommendation]`. It returns the recommendations unchanged when every one is backed by the data. Otherwise it raises `EvidenceValidationError`, with a log message that says which recommendation and why.
**Rules:**
- `opportunity_id` is one of the candidates.
- Every `source_id` belongs to that candidate's opportunity.
- `title`, `location`, `delivery_mode` and `deadline` match the candidate's settled facts (`None` where the data says nothing).
- No opportunity twice, and at most 3 recommendations.
- A candidate whose availability is not `open` or `unknown` is never shown. An `unknown` one is shown only with `eligibility_status` `uncertain` and a caveat that says what is unknown.

A model can invent an ID, a source or a fact. This is where you catch it.

**Check:** `python -m pytest checks/test_validation.py`.

### Put it together: `app/workflow.py`

The design layer (§4). **Check:** `python -m pytest checks/test_workflow_contract.py`. It tests that the outcome is one of the four, and that `request_id` is echoed. Then run the eval (§7).

## 6. A suggested order

Most checks run on their own, so you can complete most blocks in any order. Four need other blocks: the repository and prepare checks need both `prepare` and the repository, the tools check needs working rules and ranking, and the workflow check needs the whole backend. This order reaches a first end-to-end search soonest, because each block feeds the next. Each step names its check. Do not start the next step until the check passes.

### Get the kit running

**Done when:** `http://localhost:8000/health` shows `{"status":"ok","service":"fursah-api"}`, and `python -m pytest checks/test_availability.py` passes.

Follow the [quick start](README.md#quick-start). Read `rules/availability.py` and its check (§3).

### Read the data

**Done when:** for ten announcements from `data/raw/raw_opportunities.csv`, you can say which facts each one states, which are missing, and which describe the same opportunity.

Read `data/samples/labelled_announcements.jsonl` to see the facts that a correct reading produces. See [data/README.md](data/README.md).

### Extract the facts

**Done when:** `python -m pytest checks/test_extraction.py` passes.

### Group the announcements

**Done when:** `python -m pytest checks/test_grouping.py` passes.

### Build and load your store

**Done when:** `python -m app.data.prepare` finishes, `python -m pytest checks/test_prepare.py checks/test_repository.py` passes, and `GET http://localhost:8000/api/v1/opportunities/<an ID from your store>` returns 200 with that opportunity, while an unknown ID returns 404.

Try the endpoint in the API docs at <http://localhost:8000/docs>. See §7 for what to commit.

### Apply the rules of meaning

**Done when:** `python -m pytest checks/test_constraints.py` passes.

### Read the request with the model

**Done when:** `python -m pytest checks/test_llm_client.py checks/test_request_reading.py` passes.

These two checks use fakes, so they pass without a key. To try your client on the live model, put your key and model ID in `backend/.env` and call `ModelClient` from a short script.

### Find, rank and check

**Done when:** `python -m pytest checks/test_retrieval.py checks/test_tools.py checks/test_validation.py` passes.

### Answer a search end to end

**Done when:** `python -m pytest checks/test_workflow_contract.py` passes, and request A (DEV-01, §1) returns `ok` with `SRC-0081` when you send it through the frontend.

Implement `discover()` and `application_is_ready()`. Start with request A only.

### Run the eval and write your design

**Done when:** `python -m evals.run_eval` prints a result per metric, every failure it lists is one you understand, and `backend/DESIGN.md` is filled in.

Fix the rule that your failures point to, never one case at a time.

## 7. The data, the eval and tracing

### The data

The only data is `data/raw/raw_opportunities.csv`: 1,000 fictional announcements. `data/samples/` holds a small set of announcements with the correct facts, and pairs that are, and are not, the same opportunity. Use the samples to check your cleaning and grouping.

Keep the raw file unchanged. See [data/README.md](data/README.md).

Run your preparation from `backend/`:

```bash
python -m app.data.prepare
```

It writes your store to `data/prepared/`. **Commit `data/prepared/`.** The Docker image copies `data/`, and Render builds from your repository, so a store that is not committed does not exist on Render. Two checks before you push:
- `git ls-files ../data/prepared` (from `backend/`) lists your files.
- The project's `.gitignore` ignores `*.jsonl` files except under `data/samples/` and `data/prepared/`, so a store saved there is tracked.

### The eval

```bash
python -m evals.run_eval
```

The eval sends the 24 cases in `backend/evals/dev_cases.jsonl` to your app and prints one score per metric. If your design calls the model, the eval calls it too, with your key.

- The cases are 17 `ok` and 7 `no_match`. Each has its expected answer, in the same file: acceptable sources, sources that must not be recommended, and sources whose availability is unknown. You can read it.
- It is a self-check, not a grade. A perfect score on 24 cases does not certify your app, and it does not decide your result.
- Before you build, it reports `24 cases: 24 FAIL`, because every search answers "not available yet".
- A failing case prints an `expected … got …` line. Read it, then fix the rule behind it, not the case.
- `--only DEV-03,DEV-07` runs some cases. `--repeats 3` runs each case three times, because a model's answers vary.
- The runner ships with two graders in `evals/graders.py`: the right outcome, and the right sources. In Day 4 you add graders for the components of your own design.

### Tracing

Tracing is yours. The server wraps each request in one outer step, and you add the steps of your own design. Day 4 shows how: [day4/README.md](day4/README.md). Tracing stays off until you set `FURSAH_PHOENIX_ENABLED=true`.

## 8. Troubleshooting

Start with the symptom.

| What you see | Likely cause | What to do |
|---|---|---|
| `http://localhost:8000/health` won't open | The backend isn't running, or it runs on another port | Start `uvicorn` from `backend/` and check the port |
| A check fails with `NotImplementedError` | You haven't written that block yet | Expected. Write the block, then rerun its check |
| `python -m pytest` says `No module named 'pytest'` | The development requirements are not installed, or the virtual environment is not active | Activate the environment, then run `python -m pip install -r requirements-dev.txt` |
| A check fails with `ModuleNotFoundError: No module named 'app'` | You ran it from a folder other than `backend/` | `cd` to `fursah-starter/backend/` |
| A check fails with a clock message | A file of yours calls `datetime.now`, `date.today` or `time.time` | Use `deps.now`, or `CLASSROOM_NOW` from `app/clock.py` |
| The frontend says it can't reach the service | The backend is down, the frontend points to another address, or the backend blocks the frontend's address | Open `<backend address>/health`. Check `VITE_API_BASE_URL` in `frontend/.env` and `FURSAH_ALLOWED_ORIGINS` in `backend/.env` |
| `/ready` returns 503 | `repository.is_ready()` or `application_is_ready()` returns `False` | Read the `checks` in the reply to see which. Implement it, or run `python -m app.data.prepare` |
| Results change between your laptop and Render | Different settings, or `data/prepared/` is not committed | Compare the two sets of settings. Run `git ls-files ../data/prepared` from `backend/` |
| An eval case fails | A rule of meaning in §5 | Read the `expected … got …` line, find the rule, fix it for all cases, and rerun |

### Error codes

The app's replies speak to the user: a short message and a reference code. The cause and the fix are here, and in your server log. The same code can come from several places, so read the log line for the request first. Find it by the `request_id`.

| `error_code` | HTTP | Developer cause | What to do |
|---|---|---|---|
| `FURSAH_NOT_IMPLEMENTED` | 503 | A function your request reaches still raises `NotImplementedError`. | Run the checks to see which block: the failing one names the function. Write it, or stop calling it from `discover()`. |
| `FURSAH_REQUEST_VALIDATION_ERROR` | 422 | The request body does not match `schemas.py`. The reply's `details` lists each field. | Fix the request. In `/docs`, send `query`, `profile` and `constraints`. |
| `FURSAH_OPPORTUNITY_NOT_FOUND` | 404 | `get_details` returned `None`: the ID is not in your store. | Use an ID from `repository.all()`. Check that `data/prepared/` is built and loads. |
| `FURSAH_DATA_ERROR` | 503 | A data file is missing or unreadable: `data/raw/raw_opportunities.csv` changed or is missing, `data/profile-options.json` is malformed, or your repository raised `DataAccessError`. | Restore the raw file. Check `FURSAH_DATA_DIR`. Rerun `python -m app.data.prepare`. |
| `FURSAH_TOOL_ERROR` | 503 | A tool raised `ToolExecutionError`: an ID outside this request's candidates, or an unknown ID in `check_deadline`. | Only pass IDs that a tool returned in this request. If an agent calls the tool, check that it gets the IDs from tool results. |
| `FURSAH_MODEL_ERROR` | 503 | The model call failed: a network error, a 5xx reply that survived two retries, or a refusal. | Check your connection and that `FURSAH_MODEL` is a valid OpenRouter model ID. Read the log line for the provider's reply. |
| `FURSAH_MODEL_KEY_REJECTED` | 503 | The provider answered 401: the key is wrong or missing. | Check `OPENROUTER_API_KEY` in `backend/.env`: no quotes, no spaces. Restart the server. On Render, check the environment variable. |
| `FURSAH_MODEL_RATE_LIMITED` | 503 | The provider answered 429: too many calls. | Wait a moment. Make fewer model calls per search, or run fewer eval cases at once. |
| `FURSAH_MODEL_TIMEOUT` | 504 | One model call took longer than `FURSAH_MODEL_TIMEOUT_SECONDS`. | Shorten the prompt, ask for less, or raise the setting. The whole search has its own limit, `FURSAH_WORKFLOW_TIMEOUT_SECONDS`. |
| `FURSAH_INVALID_MODEL_OUTPUT` | 502 | The model answered, but not in the structure your code asked for: not JSON, or it fails your schema. | Log the model's raw answer (never the key). Tighten the schema and the prompt. |
| `FURSAH_VALIDATION_ERROR` | 503 | `validate_recommendations` rejected a recommendation. The log says which one and why. | Fix the cause: an invented ID, a source that belongs to another opportunity, or a fact that differs from the data. Do not loosen the validation. |
| `FURSAH_ROUTE_NOT_FOUND` | 404 | The URL does not exist. | Use `/api/v1/discover` and `/api/v1/opportunities/<id>`. Check that `VITE_API_BASE_URL` has no path. |
| `FURSAH_METHOD_NOT_ALLOWED` | 405 | The wrong HTTP method. | `POST` for `/api/v1/discover`, `GET` for the details. |
| `FURSAH_INTERNAL_ERROR` | 500 | An error your code did not handle. The log has the stack trace. | Read the trace and fix the cause. |
| `FURSAH_INTERNAL_ERROR` | 504 | The whole search ran longer than `FURSAH_WORKFLOW_TIMEOUT_SECONDS` (`WorkflowTimeoutError`). | Find the slow step in the log. Make fewer model calls, or stop the loop sooner. |

The frontend also shows codes that no backend sends:

| `error_code` | Developer cause | What to do |
|---|---|---|
| `FURSAH_NETWORK_ERROR` | The browser could not reach the backend: it is down, the address is wrong, or the browser blocked the call (CORS). | Open `<backend address>/health`. Check `VITE_API_BASE_URL` and `FURSAH_ALLOWED_ORIGINS`. Under `npm run dev`, the page shows the address it tried. |
| `FURSAH_TIMEOUT` | No reply within 100 seconds. | Find the slow step in your design. The server's own limit is 90 seconds. |
| `FURSAH_BAD_RESPONSE` | The reply does not match `schemas.py` and `src/types.ts`, for example a recommendation without `source_ids`. | Compare your reply with the schema. `python -m evals.run_eval` reports it as a protocol error. |
| `FURSAH_REQUEST_ID_MISMATCH` | The reply's `request_id` is not the one it received. | Echo `request.request_id` unchanged. |
| `FURSAH_CONFIG_ERROR` | `VITE_API_BASE_URL` is not a plain `http` or `https` address with no path. | Fix `frontend/.env`, then restart `npm run dev`. |
| `FURSAH_HTTP_<number>` | An error status that carried no `error_code`. | Open the same URL in the browser or `/docs` to see the body. |

Still stuck? Use the help template in the [README](README.md#getting-help).
