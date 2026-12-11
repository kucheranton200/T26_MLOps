"""Unit tests for scripts/container_smoke.py (Lab 6)."""

from __future__ import annotations

import json
from pathlib import Path
from unittest.mock import patch

import pytest

from scripts.container_smoke import run_smoke, validate_predict_response


@pytest.mark.parametrize("predicted_class", [0, 1, 2, "Dropout", "Enrolled", "Graduate"])
def test_validate_predict_response_accepts_valid_payload(predicted_class) -> None:
    body = {
        "predicted_class": predicted_class,
        "probabilities": {"Dropout": 0.1, "Enrolled": 0.2, "Graduate": 0.7},
        "model_version": "early-abc123",
        "request_id": "req-001",
    }
    validate_predict_response(body)


@pytest.mark.parametrize(
    ("mutator", "match"),
    [
        (lambda b: b.update({"predicted_class": 5}), "predicted_class"),
        (lambda b: b.update({"predicted_class": True}), "predicted_class"),
        (lambda b: b["probabilities"].update({"Dropout": 1.2}), "out of"),
        (lambda b: b["probabilities"].update({"Graduate": 0.5}), "sum"),
        (lambda b: b.update({"request_id": ""}), "request_id"),
        (lambda b: b.update({"model_version": ""}), "model_version"),
    ],
    ids=[
        "invalid_class",
        "bool_class",
        "prob_above_one",
        "sum_not_one",
        "empty_request_id",
        "empty_model_version",
    ],
)
def test_validate_predict_response_rejects_invalid_payload(mutator, match: str) -> None:
    body = {
        "predicted_class": 2,
        "probabilities": {"Dropout": 0.1, "Enrolled": 0.2, "Graduate": 0.7},
        "model_version": "early-abc123",
        "request_id": "req-001",
    }
    mutator(body)
    with pytest.raises(ValueError, match=match):
        validate_predict_response(body)


def test_run_smoke_writes_report(tmp_path: Path) -> None:
    out_path = tmp_path / "lr6-smoke.json"
    readyz_resp = (200, {"status": "ready", "model_version": "early-abc123"})
    predict_resp = (
        200,
        {
            "predicted_class": 2,
            "probabilities": {"Dropout": 0.1, "Enrolled": 0.2, "Graduate": 0.7},
            "model_version": "early-abc123",
            "request_id": "req-001",
        },
    )

    with patch("scripts.container_smoke._http_json", side_effect=[readyz_resp, predict_resp]):
        report = run_smoke("http://127.0.0.1:8080", out_path, timeout_seconds=5.0)

    assert out_path.exists()
    assert out_path.read_bytes().endswith(b"\n")
    saved = json.loads(out_path.read_text(encoding="utf-8"))
    assert saved == report
    assert saved["predict_status"] == 200
