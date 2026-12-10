"""Day 4 · 2.3: send every case in dev_cases.jsonl to your app and grade the answers.

    cd fursah-starter/backend
    python -m evals.run_eval --label baseline

In-process evaluation: your FastAPI app (`app.main:app`, or --app module:attribute) is
started with its own lifespan, and each case is POSTed to /api/v1/discover through
httpx's ASGI transport. No network and no server process, but the same route, request
validation, dependencies and startup code as the UI. The cases were labelled at the app's
fixed date (app/clock.py); the run stops if they were not.

Each case is wrapped in an `eval.case` span: a failing case prints its trace_id, which you
can open in Phoenix (Traces tab, filter: trace_id == "<trace_id>").
"""
from __future__ import annotations

import argparse
import asyncio
import importlib
import io
import inspect
import json
import math
import os
import re
import sys
import threading
import time
from collections import Counter, defaultdict
from contextlib import redirect_stdout
from datetime import datetime
from pathlib import Path
from statistics import mean

BACKEND = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACKEND))


class CaseSpans(dict):
    """{span name: attributes}, last span wins; .all(name) and .all_spans() keep every span."""

    def __init__(self, spans: list[tuple[str, dict]]):
        super().__init__()
        self._spans = spans
        for name, attributes in spans:
            self[name] = attributes

    def all(self, name: str) -> list[dict]:
        return [attributes for span_name, attributes in self._spans if span_name == name]

    def all_spans(self) -> list[dict]:
        return [attributes for _, attributes in self._spans]


def load_cases(path: Path, only: set[str] | None) -> list[dict]:
    cases = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]
    if only:
        known = {c["case_id"] for c in cases}
        unknown = sorted(only - known)
        if unknown:
            raise SystemExit(f"Unknown case ID(s): {', '.join(unknown)}. Known: {', '.join(sorted(known))}")
        cases = [c for c in cases if c["case_id"] in only]
    if not cases:
        raise SystemExit(f"No cases to run in {path}")
    return cases


SECRET = re.compile(r"(sk-[A-Za-z0-9_\-]{6,}|Bearer\s+\S+|api[_-]?key\s*[=:]\s*\S+)", re.IGNORECASE)


def summarize(text, limit: int = 200) -> str:
    """One line, secrets redacted, truncated: safe to print and to save."""
    line = SECRET.sub("[redacted]", " ".join(str(text).split()))
    return line if len(line) <= limit else line[: limit - 1] + "…"


def run_graders(graders, case, response, spans) -> tuple[list, list[str]]:
    """Valid grades, and errors for graders that raised or returned an invalid score.
    None stays valid: that metric does not apply to this case."""
    grades, errors = [], []
    for grader in graders:
        name = getattr(grader, "__name__", repr(grader))
        try:
            grade = grader(case, response, spans)
        except Exception as exc:
            errors.append(f"{name} raised {type(exc).__name__}: {summarize(exc, 120)}")
            continue
        if grade is None:
            continue
        metric, score = getattr(grade, "metric", None), getattr(grade, "score", None)
        if not isinstance(metric, str) or not metric:
            errors.append(f"{name} returned a grade without a metric name")
        elif isinstance(score, bool) or not isinstance(score, (int, float)) or not math.isfinite(score) or not 0 <= score <= 1:
            errors.append(f"{name} returned score {score!r} for {metric}: it must be a number from 0 to 1")
        else:
            grades.append(grade)
    return grades, errors


def passed_every_run(outcomes: dict[str, list[str]]) -> list[str]:
    """pass^k: the cases that passed on every one of their k runs. Passing 2 runs out of 3 is not reliable."""
    return [case_id for case_id, runs in outcomes.items() if runs and all(outcome == "PASS" for outcome in runs)]


def pass_k_line(outcomes: dict[str, list[str]], repeats: int) -> str:
    """The pass^k summary. A case no grader measured in any run is left out of the count and reported beside it."""
    measured = {case_id: runs for case_id, runs in outcomes.items() if any(run != "NOT EVALUATED" for run in runs)}
    skipped = len(outcomes) - len(measured)
    line = f"pass^{repeats}: {len(passed_every_run(measured))}/{len(measured)} cases passed all {repeats} runs"
    return line + (f" ({skipped} not evaluated)" if skipped else "")


def load_app(spec: str):
    module, _, attribute = spec.partition(":")
    return getattr(importlib.import_module(module), attribute or "app")



