"""Rule registry, findings and the lint engine for Grafana dashboard JSON."""

from __future__ import annotations

import json
import math
import os
import re
import stat
from collections.abc import Iterator, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from grafana_dashboard_linter.config import SEVERITIES, ConfigError, LintConfig

__all__ = [
    "BUILTIN_DATASOURCES",
    "MOBILE_NARROW_TYPES",
    "NON_DATA_PANEL_TYPES",
    "QUERY_FIELDS",
    "RULES",
    "Finding",
    "LintReport",
    "RuleSpec",
    "lint_paths",
]

# --- registries -----------------------------------------------------------

BUILTIN_DATASOURCES: frozenset[str] = frozenset({"-- Grafana --", "-- Mixed --", "-- Dashboard --"})
NON_DATA_PANEL_TYPES: frozenset[str] = frozenset({"row", "text", "news", "dashlist", "alertlist", "canvas"})
QUERY_FIELDS: tuple[str, ...] = (
    "expr",
    "query",
    "rawSql",
    "item",
    "itemTag",
    "metric",
    "target",
    "expression",
    "scenarioId",
    "measurement",
)
MOBILE_NARROW_TYPES: frozenset[str] = frozenset(
    {"timeseries", "table", "barchart", "logs", "state-timeline", "status-history", "heatmap"}
)
ROW_PANEL_TYPE = "row"

# Match relative /d/<uid> or /d-solo/<uid> (not external URLs like https://docs.google.com/document/d/...)
DASHBOARD_LINK_RE = re.compile(r"(?<![A-Za-z0-9._:/-])/d(?:-solo)?/([A-Za-z0-9_$\-{}]+)")
HEX_COLOR_RE = re.compile(r"#(?:[0-9a-fA-F]{3}|[0-9a-fA-F]{4}|[0-9a-fA-F]{6}|[0-9a-fA-F]{8})\b")
STYLE_ATTR_RE = re.compile(r"""style\s*=\s*(?:"([^"]*)"|'([^']*)')""", re.IGNORECASE)
STYLE_BLOCK_RE = re.compile(r"<style[^>]*>(.*?)</style>", re.IGNORECASE | re.DOTALL)
SCRIPT_TAG_RE = re.compile(r"<script\b", re.IGNORECASE)
EVENT_HANDLER_RE = re.compile(r"""<[^>]*[\s/"'](on[a-zA-Z]+\s*=)""")
JS_URI_RE = re.compile(r"""(?:href|src)\s*=\s*["']?\s*javascript:""", re.IGNORECASE)
CSS_VAR_RE = re.compile(r"var\(\s*--")

_GRID_KEYS: tuple[str, ...] = ("x", "y", "w", "h")


@dataclass(frozen=True)
class RuleSpec:
    """Static metadata about a single lint rule."""

    rule_id: str
    group: str
    severity: str
    summary: str


RULES: dict[str, RuleSpec] = {
    spec.rule_id: spec
    for spec in (
        RuleSpec(
            "GDL001",
            "core",
            "error",
            "Invalid dashboard JSON or missing required top-level 'title' / 'uid'.",
        ),
        RuleSpec("GDL002", "core", "error", "Duplicate dashboard 'uid' across linted files."),
        RuleSpec(
            "GDL003",
            "core",
            "error",
            "Duplicate panel 'id' within a dashboard (including nested 'row' panels).",
        ),
        RuleSpec(
            "GDL004",
            "core",
            "error",
            "Broken internal dashboard link (/d/<uid>) to a uid unknown to this lint run.",
        ),
        RuleSpec("GDL005", "core", "error", "Missing or legacy datasource on a data panel."),
        RuleSpec(
            "GDL006",
            "core",
            "warning",
            "Data panel has empty 'targets' or a target without a query field.",
        ),
        RuleSpec(
            "GDL007",
            "core",
            "warning",
            "Dashboard has a forbidden tag or an empty 'tags' list.",
        ),
        RuleSpec("GDL008", "core", "error", "Invalid or overlapping 'gridPos' rectangle."),
        RuleSpec(
            "GDL010",
            "theme",
            "warning",
            "Hardcoded hex color in text panel styling without var(--...) theme variables.",
        ),
        RuleSpec(
            "GDL011",
            "theme",
            "error",
            "Unsafe '<script' tag or inline on<event>= handler inside text panel content.",
        ),
        RuleSpec(
            "GDL020",
            "mobile",
            "warning",
            "Narrow non-compact panel clips on 390px viewports.",
        ),
        RuleSpec("GDL021", "mobile", "warning", "Table panel too small for mobile viewports."),
        RuleSpec(
            "GDL022",
            "mobile",
            "warning",
            "More than 20 non-row panels without any 'row' grouping.",
        ),
        RuleSpec(
            "GDL023",
            "mobile",
            "warning",
            "Legend placed on 'right' on a panel with w <= 12.",
        ),
    )
}


