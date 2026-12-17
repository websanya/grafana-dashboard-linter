#!/usr/bin/env python3
"""Generate and verify static SEO/GEO pages for grafana-dashboard-linter."""

from __future__ import annotations

import argparse
import html
import json
import pathlib
import sys
from typing import Any

ROOT = pathlib.Path(__file__).resolve().parent.parent
SITE = ROOT / "site"

BASE_URL = "https://websanya.github.io/grafana-dashboard-linter"
HUB_URL = "https://websanya.github.io/"
REPO_URL = "https://github.com/websanya/grafana-dashboard-linter"
RELEASE_URL = f"{REPO_URL}/releases"
VERSION = "0.1.0"
LASTMOD = "2026-12-18"

CSP = (
    "default-src 'self'; "
    "img-src 'self' data:; "
    "style-src 'self'; "
    "script-src 'self'; "
    "font-src 'self'; "
    "base-uri 'self'; "
    "form-action 'none';"
)

PERSON_LD: dict[str, Any] = {
    "@type": "Person",
    "@id": "https://websanya.ru/#/schema/person/d2396e7429f1981ab0b746873ae3a117",
    "name": "Alexander Goncharov",
    "alternateName": "websanya",
    "url": "https://websanya.ru",
    "sameAs": [
        "https://github.com/websanya",
        "https://websanya.github.io/",
        "https://t.me/websanya_echo",
    ],
}


def _json_ld(data: dict[str, Any]) -> str:
    raw = json.dumps(data, ensure_ascii=False, indent=2)
    return raw.replace("</", "<\\/")


