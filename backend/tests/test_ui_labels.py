"""The app's error messages speak to users: Arabic, plain, no developer or billing detail."""
from __future__ import annotations

import re
from pathlib import Path

from app.infrastructure.errors import ErrorCode, FursahError

STARTER = Path(__file__).resolve().parents[2]
LABELS_TS = STARTER / "frontend" / "src" / "labels.ts"
DEVELOPER_WORDS = re.compile(
    r"OPENROUTER|\.env|backend/|VITE_|request_id|/api/|POST|GET|Render|API|"
    r"رصيد|مجاني|المتعلم|سجلات|credit|free model|key|setting|log",
    re.I,
)


def ui_error_labels() -> dict[str, str]:
    text = LABELS_TS.read_text(encoding="utf-8")
    block = re.search(r"export const ERROR_MESSAGES[^=]*=\s*\{(.*?)\n\};", text, re.S)
    assert block, "ERROR_MESSAGES not found in labels.ts"
    return dict(re.findall(r"(FURSAH_[A-Z_]+)\s*:\s*'((?:[^'\\]|\\.)+)'", block.group(1)))


def test_every_backend_error_code_has_an_arabic_label():
    labels = ui_error_labels()
    codes = {v for k, v in vars(ErrorCode).items() if not k.startswith("_") and isinstance(v, str)}
    missing = sorted(codes - labels.keys())
    assert not missing, f"add an Arabic label in frontend/src/labels.ts ERROR_MESSAGES for: {missing}"
    for code in codes:
        assert re.search(r"[؀-ۿ]", labels[code]), f"{code} has no Arabic text"


def test_ui_error_labels_have_no_developer_or_billing_hints():
    bad = {code: text for code, text in ui_error_labels().items() if DEVELOPER_WORDS.search(text)}
    assert not bad, f"user-facing messages must not mention settings, files, routes or billing: {bad}"


def test_backend_public_messages_have_no_developer_or_billing_hints():
    def subclasses(cls):
        for sub in cls.__subclasses__():
            yield sub
            yield from subclasses(sub)

    bad = {c.__name__: c.public_message for c in [FursahError, *subclasses(FursahError)]
           if DEVELOPER_WORDS.search(c.public_message)}
    assert not bad, bad
