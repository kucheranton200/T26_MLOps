"""Validation tests for Prometheus configuration, alert rules, and monitoring compose (LR11)."""

from __future__ import annotations

from pathlib import Path

import pytest
import yaml

REPO_ROOT = Path(__file__).parent.parent
PROM_CONFIG = REPO_ROOT / "monitoring" / "prometheus" / "prometheus.yml"
ALERTS_CONFIG = REPO_ROOT / "monitoring" / "prometheus" / "alerts.yml"
COMPOSE_MONITORING = REPO_ROOT / "monitoring" / "compose.monitoring.yaml"

pytestmark = pytest.mark.skipif(
    not (REPO_ROOT / "monitoring" / "prometheus").exists() and not (REPO_ROOT / ".git").exists(),
    reason="monitoring/prometheus is not copied into the minimal Docker build context",
)


def test_prometheus_config_has_target_and_alerts() -> None:
    cfg = yaml.safe_load(PROM_CONFIG.read_text(encoding="utf-8"))
    assert "/etc/prometheus/alerts.yml" in cfg["rule_files"]
    jobs = {j["job_name"]: j for j in cfg["scrape_configs"]}
    assert "students-dropout-api" in jobs
    assert jobs["students-dropout-api"]["metrics_path"] == "/metrics"
    assert "app:8080" in jobs["students-dropout-api"]["static_configs"][0]["targets"]


def test_prometheus_alert_rules_defined() -> None:
    alerts = yaml.safe_load(ALERTS_CONFIG.read_text(encoding="utf-8"))
    rules = alerts["groups"][0]["rules"]
    names = {r["alert"]: r for r in rules}
    expected = {
        "StudentsDropoutServiceDown",
        "StudentsDropoutHigh5xxRatio",
        "StudentsDropoutHighP95Latency",
    }
    assert expected.issubset(names.keys())
    for name in expected:
        assert "expr" in names[name] and names[name]["expr"].strip()
        assert "for" in names[name]
        assert "summary" in names[name]["annotations"]


def test_monitoring_compose_no_hardcoded_secrets() -> None:
    compose = yaml.safe_load(COMPOSE_MONITORING.read_text(encoding="utf-8"))
    assert "version" not in compose
    services = compose["services"]
    assert "prometheus" in services
    assert "grafana" in services
    env = services["grafana"]["environment"]
    assert any("GRAFANA_ADMIN_PASSWORD" in item and ":?" in item for item in env)