def _render_page(lang: str) -> str:
    is_ru = lang == "ru"
    prefix = "../" if is_ru else ""
    canonical = f"{BASE_URL}/ru/" if is_ru else f"{BASE_URL}/"
    alt_href = f"{prefix}index.html" if is_ru else "ru/"
    alt_label = "EN" if is_ru else "RU"
    og_image = f"{BASE_URL}/og-image-ru.png" if is_ru else f"{BASE_URL}/og-image.png"
    og_locale = "ru_RU" if is_ru else "en_US"
    og_alt = "en_US" if is_ru else "ru_RU"

    if is_ru:
        title = "grafana-dashboard-linter · Линтер JSON-дашбордов Grafana (CLI, GitHub Action, SARIF)"
        desc = (
            "Статический линтер Grafana JSON на Python 3.12+ без зависимостей: проверка битых ссылок "
            "/d/<uid>, пересечений сетки gridPos, датасорсов, контраста Light/Dark и мобильного "
            "макета 390px с выводом в text, JSON и SARIF 2.1.0."
        )
        skip_text = "Перейти к содержимому"
        hub_label = "Все проекты"
        theme_labels = ("Тема: авто", "Тема: светлая", "Тема: темная")
        eyebrow = f"Python 3.12+ · GitHub Action · pre-commit · v{VERSION}"
        h1 = "Статическая проверка Grafana-дашбордов до мержа"
        lead = (
            "Ловит битые ссылки /d/<uid>, дубли UID и ID панелей, перекрытия 24-колоночной сетки, "
            "устаревшие строковые датасорсы, жесткие hex-цвета без токенов темы и узкие панели под "
            "мобильные экраны 390px. Работает офлайн и отдает text, JSON и SARIF 2.1.0."
        )
        cta_repo = "Открыть на GitHub"
        cta_release = "Релизы и SHA256"
        meta_items = (
            "14 правил в 3 группах",
            "CLI + GitHub Action + pre-commit",
            "SARIF 2.1.0 для Code Scanning",
            "Лицензия MIT",
        )
        sec_groups = "Три группы правил"
        groups = (
            (
                "core (GDL001–GDL008)",
                "Структура, ссылки и сетка",
                "Валидация JSON, уникальность UID дашбордов и ID панелей (включая свернутые row), "
                "битые ссылки /d/<uid>, строковые/пустые датасорсы, пустые targets и перекрытия gridPos.",
            ),
            (
                "theme (GDL010–GDL011)",
                "Светлая/темная тема и HTML",
                "Находит жестко зашитые hex-цвета в text-панелях без CSS-переменных var(--...) "
                "и блокирует небезопасные теги <script> и inline-обработчики on*=.",
            ),
            (
                "mobile (GDL020–GDL023)",
                "Адаптивность под 390px (опционально)",
                "Включается флагом --enable-group mobile: ловит узкие графики (w < 6), тесные "
                "таблицы (w < 12 или h < 6), полотна без row-секций и легенды справа на узких панелях.",
            ),
        )
        sec_quick = "Быстрый старт"
        copy_lbl = "Копировать"
        copied_lbl = "Скопировано"
        code_cli_title = "CLI и выгрузка SARIF 2.1.0"
        code_cli = (
            "grafana-dashboard-linter --enable-group mobile dashboards/\n\n"
            "grafana-dashboard-linter \\\n"
            "  --format sarif \\\n"
            "  --output grafana-lint.sarif \\\n"
            "  dashboards/"
        )
        code_act_title = "GitHub Action (.github/workflows/dashboards.yml)"
        code_act = (
            "- name: Lint Grafana dashboards\n"
            "  uses: websanya/grafana-dashboard-linter@v0.1.0\n"
            "  with:\n"
            "    paths: dashboards\n"
            '    enable-mobile: "true"\n'
            "    format: sarif\n"
            "    output: grafana-lint.sarif"
        )
        sec_faq = "Частые вопросы"
        faqs = (
            (
                "Нужен ли доступ к живому серверу Grafana?",
                "Нет. Линтер работает полностью офлайн по JSON-файлам в репозитории и не делает сетевых запросов.",
            ),
            (
                "Как не получать ложные срабатывания GDL004 на внешние дашборды?",
                "Добавьте внешние UID в known_uids в конфиге .grafana-lint.toml или передайте "
                "флаг --known-uid <uid>. Для проверки одиночного файла есть --no-check-links.",
            ),
            (
                "Можно ли использовать только часть правил?",
                "Да. Через --select / --ignore или поля select / ignore и enable_groups в TOML "
                "можно точно настроить набор правил под свой стандарт.",
            ),
        )
        footer_note = "Автор: Александр Гончаров (websanya). Лицензия MIT."
        footer_links = (
            (HUB_URL, "Хаб проектов"),
            (REPO_URL, "GitHub"),
            (f"{BASE_URL}/ru/index.md", "Markdown"),
            (f"{BASE_URL}/llms.txt", "llms.txt"),
        )
    else:
        title = "grafana-dashboard-linter · Static linter for Grafana dashboard JSON (CLI, Action, SARIF)"
        desc = (
            "Zero-dependency Python 3.12+ linter for Grafana dashboard JSON files: checks broken "
            "/d/<uid> links, 24-column gridPos overlaps, datasources, Light/Dark contrast, and "
            "opt-in 390px mobile rules with text, JSON, and SARIF 2.1.0 output."
        )
        skip_text = "Skip to content"
        hub_label = "All projects"
        theme_labels = ("Theme: auto", "Theme: light", "Theme: dark")
        eyebrow = f"Python 3.12+ · GitHub Action · pre-commit · v{VERSION}"
        h1 = "Static linting for Grafana dashboards before merge"
        lead = (
            "Catches broken /d/<uid> links, duplicate UIDs and panel IDs, 24-column grid overlaps, "
            "legacy string datasources, hardcoded hex colors that break Light theme, and cramped "
            "390px mobile panels. Runs offline and outputs text, JSON, or SARIF 2.1.0."
        )
        cta_repo = "View on GitHub"
        cta_release = "Releases & SHA256"
        meta_items = (
            "14 rules in 3 groups",
            "CLI + GitHub Action + pre-commit",
            "SARIF 2.1.0 for Code Scanning",
            "MIT License",
        )
        sec_groups = "Three rule groups"
        groups = (
            (
                "core (GDL001–GDL008)",
                "Structure, links, and grid",
                "Validates JSON, unique dashboard UIDs and panel IDs (including collapsed rows), "
                "broken /d/<uid> links, legacy/missing datasources, empty targets, and gridPos overlaps.",
            ),
            (
                "theme (GDL010–GDL011)",
                "Light/Dark contrast and HTML safety",
                "Flags hardcoded hex colors inside text panel HTML/CSS without var(--...) tokens "
                "and rejects unsafe <script> tags or inline on*= event handlers.",
            ),
            (
                "mobile (GDL020–GDL023)",
                "390px mobile layout (opt-in)",
                "Enabled with --enable-group mobile: catches narrow plots (w < 6), cramped tables "
                "(w < 12 or h < 6), ungrouped dense dashboards, and right legends on narrow panels.",
            ),
        )
        sec_quick = "Quick start"
        copy_lbl = "Copy"
        copied_lbl = "Copied"
        code_cli_title = "CLI and SARIF 2.1.0 export"
        code_cli = (
            "grafana-dashboard-linter --enable-group mobile dashboards/\n\n"
            "grafana-dashboard-linter \\\n"
            "  --format sarif \\\n"
            "  --output grafana-lint.sarif \\\n"
            "  dashboards/"
        )
        code_act_title = "GitHub Action (.github/workflows/dashboards.yml)"
        code_act = (
            "- name: Lint Grafana dashboards\n"
            "  uses: websanya/grafana-dashboard-linter@v0.1.0\n"
            "  with:\n"
            "    paths: dashboards\n"
            '    enable-mobile: "true"\n'
            "    format: sarif\n"
            "    output: grafana-lint.sarif"
        )
        sec_faq = "FAQ"
        faqs = (
            (
                "Does it require network access to a live Grafana instance?",
                "No. The linter runs completely offline against provisioned JSON files in your repo.",
            ),
            (
                "How do I avoid false GDL004 link errors for external dashboards?",
                "Add external dashboard UIDs to known_uids in .grafana-lint.toml or pass --known-uid. "
                "When linting a single standalone file, pass --no-check-links.",
            ),
            (
                "Can I enable only a subset of rules?",
                "Yes. Combine --enable-group, --select, and --ignore (or their TOML config equivalents) "
                "to match your team's dashboard standard.",
            ),
        )
        footer_note = "Built by Alexander Goncharov (websanya). MIT License."
        footer_links = (
            (HUB_URL, "Project hub"),
            (REPO_URL, "GitHub"),
            (f"{BASE_URL}/index.md", "Markdown"),
            (f"{BASE_URL}/llms.txt", "llms.txt"),
        )

    ld_graph: dict[str, Any] = {
        "@context": "https://schema.org",
        "@graph": [
            {
                "@type": "SoftwareApplication",
                "name": "grafana-dashboard-linter",
                "applicationCategory": "DeveloperApplication",
                "operatingSystem": "Linux, macOS, Windows",
                "softwareVersion": VERSION,
                "license": "https://opensource.org/licenses/MIT",
                "url": canonical,
                "codeRepository": REPO_URL,
                "description": desc,
                "author": {"@id": PERSON_LD["@id"]},
                "inLanguage": lang,
            },
            PERSON_LD,
            {
                "@type": "BreadcrumbList",
                "itemListElement": [
                    {"@type": "ListItem", "position": 1, "name": "websanya OSS", "item": HUB_URL},
                    {"@type": "ListItem", "position": 2, "name": "grafana-dashboard-linter", "item": canonical},
                ],
            },
            {
                "@type": "FAQPage",
                "mainEntity": [
                    {
                        "@type": "Question",
                        "name": q,
                        "acceptedAnswer": {"@type": "Answer", "text": a},
                    }
                    for q, a in faqs
                ],
            },
        ],
    }

    groups_html = "\n".join(
        f"""        <article class="card">
          <span class="status-tag">{html.escape(tag)}</span>
          <h3>{html.escape(heading)}</h3>
          <p>{html.escape(body)}</p>
        </article>"""
        for tag, heading, body in groups
    )

    faq_html = "\n".join(
        f"""        <details class="faq">
          <summary>{html.escape(q)}</summary>
          <p>{html.escape(a)}</p>
        </details>"""
        for q, a in faqs
    )

    meta_html = "\n".join(f"        <span>{html.escape(m)}</span>" for m in meta_items)
    footer_links_html = "\n".join(
        f'          <a href="{html.escape(href)}">{html.escape(label)}</a>' for href, label in footer_links
    )

    return f"""<!DOCTYPE html>
<html lang="{lang}">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <meta http-equiv="Content-Security-Policy" content="{CSP}">
  <meta name="referrer" content="no-referrer">
  <meta id="meta-theme-color" name="theme-color" content="#f4ede0">
  <title>{html.escape(title)}</title>
  <meta name="description" content="{html.escape(desc)}">
  <link rel="canonical" href="{canonical}">
  <link rel="alternate" hreflang="en" href="{BASE_URL}/">
  <link rel="alternate" hreflang="ru" href="{BASE_URL}/ru/">
  <link rel="alternate" hreflang="x-default" href="{BASE_URL}/">
  <link rel="icon" href="{prefix}favicon.svg" type="image/svg+xml">
  <link rel="icon" href="{prefix}favicon-48x48.png" sizes="48x48" type="image/png">
  <link rel="apple-touch-icon" href="{prefix}apple-touch-icon.png">
  <link rel="manifest" href="{prefix}site.webmanifest">
  <meta property="og:type" content="website">
  <meta property="og:site_name" content="grafana-dashboard-linter">
  <meta property="og:title" content="{html.escape(title)}">
  <meta property="og:description" content="{html.escape(desc)}">
  <meta property="og:url" content="{canonical}">
  <meta property="og:image" content="{og_image}">
  <meta property="og:image:width" content="1200">
  <meta property="og:image:height" content="630">
  <meta property="og:locale" content="{og_locale}">
  <meta property="og:locale:alternate" content="{og_alt}">
  <meta name="twitter:card" content="summary_large_image">
  <meta name="twitter:title" content="{html.escape(title)}">
  <meta name="twitter:description" content="{html.escape(desc)}">
  <meta name="twitter:image" content="{og_image}">
  <script src="{prefix}theme-init.js"></script>
  <link rel="stylesheet" href="{prefix}styles.css">
  <script type="application/ld+json">
{_json_ld(ld_graph)}
  </script>
</head>
<body>
  <a class="skip-link" href="#main">{html.escape(skip_text)}</a>
  <header class="topbar">
    <div class="wrap topbar-inner">
      <a class="brand" href="{canonical}">
        <img class="brand-mark" src="{prefix}favicon.svg" alt="" width="28" height="28">
        <span>grafana-dashboard-linter</span>
      </a>
      <nav class="nav-controls" aria-label="Site navigation">
        <a class="pill-link" href="{HUB_URL}">{html.escape(hub_label)}</a>
        <a class="pill-link" href="{REPO_URL}">GitHub</a>
        <a class="pill-link" href="{alt_href}" hreflang="{alt_label.lower()}">{alt_label}</a>
        <button
          id="theme-toggle"
          class="theme-btn"
          type="button"
          data-label-system="{html.escape(theme_labels[0])}"
          data-label-light="{html.escape(theme_labels[1])}"
          data-label-dark="{html.escape(theme_labels[2])}"
        >{html.escape(theme_labels[0])}</button>
      </nav>
    </div>
  </header>

  <main id="main" class="wrap">
    <div class="hero">
      <p class="eyebrow">{html.escape(eyebrow)}</p>
      <h1>{html.escape(h1)}</h1>
      <p class="lead">{html.escape(lead)}</p>
      <div class="cta-row">
        <a class="btn btn-primary" href="{REPO_URL}">{html.escape(cta_repo)}</a>
        <a class="btn btn-secondary" href="{RELEASE_URL}">{html.escape(cta_release)}</a>
      </div>
      <div class="meta-strip">
{meta_html}
      </div>
    </div>

    <section aria-labelledby="sec-groups">
      <h2 id="sec-groups">{html.escape(sec_groups)}</h2>
      <div class="grid-2">
{groups_html}
      </div>
    </section>

    <section aria-labelledby="sec-quick">
      <h2 id="sec-quick">{html.escape(sec_quick)}</h2>
      <div class="code-card">
        <div class="code-head">
          <span>{html.escape(code_cli_title)}</span>
          <button
            class="copy-btn"
            type="button"
            data-copy-target="code-cli"
            data-copy-label="{html.escape(copy_lbl)}"
            data-copied-label="{html.escape(copied_lbl)}"
          >{html.escape(copy_lbl)}</button>
        </div>
        <pre><code id="code-cli">{html.escape(code_cli)}</code></pre>
      </div>
      <div class="code-card">
        <div class="code-head">
          <span>{html.escape(code_act_title)}</span>
          <button
            class="copy-btn"
            type="button"
            data-copy-target="code-act"
            data-copy-label="{html.escape(copy_lbl)}"
            data-copied-label="{html.escape(copied_lbl)}"
          >{html.escape(copy_lbl)}</button>
        </div>
        <pre><code id="code-act">{html.escape(code_act)}</code></pre>
      </div>
    </section>

    <section aria-labelledby="sec-faq">
      <h2 id="sec-faq">{html.escape(sec_faq)}</h2>
      <div class="faq-list">
{faq_html}
      </div>
    </section>
  </main>

  <footer>
    <div class="wrap footer-inner">
      <span>{html.escape(footer_note)}</span>
      <div class="footer-links">
{footer_links_html}
      </div>
    </div>
  </footer>
  <script src="{prefix}app.js" defer></script>
</body>
</html>
"""


