# grafana-dashboard-linter

[Русская версия](README.ru.md) | [Project page](https://websanya.github.io/grafana-dashboard-linter/)

[![CI](https://github.com/websanya/grafana-dashboard-linter/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/websanya/grafana-dashboard-linter/actions/workflows/ci.yml)
[![Release](https://img.shields.io/github/v/release/websanya/grafana-dashboard-linter)](https://github.com/websanya/grafana-dashboard-linter/releases/latest)
[![License: MIT](https://img.shields.io/badge/License-MIT-green)](LICENSE)
[![Python: 3.12+](https://img.shields.io/badge/Python-3.12%2B-3776AB)](pyproject.toml)

A zero-dependency Python 3.12+ static linter, GitHub Action, and pre-commit hook for Grafana dashboard JSON files.

Provisioned Grafana dashboards tend to rot quietly: a renamed UID breaks `/d/<uid>` navigation links, a legacy string datasource survives an upgrade, two panels overlap on the 24-column grid, or a dark-only hex color inside a `text` panel turns unreadable in Light theme. `grafana-dashboard-linter` catches these before merge and emits plain text, JSON, or SARIF 2.1.0 for GitHub Code Scanning.

## Rule groups

Core (`core`, enabled by default):

- `GDL001` (`error`): Invalid JSON or missing top-level `title` or `uid`.
- `GDL002` (`error`): Duplicate dashboard `uid` across linted files.
- `GDL003` (`error`): Duplicate panel `id` within a dashboard (including collapsed `row` children).
- `GDL004` (`error`): Broken internal `/d/<uid>` link targeting an unknown UID.
- `GDL005` (`error`): Missing or legacy string datasource on a data panel (ignores builtin datasources and template variables).
- `GDL006` (`warning`): Data panel with empty `targets` or an empty query target.
- `GDL007` (`warning`): Missing `tags` or presence of a tag listed in `forbidden_tags`.
- `GDL008` (`error`): Out-of-bounds or overlapping `gridPos` on the 24-column grid.

Theme and HTML safety (`theme`, enabled by default):

- `GDL010` (`warning`): Hardcoded hex color in `text` panel HTML/CSS without `var(--...)` theme tokens.
- `GDL011` (`error`): Inline `<script>` tag or `on*=` event handler inside `text` panel content.

Mobile 390px layout (`mobile`, opt-in via `--enable-group mobile` or config):

- `GDL020` (`warning`): Narrow non-compact panel (`w < 6`) on `timeseries`, `table`, `barchart`, `logs`, `state-timeline`, `status-history`, or `heatmap`.
- `GDL021` (`warning`): Small `table` panel (`w < 12` or `h < 6`).
- `GDL022` (`warning`): Dashboard with more than 20 non-row panels and no `row` grouping.
- `GDL023` (`warning`): Right-placed legend (`options.legend.placement == "right"`) on a narrow panel (`w <= 12`).

## Non-goals

- `grafana-dashboard-linter` is an offline static linter. It does not talk to a live Grafana API or execute PromQL/LogQL/Zabbix queries against a backend.
- It does not auto-rewrite dashboard JSON files.

## Installation

```bash
python3 -m venv .venv
.venv/bin/pip install grafana_dashboard_linter-0.1.0-py3-none-any.whl
```

## CLI usage

Lint a directory of dashboards with mobile rules enabled:

```bash
grafana-dashboard-linter --enable-group mobile dashboards/
```

Emit SARIF 2.1.0 for GitHub Code Scanning:

```bash
grafana-dashboard-linter --format sarif --output grafana-lint.sarif dashboards/
```

List all rules and exit:

```bash
grafana-dashboard-linter --list-rules
```

Exit codes:

- `0`: passed (no findings at or above `--fail-on`)
- `1`: one or more findings at or above `--fail-on` (`error` by default, or `warning`)
- `2`: invalid config, bad CLI arguments, or missing path

## GitHub Action

```yaml
- name: Lint Grafana dashboards
  uses: websanya/grafana-dashboard-linter@v0.1.0
  with:
    paths: dashboards
    enable-mobile: "true"
    format: sarif
    output: grafana-lint.sarif
```

## Pre-commit hook

```yaml
repos:
  - repo: https://github.com/websanya/grafana-dashboard-linter
    rev: v0.1.0
    hooks:
      - id: grafana-dashboard-linter
        files: ^dashboards/.*\.json$
```

---

[Support Grafana Dashboard Linter on Boosty](https://boosty.to/websanya)

## License

MIT. See [LICENSE](LICENSE).
