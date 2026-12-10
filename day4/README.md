**English** | [العربية](README.ar.md)

# Day 4: Evaluate your FURSAH backend

**Overview:** [Main guide](../README.md)

Today you measure the backend you built on Days 2–3, whatever its design: no agent, one agent or several. You do not rebuild it. You trace your own design, build your own evaluation set and write graders for the components of your own design. Each part produces something the next part uses:

| Part | You produce | Used in |
|---|---|---|
| [2.1 Audit your backend for evaluability](2.1-audit/ASSIGNMENT.md) | An audit table: what each component outputs, how it can be checked, what is not logged | 2.2, 2.3 |
| [2.2 Instrument your backend](2.2-instrument/ASSIGNMENT.md) | One Phoenix trace per search: your framework's spans, if any, plus your own spans | 2.3, 2.4 |
| [2.3 Choose metrics and write graders](2.3-graders/ASSIGNMENT.md) | Your own evaluation set, one grader per component of your design, and a baseline score | 2.4 |
| [2.4 Run, diagnose, fix, rerun](2.4-diagnose/ASSIGNMENT.md) | A before/after score table and a diagnosis log | — |

## Before you start

- Your Days 2–3 code runs locally: `POST /api/v1/discover` returns a real response, not `FURSAH_NOT_IMPLEMENTED`.
- You have `backend/DESIGN.md` at hand: it names the components you will audit.
- Python 3.11+ and your backend virtual environment are active.
- **"Today" is fixed.** It is 18 October 2026, 12:00 Riyadh time, set in `backend/app/clock.py`. It is not a setting. Every Day 4 case was labelled at this instant. `run_eval` stops if a case was labelled at another instant. Your code uses `deps.now`, never the computer's clock.

## Files you use today

| File | Purpose |
|---|---|
| `day4/` | These instructions and the audit template |
| `backend/app/infrastructure/observability.py` | Phoenix tracing: `setup_observability()` and `start_span()` |
| `backend/requirements-observability.txt` | Phoenix and the tracing packages |
| `backend/app/infrastructure/config.py`, `backend/.env.example` | `FURSAH_PHOENIX_*` settings |
| `backend/evals/run_eval.py` | Sends the cases to your app in-process and prints a score per metric |
| `backend/evals/dev_cases.jsonl` | 24 cases with expected answers |
| `backend/evals/graders.py` | Two graders (the outcome and the sources) and the `tool_inputs` helper. You add your own graders here (2.3) |

None of these change how your application behaves. Tracing stays off until you set `FURSAH_PHOENIX_ENABLED=true`.
