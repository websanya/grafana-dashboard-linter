"""Report renderers: text, JSON and SARIF 2.1.0."""

from __future__ import annotations

import hashlib
import json
import urllib.parse
from pathlib import Path

from grafana_dashboard_linter import __version__
from grafana_dashboard_linter.rules import RULES, LintReport

__all__ = ["SARIF_SCHEMA_URI", "TOOL_NAME", "render_json", "render_sarif", "render_text"]

SARIF_SCHEMA_URI = "https://json.schemastore.org/sarif-2.1.0.json"
TOOL_NAME = "grafana-dashboard-linter"
_REPOSITORY_URI = "https://github.com/websanya/grafana-dashboard-linter"


def render_text(report: LintReport) -> str:
    """Human-readable report: one line per finding plus a summary line."""
    lines: list[str] = []
    for finding in report.findings:
        location = f"{finding.file}: {finding.severity} {finding.rule_id}"
        if finding.panel_id is not None:
            location += f" [panel {finding.panel_id}]"
        lines.append(f"{location} {finding.message}")
    lines.append(
        f"{report.files_checked} file(s) checked, {report.error_count} error(s), {report.warning_count} warning(s)"
    )
    return "\n".join(lines) + "\n"


def render_json(report: LintReport, compact: bool = False) -> str:
    """Machine-readable report matching :meth:`LintReport.to_dict`."""
    return json.dumps(report.to_dict(), indent=None if compact else 2, ensure_ascii=False)


def _sarif_uri(file_path: str) -> str:
    p = Path(file_path)
    try:
        rel = p.resolve().relative_to(Path.cwd().resolve()).as_posix()
    except (OSError, ValueError):
        rel = p.as_posix().lstrip("./")
    return urllib.parse.quote(rel, safe="/-_.~")


def render_sarif(report: LintReport) -> str:
    """SARIF 2.1.0 document suitable for GitHub Code Scanning."""
    used_rule_ids = sorted({finding.rule_id for finding in report.findings})
    rules: list[dict[str, object]] = []
    for rule_id in used_rule_ids:
        spec = RULES[rule_id]
        rules.append(
            {
                "id": rule_id,
                "name": rule_id,
                "shortDescription": {"text": spec.summary},
                "defaultConfiguration": {"level": spec.severity},
            }
        )
    results: list[dict[str, object]] = []
    for finding in report.findings:
        uri = _sarif_uri(finding.file)
        msg = finding.message
        if finding.panel_id is not None:
            panel_desc = f"panel {finding.panel_id}"
            if finding.panel_title:
                panel_desc += f" ({finding.panel_title})"
            msg = f"[{panel_desc}] {msg}"
        fp_src = f"{finding.rule_id}|{uri}|{finding.panel_id}|{finding.message}"
        fingerprint = hashlib.sha256(fp_src.encode("utf-8")).hexdigest()[:32]
        results.append(
            {
                "ruleId": finding.rule_id,
                "level": finding.severity,
                "message": {"text": msg},
                "partialFingerprints": {"primaryLocationLineHash": fingerprint},
                "locations": [
                    {
                        "physicalLocation": {
                            "artifactLocation": {"uri": uri, "uriBaseId": "%SRCROOT%"},
                            "region": {"startLine": 1},
                        }
                    }
                ],
            }
        )
    document: dict[str, object] = {
        "$schema": SARIF_SCHEMA_URI,
        "version": "2.1.0",
        "runs": [
            {
                "tool": {
                    "driver": {
                        "name": TOOL_NAME,
                        "version": __version__,
                        "informationUri": _REPOSITORY_URI,
                        "rules": rules,
                    }
                },
                "results": results,
            }
        ],
    }
    return json.dumps(document, indent=2, ensure_ascii=False)
