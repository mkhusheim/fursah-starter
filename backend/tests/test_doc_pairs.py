import re
from pathlib import Path

import pytest

STARTER = Path(__file__).resolve().parents[2]
FENCE = re.compile(r"^\s*(`{3,}|~{3,})")
SOURCE_COMMIT = re.compile(r"<!--\s*source-commit:\s*\S+\s*-->")


def _twin_paths():
    return sorted(
        p
        for p in STARTER.rglob("*.ar.md")
        if "node_modules" not in p.parts
    )


def _english_twin(path):
    return path.with_name(path.name[: -len(".ar.md")] + ".md")


def _parse(text):
    headings = []
    blocks = []
    current = None
    marker = None
    for line in text.splitlines():
        m = FENCE.match(line)
        if current is None:
            if m:
                marker = m.group(1)[0]
                current = []
            elif re.match(r"^#{1,6}\s", line):
                headings.append(line)
        elif m and m.group(1)[0] == marker and line.strip() == m.group(1):
            blocks.append("\n".join(current))
            current = None
        else:
            current.append(line)
    return headings, blocks


PAIRS = _twin_paths()


def test_pairs_found():
    assert len(PAIRS) >= 13


@pytest.mark.parametrize("ar_path", PAIRS, ids=lambda p: str(p.relative_to(STARTER)))
def test_arabic_twin_matches_english(ar_path):
    en_path = _english_twin(ar_path)
    assert en_path.exists(), f"{ar_path.name} has no English twin {en_path.name}"
    ar_text = ar_path.read_text(encoding="utf-8")
    en_text = en_path.read_text(encoding="utf-8")
    assert SOURCE_COMMIT.search(ar_text), "missing <!-- source-commit: ... --> comment"
    ar_headings, ar_blocks = _parse(ar_text)
    en_headings, en_blocks = _parse(en_text)
    assert len(ar_headings) == len(en_headings), (
        f"heading count differs: Arabic {len(ar_headings)}, English {len(en_headings)}"
    )
    assert len(ar_blocks) == len(en_blocks), (
        f"fenced block count differs: Arabic {len(ar_blocks)}, English {len(en_blocks)}"
    )
    for i, (a, e) in enumerate(zip(ar_blocks, en_blocks), start=1):
        assert a == e, f"fenced block {i} differs from the English file"
