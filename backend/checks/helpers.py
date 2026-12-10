"""Helpers the checks share: data loading, record builders and a fake model.

Nothing here reads the clock, calls the network or needs a key.
"""
from __future__ import annotations

import atexit
import csv
import json
import re
import shutil
import tempfile
import unicodedata
from datetime import date, datetime
from functools import lru_cache
from pathlib import Path

from app.clock import CLASSROOM_NOW
from app.models import Announcement, Fact, Opportunity, RawAnnouncement

BACKEND = Path(__file__).resolve().parents[1]
PROJECT = BACKEND.parent
DATA = PROJECT / "data"
RAW_CSV = DATA / "raw" / "raw_opportunities.csv"
SAMPLES = DATA / "samples"
NOW = CLASSROOM_NOW


def norm(text) -> str:
    """Compare Arabic text loosely: no diacritics, one form of alef, ya and ta marbuta, one space."""
    text = unicodedata.normalize("NFKC", str(text or "")).casefold()
    text = re.sub("[ً-ٰٟـ]", "", text)
    text = text.translate(str.maketrans("أإآٱىة", "اااايه"))
    return " ".join(text.split())


@lru_cache(maxsize=1)
def raw_rows() -> dict[str, dict[str, str]]:
    with open(RAW_CSV, encoding="utf-8-sig", newline="") as stream:
        return {row["source_id"]: row for row in csv.DictReader(stream)}


def raw_announcement(source_id: str) -> RawAnnouncement:
    row = raw_rows()[source_id]
    return RawAnnouncement(row["source_id"], row["source_type"], row["source_name"], row["published_at"], row["content"])


def load_jsonl(name: str) -> list[dict]:
    with open(SAMPLES / name, encoding="utf-8") as stream:
        return [json.loads(line) for line in stream if line.strip()]


def python_value(key: str, value):
    """JSON text -> the Python type models.py uses for that fact."""
    if value is None:
        return None
    if key == "deadline_instant":
        return datetime.fromisoformat(value)
    if key.endswith("_date"):
        return date.fromisoformat(value)
    return value


def labelled_facts(raw: dict[str, dict]) -> dict[str, Fact]:
    return {key: Fact(python_value(key, f["value"]), f["quote"]) for key, f in raw.items()}


def make_announcement(source_id: str, published: str = "2026-10-01T10:00:00+03:00", warnings=(), **facts) -> Announcement:
    """An announcement whose text is made of its quotes, so every quote can be found in it."""
    stated = {k: Fact(v, f"{k}: {v}") for k, v in facts.items() if v is not None}
    content = " . ".join(f.quote for f in stated.values()) or "text"
    return Announcement(source_id, datetime.fromisoformat(published), content, stated, list(warnings))


def make_opportunity(opportunity_id: str = "opp-1", *, announcements=None, conflicts=(), conflict_values=None,
                     published: str = "2026-10-01T10:00:00+03:00", warnings=(), **facts) -> Opportunity:
    """An Opportunity with the settled `facts` given as keyword arguments (None leaves a fact out).

    Without `announcements`, one announcement states the same facts.
    """
    announcements = announcements or [make_announcement(f"SRC-{opportunity_id}", published, **facts)]
    settled = {k: Fact(v, f"{k}: {v}") for k, v in facts.items() if v is not None}
    return Opportunity(opportunity_id, [a.source_id for a in announcements], announcements, settled,
                       set(conflicts), dict(conflict_values or {}), list(warnings))


_PREPARED: dict = {}


def prepared_data_dir() -> Path:
    """A temporary data/ folder whose `prepared/` was built by YOUR prepare(). Built once per run."""
    state = _PREPARED
    if "error" in state:
        raise state["error"]
    if "dir" not in state:
        from app.data.prepare import prepare

        root = Path(tempfile.mkdtemp(prefix="fursah-checks-"))
        atexit.register(shutil.rmtree, root, True)
        data = root / "data"
        (data / "raw").mkdir(parents=True)
        shutil.copy(RAW_CSV, data / "raw" / "raw_opportunities.csv")
        shutil.copy(DATA / "profile-options.json", data / "profile-options.json")
        try:
            prepare(data / "raw" / "raw_opportunities.csv", data / "prepared")
        except NotImplementedError as exc:
            state["error"] = NotImplementedError(*exc.args)
            raise
        except Exception as exc:
            state["error"] = AssertionError(f"prepare() raised {type(exc).__name__}: {exc}")
            raise state["error"] from exc
        state["dir"] = data
    return state["dir"]


class FakeRepository:
    """What tools need from a repository: all() and get()."""

    def __init__(self, opportunities):
        self._by_id = {o.opportunity_id: o for o in opportunities}

    def all(self):
        return list(self._by_id.values())

    def get(self, opportunity_id):
        return self._by_id.get(opportunity_id)

    def is_ready(self):
        return True

    def skipped(self):
        return {}


_SLOTS = [
    ("excluded", {"excluded", "exclude", "excludes", "avoid", "not", "without"}),
    ("budget", {"budget", "fee", "fees", "price", "cost", "sar", "money"}),
    ("duration", {"duration", "days", "length"}),
    ("topic", {"topic", "subject", "keyword", "keywords", "query", "terms", "term", "text"}),
    ("types", {"type", "types", "kind", "kinds", "category", "categories"}),
    ("cities", {"city", "cities", "location", "locations", "place", "places"}),
    ("modes", {"mode", "modes", "delivery", "attendance"}),
    ("date_from", {"from", "start", "after", "begin", "since", "earliest"}),
    ("date_to", {"to", "until", "end", "before", "latest", "by"}),
]
SLOT_WORDS = "topic, type, city, mode, budget, duration, from, to"


