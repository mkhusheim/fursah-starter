"""How the prepared store is written to disk and read back.

prepare.py writes it, repository.py reads it. They share this file so the two can never disagree
about the format. The format is plain JSON, so you can open the files and read them.

data/prepared/opportunities.json   every opportunity: settled facts, conflicts, and each announcement
data/prepared/skipped.json         source_id -> why it is in no opportunity

JSON has no date type, so a date is saved as {"$date": "2026-10-18"} and a datetime as
{"$datetime": "..."}, and turned back into the real type when loaded.
"""
from __future__ import annotations

import json
from datetime import date, datetime
from pathlib import Path
from typing import Any

from ..models import Announcement, Fact, Opportunity

OPPORTUNITIES_FILE = "opportunities.json"
SKIPPED_FILE = "skipped.json"


def _encode(value: Any) -> Any:
    if isinstance(value, datetime):  # check datetime first: a datetime is also a date
        return {"$datetime": value.isoformat()}
    if isinstance(value, date):
        return {"$date": value.isoformat()}
    if isinstance(value, list):
        return [_encode(v) for v in value]
    return value


def _decode(value: Any) -> Any:
    if isinstance(value, dict):
        if "$datetime" in value:
            return datetime.fromisoformat(value["$datetime"])
        if "$date" in value:
            return date.fromisoformat(value["$date"])
    if isinstance(value, list):
        return [_decode(v) for v in value]
    return value


def _facts_to_json(facts: dict[str, Fact]) -> dict:
    return {name: {"value": _encode(f.value), "quote": f.quote} for name, f in sorted(facts.items())}


def _facts_from_json(raw: dict) -> dict[str, Fact]:
    return {name: Fact(_decode(f["value"]), f["quote"]) for name, f in raw.items()}


def _announcement_to_json(a: Announcement) -> dict:
    return {"source_id": a.source_id, "published_at": a.published_at.isoformat(), "content": a.content,
            "facts": _facts_to_json(a.facts), "warnings": a.warnings}


def _announcement_from_json(raw: dict) -> Announcement:
    return Announcement(raw["source_id"], datetime.fromisoformat(raw["published_at"]), raw["content"],
                        _facts_from_json(raw["facts"]), list(raw["warnings"]))


def _opportunity_to_json(o: Opportunity) -> dict:
    return {
        "opportunity_id": o.opportunity_id,
        "source_ids": o.source_ids,
        "announcements": [_announcement_to_json(a) for a in o.announcements],
        "facts": _facts_to_json(o.facts),
        "conflicts": sorted(o.conflicts),
        "conflict_values": {k: _encode(v) for k, v in sorted(o.conflict_values.items())},
        "warnings": o.warnings,
    }


def _opportunity_from_json(raw: dict) -> Opportunity:
    return Opportunity(
        opportunity_id=raw["opportunity_id"],
        source_ids=list(raw["source_ids"]),
        announcements=[_announcement_from_json(a) for a in raw["announcements"]],
        facts=_facts_from_json(raw["facts"]),
        conflicts=set(raw["conflicts"]),
        conflict_values={k: _decode(v) for k, v in raw["conflict_values"].items()},
        warnings=list(raw["warnings"]),
    )


def _write(path: Path, data: Any) -> None:
    # Sorted keys, fixed indent and a final newline: the same input gives byte-identical files.
    path.write_text(json.dumps(data, ensure_ascii=False, indent=1, sort_keys=True) + "\n", encoding="utf-8")


def save_store(out_dir: Path, opportunities: list[Opportunity], skipped: dict[str, str]) -> None:
    out_dir.mkdir(parents=True, exist_ok=True)
    _write(out_dir / OPPORTUNITIES_FILE,
           [_opportunity_to_json(o) for o in sorted(opportunities, key=lambda o: o.opportunity_id)])
    _write(out_dir / SKIPPED_FILE, dict(sorted(skipped.items())))


def load_store(prepared_dir: Path) -> tuple[list[Opportunity], dict[str, str]]:
    """Raises if a file is missing or broken; the repository turns that into is_ready() == False."""
    opportunities = [_opportunity_from_json(o)
                     for o in json.loads((prepared_dir / OPPORTUNITIES_FILE).read_text(encoding="utf-8"))]
    skipped = json.loads((prepared_dir / SKIPPED_FILE).read_text(encoding="utf-8"))
    return opportunities, skipped
