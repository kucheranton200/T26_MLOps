"""Leakage fixtures and point-in-time feature join tests (Lab 13, @Z0rko32)."""

from __future__ import annotations

import csv
import json
from pathlib import Path
from typing import Any

import pandas as pd
import pytest

features = pytest.importorskip(
    "mlops_project.students.features",
    reason="mlops_project.students.features is added during LR13 integration",
)

CONTRACT_PATH = Path("features/feature_contract.json")
ENTITIES_CSV_PATH = Path("data/features/entities.csv")
HISTORY_CSV_PATH = Path("data/features/history.csv")


def _sample_entities_and_history() -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """Build deterministic fixture including the mandatory 07:00/09:00 vs 08:00 case."""
    entities = [
        {
            "request_id": "req-001",
            "student_id": "S101",
            "event_time": "2026-10-10T08:00:00Z",
        },
        {
            "request_id": "req-002",
            "student_id": "S102",
            "event_time": "2026-10-10T12:00:00Z",
        },
        {
            "request_id": "req-003",
            "student_id": "S103",
            "event_time": "2026-10-15T10:00:00Z",
        },
    ]
    history = [
        # S101: valid earlier record available before 08:00Z
        {
            "student_id": "S101",
            "feature_time": "2026-10-09T20:00:00Z",
            "available_time": "2026-10-09T21:00:00Z",
            "prev_sem_approved_ratio": 0.75,
            "prev_sem_avg_grade": 12.5,
        },
        # S101: mandatory available_time leakage fixture (07:00 feature, available at 09:00 > 08:00)
        {
            "student_id": "S101",
            "feature_time": "2026-10-10T07:00:00Z",
            "available_time": "2026-10-10T09:00:00Z",
            "prev_sem_approved_ratio": 0.99,
            "prev_sem_avg_grade": 15.0,
        },
        # S102: valid history before 12:00Z + future history at 18:00Z
        {
            "student_id": "S102",
            "feature_time": "2026-10-10T06:00:00Z",
            "available_time": "2026-10-10T07:00:00Z",
            "prev_sem_approved_ratio": 0.60,
            "prev_sem_avg_grade": 11.0,
        },
        {
            "student_id": "S102",
            "feature_time": "2026-10-10T18:00:00Z",
            "available_time": "2026-10-10T19:00:00Z",
            "prev_sem_approved_ratio": 0.20,
            "prev_sem_avg_grade": 8.0,
        },
        # S103: expired record (older than 48h TTL relative to 2026-10-15T10:00:00Z)
        {
            "student_id": "S103",
            "feature_time": "2026-10-10T00:00:00Z",
            "available_time": "2026-10-10T01:00:00Z",
            "prev_sem_approved_ratio": 0.85,
            "prev_sem_avg_grade": 13.0,
        },
    ]
    return entities, history


def test_naive_latest_join_exposes_future_and_availability_leakage() -> None:
    entities, history = _sample_entities_and_history()
    naive_rows = features.naive_latest_join(entities, history)
    pit_rows = features.point_in_time_join(entities, history, ttl_hours=48.0)

    audit = features.compute_leakage_audit(entities, naive_rows, pit_rows)
    assert audit["naive_leakage_rows"] >= 2
    assert audit["point_in_time_leakage_rows"] == 0


def test_point_in_time_join_preserves_one_row_per_request_id() -> None:
    entities, history = _sample_entities_and_history()
    pit_rows = features.point_in_time_join(entities, history, ttl_hours=48.0)

    assert len(pit_rows) == len(entities)
    assert [row["request_id"] for row in pit_rows] == [e["request_id"] for e in entities]


def test_available_time_fixture_0700_0900_blocks_unavailable_feature() -> None:
    """For event_time=08:00Z, row with feature_time=07:00Z & available_time=09:00Z is rejected."""
    entities, history = _sample_entities_and_history()

    strict_rows = features.point_in_time_join(entities, history, ttl_hours=48.0)
    s101_strict = next(r for r in strict_rows if r["request_id"] == "req-001")
    assert s101_strict["feature_time"] == "2026-10-09T20:00:00Z"
    assert s101_strict["prev_sem_approved_ratio"] == pytest.approx(0.75)

    leaky_rows = features.point_in_time_join(
        entities,
        history,
        ttl_hours=48.0,
        enforce_available_time=False,
    )
    s101_leaky = next(r for r in leaky_rows if r["request_id"] == "req-001")
    assert s101_leaky["feature_time"] == "2026-10-10T07:00:00Z"
    assert s101_leaky["available_time"] == "2026-10-10T09:00:00Z"

    naive_rows = features.naive_latest_join(entities, history)
    audit_leaky = features.compute_leakage_audit(entities, naive_rows, leaky_rows)
    assert audit_leaky["point_in_time_leakage_rows"] >= 1