def _render_404() -> str:
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <meta http-equiv="Content-Security-Policy" content="{CSP}">
  <meta name="robots" content="noindex, follow">
  <meta id="meta-theme-color" name="theme-color" content="#f4ede0">
  <title>404 · grafana-dashboard-linter</title>
  <link rel="icon" href="/grafana-dashboard-linter/favicon.svg" type="image/svg+xml">
  <script src="/grafana-dashboard-linter/theme-init.js"></script>
  <link rel="stylesheet" href="/grafana-dashboard-linter/styles.css">
</head>
<body>
  <main class="wrap hero">
    <p class="eyebrow">HTTP 404</p>
    <h1>Page not found</h1>
    <p class="lead">The requested path does not exist on this site.</p>
    <div class="cta-row">
      <a class="btn btn-primary" href="/grafana-dashboard-linter/">English home</a>
      <a class="btn btn-secondary" href="/grafana-dashboard-linter/ru/">Русская версия</a>
    </div>
  </main>
</body>
</html>
"""


def _render_llms_txt() -> str:
    return f"""# grafana-dashboard-linter

> Zero-dependency Python 3.12+ static linter, GitHub Action, and pre-commit hook for Grafana dashboard JSON files.

## Canonical pages

- English overview: {BASE_URL}/
- Russian overview: {BASE_URL}/ru/
- Markdown (EN): {BASE_URL}/index.md
- Markdown (RU): {BASE_URL}/ru/index.md
- Source repository: {REPO_URL}
- Project hub: {HUB_URL}

