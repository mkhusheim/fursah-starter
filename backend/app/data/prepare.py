"""Block: build your opportunity store from the raw file.

Spec
----
prepare(raw_csv, out_dir) -> None
Run it with:  python -m app.data.prepare      (from backend/)

Input:  data/raw/raw_opportunities.csv (1,000 announcements).
        infrastructure.data_package.DatasetLoader already reads and checks it.
Output: files in `out_dir` (default: data/prepared/) that your
        OpportunityRepository loads. The format is yours (JSON, JSONL, SQLite).

Rules:
- Every source_id in the raw file ends up in your store, in an opportunity or
  in a list of announcements you set aside with the reason (not an
  opportunity, unreadable). Nothing disappears silently.
- Keep each announcement's original text unchanged.
- Running it twice gives the same output.

Check: checks/test_prepare.py runs prepare into a temporary folder and loads
it with your OpportunityRepository.
"""
from __future__ import annotations

import csv
from pathlib import Path

from ..infrastructure.config import get_settings
from ..models import RawAnnouncement
from .extraction import extract_announcement
from .grouping import group_announcements
from .store import save_store


def prepare(raw_csv: Path, out_dir: Path) -> None:
    # utf-8-sig: the file starts with a byte-order mark. newline="": quoted cells can hold newlines.
    with open(raw_csv, encoding="utf-8-sig", newline="") as stream:
        rows = [RawAnnouncement(r["source_id"], r["source_type"], r["source_name"], r["published_at"], r["content"])
                for r in csv.DictReader(stream)]

    announcements, skipped = [], {}
    for row in rows:
        announcement = extract_announcement(row)
        # The details page needs a title. Without one this is not an opportunity we can show, so we
        # keep the announcement in the skipped list, with the reason, instead of dropping it.
        if announcement.value("title") is None:
            skipped[row.source_id] = "No title could be read from the announcement."
        else:
            announcements.append(announcement)

    save_store(out_dir, group_announcements(announcements), skipped)


if __name__ == "__main__":
    data_dir = get_settings().data_dir
    prepare(data_dir / "raw" / "raw_opportunities.csv", data_dir / "prepared")
