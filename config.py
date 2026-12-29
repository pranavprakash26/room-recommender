"""Typed application settings loaded from the environment.

Configuration used to be scattered as literals in ``app.py`` (file paths,
photo limits, room/budget bounds) and two loose variables in
``.env.example``. Centralizing it here means:

* every setting has a type, a default, and validation in one place;
* a bad value fails fast at startup with the variable name, instead of
  surfacing later as a confusing UI or ranking bug;
* tests can pass an explicit mapping instead of mutating ``os.environ``.

Values come from the real environment first. If a ``.env`` file exists
next to this module it fills in variables the environment does not set,
so local development works without exporting anything, while deployed
environments (which inject real variables) always win. Secrets are never
included in error messages or in the settings ``repr``.
"""

from __future__ import annotations

import math
import os
from dataclasses import dataclass, field
from pathlib import Path
from typing import Mapping

BASE_DIR = Path(__file__).parent

# Providers that need no API key. Any other provider name is accepted so a
# future vision integration does not need a config change, but it must be
# fully configured (key + model) or startup fails.
LOCAL_PROVIDERS = frozenset({"local", "local-demo"})


@dataclass(frozen=True)
class Settings:
    """Validated, immutable application settings."""

    vision_provider: str = "local"
    vision_api_key: str | None = field(default=None, repr=False)
    vision_model: str | None = None
    catalog_path: Path = BASE_DIR / "data" / "catalog.csv"
    feedback_path: Path = BASE_DIR / "data" / "feedback.csv"
    min_photos: int = 2
    max_photos: int = 4
    min_room_ft: float = 6.0
    max_room_ft: float = 40.0
    min_budget: float = 100.0
    max_budget: float = 20_000.0
    # Walking clearance reserved by the fit rules; keep in sync with
    # fit_rules.DEFAULT_CLEARANCE_FT (a test pins the two together).
    fit_clearance_ft: float = 0.5

    def __post_init__(self) -> None:
        if not self.vision_provider:
            raise ValueError("VISION_PROVIDER must not be empty")
        if self.vision_provider not in LOCAL_PROVIDERS:
            if not self.vision_api_key:
                raise ValueError(
                    "VISION_API_KEY is required when VISION_PROVIDER "
                    f"is {self.vision_provider!r}"
                )
            if not self.vision_model:
                raise ValueError(
                    "VISION_MODEL is required when VISION_PROVIDER "
                    f"is {self.vision_provider!r}"
                )
        if self.min_photos < 1:
            raise ValueError("MIN_PHOTOS must be at least 1")
        if self.max_photos < self.min_photos:
            raise ValueError("MAX_PHOTOS must be >= MIN_PHOTOS")
        if self.min_room_ft <= 0:
            raise ValueError("MIN_ROOM_FT must be positive")
        if self.max_room_ft < self.min_room_ft:
            raise ValueError("MAX_ROOM_FT must be >= MIN_ROOM_FT")
        if self.min_budget <= 0:
            raise ValueError("MIN_BUDGET must be positive")
        if self.max_budget < self.min_budget:
            raise ValueError("MAX_BUDGET must be >= MIN_BUDGET")
        if not math.isfinite(self.fit_clearance_ft) or self.fit_clearance_ft < 0:
            raise ValueError("FIT_CLEARANCE_FT must be a finite number >= 0")
        if self.fit_clearance_ft >= self.min_room_ft:
            # Otherwise even the smallest allowed room would have no
            # usable space left and nothing could ever be recommended.
            raise ValueError("FIT_CLEARANCE_FT must be less than MIN_ROOM_FT")

    @property
    def uses_vision_api(self) -> bool:
        return self.vision_provider not in LOCAL_PROVIDERS