## Rule groups

- `core` (`GDL001`–`GDL008`): JSON validity, unique UIDs and panel IDs, broken `/d/<uid>` links, legacy/missing datasources, empty targets, tags, 24-column `gridPos` overlaps.
- `theme` (`GDL010`–`GDL011`): Light/Dark contrast hex checks and unsafe `<script>` / `on*=` handlers in `text` panels.
- `mobile` (`GDL020`–`GDL023`, opt-in): 390px mobile layout checks for narrow panels, tables, ungrouped dashboards, and right-side legends.

## Integrations

- CLI (`--format text|json|sarif`)
- GitHub Action (`uses: websanya/grafana-dashboard-linter@v0.1.0`)
- pre-commit hook (`.pre-commit-hooks.yaml`)
"""


def _render_index_md(lang: str) -> str:
    if lang == "ru":
        return f"""# grafana-dashboard-linter

Статический линтер JSON-дашбордов Grafana на Python 3.12+ без зависимостей: CLI, GitHub Action и pre-commit хук.

- Страница проекта: {BASE_URL}/ru/
- Репозиторий: {REPO_URL}
- Версия: {VERSION}
- Лицензия: MIT

## Группы правил

1. `core` (`GDL001`–`GDL008`): структура JSON, дубли UID/ID, битые ссылки `/d/<uid>`, датасорсы, пустые targets, теги и перекрытия `gridPos`.
2. `theme` (`GDL010`–`GDL011`): жесткие hex-цвета без `var(--...)` и небезопасные `<script>` / `on*=` в `text`-панелях.
3. `mobile` (`GDL020`–`GDL023`, опционально): правила для мобильных экранов 390px.
"""
    return f"""# grafana-dashboard-linter