# --- findings and report --------------------------------------------------


@dataclass(frozen=True, kw_only=True)
class Finding:
    """A single lint violation."""

    rule_id: str
    severity: str
    file: str
    message: str
    panel_id: int | None = None
    panel_title: str | None = None

    def to_dict(self) -> dict[str, object]:
        data: dict[str, object] = {
            "rule_id": self.rule_id,
            "severity": self.severity,
            "file": self.file,
            "message": self.message,
        }
        if self.panel_id is not None:
            data["panel_id"] = self.panel_id
        if self.panel_title is not None:
            data["panel_title"] = self.panel_title
        return data


@dataclass(frozen=True, kw_only=True)
class LintReport:
    """Aggregated result of a lint run."""

    schema_version: int = 1
    files_checked: int
    error_count: int
    warning_count: int
    findings: tuple[Finding, ...]

    def passed(self, fail_on: str = "error") -> bool:
        if fail_on not in SEVERITIES:
            raise ConfigError(f"unknown fail_on level: {fail_on!r}")
        if fail_on == "error":
            return self.error_count == 0
        return self.error_count == 0 and self.warning_count == 0

    def to_dict(self) -> dict[str, object]:
        return {
            "schema_version": self.schema_version,
            "files_checked": self.files_checked,
            "error_count": self.error_count,
            "warning_count": self.warning_count,
            "findings": [finding.to_dict() for finding in self.findings],
        }


# --- traversal helpers ----------------------------------------------------


def _panel_id(panel: dict[str, Any]) -> int | None:
    pid = panel.get("id")
    if isinstance(pid, int) and not isinstance(pid, bool):
        return pid
    return None


def _panel_title(panel: dict[str, Any]) -> str | None:
    title = panel.get("title")
    if isinstance(title, str) and title:
        return title
    return None


def _iter_panel_tree(panel: dict[str, Any]) -> Iterator[dict[str, Any]]:
    """Yield a panel and every panel nested inside it (collapsed rows)."""
    stack: list[dict[str, Any]] = [panel]
    while stack:
        current = stack.pop()
        yield current
        nested = current.get("panels")
        if isinstance(nested, list):
            stack.extend(child for child in reversed(nested) if isinstance(child, dict))


def _iter_all_panels(dashboard: dict[str, Any]) -> Iterator[dict[str, Any]]:
    panels = dashboard.get("panels")
    if isinstance(panels, list):
        for panel in panels:
            if isinstance(panel, dict):
                yield from _iter_panel_tree(panel)


def _iter_sections(panels: list[dict[str, Any]]) -> Iterator[list[dict[str, Any]]]:
    """Split a top-level panel list into layout sections divided by rows."""
    section: list[dict[str, Any]] = []
    for panel in panels:
        if panel.get("type") == ROW_PANEL_TYPE:
            if section:
                yield section
                section = []
            nested = panel.get("panels")
            if isinstance(nested, list):
                nested_panels = [child for child in nested if isinstance(child, dict)]
                if nested_panels:
                    yield nested_panels
        else:
            section.append(panel)
    if section:
        yield section


def _iter_urls_in(node: Any) -> Iterator[str]:
    """Yield every ``url`` string found inside nested dicts/lists."""
    if isinstance(node, dict):
        url = node.get("url")
        if isinstance(url, str):
            yield url
        for value in node.values():
            yield from _iter_urls_in(value)
    elif isinstance(node, list):
        for item in node:
            yield from _iter_urls_in(item)


def _panel_text_content(panel: dict[str, Any]) -> str | None:
    """Return text panel content from Grafana 7+ ``options.content`` or legacy ``content``."""
    options = panel.get("options")
    if isinstance(options, dict):
        opt_content = options.get("content")
        if isinstance(opt_content, str) and opt_content:
            return opt_content
    legacy = panel.get("content")
    if isinstance(legacy, str) and legacy:
        return legacy
    return None


