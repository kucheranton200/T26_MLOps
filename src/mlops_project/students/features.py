"""Point-in-time feature join and leakage audit for student dropout (Lab 13).

Implements:
- `naive_latest_join`: intentionally leaky latest-by-student join for comparison
- `point_in_time_join`: strict as-of join enforcing
  `feature_time <= event_time`, `available_time <= event_time`, and `0 <= age <= TTL`
- `compute_leakage_audit`: quantifies leakage rows, coverage, and max feature age
- CLI: `python -m mlops_project.students.features --entities ... --history ... \
        --contract ... --output-dir ...`
"""

from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime
from pathlib import Path
from typing import Any

import pandas as pd

FEATURE_COLUMNS = ("prev_sem_approved_ratio", "prev_sem_avg_grade")
DEFAULT_TTL_HOURS = 48.0

# ---------- helpers ---------------------------------------------------------


def _parse_utc(ts: str | datetime) -> datetime:
    if isinstance(ts, datetime):
        dt = ts
    else:
        s = str(ts).strip()
        if s.endswith("Z"):
            s = s[:-1] + "+00:00"
        dt = datetime.fromisoformat(s)
    if dt.tzinfo is None:
        raise ValueError(f"Timestamp must be timezone-aware (UTC): {ts!r}")
    return dt


def _to_iso(ts: Any) -> str | None:
    if ts is None:
        return None
    if isinstance(ts, pd.Timestamp):
        return ts.tz_convert("UTC").isoformat() if ts.tz else ts.isoformat() + "+00:00"
    return str(ts)


def _validate_inputs(entities: list[dict[str, Any]], history: list[dict[str, Any]]) -> None:
    seen_requests: set[str] = set()
    for row in entities:
        req_id = str(row["request_id"])
        if req_id in seen_requests:
            raise ValueError(f"Duplicate request_id in entities: {req_id!r}")
        seen_requests.add(req_id)
        _parse_utc(row["event_time"])

    seen_hist: set[tuple[str, str]] = set()
    for row in history:
        key = (str(row["student_id"]), str(row["feature_time"]))
        if key in seen_hist:
            raise ValueError(f"Duplicate history record for {key!r}")
        seen_hist.add(key)
        _parse_utc(row["feature_time"])
        _parse_utc(row["available_time"])


# ---------- joins -----------------------------------------------------------


def naive_latest_join(entities, history):
    """Join each entity with the globally latest history row (leaky baseline)."""
    _validate_inputs(entities, history)
    latest_by_student: dict[str, dict[str, Any]] = {}
    for h in history:
        sid = str(h["student_id"])
        cur_ft = _parse_utc(h["feature_time"])
        prev = latest_by_student.get(sid)
        if prev is None or cur_ft > _parse_utc(prev["feature_time"]):
            latest_by_student[sid] = h

    joined: list[dict[str, Any]] = []
    for ent in entities:
        sid = str(ent["student_id"])
        match = latest_by_student.get(sid)
        out = {
            "request_id": str(ent["request_id"]),
            "student_id": sid,
            "event_time": _to_iso(ent["event_time"]),
            "feature_time": _to_iso(match["feature_time"]) if match else None,
            "available_time": _to_iso(match["available_time"]) if match else None,
        }
        for col in FEATURE_COLUMNS:
            out[col] = match[col] if match else None
        joined.append(out)
    return joined


def point_in_time_join(
    entities,
    history,
    ttl_hours: float = DEFAULT_TTL_HOURS,
    enforce_feature_time: bool = True,
    enforce_available_time: bool = True,
):
    """Perform strict point-in-time join returning 1 row per `request_id`."""
    _validate_inputs(entities, history)
    if ttl_hours <= 0:
        raise ValueError(f"ttl_hours must be > 0, got {ttl_hours}")

    by_student: dict[str, list[dict[str, Any]]] = {}
    for h in history:
        by_student.setdefault(str(h["student_id"]), []).append(h)

    joined: list[dict[str, Any]] = []
    for ent in entities:
        sid = str(ent["student_id"])
        event_dt = _parse_utc(ent["event_time"])
        candidates: list[tuple[datetime, float, dict[str, Any]]] = []

        for h in by_student.get(sid, []):
            feat_dt = _parse_utc(h["feature_time"])
            avail_dt = _parse_utc(h["available_time"])
            if enforce_feature_time and feat_dt > event_dt:
                continue
            if enforce_available_time and avail_dt > event_dt:
                continue
            age_hours = (event_dt - feat_dt).total_seconds() / 3600.0
            if enforce_feature_time and age_hours > ttl_hours:
                continue
            candidates.append((feat_dt, age_hours, h))

        best = None
        best_age = None
        if candidates:
            candidates.sort(key=lambda item: item[0], reverse=True)
            _, best_age, best = candidates[0]

        out = {
            "request_id": str(ent["request_id"]),
            "student_id": sid,
            "event_time": _to_iso(ent["event_time"]),
            "feature_time": _to_iso(best["feature_time"]) if best else None,
            "available_time": _to_iso(best["available_time"]) if best else None,
            "feature_age_hours": round(best_age, 4) if best_age is not None else None,
        }
        for col in FEATURE_COLUMNS:
            out[col] = best[col] if best else None
        joined.append(out)
    return joined


