![SAAI — تعلم الذكاء الاصطناعي بالتطبيق](https://i.imgur.com/YHRhgqv.png)

**English** | [العربية](README.ar.md)

# FURSAH (فرصة)

FURSAH finds opportunities that fit a person: courses, workshops, internships, volunteering and events. A user describes what they want in Arabic. The app answers with up to three matching announcements, explains why each one fits, and links each claim to its source.

You build the backend that does this. We supply the data, a finished frontend, the wiring between them, and a check for every building block. On Day 5 you deploy your app on Render.

**Read this whole page before you start.** Then follow the [guide](GUIDE.md).

## The date is fixed

"Today" in this project is **18 October 2026, 12:00 Riyadh time**. It is set in `backend/app/clock.py`. It is not a setting.

- Every deadline, start date and registration rule is judged against this date.
- The server passes it to your code with every request, as `deps.now`.
- Never read the computer's clock (`datetime.now`, `date.today`, `time.time`). `checks/test_clock.py` fails if any of your files does.

## Schedule

| Day | What you do |
|---|---|
| Day 2 | You receive the starter. Read this page and the guide. |
| Day 3 | Inspect the starter, complete one part and run it end to end. |
| Day 4 | Evaluate your backend: [day4/README.md](day4/README.md). |
| Day 5 | Deploy it on Render: [DEPLOY.md](DEPLOY.md). |

## What you get and what you build

**We supply (don't change):**

| What | Where |
|---|---|
| The 1,000 raw announcements | `data/raw/raw_opportunities.csv` |
| The frontend | `frontend/` |
| The request and response format | `backend/app/schemas.py`, `frontend/src/types.ts` |
| The HTTP wiring: errors, request IDs, CORS, `/health`, `/ready` | `backend/app/main.py`, `routes.py`, `infrastructure/` |
| The fixed date and the shared record types | `backend/app/clock.py`, `models.py` |
| One finished block, the worked example | `backend/app/rules/availability.py` |
| One check for every block | `backend/checks/` |
| The eval: 24 cases with their expected answers | `backend/evals/` |
| The Dockerfile | `Dockerfile` |

**You build.** Each building block is one file with a written spec at the top. Every block has a check. Run all commands from `backend/`.

| Block | File | Function | Check |
|---|---|---|---|
| Read one announcement into facts | `app/data/extraction.py` | `extract_announcement` | `python -m pytest checks/test_extraction.py` |
| Group announcements into opportunities | `app/data/grouping.py` | `group_announcements` | `python -m pytest checks/test_grouping.py` |
| Build your store from the raw file | `app/data/prepare.py` | `prepare` | `python -m pytest checks/test_prepare.py` |
| Load the store, answer lookups | `app/repository.py` | `OpportunityRepository` | `python -m pytest checks/test_repository.py` |
| Can someone still register? **Worked example, finished** | `app/rules/availability.py` | `availability` | `python -m pytest checks/test_availability.py` |
| Does it fit the request and the profile? | `app/rules/constraints.py` | `check_constraints` | `python -m pytest checks/test_constraints.py` |
| Read the Arabic request with the model | `app/understanding/request_reading.py` | `read_request` | `python -m pytest checks/test_request_reading.py` |
| Rank by topic | `app/search/retrieval.py` | `search` | `python -m pytest checks/test_retrieval.py` |
| Call the model safely | `app/llm/client.py` | `ModelClient.complete` | `python -m pytest checks/test_llm_client.py` |
| The actions code or an agent may take | `app/tools.py` | `search_opportunities`, `get_opportunity_details`, `check_deadline` | `python -m pytest checks/test_tools.py` |
| Reject anything the data does not support | `app/validation.py` | `validate_recommendations` | `python -m pytest checks/test_validation.py` |
| The design layer: put it together | `app/workflow.py` | `discover`, `application_is_ready` | `python -m pytest checks/test_workflow_contract.py`, then `python -m evals.run_eval` |
| One page on your design | `backend/DESIGN.md` | | |

Until you write a block, its function raises `NotImplementedError`. The server turns that into a "not available yet" reply, so it never crashes.

The design layer is free. You decide the order of the blocks and whether you use no agent, one agent or several. See [GUIDE §4](GUIDE.md#4-the-design-layer).

The full list of files you edit, and those you must not touch, is in [GUIDE §2](GUIDE.md#2-what-you-edit-and-what-you-dont).

## Quick start

You need Python 3.11 or newer and Node.js 20 or newer. You need the OpenRouter key from the bootcamp, and the model ID you are given.

**Terminal 1, the backend.** Run from `fursah-starter/backend/`:

| macOS / Linux | Windows (PowerShell) |
|---|---|
| `python3 -m venv .venv` | `py -3.12 -m venv .venv` |
| `source .venv/bin/activate` | `.venv\Scripts\Activate.ps1` |
| `python -m pip install -r requirements-dev.txt` | `python -m pip install -r requirements-dev.txt` |
| `cp .env.example .env` | `Copy-Item .env.example .env` |

Open `backend/.env`. Put the key after `OPENROUTER_API_KEY=` and the model ID after `FURSAH_MODEL=`. Never commit this file, and never put the key in the frontend.

Then start the server:

```bash
python -m uvicorn app.main:app --reload --port 8000
```

You should see `Uvicorn running on http://127.0.0.1:8000`.

**Terminal 2, the frontend.** Run from `fursah-starter/frontend/`:

| macOS / Linux | Windows (PowerShell) |
|---|---|
| `npm ci` | `npm ci` |
| `cp .env.example .env` | `Copy-Item .env.example .env` |
| `npm run dev` | `npm run dev` |

You should see `Local: http://127.0.0.1:5173/`.

## Check that it runs

1. Open <http://localhost:8000/health>. You should see:
   ```json
   {"status":"ok","service":"fursah-api"}
   ```
2. In a third terminal, in `fursah-starter/backend/` with the virtual environment active, run the check of the finished block:
   ```bash
   python -m pytest checks/test_availability.py
   ```
   It passes out of the box. The last line reads `N passed`. If it does not pass, read the first failure message and see [Troubleshooting in the guide](GUIDE.md#8-troubleshooting).
3. Open <http://127.0.0.1:5173>, click the first example request under the search box, then press **اكتشف الفرص**. You see an Arabic message saying the service is not available yet, with the reference `FURSAH_NOT_IMPLEMENTED`. That is expected: the search is your job.

## Where to go next

| When | Read |
|---|---|
| While you build | [GUIDE.md](GUIDE.md): how the blocks fit, a worked example, a suggested order and troubleshooting |
| When you prepare the data | [data/README.md](data/README.md) |
| The API format, settings and error codes | [backend/README.md](backend/README.md), [frontend/README.md](frontend/README.md) |
| Day 4: evaluate it | [day4/README.md](day4/README.md) |
| Day 5: deploy it | [DEPLOY.md](DEPLOY.md) |

## Getting help

Ask in the class channel. Copy this template and fill it in:

```text
What I ran:        <the exact command or the request I sent>
What I expected:   <the output the guide shows>
What I got:        <the output or error, copied, not retyped>
Request ID:        <the request_id from the response, if there is one>
```

Most questions are already answered in [Troubleshooting](GUIDE.md#8-troubleshooting).
# fursah-starter