def _valid_grid_pos(panel: dict[str, Any]) -> dict[str, int] | None:
    grid = panel.get("gridPos")
    if not isinstance(grid, dict):
        return None
    values: dict[str, int] = {}
    for key in _GRID_KEYS:
        value = grid.get(key)
        if isinstance(value, bool) or not isinstance(value, int | float):
            return None
        if isinstance(value, float) and (not math.isfinite(value) or not value.is_integer()):
            return None
        values[key] = int(value)
    return values


def _rects_overlap(a: dict[str, int], b: dict[str, int]) -> bool:
    return (
        a["x"] < b["x"] + b["w"] and b["x"] < a["x"] + a["w"] and a["y"] < b["y"] + b["h"] and b["y"] < a["y"] + a["h"]
    )


# --- file collection and safe reading -------------------------------------


def _collect_files(paths: Sequence[Path]) -> list[Path]:
    files: list[Path] = []
    seen: set[Path] = set()

    def add(candidate: Path) -> None:
        try:
            key = candidate.resolve()
        except OSError:
            key = candidate
        if key not in seen:
            seen.add(key)
            files.append(candidate)

    for path in paths:
        if path.is_dir():
            for child in sorted(path.rglob("*.json"), key=lambda item: item.as_posix()):
                if child.is_file():
                    add(child)
        elif path.is_file():
            add(path)
    return files


def _read_json_file(path: Path, max_file_bytes: int) -> tuple[Any, str | None]:
    """Read a regular JSON file safely; returns ``(data, error_message)``."""
    flags = os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_NONBLOCK", 0)
    try:
        fd = os.open(path, flags)
    except OSError as exc:
        return None, f"cannot read file: {exc.strerror or exc}"
    try:
        st = os.fstat(fd)
        if not stat.S_ISREG(st.st_mode):
            return None, "path is not a regular file"
        size = st.st_size
        if size > max_file_bytes:
            return None, f"file size {size} bytes exceeds max_file_bytes={max_file_bytes}"
        buffer = bytearray()
        while True:
            chunk = os.read(fd, 65536)
            if not chunk:
                break
            buffer.extend(chunk)
            if len(buffer) > max_file_bytes:
                return None, f"file size exceeds max_file_bytes={max_file_bytes}"
        text = buffer.decode("utf-8")
        return json.loads(text), None
    except json.JSONDecodeError as exc:
        return None, f"invalid JSON: {exc}"
    except UnicodeDecodeError as exc:
        return None, f"file is not valid UTF-8: {exc}"
    except (ValueError, RecursionError, OSError) as exc:
        return None, f"cannot parse JSON: {exc}"
    finally:
        os.close(fd)


# --- per-dashboard checks -------------------------------------------------


