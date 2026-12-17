# grafana-dashboard-linter

Zero-dependency Python 3.12+ static linter, GitHub Action, and pre-commit hook for Grafana dashboard JSON files.

- Project page: https://websanya.github.io/grafana-dashboard-linter/
- Repository: https://github.com/websanya/grafana-dashboard-linter
- Version: 0.1.0
- License: MIT

## Rule groups

1. `core` (`GDL001`–`GDL008`): JSON validity, duplicate UIDs/panel IDs, broken `/d/<uid>` links, datasources, empty targets, tags, and `gridPos` overlaps.
2. `theme` (`GDL010`–`GDL011`): hardcoded hex colors without `var(--...)` and unsafe `<script>` / `on*=` handlers in `text` panels.
3. `mobile` (`GDL020`–`GDL023`, opt-in): 390px mobile responsive layout checks.