Zero-dependency Python 3.12+ static linter, GitHub Action, and pre-commit hook for Grafana dashboard JSON files.

- Project page: {BASE_URL}/
- Repository: {REPO_URL}
- Version: {VERSION}
- License: MIT

## Rule groups

1. `core` (`GDL001`–`GDL008`): JSON validity, duplicate UIDs/panel IDs, broken `/d/<uid>` links, datasources, empty targets, tags, and `gridPos` overlaps.
2. `theme` (`GDL010`–`GDL011`): hardcoded hex colors without `var(--...)` and unsafe `<script>` / `on*=` handlers in `text` panels.
3. `mobile` (`GDL020`–`GDL023`, opt-in): 390px mobile responsive layout checks.
"""


def _render_sitemap() -> str:
    return f"""<?xml version="1.0" encoding="UTF-8"?>
<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9"
        xmlns:xhtml="http://www.w3.org/1999/xhtml">
  <url>
    <loc>{BASE_URL}/</loc>
    <lastmod>{LASTMOD}</lastmod>
    <xhtml:link rel="alternate" hreflang="en" href="{BASE_URL}/"/>
    <xhtml:link rel="alternate" hreflang="ru" href="{BASE_URL}/ru/"/>
    <xhtml:link rel="alternate" hreflang="x-default" href="{BASE_URL}/"/>
  </url>
  <url>
    <loc>{BASE_URL}/ru/</loc>
    <lastmod>{LASTMOD}</lastmod>
    <xhtml:link rel="alternate" hreflang="en" href="{BASE_URL}/"/>
    <xhtml:link rel="alternate" hreflang="ru" href="{BASE_URL}/ru/"/>
    <xhtml:link rel="alternate" hreflang="x-default" href="{BASE_URL}/"/>
  </url>
