"""What the server hands to your code with every request (`deps`)."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from functools import lru_cache
import logging
from typing import Any

from ..clock import CLASSROOM_NOW
from ..repository import OpportunityRepository
from .config import Settings, get_settings
from .tracing import Tracer


logger = logging.getLogger(__name__)


@dataclass
class AppDependencies:
    """Shared objects for one server.

    settings:   values from backend/.env (the API key, timeouts, Phoenix).
    repository: your OpportunityRepository, created once at start-up.
    tracer:     writes one JSON line per step to the server log.
    now:        "today" for every rule: 18 October 2026, 12:00 Riyadh (app/clock.py).
    extras:     a place for your own shared objects (a model client, an agent, a cache).
    """

    settings: Settings
    repository: OpportunityRepository
    tracer: Tracer
    now: datetime = CLASSROOM_NOW
    extras: dict[str, Any] = field(default_factory=dict)

    def readiness(self) -> tuple[dict[str, bool], dict[str, str]]:
        from ..workflow import application_is_ready
        from .data_package import load_profile_catalog
        from .errors import DataAccessError

        checks: dict[str, bool] = {}
        details: dict[str, str] = {}
        try:
            storage_ok = bool(self.repository.is_ready())
            load_profile_catalog(self.settings.data_dir)
        except NotImplementedError:
            storage_ok = False
            details["storage"] = "not available yet"
        except DataAccessError:
            storage_ok = False
            details["storage"] = "unavailable"
        except Exception:
            logger.exception("repository.is_ready() raised")
            storage_ok = False
            details["storage"] = "unavailable"
        checks["storage"] = storage_ok
        if not storage_ok:
            details.setdefault("storage", "unavailable")
        try:
            checks["application"] = bool(application_is_ready(self))
        except NotImplementedError:
            checks["application"] = False
            details["application"] = "not available yet"
        except Exception:
            logger.exception("application_is_ready() raised")
            checks["application"] = False
        if not checks["application"]:
            details.setdefault("application", "unavailable")
        return checks, details


@lru_cache(maxsize=1)
def get_app_dependencies() -> AppDependencies:
    settings = get_settings()
    return AppDependencies(
        settings=settings,
        repository=OpportunityRepository(settings.data_dir),
        tracer=Tracer(settings.trace_jsonl_path),
    )