def _lint_dashboard(rel: str, dashboard: dict[str, Any], config: LintConfig) -> list[Finding]:
    findings: list[Finding] = []
    panels = dashboard.get("panels")
    top_panels = [panel for panel in panels if isinstance(panel, dict)] if isinstance(panels, list) else []
    all_panels = list(_iter_all_panels(dashboard))

    # GDL003: duplicate panel ids (including panels nested inside rows)
    seen_ids: set[int] = set()
    for panel in all_panels:
        pid = _panel_id(panel)
        if pid is None:
            continue
        if pid in seen_ids:
            findings.append(
                Finding(
                    rule_id="GDL003",
                    severity="error",
                    file=rel,
                    message=f"duplicate panel id {pid}",
                    panel_id=pid,
                    panel_title=_panel_title(panel),
                )
            )
        else:
            seen_ids.add(pid)

    # GDL005 / GDL006: datasources and targets on data panels
    for panel in all_panels:
        if isinstance(panel.get("libraryPanel"), dict):
            continue
        ptype = panel.get("type")
        if isinstance(ptype, str) and ptype in NON_DATA_PANEL_TYPES:
            continue
        pid = _panel_id(panel)
        ptitle = _panel_title(panel)
        datasource = panel.get("datasource")
        if datasource is None or (isinstance(datasource, str) and not datasource.strip()):
            findings.append(
                Finding(
                    rule_id="GDL005",
                    severity="error",
                    file=rel,
                    message="data panel has missing or empty datasource",
                    panel_id=pid,
                    panel_title=ptitle,
                )
            )
        elif isinstance(datasource, str):
            name = datasource.strip()
            if name not in BUILTIN_DATASOURCES and "$" not in name:
                findings.append(
                    Finding(
                        rule_id="GDL005",
                        severity="error",
                        file=rel,
                        message=f"legacy string datasource '{name}' (use an object with 'type' and 'uid')",
                        panel_id=pid,
                        panel_title=ptitle,
                    )
                )
        elif isinstance(datasource, dict):
            uid = datasource.get("uid")
            dtype = datasource.get("type")
            if not ((isinstance(uid, str) and uid) or (isinstance(dtype, str) and dtype)):
                findings.append(
                    Finding(
                        rule_id="GDL005",
                        severity="error",
                        file=rel,
                        message="datasource object without 'uid' or 'type'",
                        panel_id=pid,
                        panel_title=ptitle,
                    )
                )
        else:
            findings.append(
                Finding(
                    rule_id="GDL005",
                    severity="error",
                    file=rel,
                    message="datasource must be a string or an object",
                    panel_id=pid,
                    panel_title=ptitle,
                )
            )

        targets = panel.get("targets")
        if not isinstance(targets, list) or not targets:
            findings.append(
                Finding(
                    rule_id="GDL006",
                    severity="warning",
                    file=rel,
                    message="data panel has empty or missing targets",
                    panel_id=pid,
                    panel_title=ptitle,
                )
            )
        else:
            for index, target in enumerate(targets):
                if not isinstance(target, dict):
                    findings.append(
                        Finding(
                            rule_id="GDL006",
                            severity="warning",
                            file=rel,
                            message=f"target #{index} is not an object",
                            panel_id=pid,
                            panel_title=ptitle,
                        )
                    )
                elif not any(field in target for field in QUERY_FIELDS):
                    findings.append(
                        Finding(
                            rule_id="GDL006",
                            severity="warning",
                            file=rel,
                            message=(f"target #{index} has no query field ({', '.join(QUERY_FIELDS)})"),
                            panel_id=pid,
                            panel_title=ptitle,
                        )
                    )

    # GDL007: forbidden tags / empty tags list
    tags = dashboard.get("tags")
    if not isinstance(tags, list) or not tags:
        findings.append(
            Finding(rule_id="GDL007", severity="warning", file=rel, message="dashboard has missing or empty tags list")
        )
    else:
        for tag in tags:
            if isinstance(tag, str) and tag in config.forbidden_tags:
                findings.append(
                    Finding(rule_id="GDL007", severity="warning", file=rel, message=f"forbidden tag '{tag}'")
                )

    # GDL008: gridPos validity and overlaps within layout sections
    for section in _iter_sections(top_panels):
        placed: list[tuple[str, dict[str, int]]] = []
        for panel in section:
            pid = _panel_id(panel)
            ptitle = _panel_title(panel)
            pid_label = str(pid) if pid is not None else "?"
            if panel.get("gridPos") is None:
                continue
            grid = _valid_grid_pos(panel)
            if grid is None:
                findings.append(
                    Finding(
                        rule_id="GDL008",
                        severity="error",
                        file=rel,
                        message="invalid gridPos: x, y, w and h must be numbers",
                        panel_id=pid,
                        panel_title=ptitle,
                    )
                )
                continue
            problems: list[str] = []
            if grid["x"] < 0:
                problems.append(f"x={grid['x']} < 0")
            if grid["w"] <= 0:
                problems.append(f"w={grid['w']} <= 0")
            if grid["h"] <= 0:
                problems.append(f"h={grid['h']} <= 0")
            if grid["x"] + grid["w"] > 24:
                problems.append(f"x + w = {grid['x'] + grid['w']} > 24")
            if problems:
                findings.append(
                    Finding(
                        rule_id="GDL008",
                        severity="error",
                        file=rel,
                        message="invalid gridPos (" + "; ".join(problems) + ")",
                        panel_id=pid,
                        panel_title=ptitle,
                    )
                )
                continue
            for other_label, other in placed:
                if _rects_overlap(grid, other):
                    findings.append(
                        Finding(
                            rule_id="GDL008",
                            severity="error",
                            file=rel,
                            message=(
                                f"gridPos overlaps panel {other_label} "
                                f"(x={grid['x']}, y={grid['y']}, w={grid['w']}, h={grid['h']})"
                            ),
                            panel_id=pid,
                            panel_title=ptitle,
                        )
                    )
                    break
            placed.append((pid_label, grid))

    # GDL020 / GDL021 / GDL023: mobile layout checks
    for panel in all_panels:
        pid = _panel_id(panel)
        ptitle = _panel_title(panel)
        ptype = panel.get("type")
        grid = _valid_grid_pos(panel)
        width = grid["w"] if grid is not None else None
        height = grid["h"] if grid is not None else None
        if width is not None and isinstance(ptype, str) and ptype in MOBILE_NARROW_TYPES and width < 6:
            findings.append(
                Finding(
                    rule_id="GDL020",
                    severity="warning",
                    file=rel,
                    message=f"'{ptype}' panel width {width} < 6 clips on 390px viewports",
                    panel_id=pid,
                    panel_title=ptitle,
                )
            )
        if ptype == "table" and width is not None and height is not None and (width < 12 or height < 6):
            findings.append(
                Finding(
                    rule_id="GDL021",
                    severity="warning",
                    file=rel,
                    message=f"table panel too small for mobile (w={width}, h={height})",
                    panel_id=pid,
                    panel_title=ptitle,
                )
            )
        options = panel.get("options")
        if isinstance(options, dict):
            legend = options.get("legend")
            if (
                isinstance(legend, dict)
                and legend.get("showLegend") is not False
                and legend.get("placement") == "right"
                and width is not None
                and width <= 12
            ):
                findings.append(
                    Finding(
                        rule_id="GDL023",
                        severity="warning",
                        file=rel,
                        message=f"legend placement 'right' on panel with w={width} <= 12",
                        panel_id=pid,
                        panel_title=ptitle,
                    )
                )

    # GDL022: too many flat panels without row grouping
    non_row_panels = [panel for panel in all_panels if panel.get("type") != ROW_PANEL_TYPE]
    has_row = any(panel.get("type") == ROW_PANEL_TYPE for panel in top_panels)
    if len(non_row_panels) > 20 and not has_row:
        findings.append(
            Finding(
                rule_id="GDL022",
                severity="warning",
                file=rel,
                message=f"{len(non_row_panels)} non-row panels without any row grouping",
            )
        )

    # GDL010 / GDL011: text panel content (supports both options.content and legacy content)
    for panel in all_panels:
        if panel.get("type") != "text":
            continue
        content = _panel_text_content(panel)
        if content is None:
            continue
        pid = _panel_id(panel)
        ptitle = _panel_title(panel)
        if SCRIPT_TAG_RE.search(content):
            findings.append(
                Finding(
                    rule_id="GDL011",
                    severity="error",
                    file=rel,
                    message="text panel contains a <script> tag",
                    panel_id=pid,
                    panel_title=ptitle,
                )
            )
        handlers: list[str] = []
        for match in EVENT_HANDLER_RE.finditer(content):
            handler = match.group(1).strip(" \t\n\"'")
            if handler not in handlers:
                handlers.append(handler)
        if JS_URI_RE.search(content):
            handlers.append("javascript:")
        if handlers:
            findings.append(
                Finding(
                    rule_id="GDL011",
                    severity="error",
                    file=rel,
                    message="text panel contains inline event handler(s): " + ", ".join(handlers[:3]),
                    panel_id=pid,
                    panel_title=ptitle,
                )
            )
        styles = [match.group(1) or match.group(2) or "" for match in STYLE_ATTR_RE.finditer(content)]
        styles.extend(match.group(1) for match in STYLE_BLOCK_RE.finditer(content))
        if styles:
            colors: list[str] = []
            for snippet in styles:
                if CSS_VAR_RE.search(snippet):
                    continue
                for color in HEX_COLOR_RE.findall(snippet):
                    if color not in colors:
                        colors.append(color)
            if colors:
                findings.append(
                    Finding(
                        rule_id="GDL010",
                        severity="warning",
                        file=rel,
                        message=(
                            "hardcoded color(s) "
                            + ", ".join(colors[:5])
                            + " in text panel styling without var(--...) theme variables"
                        ),
                        panel_id=pid,
                        panel_title=ptitle,
                    )
                )

    return findings