</urlset>
"""


def _render_robots() -> str:
    return f"""User-agent: *
Allow: /

Sitemap: {BASE_URL}/sitemap.xml
"""


def build_artifacts() -> dict[pathlib.Path, str]:
    return {
        SITE / "index.html": _render_page("en"),
        SITE / "ru" / "index.html": _render_page("ru"),
        SITE / "404.html": _render_404(),
        SITE / "llms.txt": _render_llms_txt(),
        SITE / "index.md": _render_index_md("en"),
        SITE / "ru" / "index.md": _render_index_md("ru"),
        SITE / "sitemap.xml": _render_sitemap(),
        SITE / "robots.txt": _render_robots(),
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Build or verify grafana-dashboard-linter static site files.")
    parser.add_argument("--check", action="store_true", help="Fail if generated files differ from disk.")
    args = parser.parse_args(argv)

    artifacts = build_artifacts()
    if args.check:
        mismatches: list[str] = []
        for path, expected in artifacts.items():
            if not path.exists() or path.read_text(encoding="utf-8") != expected:
                mismatches.append(str(path.relative_to(ROOT)))
        if mismatches:
            print("Site artifacts out of date:", ", ".join(mismatches), file=sys.stderr)
            return 1
        print(f"OK: {len(artifacts)} site artifacts match build-site.py")
        return 0

    for path, content in artifacts.items():
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content, encoding="utf-8")
    print(f"Built {len(artifacts)} site artifacts")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
