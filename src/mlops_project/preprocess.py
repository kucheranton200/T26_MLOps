"""Preprocessing stage: clean raw data and create target label.

Supports two modes (driven by params.yaml):
- threshold mode: binary label = 1 if target_col > target_threshold else 0
  (used for e.g. flight-delay dataset with raw ArrDelay)
- direct mode: label = target_col as-is, no transformation
  (used for multiclass targets, e.g. student Target in {0, 1, 2}).
  Enabled by omitting `target_threshold` or setting it to null.

Usage:
    python -m mlops_project.preprocess --config params.yaml
"""

from __future__ import annotations

import argparse
import csv
import json
import sys
from pathlib import Path

import yaml


def load_params(config_path: str | Path) -> dict:
    """Load YAML params file and return the 'prepare' section."""
    with open(config_path, encoding="utf-8") as f:
        return yaml.safe_load(f)


def preprocess(params: dict) -> None:
    """Run the preprocessing stage.

    Reads raw CSV, applies cleaning rules, creates the target label
    and writes processed CSV. The source target column is NOT included
    in the output features to prevent leakage.
    """
    cfg = params["prepare"]
    input_path = Path(cfg["input_data"])
    output_path = Path(cfg["output_data"])
    target_col: str = cfg["target_col"]
    # None => target used directly (multiclass), int => binary thresholding
    target_threshold: int | None = cfg.get("target_threshold")
    if target_threshold is not None:
        target_threshold = int(target_threshold)
    feature_cols: list[str] = list(cfg["feature_cols"])
    drop_duplicates: bool = bool(cfg.get("drop_duplicates", True))

    if not input_path.exists():
        sys.exit(f"ERROR: input file not found: {input_path}")

    # Read raw CSV
    with open(input_path, newline="", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        rows = list(reader)

    if not rows:
        sys.exit("ERROR: input CSV is empty")

    # Validate required columns are present
    required = feature_cols + [target_col]
    missing = [c for c in required if c not in rows[0]]
    if missing:
        sys.exit(f"ERROR: missing columns in input data: {missing}")

    # Drop duplicates if configured (based on features + target)
    if drop_duplicates:
        seen: set[tuple] = set()
        unique_rows: list[dict] = []
        for row in rows:
            key = tuple(row[c] for c in required)
            if key not in seen:
                seen.add(key)
                unique_rows.append(row)
        rows = unique_rows

    # Build processed records: features + label
    # IMPORTANT: target_col is NOT a feature — it is only used to derive the label.
    processed: list[dict] = []
    for row in rows:
        try:
            raw_target = int(row[target_col])
            if target_threshold is None:
                # Direct mode: keep multiclass target as-is
                label = raw_target
            else:
                # Threshold mode: binary label
                label = 1 if raw_target > target_threshold else 0
            record: dict[str, object] = {col: int(row[col]) for col in feature_cols}
            record["label"] = label
            processed.append(record)
        except (ValueError, KeyError) as exc:
            # Skip malformed rows with a warning
            print(f"WARNING: skipping malformed row {row}: {exc}", file=sys.stderr)

    if not processed:
        sys.exit("ERROR: no valid rows after preprocessing")

    # Ensure output directory exists
    output_path.parent.mkdir(parents=True, exist_ok=True)

    # Write processed CSV (LF line endings, UTF-8)
    fieldnames = feature_cols + ["label"]
    with open(output_path, "w", newline="\n", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(processed)

    print(f"Preprocess: {len(processed)} rows -> {output_path}")

    # Class distribution works for both binary and multiclass
    class_counts: dict[int, int] = {}
    for r in processed:
        label = int(r["label"])
        class_counts[label] = class_counts.get(label, 0) + 1

    # Write a brief summary alongside
    summary = {
        "stage": "preprocess",
        "input": str(input_path),
        "output": str(output_path),
        "rows_in": len(rows),
        "rows_out": len(processed),
        "target_col": target_col,
        "target_mode": "threshold" if target_threshold is not None else "direct",
        "target_threshold": target_threshold,
        "class_distribution": dict(sorted(class_counts.items())),
    }
    summary_path = output_path.parent / "preprocess_summary.json"
    with open(summary_path, "w", encoding="utf-8") as f:
        json.dump(summary, f, indent=2, ensure_ascii=False)
        f.write("\n")


def main() -> None:
    parser = argparse.ArgumentParser(description="Preprocessing stage")
    parser.add_argument("--config", default="params.yaml", help="Path to params.yaml")
    args = parser.parse_args()
    params = load_params(args.config)
    preprocess(params)


if __name__ == "__main__":
    main()
