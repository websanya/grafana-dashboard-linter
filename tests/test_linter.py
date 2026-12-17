"""Test suite for grafana-dashboard-linter: rules, config, renderers and CLI."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from grafana_dashboard_linter.cli import main
from grafana_dashboard_linter.config import (
    RULE_GROUPS,
    SEVERITIES,
    ConfigError,
    LintConfig,
    load_config,
)
from grafana_dashboard_linter.render import render_json, render_sarif, render_text
from grafana_dashboard_linter.rules import RULES, Finding, LintReport, lint_paths

# --- helpers ---------------------------------------------------------------


def make_panel(pid=1, ptype="timeseries", title="Panel", **overrides):
    panel = {
        "id": pid,
        "type": ptype,
        "title": title,
        "gridPos": {"x": 0, "y": 0, "w": 12, "h": 8},
        "datasource": {"type": "prometheus", "uid": "prom-uid"},
        "targets": [{"refId": "A", "expr": "up"}],
    }
    panel.update(overrides)
    return panel


def make_dashboard(uid="dash-a", title="Dashboard", panels=None, **overrides):
    dashboard = {
        "uid": uid,
        "title": title,
        "tags": ["prod"],
        "panels": panels if panels is not None else [],
    }
    dashboard.update(overrides)
    return dashboard


def write_dashboard(directory: Path, name: str, dashboard: dict) -> Path:
    path = directory / name
    path.write_text(json.dumps(dashboard, ensure_ascii=False), encoding="utf-8")
    return path


def lint_directory(directory: Path, config: LintConfig | None = None, check_links: bool = True) -> LintReport:
    return lint_paths([directory], config or LintConfig(), check_links=check_links)


def rule_ids(report: LintReport) -> set[str]:
    return {finding.rule_id for finding in report.findings}


def findings_for(report: LintReport, rule_id: str) -> list[Finding]:
    return [finding for finding in report.findings if finding.rule_id == rule_id]


def lint_single(
    tmp_path: Path, dashboard: dict, config: LintConfig | None = None, check_links: bool = True
) -> LintReport:
    write_dashboard(tmp_path, "dash.json", dashboard)
    return lint_directory(tmp_path, config=config, check_links=check_links)


def mobile_config() -> LintConfig:
    return LintConfig(enable_groups=("core", "theme", "mobile"))


# --- registry --------------------------------------------------------------


def test_registry_has_all_fourteen_rules():
    expected = {
        "GDL001",
        "GDL002",
        "GDL003",
        "GDL004",
        "GDL005",
        "GDL006",
        "GDL007",
        "GDL008",
        "GDL010",
        "GDL011",
        "GDL020",
        "GDL021",
        "GDL022",
        "GDL023",
    }
    assert set(RULES) == expected
    assert len(RULES) == 14


def test_registry_groups_and_severities():
    for spec in RULES.values():
        assert spec.group in RULE_GROUPS
        assert spec.severity in SEVERITIES
    assert RULES["GDL001"].group == "core" and RULES["GDL001"].severity == "error"
    assert RULES["GDL010"].group == "theme" and RULES["GDL010"].severity == "warning"
    assert RULES["GDL020"].group == "mobile" and RULES["GDL020"].severity == "warning"
    assert RULES["GDL011"].severity == "error"


# --- GDL001 ----------------------------------------------------------------


def test_gdl001_invalid_json(tmp_path):
    (tmp_path / "bad.json").write_text("{not json", encoding="utf-8")
    report = lint_directory(tmp_path)
    assert "GDL001" in rule_ids(report)
    assert report.error_count >= 1


def test_gdl001_missing_title(tmp_path):
    dashboard = make_dashboard()
    del dashboard["title"]
    report = lint_single(tmp_path, dashboard)
    assert any("title" in finding.message for finding in findings_for(report, "GDL001"))


def test_gdl001_missing_uid(tmp_path):
    dashboard = make_dashboard()
    del dashboard["uid"]
    report = lint_single(tmp_path, dashboard)
    assert any("uid" in finding.message for finding in findings_for(report, "GDL001"))


def test_gdl001_empty_title_and_uid(tmp_path):
    report = lint_single(tmp_path, make_dashboard(uid="", title="  "))
    messages = " ".join(finding.message for finding in findings_for(report, "GDL001"))
    assert "title" in messages and "uid" in messages


def test_gdl001_top_level_not_object(tmp_path):
    (tmp_path / "list.json").write_text("[1, 2, 3]", encoding="utf-8")
    report = lint_directory(tmp_path)
    assert "GDL001" in rule_ids(report)


def test_gdl001_clean_dashboard_has_no_gdl001(tmp_path):
    report = lint_single(tmp_path, make_dashboard())
    assert "GDL001" not in rule_ids(report)
    assert report.findings == ()


# --- GDL002 ----------------------------------------------------------------


def test_gdl002_duplicate_uid_between_files(tmp_path):
    write_dashboard(tmp_path, "a.json", make_dashboard(uid="same-uid"))
    write_dashboard(tmp_path, "b.json", make_dashboard(uid="same-uid"))
    report = lint_directory(tmp_path, check_links=False)
    dupes = findings_for(report, "GDL002")
    assert len(dupes) == 1
    assert dupes[0].file.endswith("b.json")
    assert "same-uid" in dupes[0].message


def test_gdl002_unique_uids_pass(tmp_path):
    write_dashboard(tmp_path, "a.json", make_dashboard(uid="uid-a"))
    write_dashboard(tmp_path, "b.json", make_dashboard(uid="uid-b"))
    report = lint_directory(tmp_path, check_links=False)
    assert "GDL002" not in rule_ids(report)


def test_gdl002_single_file_passes(tmp_path):
    report = lint_single(tmp_path, make_dashboard(uid="only"))
    assert "GDL002" not in rule_ids(report)


# --- GDL003 ----------------------------------------------------------------


def test_gdl003_duplicate_top_level_ids(tmp_path):
    report = lint_single(tmp_path, make_dashboard(panels=[make_panel(1), make_panel(1)]))
    dupes = findings_for(report, "GDL003")
    assert len(dupes) == 1
    assert dupes[0].panel_id == 1


def test_gdl003_duplicate_ids_inside_row(tmp_path):
    row = make_panel(100, ptype="row", title="Row", collapsed=True, panels=[make_panel(1), make_panel(1)])
    report = lint_single(tmp_path, make_dashboard(panels=[row]))
    assert "GDL003" in rule_ids(report)


def test_gdl003_nested_id_collides_with_top_level(tmp_path):
    row = make_panel(100, ptype="row", title="Row", panels=[make_panel(7)])
    report = lint_single(tmp_path, make_dashboard(panels=[make_panel(7), row]))
    assert "GDL003" in rule_ids(report)


def test_gdl003_unique_ids_pass(tmp_path):
    report = lint_single(tmp_path, make_dashboard(panels=[make_panel(1), make_panel(2)]))
    assert "GDL003" not in rule_ids(report)


# --- GDL004 ----------------------------------------------------------------


def test_gdl004_dashboard_links(tmp_path):
    report = lint_single(tmp_path, make_dashboard(links=[{"title": "Go", "url": "/d/ghost-uid?orgId=1"}]))
    broken = findings_for(report, "GDL004")
    assert len(broken) == 1
    assert "ghost-uid" in broken[0].message


def test_gdl004_panel_links(tmp_path):
    panel = make_panel(links=[{"url": "/d/ghost"}])
    report = lint_single(tmp_path, make_dashboard(panels=[panel]))
    assert "GDL004" in rule_ids(report)


def test_gdl004_fieldconfig_defaults_links(tmp_path):
    panel = make_panel(fieldConfig={"defaults": {"links": [{"url": "/d/ghost"}]}})
    report = lint_single(tmp_path, make_dashboard(panels=[panel]))
    assert "GDL004" in rule_ids(report)


def test_gdl004_fieldconfig_overrides_links(tmp_path):
    panel = make_panel(
        fieldConfig={
            "defaults": {},
            "overrides": [
                {
                    "matcher": {"id": "byName", "options": "A"},
                    "properties": [{"id": "links", "value": [{"title": "Go", "url": "/d/ghost"}]}],
                }
            ],
        }
    )
    report = lint_single(tmp_path, make_dashboard(panels=[panel]))
    assert "GDL004" in rule_ids(report)


def test_gdl004_text_content_link(tmp_path):
    panel = make_panel(ptype="text", content='See <a href="/d/ghost">dash</a>')
    report = lint_single(tmp_path, make_dashboard(panels=[panel]))
    assert "GDL004" in rule_ids(report)


def test_gdl004_link_to_other_linted_dashboard_ok(tmp_path):
    write_dashboard(tmp_path, "a.json", make_dashboard(uid="target-uid"))
    write_dashboard(tmp_path, "b.json", make_dashboard(uid="source-uid", links=[{"url": "/d/target-uid"}]))
    report = lint_directory(tmp_path)
    assert "GDL004" not in rule_ids(report)


def test_gdl004_known_uids_ok(tmp_path):
    config = LintConfig(known_uids=frozenset({"ghost"}))
    report = lint_single(tmp_path, make_dashboard(links=[{"url": "/d/ghost"}]), config=config)
    assert "GDL004" not in rule_ids(report)


def test_gdl004_templated_uids_ignored(tmp_path):
    dashboard = make_dashboard(
        links=[{"url": "/d/${dash_uid}"}, {"url": "/d/$var"}],
        panels=[make_panel(ptype="text", content="go to /d/${other} or /d/$x")],
    )
    report = lint_single(tmp_path, dashboard)
    assert "GDL004" not in rule_ids(report)


def test_gdl004_no_check_links_flag(tmp_path):
    report = lint_single(tmp_path, make_dashboard(links=[{"url": "/d/ghost"}]), check_links=False)
    assert "GDL004" not in rule_ids(report)


def test_gdl004_skipped_without_dashboards(tmp_path):
    (tmp_path / "broken.json").write_text("{oops", encoding="utf-8")
    report = lint_directory(tmp_path)
    assert "GDL001" in rule_ids(report)
    assert "GDL004" not in rule_ids(report)


# --- GDL005 ----------------------------------------------------------------


def _data_panel_without(key: str, **overrides) -> dict:
    panel = make_panel(**overrides)
    del panel[key]
    return panel


def test_gdl005_missing_datasource(tmp_path):
    report = lint_single(tmp_path, make_dashboard(panels=[_data_panel_without("datasource")]))
    assert "GDL005" in rule_ids(report)


def test_gdl005_empty_datasource_string(tmp_path):
    report = lint_single(tmp_path, make_dashboard(panels=[make_panel(datasource="  ")]))
    assert "GDL005" in rule_ids(report)


def test_gdl005_legacy_string_datasource(tmp_path):
    report = lint_single(tmp_path, make_dashboard(panels=[make_panel(datasource="postgresql/my-db")]))
    assert "GDL005" in rule_ids(report)


def test_gdl005_object_datasource_ok(tmp_path):
    report = lint_single(tmp_path, make_dashboard(panels=[make_panel(datasource={"type": "prometheus", "uid": "p1"})]))
    assert "GDL005" not in rule_ids(report)


def test_gdl005_builtin_datasources_ok(tmp_path):
    panels = [
        make_panel(1, datasource="-- Grafana --"),
        make_panel(2, datasource="-- Mixed --"),
        make_panel(3, datasource="-- Dashboard --"),
    ]
    report = lint_single(tmp_path, make_dashboard(panels=panels))
    assert "GDL005" not in rule_ids(report)


def test_gdl005_variable_datasource_ok(tmp_path):
    panels = [make_panel(1, datasource="$ds"), make_panel(2, datasource="${ds}")]
    report = lint_single(tmp_path, make_dashboard(panels=panels))
    assert "GDL005" not in rule_ids(report)


def test_gdl005_non_data_panels_skipped(tmp_path):
    panels = [
        make_panel(1, ptype="row", title="Row"),
        make_panel(2, ptype="text", content="hi"),
        make_panel(3, ptype="news"),
        make_panel(4, ptype="dashlist"),
        make_panel(5, ptype="alertlist"),
        make_panel(6, ptype="canvas"),
    ]
    for panel in panels:
        del panel["datasource"]
        del panel["targets"]
    report = lint_single(tmp_path, make_dashboard(panels=panels))
    assert "GDL005" not in rule_ids(report)
    assert "GDL006" not in rule_ids(report)


def test_gdl005_datasource_object_without_uid_or_type(tmp_path):
    report = lint_single(tmp_path, make_dashboard(panels=[make_panel(datasource={"name": "x"})]))
    assert "GDL005" in rule_ids(report)


# --- GDL006 ----------------------------------------------------------------


def test_gdl006_empty_targets(tmp_path):
    report = lint_single(tmp_path, make_dashboard(panels=[make_panel(targets=[])]))
    assert "GDL006" in rule_ids(report)


def test_gdl006_missing_targets(tmp_path):
    report = lint_single(tmp_path, make_dashboard(panels=[_data_panel_without("targets")]))
    assert "GDL006" in rule_ids(report)


def test_gdl006_target_without_query_field(tmp_path):
    report = lint_single(tmp_path, make_dashboard(panels=[make_panel(targets=[{"refId": "A"}])]))
    assert "GDL006" in rule_ids(report)


def test_gdl006_query_field_variants_ok(tmp_path):
    targets = [
        {"refId": "A", "expr": "up"},
        {"refId": "B", "query": "select 1"},
        {"refId": "C", "rawSql": "select 1"},
        {"refId": "D", "item": "cpu"},
        {"refId": "E", "itemTag": "host"},
        {"refId": "F", "metric": "rate"},
    ]
    report = lint_single(tmp_path, make_dashboard(panels=[make_panel(targets=targets)]))
    assert "GDL006" not in rule_ids(report)


def test_gdl006_non_object_target(tmp_path):
    report = lint_single(tmp_path, make_dashboard(panels=[make_panel(targets=["up"])]))
    assert "GDL006" in rule_ids(report)


# --- GDL007 ----------------------------------------------------------------


def test_gdl007_forbidden_tag(tmp_path):
    config = LintConfig(forbidden_tags=frozenset({"tmp"}))
    report = lint_single(tmp_path, make_dashboard(tags=["prod", "tmp"]), config=config)
    assert "GDL007" in rule_ids(report)
    assert any("tmp" in finding.message for finding in findings_for(report, "GDL007"))


def test_gdl007_empty_tags_list(tmp_path):
    report = lint_single(tmp_path, make_dashboard(tags=[]))
    assert "GDL007" in rule_ids(report)


def test_gdl007_missing_tags(tmp_path):
    dashboard = make_dashboard()
    del dashboard["tags"]
    report = lint_single(tmp_path, dashboard)
    assert "GDL007" in rule_ids(report)


def test_gdl007_allowed_tags_pass(tmp_path):
    report = lint_single(tmp_path, make_dashboard(tags=["prod", "node"]))
    assert "GDL007" not in rule_ids(report)


# --- GDL008 ----------------------------------------------------------------


def test_gdl008_negative_x(tmp_path):
    report = lint_single(tmp_path, make_dashboard(panels=[make_panel(gridPos={"x": -1, "y": 0, "w": 12, "h": 8})]))
    assert "GDL008" in rule_ids(report)


def test_gdl008_zero_width(tmp_path):
    report = lint_single(tmp_path, make_dashboard(panels=[make_panel(gridPos={"x": 0, "y": 0, "w": 0, "h": 8})]))
    assert "GDL008" in rule_ids(report)


def test_gdl008_zero_height(tmp_path):
    report = lint_single(tmp_path, make_dashboard(panels=[make_panel(gridPos={"x": 0, "y": 0, "w": 12, "h": 0})]))
    assert "GDL008" in rule_ids(report)


def test_gdl008_exceeds_24_columns(tmp_path):
    report = lint_single(tmp_path, make_dashboard(panels=[make_panel(gridPos={"x": 20, "y": 0, "w": 8, "h": 8})]))
    assert "GDL008" in rule_ids(report)


def test_gdl008_overlapping_panels(tmp_path):
    panels = [
        make_panel(1, gridPos={"x": 0, "y": 0, "w": 12, "h": 8}),
        make_panel(2, gridPos={"x": 6, "y": 4, "w": 12, "h": 8}),
    ]
    report = lint_single(tmp_path, make_dashboard(panels=panels))
    overlap = findings_for(report, "GDL008")
    assert len(overlap) == 1
    assert "overlap" in overlap[0].message


def test_gdl008_stacked_panels_ok(tmp_path):
    panels = [
        make_panel(1, gridPos={"x": 0, "y": 0, "w": 12, "h": 8}),
        make_panel(2, gridPos={"x": 0, "y": 8, "w": 12, "h": 8}),
    ]
    report = lint_single(tmp_path, make_dashboard(panels=panels))
    assert "GDL008" not in rule_ids(report)


def test_gdl008_no_overlap_across_row_sections(tmp_path):
    row = make_panel(
        100,
        ptype="row",
        title="Row",
        gridPos={"x": 0, "y": 8, "w": 24, "h": 1},
        panels=[make_panel(3, gridPos={"x": 6, "y": 4, "w": 12, "h": 8})],
    )
    first = make_panel(1, gridPos={"x": 0, "y": 0, "w": 12, "h": 8})
    report = lint_single(tmp_path, make_dashboard(panels=[first, row]))
    assert "GDL008" not in rule_ids(report)


def test_gdl008_malformed_gridpos(tmp_path):
    report = lint_single(tmp_path, make_dashboard(panels=[make_panel(gridPos={"x": "0", "y": 0, "w": 12, "h": 8})]))
    assert "GDL008" in rule_ids(report)


# --- GDL010 / GDL011 -------------------------------------------------------


def test_gdl010_style_attribute_hex(tmp_path):
    panel = make_panel(ptype="text", content='<div style="color: #111111">hi</div>')
    report = lint_single(tmp_path, make_dashboard(panels=[panel]))
    assert "GDL010" in rule_ids(report)


def test_gdl010_style_block_hex(tmp_path):
    panel = make_panel(ptype="text", content="<style>.title { color: #ABCDEF; }</style><p>x</p>")
    report = lint_single(tmp_path, make_dashboard(panels=[panel]))
    assert "GDL010" in rule_ids(report)


def test_gdl010_css_var_ok(tmp_path):
    panel = make_panel(ptype="text", content='<div style="color: var(--text-primary)">hi</div>')
    report = lint_single(tmp_path, make_dashboard(panels=[panel]))
    assert "GDL010" not in rule_ids(report)


def test_gdl010_hex_with_var_elsewhere_ok(tmp_path):
    panel = make_panel(
        ptype="text",
        content="<style>.a{color:#111}.b{color:var(--text-primary)}</style>",
    )
    report = lint_single(tmp_path, make_dashboard(panels=[panel]))
    assert "GDL010" not in rule_ids(report)


def test_gdl010_plain_text_ok(tmp_path):
    panel = make_panel(ptype="text", content="hello **world**")
    report = lint_single(tmp_path, make_dashboard(panels=[panel]))
    assert "GDL010" not in rule_ids(report)


def test_gdl011_script_tag(tmp_path):
    panel = make_panel(ptype="text", content="<script>alert(1)</script>")
    report = lint_single(tmp_path, make_dashboard(panels=[panel]))
    assert "GDL011" in rule_ids(report)


def test_gdl011_onclick_handler(tmp_path):
    panel = make_panel(ptype="text", content='<div onclick="go()">x</div>')
    report = lint_single(tmp_path, make_dashboard(panels=[panel]))
    assert "GDL011" in rule_ids(report)


def test_gdl011_onmouseover_handler(tmp_path):
    panel = make_panel(ptype="text", content='<b onmouseover="go()">x</b>')
    report = lint_single(tmp_path, make_dashboard(panels=[panel]))
    assert "GDL011" in rule_ids(report)


def test_gdl011_clean_text_ok(tmp_path):
    panel = make_panel(ptype="text", content="<b>bold</b> and <i>italic</i>")
    report = lint_single(tmp_path, make_dashboard(panels=[panel]))
    assert "GDL011" not in rule_ids(report)


# --- GDL020..GDL023 (mobile) ----------------------------------------------


def test_gdl020_narrow_timeseries(tmp_path):
    panel = make_panel(gridPos={"x": 0, "y": 0, "w": 4, "h": 8})
    report = lint_single(tmp_path, make_dashboard(panels=[panel]), config=mobile_config())
    assert "GDL020" in rule_ids(report)


def test_gdl020_width_six_ok(tmp_path):
    panel = make_panel(gridPos={"x": 0, "y": 0, "w": 6, "h": 8})
    report = lint_single(tmp_path, make_dashboard(panels=[panel]), config=mobile_config())
    assert "GDL020" not in rule_ids(report)


def test_gdl020_type_outside_list_ok(tmp_path):
    panel = make_panel(ptype="stat", gridPos={"x": 0, "y": 0, "w": 4, "h": 8})
    report = lint_single(tmp_path, make_dashboard(panels=[panel]), config=mobile_config())
    assert "GDL020" not in rule_ids(report)


def test_gdl020_logs_narrow(tmp_path):
    panel = make_panel(ptype="logs", gridPos={"x": 0, "y": 0, "w": 5, "h": 8})
    report = lint_single(tmp_path, make_dashboard(panels=[panel]), config=mobile_config())
    assert "GDL020" in rule_ids(report)


def test_gdl021_table_narrow_width(tmp_path):
    panel = make_panel(ptype="table", gridPos={"x": 0, "y": 0, "w": 10, "h": 8})
    report = lint_single(tmp_path, make_dashboard(panels=[panel]), config=mobile_config())
    assert "GDL021" in rule_ids(report)


def test_gdl021_table_short_height(tmp_path):
    panel = make_panel(ptype="table", gridPos={"x": 0, "y": 0, "w": 12, "h": 5})
    report = lint_single(tmp_path, make_dashboard(panels=[panel]), config=mobile_config())
    assert "GDL021" in rule_ids(report)


def test_gdl021_table_min_sizes_ok(tmp_path):
    panel = make_panel(ptype="table", gridPos={"x": 0, "y": 0, "w": 12, "h": 6})
    report = lint_single(tmp_path, make_dashboard(panels=[panel]), config=mobile_config())
    assert "GDL021" not in rule_ids(report)


def test_gdl021_non_table_ignored(tmp_path):
    panel = make_panel(ptype="timeseries", gridPos={"x": 0, "y": 0, "w": 10, "h": 5})
    report = lint_single(tmp_path, make_dashboard(panels=[panel]), config=mobile_config())
    assert "GDL021" not in rule_ids(report)


def test_gdl022_too_many_panels_without_rows(tmp_path):
    panels = [make_panel(pid=i) for i in range(1, 22)]
    report = lint_single(tmp_path, make_dashboard(panels=panels), config=mobile_config())
    assert "GDL022" in rule_ids(report)


def test_gdl022_rows_grouping_ok(tmp_path):
    row = make_panel(100, ptype="row", title="Row", panels=[make_panel(pid=i) for i in range(1, 22)])
    report = lint_single(tmp_path, make_dashboard(panels=[row]), config=mobile_config())
    assert "GDL022" not in rule_ids(report)


def test_gdl022_twenty_panels_ok(tmp_path):
    panels = [make_panel(pid=i) for i in range(1, 21)]
    report = lint_single(tmp_path, make_dashboard(panels=panels), config=mobile_config())
    assert "GDL022" not in rule_ids(report)


def test_gdl023_legend_right_narrow_panel(tmp_path):
    panel = make_panel(options={"legend": {"placement": "right"}}, gridPos={"x": 0, "y": 0, "w": 12, "h": 8})
    report = lint_single(tmp_path, make_dashboard(panels=[panel]), config=mobile_config())
    assert "GDL023" in rule_ids(report)


def test_gdl023_legend_right_wide_panel_ok(tmp_path):
    panel = make_panel(options={"legend": {"placement": "right"}}, gridPos={"x": 0, "y": 0, "w": 24, "h": 8})
    report = lint_single(tmp_path, make_dashboard(panels=[panel]), config=mobile_config())
    assert "GDL023" not in rule_ids(report)


def test_gdl023_legend_bottom_ok(tmp_path):
    panel = make_panel(options={"legend": {"placement": "bottom"}}, gridPos={"x": 0, "y": 0, "w": 12, "h": 8})
    report = lint_single(tmp_path, make_dashboard(panels=[panel]), config=mobile_config())
    assert "GDL023" not in rule_ids(report)


def test_mobile_group_disabled_by_default(tmp_path):
    panel = make_panel(gridPos={"x": 0, "y": 0, "w": 4, "h": 8})
    report = lint_single(tmp_path, make_dashboard(panels=[panel]))
    assert "GDL020" not in rule_ids(report)


# --- engine behavior -------------------------------------------------------


def test_lint_explicit_file_paths(tmp_path):
    first = write_dashboard(tmp_path, "a.json", make_dashboard(uid="uid-a"))
    second = write_dashboard(tmp_path, "b.json", make_dashboard(uid="uid-b"))
    report = lint_paths([first, second], LintConfig(), check_links=False)
    assert report.files_checked == 2


def test_lint_nested_directories(tmp_path):
    inner = tmp_path / "sub" / "deep"
    inner.mkdir(parents=True)
    write_dashboard(inner, "nested.json", make_dashboard())
    report = lint_directory(tmp_path)
    assert report.files_checked == 1


def test_max_file_bytes_enforced(tmp_path):
    write_dashboard(tmp_path, "dash.json", make_dashboard())
    report = lint_directory(tmp_path, config=LintConfig(max_file_bytes=8))
    assert "GDL001" in rule_ids(report)


def test_findings_sorted_stably(tmp_path):
    dashboard = make_dashboard(
        tags=[],
        panels=[make_panel(1, datasource="legacy-db")],
    )
    report = lint_single(tmp_path, dashboard)
    keys = [
        (finding.file, finding.rule_id, finding.panel_id if finding.panel_id is not None else -1, finding.message)
        for finding in report.findings
    ]
    assert keys == sorted(keys)


def test_finding_to_dict_omits_none():
    finding = Finding(rule_id="GDL007", severity="warning", file="d.json", message="m")
    data = finding.to_dict()
    assert data == {"rule_id": "GDL007", "severity": "warning", "file": "d.json", "message": "m"}
    with_panel = Finding(rule_id="GDL003", severity="error", file="d.json", message="m", panel_id=2, panel_title="P")
    assert with_panel.to_dict()["panel_id"] == 2
    assert with_panel.to_dict()["panel_title"] == "P"


def test_report_passed_levels():
    report = LintReport(
        schema_version=1,
        files_checked=1,
        error_count=0,
        warning_count=2,
        findings=(),
    )
    assert report.passed("error") is True
    assert report.passed("warning") is False
    with pytest.raises(ConfigError):
        report.passed("fatal")


# --- config ----------------------------------------------------------------


def _write_config(directory: Path, text: str) -> Path:
    path = directory / "lint.toml"
    path.write_text(text, encoding="utf-8")
    return path


def test_load_config_ok(tmp_path):
    path = _write_config(
        tmp_path,
        """