def _count_leakage_rows(rows: list[dict[str, Any]]) -> int:
    leaks = 0
    for r in rows:
        if r.get("feature_time") is None:
            continue
        event_dt = _parse_utc(r["event_time"])
        feat_dt = _parse_utc(r["feature_time"])
        avail_dt = _parse_utc(r["available_time"])
        if feat_dt > event_dt or avail_dt > event_dt:
            leaks += 1
    return leaks


# ---------- audit -----------------------------------------------------------


def _age_histogram(ages: list[float], bins: list[float] | None = None) -> dict[str, int]:
    """Coarse histogram of feature ages in hours (for evidence in audit.json)."""
    if bins is None:
        bins = [0.0, 6.0, 12.0, 24.0, 48.0, 72.0, float("inf")]
    counts: dict[str, int] = {}
    for i in range(len(bins) - 1):
        lo, hi = bins[i], bins[i + 1]
        label = f"[{lo:g}, {hi:g})"
        counts[label] = 0
    for age in ages:
        for i in range(len(bins) - 1):
            lo, hi = bins[i], bins[i + 1]
            if lo <= age < hi:
                counts[f"[{lo:g}, {hi:g})"] += 1
                break
    return counts


def compute_leakage_audit(
    entities: list[dict[str, Any]],
    naive_rows: list[dict[str, Any]],
    pit_rows: list[dict[str, Any]],
    contract: dict[str, Any] | None = None,
    ttl_hours: float = DEFAULT_TTL_HOURS,
) -> dict[str, Any]:
    """Quantify leakage rows, coverage (num/den), feature age distribution, status."""
    total = len(entities)
    covered = sum(1 for r in pit_rows if r.get("feature_time") is not None)
    ages = [
        float(r["feature_age_hours"]) for r in pit_rows if r.get("feature_age_hours") is not None
    ]

    # rows that PIT join changed relative to the leaky baseline
    changed = 0
    for n, p in zip(naive_rows, pit_rows):
        if n.get("feature_time") != p.get("feature_time"):
            changed += 1
            continue
        if any(n.get(c) != p.get(c) for c in FEATURE_COLUMNS):
            changed += 1

    naive_leak = _count_leakage_rows(naive_rows)
    pit_leak = _count_leakage_rows(pit_rows)
    max_age = max(ages) if ages else None
    min_age = min(ages) if ages else None
    stale_rows = sum(1 for a in ages if a > ttl_hours)
    negative_age_rows = sum(1 for a in ages if a < 0)

    coverage_value = round(covered / total, 6) if total else 0.0

    status = "pass"
    reasons: list[str] = []
    if total == 0:
        status, reasons = "fail", ["no_entities"]
    if pit_leak > 0:
        status = "fail"
        reasons.append(f"point_in_time_leakage_rows={pit_leak}")
    if stale_rows > 0:
        status = "fail"
        reasons.append(f"stale_rows={stale_rows}")
    if negative_age_rows > 0:
        status = "fail"
        reasons.append(f"negative_age_rows={negative_age_rows}")
    if coverage_value < 1.0:
        reasons.append(f"coverage_lt_1.0 ({covered}/{total})")

    return {
        "contract_version": (contract or {}).get("version"),
        "ttl_hours": ttl_hours,
        "total_entities": total,
        "naive_leakage_rows": naive_leak,
        "point_in_time_leakage_rows": pit_leak,
        "rows_changed_vs_naive": changed,
        "coverage": coverage_value,
        "coverage_numerator": covered,
        "coverage_denominator": total,
        "coverage_missing": total - covered,
        "max_feature_age_hours": max_age,
        "min_feature_age_hours": min_age,
        "stale_rows": stale_rows,
        "negative_age_rows": negative_age_rows,
        "feature_age_histogram": _age_histogram(ages),
        "status": status,
        "status_reasons": reasons,
    }


# ---------- IO --------------------------------------------------------------


def _load_contract(path: Path) -> dict[str, Any]:
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def _write_json(path: Path, data: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2, default=str)


def _write_csv(path: Path, rows: list[dict[str, Any]], columns: list[str] | None = None) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    df = pd.DataFrame(rows)
    if columns:
        ordered = [c for c in columns if c in df.columns]
        rest = [c for c in df.columns if c not in ordered]
        df = df[ordered + rest]
    df.to_csv(path, index=False)


