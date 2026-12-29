# grafana-dashboard-linter

[English version](README.md) | [Страница проекта](https://websanya.github.io/grafana-dashboard-linter/ru/)

[![CI](https://github.com/websanya/grafana-dashboard-linter/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/websanya/grafana-dashboard-linter/actions/workflows/ci.yml)
[![Release](https://img.shields.io/github/v/release/websanya/grafana-dashboard-linter)](https://github.com/websanya/grafana-dashboard-linter/releases/latest)
[![License: MIT](https://img.shields.io/badge/License-MIT-green)](LICENSE)
[![Python: 3.12+](https://img.shields.io/badge/Python-3.12%2B-3776AB)](pyproject.toml)

Статический линтер JSON-дашбордов Grafana на Python 3.12+ без сторонних зависимостей, с готовым GitHub Action и хуком для pre-commit.

При правках provisioned-дашбордов легко пропустить тихие поломки: переименованный UID ломает ссылки `/d/<uid>`, старый строковый датасорс перестает работать после обновления, две панели накладываются на 24-колоночной сетке, а жестко зашитый hex-цвет в `text`-панели превращается в нечитаемый блок в светлой теме. `grafana-dashboard-linter` ловит эти ошибки до мержа и выводит отчет в `text`, `json` или SARIF 2.1.0 для GitHub Code Scanning.

## Группы правил

Базовые (`core`, включены по умолчанию):

- `GDL001` (`error`): невалидный JSON или отсутствует `title` / `uid`.
- `GDL002` (`error`): дублирующийся `uid` дашборда в наборе файлов.
- `GDL003` (`error`): дублирующийся `id` панели внутри дашборда (включая вложенные панели свернутых `row`).
- `GDL004` (`error`): битая внутренняя ссылка `/d/<uid>` на неизвестный UID.
- `GDL005` (`error`): пустой или устаревший строковый датасорс на data-панели (встроенные датасорсы и переменные `$ds` игнорируются).
- `GDL006` (`warning`): data-панель с пустым `targets` или пустым выражением запроса.
- `GDL007` (`warning`): пустые `tags` или запрещенный тег из `forbidden_tags`.
- `GDL008` (`error`): выход `gridPos` за 24 колонки или пересечение панелей.

Тема и безопасность HTML (`theme`, включены по умолчанию):

- `GDL010` (`warning`): захардкоженный hex-цвет в HTML/CSS `text`-панели без `var(--...)`.
- `GDL011` (`error`): тег `<script>` или inline-обработчик `on*=` в содержимом `text`-панели.

Адаптивность под 390px (`mobile`, включается флагом `--enable-group mobile` или в конфиге):

- `GDL020` (`warning`): слишком узкая панель (`w < 6`) для графиков, таблиц и логов.
- `GDL021` (`warning`): тесная таблица (`w < 12` или `h < 6`).
- `GDL022` (`warning`): больше 20 панелей без группировки в `row`.
- `GDL023` (`warning`): легенда справа (`placement == "right"`) на узкой панели (`w <= 12`).

## Чего утилита не делает

- Это офлайн-линтер. Он не ходит в живой API Grafana и не проверяет выполнение запросов PromQL/LogQL/Zabbix на бэкенде.
- Утилита не переписывает JSON-файлы автоматически.

## Использование

Проверка каталога дашбордов с включенными мобильными правилами:

```bash
grafana-dashboard-linter --enable-group mobile dashboards/
```

Выгрузка SARIF 2.1.0 для GitHub Code Scanning:

```bash
grafana-dashboard-linter --format sarif --output grafana-lint.sarif dashboards/
```

Коды возврата:

- `0` если нет нарушений уровня `--fail-on` и выше
- `1` если найдены нарушения уровня `--fail-on` (`error` по умолчанию или `warning`)
- `2` при ошибке конфига, аргументов или отсутствующем пути

## GitHub Action и pre-commit

```yaml
- name: Lint Grafana dashboards
  uses: websanya/grafana-dashboard-linter@v0.1.0
  with:
    paths: dashboards
    enable-mobile: "true"
    format: sarif
    output: grafana-lint.sarif
```

```yaml
repos:
  - repo: https://github.com/websanya/grafana-dashboard-linter
    rev: v0.1.0
    hooks:
      - id: grafana-dashboard-linter
        files: ^dashboards/.*\.json$
```

---

[Поддержать разработку Grafana Dashboard Linter на Boosty](https://boosty.to/websanya)

## Лицензия

MIT, см. [LICENSE](LICENSE).
