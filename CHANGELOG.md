# Changelog

All notable changes to `grafana-dashboard-linter` are documented in this file.

The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and this project uses [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [0.1.0] - 2026-12-18

### Added

- Zero-dependency Python 3.12+ CLI (`grafana-dashboard-linter`) with 14 rules across three toggleable groups (`core`, `theme`, `mobile`).
- Structural validation (`GDL001`–`GDL008`): JSON schema, duplicate UIDs, duplicate panel IDs (including collapsed rows), broken `/d/<uid>` links, legacy/missing datasources, empty targets, forbidden/missing tags, and 24-column `gridPos` overlaps.
- Light/Dark contrast and HTML safety rules (`GDL010`–`GDL011`): hardcoded hex colors without CSS custom properties and inline `<script>` / `on*=` handlers in `text` panels.
- Opt-in 390px mobile responsive rules (`GDL020`–`GDL023`): narrow plot panels, cramped tables, ungrouped dense dashboards, and right-side legends on narrow panels.
- Output renderers for human-readable `text`, structured `json`, and `sarif` (SARIF 2.1.0 for GitHub Code Scanning).
- Composite GitHub Action (`action.yml`) and pre-commit hook (`.pre-commit-hooks.yaml`).
