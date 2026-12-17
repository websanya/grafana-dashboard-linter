# grafana-dashboard-linter

Статический линтер JSON-дашбордов Grafana на Python 3.12+ без зависимостей: CLI, GitHub Action и pre-commit хук.

- Страница проекта: https://websanya.github.io/grafana-dashboard-linter/ru/
- Репозиторий: https://github.com/websanya/grafana-dashboard-linter
- Версия: 0.1.0
- Лицензия: MIT

## Группы правил

1. `core` (`GDL001`–`GDL008`): структура JSON, дубли UID/ID, битые ссылки `/d/<uid>`, датасорсы, пустые targets, теги и перекрытия `gridPos`.
2. `theme` (`GDL010`–`GDL011`): жесткие hex-цвета без `var(--...)` и небезопасные `<script>` / `on*=` в `text`-панелях.
3. `mobile` (`GDL020`–`GDL023`, опционально): правила для мобильных экранов 390px.