select = ["GDL007"]
ignore = ["GDL010"]
enable_groups = ["core", "theme", "mobile"]
known_uids = ["abc", "def"]
forbidden_tags = ["tmp"]
fail_on = "warning"
max_file_bytes = 1048576
""",
    )
    config = load_config(path)
    assert config.select == ("GDL007",)
    assert config.ignore == ("GDL010",)
    assert config.enable_groups == ("core", "theme", "mobile")
    assert config.known_uids == frozenset({"abc", "def"})
    assert config.forbidden_tags == frozenset({"tmp"})
    assert config.fail_on == "warning"
    assert config.max_file_bytes == 1048576


def test_load_config_defaults(tmp_path):
    path = _write_config(tmp_path, "")
    config = load_config(path)
    assert config == LintConfig()


def test_load_config_unknown_key(tmp_path):
    path = _write_config(tmp_path, "bogus = 1\n")
    with pytest.raises(ConfigError, match="unknown config key"):
        load_config(path)


def test_load_config_bad_fail_on(tmp_path):
    path = _write_config(tmp_path, 'fail_on = "debug"\n')
    with pytest.raises(ConfigError, match="fail_on"):
        load_config(path)


def test_load_config_bool_max_file_bytes(tmp_path):
    path = _write_config(tmp_path, "max_file_bytes = true\n")
    with pytest.raises(ConfigError, match="max_file_bytes"):
        load_config(path)


def test_load_config_str_max_file_bytes(tmp_path):
    path = _write_config(tmp_path, 'max_file_bytes = "10mb"\n')
    with pytest.raises(ConfigError, match="max_file_bytes"):
        load_config(path)


def test_load_config_negative_max_file_bytes(tmp_path):
    path = _write_config(tmp_path, "max_file_bytes = -5\n")
    with pytest.raises(ConfigError, match="positive"):
        load_config(path)


def test_load_config_unknown_group(tmp_path):
    path = _write_config(tmp_path, 'enable_groups = ["ops"]\n')
    with pytest.raises(ConfigError, match="unknown rule group"):
        load_config(path)


def test_load_config_select_not_list(tmp_path):
    path = _write_config(tmp_path, 'select = "GDL001"\n')
    with pytest.raises(ConfigError, match="select"):
        load_config(path)


def test_load_config_known_uids_not_strings(tmp_path):
    path = _write_config(tmp_path, "known_uids = [1, 2]\n")
    with pytest.raises(ConfigError, match="known_uids"):
        load_config(path)


def test_load_config_missing_file(tmp_path):
    with pytest.raises(ConfigError, match="not found"):
        load_config(tmp_path / "nope.toml")


def test_load_config_invalid_toml(tmp_path):
    path = tmp_path / "bad.toml"
    path.write_text("[unclosed\n", encoding="utf-8")
    with pytest.raises(ConfigError, match="invalid TOML"):
        load_config(path)


# --- renderers -------------------------------------------------------------


def sample_report() -> LintReport:
    finding = Finding(
        rule_id="GDL007",
        severity="warning",
        file="d.json",
        message="dashboard has missing or empty tags list",
        panel_id=3,
        panel_title="P",
    )
    return LintReport(schema_version=1, files_checked=1, error_count=0, warning_count=1, findings=(finding,))


def test_render_text_format():
    text = render_text(sample_report())
    assert "d.json: warning GDL007 [panel 3] dashboard has missing or empty tags list" in text
    assert "1 file(s) checked, 0 error(s), 1 warning(s)" in text


def test_render_json_structure():
    data = json.loads(render_json(sample_report()))
    assert data["schema_version"] == 1
    assert data["files_checked"] == 1
    assert data["error_count"] == 0
    assert data["warning_count"] == 1
    assert data["findings"][0]["rule_id"] == "GDL007"
    assert data["findings"][0]["panel_title"] == "P"


def test_render_json_compact():
    compact = render_json(sample_report(), compact=True)
    assert "\n" not in compact
    assert json.loads(compact) == json.loads(render_json(sample_report()))


def test_render_sarif_structure():
    doc = json.loads(render_sarif(sample_report()))
    assert doc["version"] == "2.1.0"
    assert "$schema" in doc
    driver = doc["runs"][0]["tool"]["driver"]
    assert driver["name"] == "grafana-dashboard-linter"
    assert driver["version"] == "0.1.0"
    assert driver["rules"][0]["id"] == "GDL007"
    result = doc["runs"][0]["results"][0]
    assert result["ruleId"] == "GDL007"
    assert result["level"] == "warning"
    assert result["message"]["text"] == "[panel 3 (P)] dashboard has missing or empty tags list"
    assert "partialFingerprints" in result
    assert result["locations"][0]["physicalLocation"]["artifactLocation"]["uriBaseId"] == "%SRCROOT%"
    assert result["locations"][0]["physicalLocation"]["artifactLocation"]["uri"] == "d.json"


def test_render_sarif_error_level():
    report = LintReport(
        schema_version=1,
        files_checked=1,
        error_count=1,
        warning_count=0,
        findings=(Finding(rule_id="GDL001", severity="error", file="e.json", message="bad"),),
    )
    doc = json.loads(render_sarif(report))
    assert doc["runs"][0]["results"][0]["level"] == "error"


# --- CLI -------------------------------------------------------------------


def run_cli(tmp_path: Path, *args: str) -> int:
    return main([str(tmp_path), *args])


def test_cli_exit_zero_clean(tmp_path, capsys):
    write_dashboard(tmp_path, "dash.json", make_dashboard())
    assert run_cli(tmp_path) == 0
    assert "0 error(s), 0 warning(s)" in capsys.readouterr().out


def test_cli_exit_one_on_error(tmp_path, capsys):
    write_dashboard(tmp_path, "dash.json", make_dashboard(uid=""))
    assert run_cli(tmp_path) == 1
    assert "GDL001" in capsys.readouterr().out


def test_cli_warning_only_passes_by_default(tmp_path, capsys):
    write_dashboard(tmp_path, "dash.json", make_dashboard(tags=[]))
    assert run_cli(tmp_path) == 0
    assert "GDL007" in capsys.readouterr().out


def test_cli_fail_on_warning_exits_one(tmp_path, capsys):
    write_dashboard(tmp_path, "dash.json", make_dashboard(tags=[]))
    assert run_cli(tmp_path, "--fail-on", "warning") == 1


def test_cli_missing_path_exits_two(tmp_path, capsys):
    code = main([str(tmp_path / "nope")])
    assert code == 2
    assert "does not exist" in capsys.readouterr().err


def test_cli_no_paths_exits_two(tmp_path, capsys):
    assert main([]) == 2
    assert "at least one PATH" in capsys.readouterr().err


def test_cli_bad_config_exits_two(tmp_path, capsys):
    write_dashboard(tmp_path, "dash.json", make_dashboard())
    config = _write_config(tmp_path, "bogus = 1\n")
    assert run_cli(tmp_path, "--config", str(config)) == 2
    assert "unknown config key" in capsys.readouterr().err


def test_cli_bad_format_exits_two(tmp_path):
    write_dashboard(tmp_path, "dash.json", make_dashboard())
    with pytest.raises(SystemExit) as excinfo:
        run_cli(tmp_path, "--format", "xml")
    assert excinfo.value.code == 2


def test_cli_list_rules(tmp_path, capsys):
    code = main(["--list-rules"])
    assert code == 0
    out = capsys.readouterr().out
    for rule_id in RULES:
        assert rule_id in out
    assert len(out.strip().splitlines()) == len(RULES)


def test_cli_version(capsys):
    with pytest.raises(SystemExit) as excinfo:
        main(["--version"])
    assert excinfo.value.code == 0
    assert "0.1.0" in capsys.readouterr().out


def test_cli_enable_group_mobile(tmp_path, capsys):
    panel = make_panel(gridPos={"x": 0, "y": 0, "w": 4, "h": 8})
    write_dashboard(tmp_path, "dash.json", make_dashboard(panels=[panel]))
    assert run_cli(tmp_path, "--enable-group", "mobile") == 0
    assert "GDL020" in capsys.readouterr().out


def test_cli_mobile_disabled_by_default(tmp_path, capsys):
    panel = make_panel(gridPos={"x": 0, "y": 0, "w": 4, "h": 8})
    write_dashboard(tmp_path, "dash.json", make_dashboard(panels=[panel]))
    assert run_cli(tmp_path) == 0
    assert "GDL020" not in capsys.readouterr().out


def test_cli_ignore_rule(tmp_path, capsys):
    write_dashboard(tmp_path, "dash.json", make_dashboard(tags=[]))
    run_cli(tmp_path, "--ignore", "GDL007")
    assert "GDL007" not in capsys.readouterr().out


def test_cli_select_rule(tmp_path, capsys):
    write_dashboard(
        tmp_path,
        "dash.json",
        make_dashboard(tags=[], panels=[make_panel(datasource="legacy-db")]),
    )
    run_cli(tmp_path, "--select", "GDL007")
    out = capsys.readouterr().out
    assert "GDL007" in out
    assert "GDL005" not in out


def test_cli_no_check_links(tmp_path, capsys):
    write_dashboard(tmp_path, "dash.json", make_dashboard(links=[{"url": "/d/ghost"}]))
    assert run_cli(tmp_path) == 1
    assert "GDL004" in capsys.readouterr().out
    assert run_cli(tmp_path, "--no-check-links") == 0


def test_cli_known_uid(tmp_path, capsys):
    write_dashboard(tmp_path, "dash.json", make_dashboard(links=[{"url": "/d/ghost"}]))
    assert run_cli(tmp_path, "--known-uid", "ghost") == 0
    assert "GDL004" not in capsys.readouterr().out


def test_cli_output_file(tmp_path, capsys):
    write_dashboard(tmp_path, "dash.json", make_dashboard(tags=[]))
    out_file = tmp_path / "report.txt"
    assert run_cli(tmp_path, "--output", str(out_file)) == 0
    content = out_file.read_text(encoding="utf-8")
    assert "GDL007" in content
    assert capsys.readouterr().out == ""


def test_cli_format_json(tmp_path, capsys):
    write_dashboard(tmp_path, "dash.json", make_dashboard(tags=[]))
    assert run_cli(tmp_path, "--format", "json") == 0
    data = json.loads(capsys.readouterr().out)
    assert data["schema_version"] == 1
    assert data["findings"][0]["rule_id"] == "GDL007"


def test_cli_format_sarif(tmp_path, capsys):
    write_dashboard(tmp_path, "dash.json", make_dashboard(uid=""))
    assert run_cli(tmp_path, "--format", "sarif") == 1
    doc = json.loads(capsys.readouterr().out)
    assert doc["version"] == "2.1.0"
    assert doc["runs"][0]["results"][0]["ruleId"] == "GDL001"


def test_cli_config_file_enable_mobile(tmp_path, capsys):
    panel = make_panel(gridPos={"x": 0, "y": 0, "w": 4, "h": 8})
    write_dashboard(tmp_path, "dash.json", make_dashboard(panels=[panel]))
    config = _write_config(tmp_path, 'enable_groups = ["core", "theme", "mobile"]\n')
    assert run_cli(tmp_path, "--config", str(config)) == 0
    assert "GDL020" in capsys.readouterr().out


def test_p0_modern_options_content_text_panel_rules(tmp_path: Path) -> None:
    panel = {
        "id": 1,
        "type": "text",
        "title": "Modern Text",
        "gridPos": {"x": 0, "y": 0, "w": 12, "h": 4},
        "options": {
            "content": '<div style="color:#111"><img/src=x/onerror=alert(1)><a href="/d/missing-uid">go</a></div>'
        },
    }
    write_dashboard(tmp_path, "modern.json", make_dashboard(panels=[panel]))
    report = lint_paths([tmp_path], LintConfig())
    ids = {f.rule_id for f in report.findings}
    assert {"GDL004", "GDL010", "GDL011"} <= ids


def test_p1_event_handler_no_false_positive_on_markdown_prose(tmp_path: Path) -> None:
    panel = {
        "id": 1,
        "type": "text",
        "title": "Notes",
        "gridPos": {"x": 0, "y": 0, "w": 12, "h": 4},
        "options": {"content": "Mode: online=true, only = 5 items. Docs: https://docs.google.com/document/d/abc123"},
    }
    write_dashboard(tmp_path, "notes.json", make_dashboard(panels=[panel]))
    report = lint_paths([tmp_path], LintConfig())
    assert report.findings == ()


def test_p0_deep_json_nesting_and_nan_gridpos_do_not_crash(tmp_path: Path) -> None:
    (tmp_path / "deep.json").write_text("[" * 5000 + "]" * 5000, encoding="utf-8")
    (tmp_path / "nan.json").write_text(
        '{"title":"T","uid":"u1","tags":["ok"],"panels":[{"id":1,"type":"text","gridPos":{"x":NaN,"y":0,"w":12,"h":4}}]}',
        encoding="utf-8",
    )
    report = lint_paths([tmp_path], LintConfig())
    assert any(f.file.endswith("deep.json") and f.rule_id == "GDL001" for f in report.findings)
    assert any(f.file.endswith("nan.json") and f.rule_id == "GDL008" for f in report.findings)


def test_p1_unwrap_api_envelope_and_skip_library_panel(tmp_path: Path) -> None:
    wrapped = {
        "meta": {"slug": "demo"},
        "dashboard": make_dashboard(
            panels=[
                {
                    "id": 1,
                    "libraryPanel": {"uid": "lib-1", "name": "Shared"},
                    "gridPos": {"x": 0, "y": 0, "w": 12, "h": 4},
                }
            ]
        ),
    }
    write_dashboard(tmp_path, "api.json", wrapped)
    report = lint_paths([tmp_path], LintConfig())
    assert report.findings == ()


def test_p1_cli_rejects_unknown_rule_id(tmp_path: Path, capsys) -> None:
    write_dashboard(tmp_path, "dash.json", make_dashboard())
    assert run_cli(tmp_path, "--select", "GDL999") == 2
    assert "unknown rule" in capsys.readouterr().err
