"""Tests for LR13 point-in-time feature join and leakage audit."""

from __future__ import annotations

import pytest

from mlops_project.students.features import (
    compute_leakage_audit,
    naive_latest_join,
    point_in_time_join,
)


def _sample_entities_and_history() -> tuple[list[dict], list[dict]]:
    entities = [
        {"request_id": "req-1", "student_id": "S1", "event_time": "2026-12-01T08:00:00+00:00"},
        {"request_id": "req-2", "student_id": "S2", "event_time": "2026-12-01T08:00:00+00:00"},
        {"request_id": "req-3", "student_id": "S3", "event_time": "2026-12-01T08:00:00+00:00"},
    ]
    history = [
        # S1: valid at 06:00 (avail 07:00) AND leaky future record at 10:00
        {
            "student_id": "S1",
            "feature_time": "2026-12-01T06:00:00+00:00",
            "available_time": "2026-12-01T07:00:00+00:00",
            "prev_sem_approved_ratio": 0.8,
            "prev_sem_avg_grade": 14.0,
        },
        {
            "student_id": "S1",
            "feature_time": "2026-12-01T10:00:00+00:00",
            "available_time": "2026-12-01T10:05:00+00:00",
            "prev_sem_approved_ratio": 0.2,
            "prev_sem_avg_grade": 6.0,
        },
        # S2: feature_time 07:00, but available_time 09:00 (> event_time 08:00)
        {
            "student_id": "S2",
            "feature_time": "2026-12-01T07:00:00+00:00",
            "available_time": "2026-12-01T09:00:00+00:00",
            "prev_sem_approved_ratio": 0.9,
            "prev_sem_avg_grade": 16.0,
        },
        # S3: stale feature (> 48h TTL)
        {
            "student_id": "S3",
            "feature_time": "2026-11-28T01:00:00+00:00",
            "available_time": "2026-11-28T02:00:00+00:00",
            "prev_sem_approved_ratio": 0.5,
            "prev_sem_avg_grade": 11.0,
        },
    ]
    return entities, history


def test_pit_join_prevents_future_and_available_time_leakage() -> None:
    entities, history = _sample_entities_and_history()
    naive = naive_latest_join(entities, history)
    pit = point_in_time_join(entities, history, ttl_hours=48.0)

    assert len(pit) == len(entities)
    # S1 gets 06:00 (not 10:00); S2 gets None (available 09:00 > 08:00); S3 gets None (stale > 48h)
    assert pit[0]["prev_sem_approved_ratio"] == 0.8
    assert pit[1]["prev_sem_approved_ratio"] is None
    assert pit[2]["prev_sem_approved_ratio"] is None

    audit = compute_leakage_audit(entities, naive, pit)
    assert audit["naive_leakage_rows"] == 2
    assert audit["point_in_time_leakage_rows"] == 0
    assert audit["coverage"] == pytest.approx(1 / 3, abs=1e-5)


def test_failure_scenario_disabling_feature_time_filter_causes_leakage() -> None:
    """Verify failure scenario: removing feature_time <= event_time leaks future rows."""
    entities = [
        {"request_id": "req-1", "student_id": "S1", "event_time": "2026-12-01T08:00:00+00:00"},
    ]
    history = [
        {
            "student_id": "S1",
            "feature_time": "2026-12-01T10:00:00+00:00",
            "available_time": "2026-12-01T07:30:00+00:00",
            "prev_sem_approved_ratio": 0.2,
            "prev_sem_avg_grade": 6.0,
        },
    ]
    naive = naive_latest_join(entities, history)
    broken_pit = point_in_time_join(
        entities,
        history,
        ttl_hours=48.0,
        enforce_feature_time=False,
    )
    audit = compute_leakage_audit(entities, naive, broken_pit)
    assert audit["point_in_time_leakage_rows"] > 0


def test_duplicate_request_id_rejected() -> None:
    entities = [
        {"request_id": "dup", "student_id": "S1", "event_time": "2026-12-01T08:00:00+00:00"},
        {"request_id": "dup", "student_id": "S2", "event_time": "2026-12-01T08:00:00+00:00"},
    ]
    with pytest.raises(ValueError, match="Duplicate request_id"):
        point_in_time_join(entities, [])
