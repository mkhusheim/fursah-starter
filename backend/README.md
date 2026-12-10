![SAAI — تعلم الذكاء الاصطناعي بالتطبيق](https://i.imgur.com/YHRhgqv.png)

**English** | [العربية](README.ar.md)

# Backend: reference for your implementation

**Previous:** [Data](../data/README.md) · **Overview:** [Main guide](../README.md) · **Next:** [Frontend](../frontend/README.md)

This page is the reference for the backend: its layout, its settings, the API format and the date. For the order in which to build, see the [guide](../GUIDE.md).

## Layout

```text
backend/
  app/
    main.py, routes.py, schemas.py, infrastructure/   supplied: HTTP wiring, API format, errors, tracing
    clock.py                  supplied: the fixed date
    models.py                 supplied: the record types the blocks pass to each other
    data/extraction.py        you: one announcement -> facts
    data/grouping.py          you: announcements -> opportunities
    data/prepare.py           you: raw file -> your store (python -m app.data.prepare)
    repository.py             you: load the store, answer lookups
    rules/availability.py     the worked example, finished
    rules/constraints.py      you: does it fit the request and the profile?
    understanding/request_reading.py   you: the model reads the Arabic request
    search/retrieval.py       you: rank by topic
    llm/client.py             you: call the model safely
    tools.py                  you: the actions code or an agent may take
    validation.py             you: reject what the data does not support
    workflow.py               you: the design layer
    agents/                   you: optional, any number of files
  checks/                     supplied: one check file per block, and a clock check
  evals/                      supplied: run_eval.py, dev_cases.jsonl (24 cases), graders.py (two graders)
  DESIGN.md                   you: one page on your design
  requirements.txt            runtime libraries; the Dockerfile installs this file
  requirements-dev.txt        adds pytest and the tracing SDK that the checks and the eval use
  requirements-observability.txt   Phoenix, for Day 4
```

Every function you write starts as a spec docstring and a `raise NotImplementedError`. The server turns that into a "not available yet" reply instead of a crash.

## Start the server

Use Python 3.11 or newer, from `fursah-starter/backend/`:

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements-dev.txt
cp .env.example .env
python -m uvicorn app.main:app --reload --port 8000
```

On Windows, use `py -3.12 -m venv .venv`, `.venv\Scripts\Activate.ps1` and `Copy-Item .env.example .env`. Copy the template only if `.env` does not already exist. Open the API docs at <http://localhost:8000/docs>.

## What happens before you implement anything

| Endpoint | State of the starter |
|---|---|
| `GET /health` | 200: the process is running. |
| `GET /ready` | 503: your storage and application are not ready yet. |
| `POST /api/v1/discover` with a valid request | 503 with `FURSAH_NOT_IMPLEMENTED`. |
| `GET /api/v1/opportunities/{id}` | 503 with `FURSAH_NOT_IMPLEMENTED`. |
| An invalid discovery request | 422 with `FURSAH_REQUEST_VALIDATION_ERROR`. |

These errors are intentional until you write the blocks. Do not fill an unfinished endpoint with a fake successful recommendation.

## Settings

The backend reads `backend/.env`, or the environment. Copy `.env.example` to `.env`. Never commit `.env`.

| Setting | Default | What it does |
|---|---|---|
| `OPENROUTER_API_KEY` | empty | Your key from the bootcamp. Backend only: never in the frontend, in source records or in logs. |
| `FURSAH_MODEL` | empty | The OpenRouter model ID your code calls (`settings.model`). |
| `FURSAH_MODEL_TIMEOUT_SECONDS` | `20` | Seconds to wait for one model call. |
| `FURSAH_WORKFLOW_TIMEOUT_SECONDS` | `90` | Seconds allowed for one whole search. |
| `FURSAH_DATA_DIR` | `data` | The data folder, relative to `fursah-starter/`. |
| `FURSAH_ALLOWED_ORIGINS` | the local frontend | Browser origins allowed to call the API, comma-separated. On Render, set your frontend's URL. |
| `FURSAH_TRACE_JSONL_PATH` | empty | Also write the server's step log to this file. |
| `FURSAH_PHOENIX_ENABLED` | `false` | Day 4: send traces to Phoenix. |
| `FURSAH_PHOENIX_INSTRUMENT` | `none` | Day 4: which library to instrument: `auto`, `langchain`, `pydantic_ai`, `openai` or `none`. |
| `FURSAH_PHOENIX_ENDPOINT` | `http://localhost:6006/v1/traces` | Day 4: where Phoenix receives traces. |

Restart the server after you change a setting.

## The date is fixed

"Today" is **18 October 2026, 12:00 Riyadh time**. It is set in `app/clock.py` as `CLASSROOM_NOW`. It is not a setting. The server hands it to your code in every request as `deps.now`, and the eval cases are labelled at this instant.

Never read the computer's clock (`datetime.now`, `date.today`, `time.time`). `checks/test_clock.py` fails if any of your files does. Use the same `deps.now` for every check in one request.

By classroom policy, a date-only deadline counts as passed from the next calendar day in Riyadh time. A deadline with a time passes at that instant. Dataset timestamps stay unchanged.

## Readiness

`GET /ready` returns 200 only when both of these return `True`:
- `OpportunityRepository.is_ready()`: your store loads;
- `application_is_ready(deps)` in `workflow.py`: your design can answer.

Otherwise it returns 503 with the failing `checks`. Do not return `True` unconditionally. Keep both calls fast and free of model calls.

## The API format

`app/schemas.py` defines the request and response models that the frontend uses. Read it next to `frontend/src/types.ts`. Keep both unchanged.

**Discovery request:** `POST /api/v1/discover`

```json
{"request_id":"example-1","query":"أبحث عن ورشة","profile":{"interests":[],"skills":null},"constraints":{}}
```

**Missing information (HTTP 200):**

```json
{"request_id":"example-1","status":"needs_info","message":"هل لديك معرفة Python المطلوبة في الإعلان؟","recommendations":[],"missing_fields":["profile.skills"]}
```

**A result (HTTP 200).** The content is illustrative only. Send every list field, even when empty (`"caveats":[]`): the frontend rejects a reply that leaves one out.

```json
{"request_id":"example-1","status":"ok","message":"مثال لتنسيق الاستجابة فقط","recommendations":[{"opportunity_id":"EXAMPLE","title":"عنوان توضيحي","eligibility_status":"uncertain","reason":"نص توضيحي وليس قرار أهلية","caveats":[],"source_ids":["EXAMPLE-SOURCE"]}],"missing_fields":[]}
```

**No match (HTTP 200):**

```json
{"request_id":"example-1","status":"no_match","message":"لم نجد فرصة تدعم الأدلة مطابقتها لطلبك","recommendations":[],"missing_fields":[]}
```

`needs_info` is for a missing fact that an answer from the user can settle, or a conflict between the query and the form. It is not a substitute for a model failure, and not for every unknown fact in an announcement.

**Details request:** `GET /api/v1/opportunities/EXAMPLE`, no body.

```json
{"opportunity_id":"EXAMPLE","title":"عنوان توضيحي","source_ids":["EXAMPLE-SOURCE"],"topics":[],"required_skills":null,"eligibility_requirements":{"mandatory":null,"preferred":null},"data_warnings":[]}
```

**Errors.** A failed search has `status: "error"` and an `error_code`. Other errors use the generic shape:

```json
{"request_id":"example-1","error_code":"FURSAH_NOT_IMPLEMENTED","message":"This service is not available yet. Please try again later.","details":[]}
```

An unknown route returns 404 with `FURSAH_ROUTE_NOT_FOUND`, and a wrong method returns 405 with `FURSAH_METHOD_NOT_ALLOWED`.

The messages in replies are written for users. The developer cause and fix for every `error_code` are in the [guide's error table](../GUIDE.md#error-codes). Raise the typed errors from `app/infrastructure/errors.py` and the server builds the reply.

## Important contract meanings

- Skills `null` means not answered; `[]` means explicitly none. Do not ask for profile fields that the form does not collect.
- Eligibility is not registration status. Mandatory and preferred requirements are nullable lists of statements that a source supports.
- Duration is a positive whole number of days, or `null`. Sessions and time of day are separate facts.
- Delivery mode and physical attendance are separate facts. Conflicting facts produce uncertainty.
- `evidence_version` optionally identifies the source facts behind a recommendation or details reply. Change it when the evidence changes. The frontend keeps an earlier eligibility confirmation only when the source IDs, a nonempty version and the displayed facts all match.
- Every recommendation and every details reply carries `source_ids`.

See the [registration-status display values](../frontend/README.md#registration-status-display-values) when you map internal states. A past opening date alone does not prove registration is open now.

## Validate meaning as well as structure

Valid JSON does not prove that the model understood the query. If the user asked for Jeddah and the model left it out, the reply can be well formed and wrong. Check explicit constraints before ranking, return readable `interpreted_filters`, and account for negation and alternatives.

Check that every chosen ID belongs to the candidates, that its evidence belongs to the same record, and that quoted text matches its source. After a failure, you may retry within a fixed limit. After that, raise a typed error. Never accept an unsupported answer just to avoid an error.

Measure retrieval time and model time separately. Bound every retry, and bound the whole search.

## Troubleshooting

See [GUIDE §8](../GUIDE.md#8-troubleshooting).

**Next: [connect the frontend](../frontend/README.md).**
