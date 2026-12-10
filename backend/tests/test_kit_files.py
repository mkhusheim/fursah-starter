"""The supplied files stay consistent: settings example, Docker files, requirements."""
from __future__ import annotations

from app.infrastructure.config import BACKEND_ROOT, PROJECT_ROOT, Settings

REQUIRED_IGNORES = ("venv/", ".venv/", "tests/", "__pycache__/", "evals/results/", ".env", "node_modules/")


def _example_keys() -> dict[str, str]:
    lines = (BACKEND_ROOT / ".env.example").read_text(encoding="utf-8").splitlines()
    return {l.split("=", 1)[0]: l.split("=", 1)[1] for l in lines if "=" in l and not l.startswith("#")}


def test_env_example_matches_settings_defaults():
    from_example = Settings(_env_file=BACKEND_ROOT / ".env.example")
    defaults = Settings(_env_file=None)
    differing = {n: (getattr(from_example, n), getattr(defaults, n)) for n in Settings.model_fields
                 if getattr(from_example, n) != getattr(defaults, n)}
    assert not differing, differing


def test_env_example_has_no_key_no_model_and_no_date_setting():
    keys = _example_keys()
    assert keys["OPENROUTER_API_KEY"] == "" and keys["FURSAH_MODEL"] == ""
    assert not any("EVALUATION_TIME" in k or "BUDGET" in k for k in keys)


def test_dockerfile_serves_the_app_on_render_port():
    text = (PROJECT_ROOT / "Dockerfile").read_text(encoding="utf-8")
    assert "COPY backend/ ./" in text and "COPY data " in text
    assert "--host 0.0.0.0 --port ${PORT}" in text


def test_dockerignore_excludes_local_and_secret_files():
    lines = (PROJECT_ROOT / ".dockerignore").read_text(encoding="utf-8").splitlines()
    for needed in REQUIRED_IGNORES:
        assert any(needed in line for line in lines), needed


def test_dev_requirements_cover_tests_and_eval():
    dev = (BACKEND_ROOT / "requirements-dev.txt").read_text(encoding="utf-8")
    assert "-r requirements.txt" in dev and "pytest" in dev and "opentelemetry-sdk" in dev