def slot_for(name: str) -> str | None:
    tokens = set(re.findall(r"[a-z]+", re.sub(r"(?<=[a-z])(?=[A-Z])", "_", name).lower()))
    for slot, words in _SLOTS:
        if tokens & words:
            return slot
    return None


def _resolve(sub, root):
    seen = 0
    while isinstance(sub, dict) and "$ref" in sub and seen < 20:
        node = root
        for part in str(sub["$ref"]).lstrip("#/").split("/"):
            node = node.get(part, {}) if isinstance(node, dict) else {}
        sub, seen = node, seen + 1
    return sub if isinstance(sub, dict) else {}


def schema_properties(schema: dict, root: dict | None = None) -> dict:
    """The properties of the schema's main object (also when wrapped in $ref, anyOf or an outer object)."""
    root = root or schema
    schema = _resolve(schema, root)
    if isinstance(schema.get("properties"), dict):
        return schema["properties"]
    for value in schema.values():
        for sub in value if isinstance(value, list) else [value]:
            if isinstance(sub, dict):
                found = schema_properties(sub, root)
                if found:
                    return found
    return {}


def minimal_value(sub, root: dict | None = None, depth: int = 0):
    """The smallest value that is valid for a JSON Schema: null when allowed, else an empty value of its type."""
    root = root if root is not None else sub
    sub = _resolve(sub, root)
    if depth > 8:
        return None
    if "const" in sub:
        return sub["const"]
    options = sub.get("anyOf") or sub.get("oneOf")
    if options:
        resolved = [_resolve(o, root) for o in options]
        if any(o.get("type") == "null" or (isinstance(o.get("type"), list) and "null" in o["type"])
               or ("const" in o and o["const"] is None) or None in (o.get("enum") or []) for o in resolved):
            return None
        return minimal_value(resolved[0], root, depth + 1)
    if sub.get("enum"):
        return None if None in sub["enum"] else sub["enum"][0]
    kinds = sub.get("type")
    kinds = kinds if isinstance(kinds, list) else [kinds or ("object" if "properties" in sub else "string")]
    if "null" in kinds:
        return None
    kind = kinds[0]
    if kind == "string":
        if sub.get("format") == "date":
            return "2026-10-18"
        if sub.get("format") == "date-time":
            return "2026-10-18T12:00:00+03:00"
        return "x" * int(sub.get("minLength", 0))
    if kind == "array":
        item = sub.get("items", {})
        return [minimal_value(item, root, depth + 1) for _ in range(int(sub.get("minItems", 0)))]
    if kind in ("integer", "number"):
        low = sub.get("minimum", sub.get("exclusiveMinimum"))
        value = 0 if low is None or low <= 0 else low
        if "exclusiveMinimum" in sub and value <= sub["exclusiveMinimum"]:
            value = sub["exclusiveMinimum"] + 1
        return value
    if kind == "boolean":
        return False
    if kind == "object":
        props = sub.get("properties", {})
        return {k: minimal_value(v, root, depth + 1) for k, v in props.items()}
    return None


class IntentModel:
    """A fake model that answers whatever schema it is given, from a canned `intent`.

    `complete(messages, response_schema)` takes its arguments by position or by
    keyword, like ModelClient.complete.

    It recognizes your schema's property names by these words: topic, type,
    city, mode, budget, duration, from, to (for example `topic`,
    `opportunity_types`, `cities`, `delivery_modes`, `max_budget_sar`,
    `max_duration_days`, `available_from`, `available_to`). A property it does
    not recognize, or that the intent does not give, gets null when the schema
    allows null, otherwise the smallest valid value of its type.

    A schema with no recognized property (for example a second call that ranks
    or explains results) gets a minimal valid object, so extra model calls keep
    working. A list value is given as its first item when the schema asks for
    one value.

    intent keys: topic, types, cities, modes, budget, duration, date_from, date_to.
    """

    def __init__(self, corrupt: str | None = None, **intent):
        self.intent = intent
        self.corrupt = corrupt
        self.calls: list[tuple[list, dict]] = []

    def complete(self, messages, response_schema):
        self.calls.append((messages, response_schema))
        props = schema_properties(response_schema)
        recognized = {slot_for(k) for k in props} - {None, "excluded"}
        if not recognized:
            return minimal_value(response_schema)
        if self.corrupt == "empty":
            return {}
        answer = self._answer(response_schema, props)
        cities_key = next((k for k in props if slot_for(k) == "cities"), None)
        if self.corrupt == "missing_key" and cities_key:
            answer.pop(cities_key, None)
        elif self.corrupt == "wrong_type" and cities_key:
            answer[cities_key] = "جدة"
        elif self.corrupt == "unknown_city" and cities_key:
            answer[cities_key] = ["مدينة غير موجودة في القائمة"]
        return answer

    def _answer(self, schema, props):
        out = {}
        for name, sub in props.items():
            slot = slot_for(name)
            if slot in self.intent and slot != "excluded":
                value = self.intent[slot]
                resolved = _resolve(sub, schema)
                kinds = resolved.get("type")
                kinds = kinds if isinstance(kinds, list) else [kinds]
                if "array" in kinds and not isinstance(value, list):
                    value = [value]
                elif "array" not in kinds and kinds != [None] and isinstance(value, list):
                    value = value[0] if value else minimal_value(sub, schema)
                out[name] = value
            else:
                out[name] = minimal_value(sub, schema)
        return out