def frontend_rejects(body: dict) -> str:
    """Why frontend/src/api/client.ts (validDiscovery) would reject a 2xx reply, or ''."""
    def text(v): return isinstance(v, str) and v.strip() != ""
    def strings(v): return isinstance(v, list) and all(isinstance(x, str) for x in v)
    def optional_text(v): return v is None or isinstance(v, str)
    if not text(body.get("request_id")) or not isinstance(body.get("message"), str):
        return "request_id and message are required"
    for key in ("recommendations", "missing_fields"):
        if not isinstance(body.get(key), list):
            return f"{key} must be a list (send [] when empty)"
    if not strings(body["missing_fields"]) or not optional_text(body.get("error_code")):
        return "missing_fields must be strings and error_code text or null"
    for key in ("interpreted_filters", "missing_explanations"):
        if key in body and not strings(body[key]):
            return f"{key} must be a list of strings"
    if "constraint_conflict" in body and not isinstance(body["constraint_conflict"], bool):
        return "constraint_conflict must be true or false"
    for i, rec in enumerate(body["recommendations"], 1):
        if not isinstance(rec, dict):
            return f"recommendation {i} is not an object"
        if not (text(rec.get("opportunity_id")) and text(rec.get("title")) and isinstance(rec.get("reason"), str)):
            return f"recommendation {i} needs opportunity_id, title and reason"
        if rec.get("eligibility_status") not in ("confirmed", "uncertain"):
            return f"recommendation {i} eligibility_status must be confirmed or uncertain"
        if not strings(rec.get("caveats")):
            return f"recommendation {i} caveats must be a list (send [] when empty)"
        if not strings(rec.get("source_ids")) or not rec["source_ids"] or not all(map(text, rec["source_ids"])):
            return f"recommendation {i} needs at least one source_id"
        for key in ("opportunity_type", "location", "delivery_mode", "deadline", "application_status", "next_action"):
            if not optional_text(rec.get(key)):
                return f"recommendation {i} {key} must be text or null"
        score = rec.get("relevance_score")
        if score is not None and (isinstance(score, bool) or not isinstance(score, (int, float)) or not 0 <= score <= 100):
            return f"recommendation {i} relevance_score must be a number from 0 to 100"
    return ""

