"""Validation tests for Grafana provisioning and dashboard configs (Lab 11)."""

from __future__ import annotations

import json
from pathlib import Path

import pytest
import yaml

pytestmark = pytest.mark.skipif(
    not Path("monitoring/grafana").exists() and not Path(".git").exists(),
    reason="monitoring/grafana is not copied into the minimal Docker build context",
)

DATASOURCE_PATH = Path("monitoring/grafana/provisioning/datasources/prometheus.yml")
DASHBOARD_PROV_PATH = Path("monitoring/grafana/provisioning/dashboards/mlops.yml")
DASHBOARD_JSON_PATH = Path("monitoring/grafana/dashboards/students-service.json")

REQUIRED_METRICS = (
    "http_requests_total",
    "http_request_duration_seconds",
    "prediction_outcomes_total",
    "model_info",
)


def test_prometheus_datasource_provisioning() -> None:
    cfg = yaml.safe_load(DATASOURCE_PATH.read_text(encoding="utf-8"))
    datasources = cfg["datasources"]
    assert len(datasources) >= 1
    prom = datasources[0]
    assert prom["type"] == "prometheus"
    assert prom["uid"] == "prometheus"
    assert prom["url"] == "http://prometheus:9090"


def test_dashboard_provider_uses_mlops_folder() -> None:
    cfg = yaml.safe_load(DASHBOARD_PROV_PATH.read_text(encoding="utf-8"))
    providers = cfg["providers"]
    assert len(providers) >= 1
    assert providers[0]["folder"] == "MLOps"
    assert providers[0]["options"]["path"] == "/var/lib/grafana/dashboards"


def test_dashboard_has_six_panels_and_required_metrics() -> None:
    dashboard = json.loads(DASHBOARD_JSON_PATH.read_text(encoding="utf-8"))
    panels = dashboard["panels"]
    assert len(panels) >= 6

    all_exprs = " ".join(
        target.get("expr", "") for panel in panels for target in panel.get("targets", [])
    )
    for metric in REQUIRED_METRICS:
        assert metric in all_exprs, f"Metric {metric!r} missing from Grafana dashboard"
