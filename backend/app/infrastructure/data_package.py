from __future__ import annotations

import csv
import hashlib
import io
import json
from pathlib import Path
import threading

from .config import Settings
from .errors import DataAccessError

RAW_COLUMNS = ["source_id", "source_type", "source_name", "published_at", "content"]
EMPTY_CATALOG: dict[str, list] = {
    "CITIES": [],
    "MAJORS": [],
    "INTERESTS": [],
    "SKILLS": [],
    "EDUCATION_OPTIONS": [],
    "LEVEL_OPTIONS": [],
}
_CATALOG_LOCK = threading.Lock()
_CATALOG_CACHE: dict[Path, tuple[tuple[int, int], dict[str, list]]] = {}


def _empty_catalog() -> dict[str, list]:
    return {key: list(val) for key, val in EMPTY_CATALOG.items()}


def _clear_profile_catalog_cache() -> None:
    with _CATALOG_LOCK:
        _CATALOG_CACHE.clear()


_STRING_LIST_KEYS = ("CITIES", "MAJORS", "INTERESTS", "SKILLS")
_PAIR_LIST_KEYS = ("EDUCATION_OPTIONS", "LEVEL_OPTIONS")


def _validate_catalog(data: object) -> dict[str, list]:
    if not isinstance(data, dict):
        raise DataAccessError("Profile catalog file must be a JSON object.")
    parsed: dict[str, list] = {}
    for key in _STRING_LIST_KEYS:
        raw = data.get(key, [])
        if not isinstance(raw, list) or any(not isinstance(item, str) for item in raw):
            raise DataAccessError(f"Profile catalog field '{key}' must be a list of strings.")
        parsed[key] = list(raw)
    for key in _PAIR_LIST_KEYS:
        raw = data.get(key, [])
        if not isinstance(raw, list) or any(
            not isinstance(item, list)
            or len(item) != 2
            or not all(isinstance(part, str) for part in item)
            for item in raw
        ):
            raise DataAccessError(
                f"Profile catalog field '{key}' must be a list of [value, label] string pairs."
            )
        parsed[key] = [list(item) for item in raw]
    return parsed


def load_profile_catalog(data_dir: Path) -> dict[str, list]:
    """Load optional profile-options.json once per configured data directory."""
    resolved_dir = data_dir.resolve()
    path = resolved_dir / "profile-options.json"
    if not path.is_file():
        with _CATALOG_LOCK:
            _CATALOG_CACHE.pop(resolved_dir, None)
        return _empty_catalog()
    try:
        stat = path.stat()
    except OSError as exc:
        raise DataAccessError("Profile catalog file could not be read.") from exc
    stamp = (stat.st_mtime_ns, stat.st_size)
    with _CATALOG_LOCK:
        cached = _CATALOG_CACHE.get(resolved_dir)
        if cached is not None and cached[0] == stamp:
            return cached[1]
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeError, ValueError) as exc:
        raise DataAccessError("Profile catalog file is unreadable or malformed.") from exc
    parsed = _validate_catalog(data)
    with _CATALOG_LOCK:
        _CATALOG_CACHE[resolved_dir] = (stamp, parsed)
    return parsed


def canonical_csv_bytes(path: Path) -> bytes:
    """Read raw CSV bytes with CRLF normalized to LF for cross-platform determinism."""
    return path.read_bytes().replace(b"\r\n", b"\n")


def raw_csv_fingerprint(data: bytes) -> str:
    """Return the SHA-256 hex digest of canonical raw CSV bytes."""
    return hashlib.sha256(data).hexdigest()


class DatasetLoader:
    def __init__(self, settings: Settings) -> None:
        self.data_dir = settings.data_dir

    def load_raw_with_fingerprint(self) -> tuple[str, list[dict[str, str]]]:
        """Read raw announcements once, returning canonical SHA-256 and parsed rows."""
        path = self.data_dir / "raw" / "raw_opportunities.csv"
        try:
            data = canonical_csv_bytes(path)
            stream = io.StringIO(data.decode("utf-8-sig"), newline="")
            reader = csv.DictReader(stream, strict=True)
            if reader.fieldnames != RAW_COLUMNS:
                raise DataAccessError(
                    "Raw CSV columns do not match data/README.md."
                )
            records = list(reader)
        except (OSError, UnicodeError, csv.Error) as exc:
            raise DataAccessError(
                "Raw announcements could not be read; check data/README.md."
            ) from exc
        if not records or any(
            set(row) != set(RAW_COLUMNS)
            or any(
                not isinstance(value, str) or not value.strip()
                for value in row.values()
            )
            for row in records
        ):
            raise DataAccessError("Raw CSV contains empty or malformed records.")
        if len({row["source_id"] for row in records}) != len(records):
            raise DataAccessError("Raw CSV contains duplicate source IDs.")
        return raw_csv_fingerprint(data), records

    def load_raw_opportunities(self) -> list[dict[str, str]]:
        """Return announcements as text, without solving the preparation exercise."""
        return self.load_raw_with_fingerprint()[1]