def test_ttl_expiration_keeps_nulls_without_silent_mean_imputation() -> None:
    entities, history = _sample_entities_and_history()
    naive_rows = features.naive_latest_join(entities, history)

    pit_48h = features.point_in_time_join(entities, history, ttl_hours=48.0)
    by_req_48 = {row["request_id"]: row for row in pit_48h}
    assert by_req_48["req-001"]["feature_time"] == "2026-10-09T20:00:00Z"  # age 12h <= 48h
    assert by_req_48["req-002"]["feature_time"] == "2026-10-10T06:00:00Z"  # age 6h <= 48h
    assert by_req_48["req-003"]["feature_time"] is None  # age 130h > 48h
    assert by_req_48["req-003"]["prev_sem_approved_ratio"] is None
    assert by_req_48["req-003"]["prev_sem_avg_grade"] is None

    pit_6h = features.point_in_time_join(entities, history, ttl_hours=6.0)
    by_req_6 = {row["request_id"]: row for row in pit_6h}
    assert by_req_6["req-001"]["feature_time"] is None  # age 12h > 6h -> expired
    assert by_req_6["req-001"]["prev_sem_approved_ratio"] is None
    assert by_req_6["req-002"]["feature_time"] == "2026-10-10T06:00:00Z"  # age 6h <= 6h
    assert by_req_6["req-003"]["feature_time"] is None

    audit_48h = features.compute_leakage_audit(entities, naive_rows, pit_48h)
    audit_6h = features.compute_leakage_audit(entities, naive_rows, pit_6h)
    assert audit_48h["coverage"] == pytest.approx(2 / 3, abs=1e-6)
    assert audit_6h["coverage"] == pytest.approx(1 / 3, abs=1e-6)
    assert audit_6h["max_feature_age_hours"] == pytest.approx(6.0)


def test_duplicate_request_id_rejected_before_join() -> None:
    """Failure scenario for @Z0rko32: duplicate request_id must fail contract validation."""
    entities, history = _sample_entities_and_history()
    dup_entities = [*entities, dict(entities[0])]

    with pytest.raises(ValueError, match=r"(?i)duplicate.*request_id"):
        features.point_in_time_join(dup_entities, history, ttl_hours=48.0)

    entities_df = pd.DataFrame(dup_entities)
    history_df = pd.DataFrame(history)
    with pytest.raises(ValueError, match=r"(?i)duplicate.*request_id"):
        features.validate_inputs_before_join(entities_df, history_df)


def test_duplicate_history_record_rejected_before_join() -> None:
    entities, history = _sample_entities_and_history()
    dup_history = [*history, dict(history[0])]

    with pytest.raises(ValueError, match=r"(?i)duplicate.*history"):
        features.point_in_time_join(entities, dup_history, ttl_hours=48.0)

    with pytest.raises(ValueError, match=r"(?i)duplicate.*history"):
        features.validate_history_df(pd.DataFrame(dup_history))


def test_naive_timestamps_without_utc_timezone_are_rejected() -> None:
    entities, history = _sample_entities_and_history()
    bad_entities = [dict(entities[0], event_time="2026-10-10T08:00:00")]

    with pytest.raises(ValueError, match=r"(?i)utc|timezone"):
        features.point_in_time_join(bad_entities, history, ttl_hours=48.0)

    with pytest.raises(ValueError, match=r"(?i)utc|timezone"):
        features.validate_entities_df(pd.DataFrame(bad_entities))


def test_disabled_feature_time_filter_and_student_id_mismatch() -> None:
    entities, history = _sample_entities_and_history()
    naive_rows = features.naive_latest_join(entities, history)

    leaky = features.point_in_time_join(
        entities,
        history,
        ttl_hours=48.0,
        enforce_feature_time=False,
        enforce_available_time=False,
    )
    audit_leaky = features.compute_leakage_audit(entities, naive_rows, leaky)
    assert audit_leaky["point_in_time_leakage_rows"] >= 2

    mismatched_entities = [
        {
            "request_id": "req-mismatch",
            "student_id": "S999-UNKNOWN",
            "event_time": "2026-10-10T08:00:00Z",
        }
    ]
    naive_mismatch = features.naive_latest_join(mismatched_entities, history)
    pit_mismatch = features.point_in_time_join(mismatched_entities, history, ttl_hours=48.0)
    assert pit_mismatch[0]["prev_sem_approved_ratio"] is None
    assert pit_mismatch[0]["prev_sem_avg_grade"] is None
    audit_mismatch = features.compute_leakage_audit(
        mismatched_entities, naive_mismatch, pit_mismatch
    )
    assert audit_mismatch["coverage"] == 0.0


@pytest.mark.skipif(
    not CONTRACT_PATH.exists() and not Path(".git").exists(),
    reason="features/ is not copied into the minimal Docker build context",
)
def test_team_feature_contract_and_csv_dataset_pass_pit_audit() -> None:
    contract = json.loads(CONTRACT_PATH.read_text(encoding="utf-8"))
    assert contract["entity_key"] == "student_id"
    assert contract["ttl_hours"] == 48
    assert contract["missing_value_policy"]["allow_silent_mean_imputation"] is False

    entities_df = pd.read_csv(ENTITIES_CSV_PATH)
    history_df = pd.read_csv(HISTORY_CSV_PATH)
    clean_entities, clean_history = features.validate_inputs_before_join(
        entities_df, history_df, contract=contract
    )
    assert len(clean_entities) >= 6
    assert len(clean_history) >= 6

    with open(ENTITIES_CSV_PATH, encoding="utf-8", newline="") as f:
        entities_rows = list(csv.DictReader(f))
    with open(HISTORY_CSV_PATH, encoding="utf-8", newline="") as f:
        history_rows = list(csv.DictReader(f))
        for row in history_rows:
            for col in features.FEATURE_COLUMNS:
                row[col] = float(row[col]) if row[col] != "" else None

    naive_rows = features.naive_latest_join(entities_rows, history_rows)
    pit_rows = features.point_in_time_join(
        entities_rows,
        history_rows,
        ttl_hours=float(contract["ttl_hours"]),
    )
    audit = features.compute_leakage_audit(entities_rows, naive_rows, pit_rows)
    assert audit["naive_leakage_rows"] > 0
    assert audit["point_in_time_leakage_rows"] == 0
    assert audit["max_feature_age_hours"] is not None
    assert audit["max_feature_age_hours"] <= float(contract["ttl_hours"])