def _lint_links(rel: str, dashboard: dict[str, Any], known_uids: frozenset[str]) -> list[Finding]:
    """GDL004: broken ``/d/<uid>`` links across all link-carrying locations."""
    findings: list[Finding] = []
    bad_uids: set[str] = set()

    def check_raw(raw: str) -> None:
        for uid in DASHBOARD_LINK_RE.findall(raw):
            uid = uid.strip()
            if not uid or "$" in uid or "{" in uid or "}" in uid:
                continue
            if uid not in known_uids and uid not in bad_uids:
                bad_uids.add(uid)
                findings.append(
                    Finding(
                        rule_id="GDL004",
                        severity="error",
                        file=rel,
                        message=f"broken dashboard link /d/{uid} (uid not found among linted dashboards or known_uids)",
                    )
                )

    for url in _iter_urls_in(dashboard.get("links")):
        check_raw(url)

    for panel in _iter_all_panels(dashboard):
        for url in _iter_urls_in(panel.get("links")):
            check_raw(url)
        field_config = panel.get("fieldConfig")
        if isinstance(field_config, dict):
            defaults = field_config.get("defaults")
            if isinstance(defaults, dict):
                for url in _iter_urls_in(defaults.get("links")):
                    check_raw(url)
            overrides = field_config.get("overrides")
            if isinstance(overrides, list):
                for override in overrides:
                    if not isinstance(override, dict):
                        continue
                    properties = override.get("properties")
                    if isinstance(properties, list):
                        for prop in properties:
                            if isinstance(prop, dict):
                                for url in _iter_urls_in(prop.get("value")):
                                    check_raw(url)
        if panel.get("type") == "text":
            content = _panel_text_content(panel)
            if content is not None:
                check_raw(content)

    return findings


