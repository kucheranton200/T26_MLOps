from __future__ import annotations

from datetime import datetime
from typing import Any

import pandas as pd

def parse_utc_series(series: pd.Series, col_name: str) -> pd.Series:
    raw = series.astype(str).str.strip()
    has_tz = raw.str.endswith("Z") | raw.str.contains(r"[+-]\d{2}:?\d{2}$", regex=True)
    if not has_tz.all():
        raise ValueError(f"Column '{col_name}' must contain explicit UTC timestamps")
    parsed = pd.to_datetime(raw, format="ISO8601", utc=True, errors="coerce")
    if parsed.isna().any():
        raise ValueError(f"Invalid timestamp values found in column '{col_name}'")
    return parsed

def validate_entities_df(
    entities_df: pd.DataFrame,
    *,
    request_id_col: str = "request_id",
    entity_key_col: str = "student_id",
    event_time_col: str = "event_time",
    min_rows: int = 1,
) -> pd.DataFrame:
    required = [request_id_col, entity_key_col, event_time_col]
    missing = [col for col in required if col not in entities_df.columns]
    if missing:
        raise ValueError(f"Missing required entity columns: {missing}")

    if len(entities_df) < min_rows:
        raise ValueError(f"Entities table must contain at least {min_rows} rows")

    df = entities_df.copy()
    if df[request_id_col].isna().any() or (df[request_id_col].astype(str).str.strip() == "").any():
        raise ValueError(f"Null or empty '{request_id_col}' found in entities")
    if df[request_id_col].duplicated().any():
        raise ValueError(f"Duplicate '{request_id_col}' found in entities")

    if df[entity_key_col].isna().any() or (df[entity_key_col].astype(str).str.strip() == "").any():
        raise ValueError(f"Null or empty '{entity_key_col}' found in entities")

    df[event_time_col] = parse_utc_series(df[event_time_col], event_time_col)
    return df

def validate_history_df(
    history_df: pd.DataFrame,
    *,
    entity_key_col: str = "student_id",
    feature_time_col: str = "feature_time",
    available_time_col: str = "available_time",
    feature_cols: tuple[str, ...] = ("prev_sem_approved_ratio", "prev_sem_avg_grade"),
) -> pd.DataFrame:
    required = [entity_key_col, feature_time_col, available_time_col, *feature_cols]
    missing = [col for col in required if col not in history_df.columns]
    if missing:
        raise ValueError(f"Missing required history columns: {missing}")

    df = history_df.copy()
    if df[entity_key_col].isna().any() or (df[entity_key_col].astype(str).str.strip() == "").any():
        raise ValueError(f"Null or empty '{entity_key_col}' found in history")

    df[feature_time_col] = parse_utc_series(df[feature_time_col], feature_time_col)
    df[available_time_col] = parse_utc_series(df[available_time_col], available_time_col)

    dup_mask = df.duplicated(subset=[entity_key_col, feature_time_col, available_time_col], keep=False)
    if dup_mask.any():
        raise ValueError(
            f"Duplicate history records found for ({entity_key_col}, {feature_time_col}, {available_time_col})"
        )

    return df

def validate_inputs_before_join(
    entities_df: pd.DataFrame,
    history_df: pd.DataFrame,
    contract: dict[str, Any] | None = None,
) -> tuple[pd.DataFrame, pd.DataFrame]:
    cfg = contract or {}
    entity_key = str(cfg.get("entity_key", "student_id"))
    request_id_col = str(cfg.get("request_id_col", "request_id"))
    ts_cfg = cfg.get("timestamps", {})
    event_time_col = str(ts_cfg.get("event_time", {}).get("column", "event_time"))
    feature_time_col = str(ts_cfg.get("feature_time", {}).get("column", "feature_time"))
    available_time_col = str(ts_cfg.get("available_time", {}).get("column", "available_time"))
    feature_cols = tuple(item["name"] for item in cfg.get("features", []) if "name" in item) or (
        "prev_sem_approved_ratio",
        "prev_sem_avg_grade",
    )

    clean_entities = validate_entities_df(
        entities_df,
        request_id_col=request_id_col,
        entity_key_col=entity_key,
        event_time_col=event_time_col,
    )
    clean_history = validate_history_df(
        history_df,
        entity_key_col=entity_key,
        feature_time_col=feature_time_col,
        available_time_col=available_time_col,
        feature_cols=feature_cols,
    )
    return clean_entities, clean_history
