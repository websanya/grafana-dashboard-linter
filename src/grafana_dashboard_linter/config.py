"""Configuration loading and validation for grafana-dashboard-linter."""

from __future__ import annotations

import tomllib
from dataclasses import dataclass
from pathlib import Path
from typing import Any

__all__ = ["DEFAULT_ENABLE_GROUPS", "RULE_GROUPS", "SEVERITIES", "ConfigError", "LintConfig", "load_config"]


class ConfigError(ValueError):
    """Raised when the lint configuration file is invalid."""


SEVERITIES: tuple[str, ...] = ("error", "warning")
RULE_GROUPS: tuple[str, ...] = ("core", "theme", "mobile")
DEFAULT_ENABLE_GROUPS: tuple[str, ...] = ("core", "theme")
_DEFAULT_MAX_FILE_BYTES: int = 16 * 1024 * 1024

_CONFIG_KEYS: frozenset[str] = frozenset(
    {"select", "ignore", "enable_groups", "known_uids", "forbidden_tags", "fail_on", "max_file_bytes"}
)


@dataclass(frozen=True)
class LintConfig:
    """Resolved lint configuration."""

    select: tuple[str, ...] = ()
    ignore: tuple[str, ...] = ()
    enable_groups: tuple[str, ...] = DEFAULT_ENABLE_GROUPS
    known_uids: frozenset[str] = frozenset()
    forbidden_tags: frozenset[str] = frozenset()
    fail_on: str = "error"
    max_file_bytes: int = _DEFAULT_MAX_FILE_BYTES


def _as_string_tuple(value: Any, key: str) -> tuple[str, ...]:
    if not isinstance(value, list):
        raise ConfigError(f"{key!r} must be a list of strings")
    items: list[str] = []
    for item in value:
        if not isinstance(item, str) or not item.strip():
            raise ConfigError(f"{key!r} must be a list of non-empty strings")
        items.append(item.strip())
    return tuple(items)


def _load_config_data(data: dict[str, Any]) -> LintConfig:
    unknown = sorted(set(data) - _CONFIG_KEYS)
    if unknown:
        raise ConfigError(f"unknown config key(s): {', '.join(unknown)}")

    select = _as_string_tuple(data.get("select", []), "select")
    ignore = _as_string_tuple(data.get("ignore", []), "ignore")

    groups = _as_string_tuple(data.get("enable_groups", list(DEFAULT_ENABLE_GROUPS)), "enable_groups")
    for group in groups:
        if group not in RULE_GROUPS:
            raise ConfigError(f"unknown rule group '{group}' (expected one of: {', '.join(RULE_GROUPS)})")

    known_uids = frozenset(_as_string_tuple(data.get("known_uids", []), "known_uids"))
    forbidden_tags = frozenset(_as_string_tuple(data.get("forbidden_tags", []), "forbidden_tags"))

    fail_on = data.get("fail_on", "error")
    if not isinstance(fail_on, str) or fail_on not in SEVERITIES:
        raise ConfigError(f"'fail_on' must be one of: {', '.join(SEVERITIES)}")

    max_file_bytes = data.get("max_file_bytes", _DEFAULT_MAX_FILE_BYTES)
    if isinstance(max_file_bytes, bool) or not isinstance(max_file_bytes, int):
        raise ConfigError("'max_file_bytes' must be an integer")
    if max_file_bytes <= 0:
        raise ConfigError("'max_file_bytes' must be a positive integer")

    return LintConfig(
        select=select,
        ignore=ignore,
        enable_groups=tuple(groups) or DEFAULT_ENABLE_GROUPS,
        known_uids=known_uids,
        forbidden_tags=forbidden_tags,
        fail_on=fail_on,
        max_file_bytes=max_file_bytes,
    )


def load_config(path: Path) -> LintConfig:
    """Load a ``.toml`` lint configuration file, validating every field."""
    if not path.is_file():
        raise ConfigError(f"config file not found: {path}")
    try:
        with path.open("rb") as handle:
            data = tomllib.load(handle)
    except tomllib.TOMLDecodeError as exc:
        raise ConfigError(f"invalid TOML in {path}: {exc}") from exc
    except OSError as exc:
        raise ConfigError(f"cannot read config {path}: {exc}") from exc
    return _load_config_data(data)