def parse_dotenv(text: str) -> dict[str, str]:
    """Parse ``KEY=value`` lines from ``.env`` file contents.

    Blank lines and ``#`` comments are ignored, an optional ``export``
    prefix is accepted, and matching single/double quotes around the
    value are stripped. Anything else raises ``ValueError`` naming the
    line number (never the line contents, which may hold a secret).
    """
    values: dict[str, str] = {}
    for line_number, raw_line in enumerate(text.splitlines(), start=1):
        line = raw_line.strip()
        if not line or line.startswith("#"):
            continue
        if line.startswith("export "):
            line = line[len("export ") :].lstrip()
        key, separator, value = line.partition("=")
        key = key.strip()
        if not separator or not key or not key.replace("_", "").isalnum():
            raise ValueError(f"Invalid .env line {line_number}: expected KEY=value")
        value = value.strip()
        if len(value) >= 2 and value[0] == value[-1] and value[0] in {"'", '"'}:
            value = value[1:-1]
        values[key] = value
    return values


def _parse_int(env: Mapping[str, str], name: str, default: int) -> int:
    raw = env.get(name)
    if raw is None or raw.strip() == "":
        return default
    try:
        return int(raw)
    except ValueError:
        raise ValueError(f"{name} must be an integer, got {raw!r}") from None


def _parse_float(env: Mapping[str, str], name: str, default: float) -> float:
    raw = env.get(name)
    if raw is None or raw.strip() == "":
        return default
    try:
        return float(raw)
    except ValueError:
        raise ValueError(f"{name} must be a number, got {raw!r}") from None


def _parse_path(env: Mapping[str, str], name: str, default: Path) -> Path:
    raw = env.get(name)
    if raw is None or raw.strip() == "":
        return default
    path = Path(raw.strip()).expanduser()
    # Relative paths are resolved against the project root, not the
    # process working directory, so the app behaves the same wherever
    # it is launched from.
    return path if path.is_absolute() else BASE_DIR / path


def _optional(env: Mapping[str, str], name: str) -> str | None:
    raw = env.get(name)
    if raw is None or raw.strip() == "":
        return None
    return raw.strip()


def load_settings(
    env: Mapping[str, str] | None = None,
    *,
    env_file: str | Path | None = None,
) -> Settings:
    """Build :class:`Settings` from ``env`` (default: ``os.environ``).

    ``env_file`` defaults to ``.env`` next to this module when ``env`` is
    not supplied; pass an explicit path in tests, or ``env`` alone to
    skip file loading entirely. Environment values override file values.
    """
    if env is None:
        merged: dict[str, str] = {}
        dotenv_path = Path(env_file) if env_file is not None else BASE_DIR / ".env"
        if dotenv_path.is_file():
            merged.update(parse_dotenv(dotenv_path.read_text(encoding="utf-8")))
        merged.update(os.environ)
        env = merged
    elif env_file is not None:
        merged = parse_dotenv(Path(env_file).read_text(encoding="utf-8"))
        merged.update(env)
        env = merged

    defaults = Settings()
    return Settings(
        vision_provider=(
            _optional(env, "VISION_PROVIDER") or defaults.vision_provider
        ).lower(),
        vision_api_key=_optional(env, "VISION_API_KEY"),
        vision_model=_optional(env, "VISION_MODEL"),
        catalog_path=_parse_path(env, "CATALOG_PATH", defaults.catalog_path),
        feedback_path=_parse_path(env, "FEEDBACK_PATH", defaults.feedback_path),
        min_photos=_parse_int(env, "MIN_PHOTOS", defaults.min_photos),
        max_photos=_parse_int(env, "MAX_PHOTOS", defaults.max_photos),
        min_room_ft=_parse_float(env, "MIN_ROOM_FT", defaults.min_room_ft),
        max_room_ft=_parse_float(env, "MAX_ROOM_FT", defaults.max_room_ft),
        min_budget=_parse_float(env, "MIN_BUDGET", defaults.min_budget),
        max_budget=_parse_float(env, "MAX_BUDGET", defaults.max_budget),
        fit_clearance_ft=_parse_float(
            env, "FIT_CLEARANCE_FT", defaults.fit_clearance_ft
        ),
    )
