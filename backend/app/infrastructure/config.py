from __future__ import annotations

from pathlib import Path
from typing import Literal

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

PROJECT_ROOT = Path(__file__).resolve().parents[3]
BACKEND_ROOT = PROJECT_ROOT / "backend"


class Settings(BaseSettings):
    """Settings read from backend/.env or the environment.

    "Today" is not a setting: it is fixed in app/clock.py.
    """

    model_config = SettingsConfigDict(
        env_prefix="FURSAH_",
        env_file=BACKEND_ROOT / ".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    openrouter_api_key: str = Field(default="", validation_alias="OPENROUTER_API_KEY", repr=False)
    model: str = ""
    model_timeout_seconds: int = Field(default=20, gt=0)
    workflow_timeout_seconds: int = Field(default=90, gt=0)

    data_dir: Path = PROJECT_ROOT / "data"
    allowed_origins: str = "http://localhost:5173,http://127.0.0.1:5173"
    trace_jsonl_path: str = ""

    phoenix_enabled: bool = False
    phoenix_endpoint: str = "http://localhost:6006/v1/traces"
    phoenix_project: str = "fursah"
    phoenix_instrument: Literal["auto", "langchain", "pydantic_ai", "openai", "none"] = "none"

    @field_validator("data_dir")
    @classmethod
    def resolve_data_dir(cls, value: Path) -> Path:
        return value if value.is_absolute() else PROJECT_ROOT / value

    @property
    def allowed_origin_list(self) -> list[str]:
        items = (item.strip().rstrip("/") for item in self.allowed_origins.split(","))
        return [item for item in items if item]


def get_settings() -> Settings:
    return Settings()
