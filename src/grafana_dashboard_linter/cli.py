"""Command-line interface for grafana-dashboard-linter."""

from __future__ import annotations

import argparse
import sys
from collections.abc import Sequence
from dataclasses import replace
from pathlib import Path

from grafana_dashboard_linter import __version__
from grafana_dashboard_linter.config import RULE_GROUPS, SEVERITIES, ConfigError, LintConfig, load_config
from grafana_dashboard_linter.render import render_json, render_sarif, render_text
from grafana_dashboard_linter.rules import RULES, lint_paths

__all__ = ["build_parser", "main"]


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="grafana-dashboard-linter",
        description=(
            "Static linter for Grafana JSON dashboards (structure, links, gridPos, datasources, theme, mobile)."
        ),
    )
    parser.add_argument(
        "paths",
        nargs="*",
        metavar="PATH",
        help="dashboard JSON files or directories to lint",
    )
    parser.add_argument(
        "--config",
        type=Path,
        default=None,
        metavar="PATH",
        help="TOML config file (only loaded when given explicitly)",
    )
    parser.add_argument(
        "--format",
        choices=("text", "json", "sarif"),
        default="text",
        dest="report_format",
        help="report format (default: text)",
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=None,
        metavar="PATH",
        help="write the report to a file instead of stdout",
    )
    parser.add_argument(
        "--enable-group",
        action="append",
        choices=RULE_GROUPS,
        default=None,
        metavar="GROUP",
        dest="enable_group",
        help="add a rule group on top of the configured ones (repeatable)",
    )
    parser.add_argument(
        "--select",
        action="append",
        default=None,
        metavar="RULE_ID",
        help="enable only these rules (repeatable)",
    )
    parser.add_argument(
        "--ignore",
        action="append",
        default=None,
        metavar="RULE_ID",
        help="ignore these rules (repeatable)",
    )
    parser.add_argument(
        "--known-uid",
        action="append",
        default=None,
        metavar="UID",
        dest="known_uid",
        help="extra uid considered valid for /d/<uid> links (repeatable)",
    )
    parser.add_argument(
        "--no-check-links",
        action="store_true",
        dest="no_check_links",
        help="disable GDL004 broken-link checks",
    )
    parser.add_argument(
        "--fail-on",
        choices=SEVERITIES,
        default=None,
        dest="fail_on",
        help="exit non-zero when findings at this level exist (default: error)",
    )
    parser.add_argument(
        "--list-rules",
        action="store_true",
        dest="list_rules",
        help="print the rule registry and exit",
    )
    parser.add_argument(
        "--version",
        action="version",
        version=f"%(prog)s {__version__}",
    )
    return parser


def _print_rule_table() -> None:
    for spec in sorted(RULES.values(), key=lambda item: item.rule_id):
        print(f"{spec.rule_id}  {spec.group:<6}  {spec.severity:<7}  {spec.summary}")


def _merge_config(config: LintConfig, args: argparse.Namespace) -> LintConfig:
    groups = list(dict.fromkeys([*config.enable_groups, *(args.enable_group or [])]))
    select = tuple(dict.fromkeys([*config.select, *(args.select or [])]))
    ignore = tuple(dict.fromkeys([*config.ignore, *(args.ignore or [])]))
    known_uids = config.known_uids | frozenset(args.known_uid or [])
    fail_on = args.fail_on or config.fail_on
    return replace(
        config,
        enable_groups=tuple(groups),
        select=select,
        ignore=ignore,
        known_uids=known_uids,
        fail_on=fail_on,
    )


def main(argv: Sequence[str] | None = None) -> int:
    """CLI entry point. Returns the process exit code."""
    parser = build_parser()
    args = parser.parse_args(argv)

    if args.list_rules:
        _print_rule_table()
        return 0

    if not args.paths:
        print("error: at least one PATH is required", file=sys.stderr)
        return 2

    config = LintConfig()
    if args.config is not None:
        try:
            config = load_config(args.config)
        except ConfigError as exc:
            print(f"error: {exc}", file=sys.stderr)
            return 2

    for raw_path in args.paths:
        path = Path(raw_path)
        if not path.exists():
            print(f"error: path does not exist: {path}", file=sys.stderr)
            return 2

    config = _merge_config(config, args)
    unknown_rules = sorted((set(config.select) | set(config.ignore)) - set(RULES))
    if unknown_rules:
        print(f"error: unknown rule id(s): {', '.join(unknown_rules)}", file=sys.stderr)
        return 2

    try:
        report = lint_paths([Path(raw) for raw in args.paths], config, check_links=not args.no_check_links)
    except Exception as exc:
        print(f"error: internal lint failure: {exc}", file=sys.stderr)
        return 2

    if report.files_checked == 0:
        print("warning: no JSON dashboard files found in given path(s)", file=sys.stderr)

    if args.report_format == "json":
        rendered = render_json(report)
    elif args.report_format == "sarif":
        rendered = render_sarif(report)
    else:
        rendered = render_text(report)

    if args.output is not None:
        try:
            args.output.write_text(rendered, encoding="utf-8")
        except OSError as exc:
            print(f"error: cannot write output {args.output}: {exc}", file=sys.stderr)
            return 2
    else:
        sys.stdout.write(rendered)

    return 0 if report.passed(config.fail_on) else 1


if __name__ == "__main__":
    sys.exit(main())
