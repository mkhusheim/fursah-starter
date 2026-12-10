"""Block: call the language model, safely.

Spec
----
ModelClient(api_key, model, timeout_seconds, base_url=OPENROUTER_URL)
  complete(messages, response_schema) -> dict

Input:  chat `messages` ([{"role": "system"|"user", "content": "..."}]) and a
        JSON Schema the answer must match.
Output: the parsed JSON object the model returned.

Rules:
- OpenRouter speaks the OpenAI chat-completions API: POST
  {base_url}/chat/completions with "Authorization: Bearer <key>".
  The key is OPENROUTER_API_KEY and the model is FURSAH_MODEL in backend/.env
  (settings.openrouter_api_key, settings.model). Never log or print the key.
- Every call has a time limit (timeout_seconds) -> ModelTimeoutError.
- HTTP 401 -> ModelKeyRejectedError (retrying cannot help).
- HTTP 429 -> ModelRateLimitedError; 5xx or a network error -> retry at most
  twice with a short wait, then ModelExecutionError.
- Answer that is not JSON, or JSON that does not match response_schema
  -> InvalidModelOutputError.
- All errors are in infrastructure/errors.py; their messages are already
  written for users.

Check: checks/test_llm_client.py runs your client against a small local fake
server, so it needs no key and no network.
"""
from __future__ import annotations

import json
import logging
import time
from typing import Any

import httpx

from ..infrastructure.observability import start_span
from ..infrastructure.errors import (
    InvalidModelOutputError,
    ModelExecutionError,
    ModelKeyRejectedError,
    ModelRateLimitedError,
    ModelTimeoutError,
)

OPENROUTER_URL = "https://openrouter.ai/api/v1"
RETRIES = 2            # after the first call: at most 3 calls in all
RETRY_WAIT_SECONDS = 0.5

logger = logging.getLogger(__name__)


# --- a small JSON Schema checker -------------------------------------------------------------
# It understands what schemas (including ones Pydantic writes) use: type, enum, const, properties,
# required, additionalProperties, items, anyOf / oneOf / allOf, $ref into #/$defs, and min/max.
# It returns a list of problems; an empty list means the value matches.

_TYPES = {
    "object": lambda v: isinstance(v, dict),
    "array": lambda v: isinstance(v, list),
    "string": lambda v: isinstance(v, str),
    "boolean": lambda v: isinstance(v, bool),
    # bool is a kind of int in Python, but true is not the number 1 in JSON.
    "integer": lambda v: isinstance(v, int) and not isinstance(v, bool),
    "number": lambda v: isinstance(v, (int, float)) and not isinstance(v, bool),
    "null": lambda v: v is None,
}


def _resolve(schema: dict, root: dict) -> dict:
    ref = schema.get("$ref")
    if not ref:
        return schema
    node: Any = root
    for part in ref.removeprefix("#/").split("/"):
        node = node[part]
    return node


def schema_problems(value: Any, schema: dict, root: dict | None = None, path: str = "answer") -> list[str]:
    root = root if root is not None else schema
    schema = _resolve(schema, root)
    problems: list[str] = []

    if "anyOf" in schema or "oneOf" in schema:
        options = schema.get("anyOf") or schema.get("oneOf")
        if not any(not schema_problems(value, option, root, path) for option in options):
            problems.append(f"{path}: matches none of the allowed shapes")
    for part in schema.get("allOf", []):
        problems += schema_problems(value, part, root, path)

    wanted = schema.get("type")
    if wanted is not None:
        kinds = wanted if isinstance(wanted, list) else [wanted]
        if not any(_TYPES[k](value) for k in kinds if k in _TYPES):
            return problems + [f"{path}: expected {' or '.join(kinds)}, got {type(value).__name__}"]
    if "enum" in schema and value not in schema["enum"]:
        problems.append(f"{path}: {value!r} is not one of {schema['enum']}")
    if "const" in schema and value != schema["const"]:
        problems.append(f"{path}: expected {schema['const']!r}")

    if isinstance(value, dict):
        properties = schema.get("properties", {})
        problems += [f"{path}.{key}: missing" for key in schema.get("required", []) if key not in value]
        for key, item in value.items():
            if key in properties:
                problems += schema_problems(item, properties[key], root, f"{path}.{key}")
            elif schema.get("additionalProperties") is False:
                problems.append(f"{path}.{key}: not allowed")
    elif isinstance(value, list):
        if "items" in schema:
            for i, item in enumerate(value):
                problems += schema_problems(item, schema["items"], root, f"{path}[{i}]")
        if "minItems" in schema and len(value) < schema["minItems"]:
            problems.append(f"{path}: needs at least {schema['minItems']} items")
        if "maxItems" in schema and len(value) > schema["maxItems"]:
            problems.append(f"{path}: allows at most {schema['maxItems']} items")
    elif isinstance(value, (int, float)) and not isinstance(value, bool):
        if "minimum" in schema and value < schema["minimum"]:
            problems.append(f"{path}: {value} is below {schema['minimum']}")
        if "maximum" in schema and value > schema["maximum"]:
            problems.append(f"{path}: {value} is above {schema['maximum']}")
    return problems