# --- filtering and entry point --------------------------------------------


def _filter_findings(findings: list[Finding], config: LintConfig) -> list[Finding]:
    enabled_groups = set(config.enable_groups)
    selected = set(config.select)
    ignored = set(config.ignore)
    result: list[Finding] = []
    for finding in findings:
        spec = RULES.get(finding.rule_id)
        if spec is None:
            continue
        if finding.rule_id in ignored:
            continue
        if selected:
            if finding.rule_id not in selected:
                continue
        elif spec.group not in enabled_groups:
            continue
        result.append(finding)
    return result


def lint_paths(paths: Sequence[Path], config: LintConfig, check_links: bool = True) -> LintReport:
    """Lint dashboard JSON files/directories and return a stable report."""
    files = _collect_files(paths)
    findings: list[Finding] = []
    dashboards: list[tuple[str, dict[str, Any]]] = []
    seen_uids: dict[str, str] = {}

    for path in files:
        rel = path.as_posix()
        data, error = _read_json_file(path, config.max_file_bytes)
        if error is not None:
            findings.append(Finding(rule_id="GDL001", severity="error", file=rel, message=error))
            continue
        if not isinstance(data, dict):
            findings.append(
                Finding(
                    rule_id="GDL001", severity="error", file=rel, message="dashboard JSON must be a top-level object"
                )
            )
            continue
        # Unwrap Grafana HTTP API export envelope {"dashboard": {...}, "meta": {...}}
        if isinstance(data.get("dashboard"), dict) and "title" not in data and "uid" not in data:
            data = data["dashboard"]
        title = data.get("title")
        uid = data.get("uid")
        if not (isinstance(title, str) and title.strip()):
            findings.append(
                Finding(rule_id="GDL001", severity="error", file=rel, message="missing or empty dashboard 'title'")
            )
        if not (isinstance(uid, str) and uid.strip()):
            findings.append(
                Finding(rule_id="GDL001", severity="error", file=rel, message="missing or empty dashboard 'uid'")
            )
        else:
            key = uid.strip()
            if key in seen_uids:
                findings.append(
                    Finding(
                        rule_id="GDL002",
                        severity="error",
                        file=rel,
                        message=f"duplicate dashboard uid '{key}' (first seen in {seen_uids[key]})",
                    )
                )
            else:
                seen_uids[key] = rel
        dashboards.append((rel, data))

    known_uids = frozenset(seen_uids) | config.known_uids
    for rel, dashboard in dashboards:
        findings.extend(_lint_dashboard(rel, dashboard, config))
    if check_links and dashboards:
        for rel, dashboard in dashboards:
            findings.extend(_lint_links(rel, dashboard, known_uids))

    filtered = _filter_findings(findings, config)
    filtered.sort(
        key=lambda finding: (
            finding.file,
            finding.rule_id,
            finding.panel_id if finding.panel_id is not None else -1,
            finding.message,
        )
    )
    error_count = sum(1 for finding in filtered if finding.severity == "error")
    warning_count = sum(1 for finding in filtered if finding.severity == "warning")
    return LintReport(
        schema_version=1,
        files_checked=len(files),
        error_count=error_count,
        warning_count=warning_count,
        findings=tuple(filtered),
    )