# ---------- CLI -------------------------------------------------------------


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

    dup_mask = df.duplicated(
        subset=[entity_key_col, feature_time_col, available_time_col], keep=False
    )
    if dup_mask.any():
        raise ValueError(
            f"Duplicate history records found for "
            f"({entity_key_col}, {feature_time_col}, {available_time_col})"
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


def build_arg_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog="python -m mlops_project.students.features",
        description="Point-in-time feature join + leakage/coverage audit (Lab 13).",
    )
    p.add_argument("--entities", required=True)
    p.add_argument("--history", required=True)
    p.add_argument("--contract", required=True)
    p.add_argument("--output-dir", required=True)
    p.add_argument(
        "--ttl-hours",
        type=float,
        default=None,
        help="Override TTL (hours). Default: contract.ttl_hours or 48.",
    )
    p.add_argument(
        "--no-feature-time",
        action="store_true",
        help="Disable feature_time <= event_time filter (negative test).",
    )
    p.add_argument(
        "--no-available-time",
        action="store_true",
        help="Disable available_time <= event_time filter (negative test).",
    )
    return p


def _resolve_contract_columns(contract: dict[str, Any]):
    ts_cfg = contract.get("timestamps", {}) or {}
    return {
        "entity_key": str(contract.get("entity_key", "student_id")),
        "request_id_col": str(contract.get("request_id_col", "request_id")),
        "event_time_col": str(ts_cfg.get("event_time", {}).get("column", "event_time")),
        "feature_time_col": str(ts_cfg.get("feature_time", {}).get("column", "feature_time")),
        "available_time_col": str(ts_cfg.get("available_time", {}).get("column", "available_time")),
        "feature_cols": tuple(
            item["name"]
            for item in contract.get("features", [])
            if isinstance(item, dict) and "name" in item
        )
        or FEATURE_COLUMNS,
    }


def main(argv: list[str] | None = None) -> int:
    args = build_arg_parser().parse_args(argv)
    out_dir = Path(args.output_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    contract = _load_contract(Path(args.contract))
    cols = _resolve_contract_columns(contract)

    ttl = (
        args.ttl_hours
        if args.ttl_hours is not None
        else float(contract.get("ttl_hours", DEFAULT_TTL_HOURS))
    )

    entities_df = pd.read_csv(args.entities)
    history_df = pd.read_csv(args.history)

    clean_entities_df, clean_history_df = validate_inputs_before_join(
        entities_df, history_df, contract
    )

    # rename to canonical names for the join core
    rename: dict[str, str] = {}
    if cols["entity_key"] != "student_id":
        rename[cols["entity_key"]] = "student_id"
    if cols["request_id_col"] != "request_id":
        rename[cols["request_id_col"]] = "request_id"
    if cols["event_time_col"] != "event_time":
        rename[cols["event_time_col"]] = "event_time"
    if cols["feature_time_col"] != "feature_time":
        rename[cols["feature_time_col"]] = "feature_time"
    if cols["available_time_col"] != "available_time":
        rename[cols["available_time_col"]] = "available_time"
    for src, dst in zip(cols["feature_cols"], FEATURE_COLUMNS):
        if src != dst and src in clean_history_df.columns and dst not in clean_history_df.columns:
            rename[src] = dst

    clean_entities_df = clean_entities_df.rename(columns=rename)
    clean_history_df = clean_history_df.rename(columns=rename)

    entities = clean_entities_df.to_dict(orient="records")
    history = clean_history_df.to_dict(orient="records")

    naive_rows = naive_latest_join(entities, history)
    pit_rows = point_in_time_join(
        entities,
        history,
        ttl_hours=ttl,
        enforce_feature_time=not args.no_feature_time,
        enforce_available_time=not args.no_available_time,
    )

    audit = compute_leakage_audit(entities, naive_rows, pit_rows, contract=contract, ttl_hours=ttl)

    pit_cols = [
        "request_id",
        "student_id",
        "event_time",
        "feature_time",
        "available_time",
        "feature_age_hours",
        *FEATURE_COLUMNS,
    ]
    naive_cols = [
        "request_id",
        "student_id",
        "event_time",
        "feature_time",
        "available_time",
        *FEATURE_COLUMNS,
    ]

    _write_csv(out_dir / "naive.csv", naive_rows, columns=naive_cols)
    _write_csv(out_dir / "point-in-time.csv", pit_rows, columns=pit_cols)
    _write_json(out_dir / "audit.json", audit)

    return 0 if audit["status"] == "pass" else 1


if __name__ == "__main__":
    sys.exit(main())