# --- the client ---------------------------------------------------------------------------------

class ModelClient:
    def __init__(self, api_key: str, model: str, timeout_seconds: float, base_url: str = OPENROUTER_URL) -> None:
        self.api_key = api_key
        self.model = model
        self.timeout_seconds = timeout_seconds
        self.base_url = base_url.rstrip("/")

    def __repr__(self) -> str:  # never show the key, even by accident in a log or a traceback
        return f"ModelClient(model={self.model!r}, base_url={self.base_url!r})"

    def complete(self, messages: list[dict], response_schema: dict) -> dict:
        body = {
            "model": self.model,
            "messages": messages,
            # A hint to the provider to answer in this shape. We still check the answer ourselves.
            "response_format": {"type": "json_schema",
                                "json_schema": {"name": "answer", "strict": False, "schema": response_schema}},
        }
        # One LLM span per model call. It records what was sent and answered, and the tokens used, never the key.
        with start_span("llm.generate", **{"openinference.span.kind": "LLM", "llm.model_name": self.model,
                                           "input.value": json.dumps(messages, ensure_ascii=False)}) as span:
            reply = self._post_with_retries(body)
            answer = self._read_answer(reply, response_schema)
            span.set_attribute("output.value", json.dumps(answer, ensure_ascii=False))
            usage = _usage(reply)
            for key, name in (("prompt_tokens", "llm.token_count.prompt"), ("completion_tokens", "llm.token_count.completion")):
                if isinstance(usage.get(key), int):
                    span.set_attribute(name, usage[key])
            return answer

    def _post_with_retries(self, body: dict) -> httpx.Response:
        headers = {"Authorization": f"Bearer {self.api_key}", "Content-Type": "application/json"}
        for attempt in range(RETRIES + 1):
            try:
                reply = httpx.post(f"{self.base_url}/chat/completions", json=body, headers=headers,
                                   timeout=self.timeout_seconds)
            except httpx.TimeoutException as exc:  # too slow: waiting again would only take longer
                raise ModelTimeoutError("The model did not answer in time.") from exc
            except httpx.HTTPError as exc:  # network trouble: worth another try
                logger.warning("model call failed (%s), attempt %d", type(exc).__name__, attempt + 1)
                failure = f"network error: {type(exc).__name__}"
            else:
                status = reply.status_code
                if status == 401:  # the key is wrong: retrying cannot help
                    raise ModelKeyRejectedError("The model provider rejected the API key.")
                if status == 429:
                    raise ModelRateLimitedError("The model provider is rate limiting us.",
                                                retry_after=_retry_after(reply))
                if status >= 500:
                    logger.warning("model call got HTTP %d, attempt %d", status, attempt + 1)
                    failure = f"HTTP {status}"
                elif status >= 400:  # our request is wrong: sending it again will not fix it
                    raise ModelExecutionError(f"The model provider refused the request (HTTP {status}).")
                else:
                    return reply
            if attempt < RETRIES:
                time.sleep(RETRY_WAIT_SECONDS * (attempt + 1))
        raise ModelExecutionError(f"The model call failed after {RETRIES + 1} tries ({failure}).")

    @staticmethod
    def _read_answer(reply: httpx.Response, response_schema: dict) -> dict:
        try:
            content = reply.json()["choices"][0]["message"]["content"]
            answer = json.loads(content)
        except (ValueError, KeyError, IndexError, TypeError) as exc:
            raise InvalidModelOutputError("The model's answer was not valid JSON.") from exc
        if not isinstance(answer, dict):
            raise InvalidModelOutputError("The model's answer was not a JSON object.")
        problems = schema_problems(answer, response_schema)
        if problems:
            # The problems go to the log (they hold no key); the user only sees the standard message.
            logger.warning("model answer did not match the schema: %s", "; ".join(problems[:5]))
            raise InvalidModelOutputError("The model's answer did not match the requested schema.")
        return answer


def _usage(reply: httpx.Response) -> dict:
    try:
        usage = reply.json().get("usage")
        return usage if isinstance(usage, dict) else {}
    except ValueError:
        return {}


def _retry_after(reply: httpx.Response) -> float | None:
    try:
        return float(reply.headers.get("Retry-After", ""))
    except ValueError:
        return None