def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--cases", default=str(BACKEND / "evals" / "dev_cases.jsonl"))
    parser.add_argument("--graders", default="evals.graders", help="module that defines GRADERS")
    parser.add_argument("--app", default="app.main:app", help="your FastAPI app, if you moved it")
    parser.add_argument("--label", default="", help="e.g. baseline or after-fix-1")
    parser.add_argument("--only", default="", help="comma-separated case IDs, e.g. DEV-03,DEV-07")
    parser.add_argument("--repeats", type=int, default=1,
                        help="runs per case, e.g. 3 against a live model, whose answers vary between runs")
    parser.add_argument("--project", default="fursah-eval", help="Phoenix project for these traces")
    parser.add_argument("--results-dir", default=str(BACKEND / "evals" / "results"),
                        help="directory where the JSONL results file is written")
    parser.add_argument("--case-timeout", type=float, default=100,
                        help="seconds per case; 100 matches how long the UI waits")
    args = parser.parse_args()
    print(f"Evaluation cases: {Path(args.cases).name}")

    cases = load_cases(Path(args.cases), {c.strip() for c in args.only.split(",") if c.strip()} or None)
    times = {c["evaluation_time"] for c in cases}
    if len(times) != 1:
        raise SystemExit(f"All cases must share one evaluation_time (the app has one fixed date): {times}")

    # The cases were labelled at the app's fixed "today" (app/clock.py). Stop if they differ.
    from app.clock import CLASSROOM_NOW
    case_time = times.pop()
    if datetime.fromisoformat(case_time) != CLASSROOM_NOW:
        raise SystemExit(f"These cases were labelled at {case_time}, but the app's fixed date is "
                         f"{CLASSROOM_NOW.isoformat()} (app/clock.py). Use cases labelled at that date.")

    os.environ["FURSAH_PHOENIX_ENABLED"] = "true"
    os.environ["FURSAH_PHOENIX_PROJECT"] = args.project

    import httpx
    from opentelemetry import trace
    from opentelemetry.sdk.trace.export import SimpleSpanProcessor
    from opentelemetry.sdk.trace.export.in_memory_span_exporter import InMemorySpanExporter
    from app.infrastructure.config import get_settings
    from app.infrastructure.observability import setup_observability, start_span

    # A live model does not answer the same way twice, so one pass proves little: --repeats 3 runs each case 3 times.
    repeats = args.repeats
    if repeats < 1:
        raise SystemExit("--repeats must be 1 or more")
    if repeats == 1:
        print("Note: a model's answers vary between runs. Add --repeats 3 to see how many cases pass every time.\n")

    # Tracing: Phoenix (to inspect failures) + in memory (for the graders).
    endpoint = get_settings().phoenix_endpoint
    try:
        httpx.get(endpoint.split("/v1/")[0], timeout=2)
        phoenix_up = True
    except httpx.HTTPError:
        phoenix_up = False
        print(f"Phoenix is not reachable at {endpoint}: grading continues, but traces are not saved.\n"
              f"Start it with `phoenix serve` to open failing cases in Phoenix.\n")
    with redirect_stdout(io.StringIO()):
        setup_observability(export=phoenix_up)
    memory = InMemorySpanExporter()
    provider = trace.get_tracer_provider()
    if phoenix_up:  # Phoenix's provider: keep its exporter next to the in-memory one
        provider.add_span_processor(SimpleSpanProcessor(memory), replace_default_processor=False)
    else:
        provider.add_span_processor(SimpleSpanProcessor(memory))

    from app.schemas import DiscoveryResponse, DiscoveryStatus

    app = load_app(args.app)
    # The app's own handler turns any exception into a generic 500 (right for production).
    # Record the exception first, so a crash shows its real cause here.
    app_errors: list[str] = []
    original_handler = app.exception_handlers.get(Exception)

    async def record_exception(request, exc):
        app_errors.append(f"{type(exc).__name__}: {exc}")
        if original_handler is None:
            from fastapi.responses import JSONResponse
            return JSONResponse({"message": "Internal Server Error"}, status_code=500)
        result = original_handler(request, exc)
        return await result if inspect.isawaitable(result) else result

    app.exception_handlers[Exception] = record_exception
    GRADERS = importlib.import_module(args.graders).GRADERS
    run = args.label or datetime.now().strftime("%Y%m%d-%H%M%S")

    out_dir = Path(args.results_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    out_path = out_dir / f"{datetime.now().strftime('%Y%m%d-%H%M%S')}{'-' + args.label if args.label else ''}.jsonl"
    out_display = out_path.relative_to(BACKEND) if out_path.is_relative_to(BACKEND) else out_path
    scores: dict[str, list[float]] = defaultdict(list)
    failures: dict[str, list[str]] = defaultdict(list)
    outcomes: Counter = Counter()
    runs_by_case: dict[str, list[str]] = defaultdict(list)

    def as_error(case: dict, message: str, code: str) -> DiscoveryResponse:
        """What the UI shows for a reply it cannot use: an error."""
        return DiscoveryResponse(request_id=case["case_id"], status=DiscoveryStatus.ERROR,
                                 message=message[:300], error_code=code)

    async def run_case(client: httpx.AsyncClient, case: dict) -> tuple[DiscoveryResponse, tuple | None]:
        """The reply to grade, and a problem: None, ("protocol", why) or ("execution", why).

        Protocol invariants are checked before any grader, with the same rules as the UI
        (frontend/src/api/client.ts): any non-2xx reply is an error whatever its body.
        A structured error (status "error") is a legitimate reply on any HTTP code.
        """
        payload = {"request_id": case["case_id"], "query": case["query"],
                   "profile": case["profile"], "constraints": case["constraints"]}
        try:
            with redirect_stdout(io.StringIO()):  # the app's JSONL tracer prints every event
                reply = await client.post("/api/v1/discover", json=payload)
        except Exception as exc:  # the app could not answer at all
            return as_error(case, f"{type(exc).__name__}: {exc}", "EVAL_EXCEPTION"), ("execution", f"{type(exc).__name__}: {exc}")
        code = reply.status_code
        try:
            body = reply.json()
        except ValueError:
            why = f"HTTP {code}: the response is not valid JSON"
            return as_error(case, why, "EVAL_BAD_JSON"), ("execution", why)
        if not isinstance(body, dict) or "status" not in body:  # e.g. the generic 500/422 error shape
            why = f"HTTP {code}: {body.get('message', '') if isinstance(body, dict) else ''} {body.get('details', '') if isinstance(body, dict) else ''}"
            return as_error(case, why, "EVAL_EXCEPTION"), ("execution", why)
        if 200 <= code < 300:
            rejected = frontend_rejects(body)
            if rejected:
                why = f"HTTP {code}: the UI would reject this reply: {rejected}"
                return as_error(case, why, "EVAL_BAD_CONTRACT"), ("protocol", why)
        try:
            response = DiscoveryResponse.model_validate(body)
        except Exception as exc:
            why = f"HTTP {code}: the body breaks the DiscoveryResponse contract: {summarize(exc, 160)}"
            return as_error(case, why, "EVAL_BAD_CONTRACT"), ("protocol", why)
        if response.request_id != case["case_id"]:
            why = f"request_id {response.request_id!r} is not the request's {case['case_id']!r}: echo request.request_id"
            return as_error(case, why, "EVAL_WRONG_REQUEST_ID"), ("protocol", why)
        if not 200 <= code < 300 and response.status != DiscoveryStatus.ERROR:
            why = (f"HTTP {code} with a {response.status.value!r} body: the UI rejects every non-2xx reply, "
                   f"so users see an error, not this answer")
            return as_error(case, why, "EVAL_HTTP_STATUS"), ("protocol", why)
        return response, None

    # Watchdog for code that BLOCKS the event loop (time.sleep, synchronous HTTP, heavy CPU
    # inside async code): asyncio cannot cancel it, so the process is stopped instead.
    GRACE = 10
    running: dict = {}

    def watchdog():
        while True:
            time.sleep(0.5)
            case_id, started = running.get("case"), running.get("started")
            if case_id and time.monotonic() - started > args.case_timeout + GRACE:
                why = (f"{case_id} blocked the event loop for over {args.case_timeout + GRACE:.0f}s, so its "
                       f"{args.case_timeout:.0f}s deadline could not stop it. Look for blocking calls inside "
                       f"async code (time.sleep, requests, heavy loops): use their async versions.")
                with out_path.open("a", encoding="utf-8") as out:
                    out.write(json.dumps({"case_id": case_id, "outcome": "TIMEOUT", "timeout": why},
                                         ensure_ascii=False) + "\n")
                print(f"{case_id:7} TIMEOUT   (blocking code)\n        {why}\n"
                      f"Run stopped: the remaining cases were not run. Results so far: {out_display}",
                      file=sys.__stdout__, flush=True)  # sys.stdout may be redirected while a case runs
                os._exit(3)

    threading.Thread(target=watchdog, daemon=True).start()

    # ONE event loop for the whole run, as in a server: the app starts once (lifespan),
    # and a client it reuses across requests stays bound to that loop.
    async def run_suite():
        transport = httpx.ASGITransport(app=app, raise_app_exceptions=False)
        with redirect_stdout(io.StringIO()):
            lifespan = app.router.lifespan_context(app)
            await lifespan.__aenter__()
        try:
            with out_path.open("a", encoding="utf-8") as out:
                # No network timeout: the ASGI transport has no network, so it would never fire.
                # The per-case deadline below is the real limit.
                async with httpx.AsyncClient(transport=transport, base_url="http://fursah.eval", timeout=None) as client:
                    for case, trial in ((case, trial) for case in cases for trial in range(1, repeats + 1)):
                        memory.clear()
                        app_errors.clear()
                        tag = f"{case['case_id']:7}" + (f" run {trial}/{repeats}" if repeats > 1 else "")
                        with start_span("eval.case", **{"eval.case_id": case["case_id"], "eval.run": run, "eval.trial": trial}) as root:
                            running.update(case=case["case_id"], started=time.monotonic())
                            try:
                                response, problem = await asyncio.wait_for(run_case(client, case), args.case_timeout)
                            except asyncio.TimeoutError:
                                why = (f"no reply within {args.case_timeout:.0f}s: the UI gives up at 100s "
                                       f"(the workflow budget is 90s)")
                                response, problem = as_error(case, why, "EVAL_TIMEOUT"), ("timeout", why)
                            finally:
                                running.clear()
                            trace_id = root.get_span_context().trace_id
                            finished = sorted((s for s in memory.get_finished_spans() if s.context.trace_id == trace_id),
                                              key=lambda s: s.start_time)
                            spans = CaseSpans([(s.name, {k: list(v) if isinstance(v, tuple) else v
                                                         for k, v in s.attributes.items()}) for s in finished])
                            grades, grader_errors = run_graders(GRADERS, case, response, spans)
                            failed = [g for g in grades if g.score < 1]
                            crash = app_errors[-1] if app_errors else (
                                problem[1] if problem and problem[0] == "execution" else None)
                            protocol = problem[1] if problem and problem[0] == "protocol" else None
                            timed_out = problem[1] if problem and problem[0] == "timeout" else None
                            outcome = ("GRADER ERROR" if grader_errors else "ERROR" if crash
                                       else "TIMEOUT" if timed_out else "PROTOCOL ERROR" if protocol
                                       else "NOT EVALUATED" if not grades else "FAIL" if failed else "PASS")
                            root.set_attribute("eval.outcome", outcome)
                            root.set_attribute("eval.failed_metrics", [g.metric for g in failed])
                            root.set_attribute("output.value", response.status.value)

                        for g in grades:
                            scores[g.metric].append(g.score)
                            if g.score < 1:
                                failures[g.metric].append(case["case_id"])
                        outcomes[outcome] += 1
                        runs_by_case[case["case_id"]].append(outcome)
                        out.write(json.dumps({"case_id": case["case_id"], "trial": trial, "outcome": outcome,
                                              "trace_id": format(trace_id, "032x"),
                                              "sources": [r.source_ids for r in response.recommendations],
                                              "steps": [{"name":s.name,"ms":round((s.end_time-s.start_time)/1e6,2),
                                                         "model":s.attributes.get("llm.model_name"),
                                                         "prompt_tokens":s.attributes.get("llm.token_count.prompt"),
                                                         "completion_tokens":s.attributes.get("llm.token_count.completion")}
                                                        for s in finished],
                                              "status": response.status.value, "message": summarize(response.message, 300),
                                              "execution_error": summarize(crash, 300) if crash else None,
                                              "protocol_error": summarize(protocol, 300) if protocol else None,
                                              "timeout": timed_out,
                                              "grader_errors": grader_errors,
                                              "grades": [g.__dict__ for g in grades]}, ensure_ascii=False) + "\n")
                        out.flush()

                        if outcome == "PASS":
                            print(f"{tag} PASS")
                            continue
                        trace_note = f"trace_id={format(trace_id, '032x')}" if phoenix_up else "(trace not saved)"
                        print(f"{tag} {outcome}   {trace_note}")
                        for g in failed:
                            print(f"        {g.metric:28} {g.reason}")
                        for error in grader_errors:
                            print(f"        grader error: {error}")
                        if crash:
                            print(f"        execution error: {summarize(crash)}")
                        elif timed_out:
                            print(f"        timeout: {timed_out}")
                        elif protocol:
                            print(f"        protocol error: {summarize(protocol, 260)}")
                        elif response.status.value == "error":
                            print(f"        your app returned an error: {summarize(response.message)}")
                        if outcome == "NOT EVALUATED":
                            print("        every grader returned None: nothing was measured for this case")
        finally:
            with redirect_stdout(io.StringIO()):
                await lifespan.__aexit__(None, None, None)

    asyncio.run(run_suite())

    trace.get_tracer_provider().force_flush()
    print(f"\n{'metric':30} {'score':>6} {'n':>3}  failing cases")
    for metric in sorted(scores):
        values = scores[metric]
        print(f"{metric:30} {mean(values):6.2f} {len(values):3}  {', '.join(dict.fromkeys(failures[metric]))}")
    order = ["PASS", "FAIL", "NOT EVALUATED", "PROTOCOL ERROR", "TIMEOUT", "ERROR", "GRADER ERROR"]
    print(f"\n{len(cases)} cases{f' x {repeats} runs' if repeats > 1 else ''}: " + ", ".join(f"{outcomes[o]} {o}" for o in order if outcomes[o]))
    if repeats > 1:
        print(pass_k_line(runs_by_case, repeats))
    print(f"Results: {out_display}   Traces: Phoenix project '{args.project}', run '{run}'")
    if phoenix_up:
        print('Open a failing case: Phoenix -> Traces -> filter: trace_id == "<trace_id>"')
    if outcomes["GRADER ERROR"]:
        print("\nSome graders raised or returned invalid scores: fix them before reading the table.")
        sys.exit(1)
    if any(outcomes[name] for name in ("FAIL", "ERROR", "PROTOCOL ERROR", "TIMEOUT")):
        sys.exit(1)
    if outcomes["NOT EVALUATED"] == len(cases) * repeats:
        print("\nNo case was evaluated: every grader returned None.")
        sys.exit(1)


if __name__ == "__main__":
    main()
