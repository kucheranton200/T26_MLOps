"""Unit and end-to-end tests for `mlops_project.students.registry` `register` (Lab 10).

Kept separate from `tests/test_students_registry.py` (owned by @kucheranton200).
"""

from __future__ import annotations

import importlib.util
import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

from mlops_project.students.registry import (
    DEFAULT_MODEL_NAME,
    REQUIRED_TAGS,
    build_safe_input_example,
    compute_file_sha256,
    load_quality_summary,
    normalize_relative_path,
    validate_candidate_manifest,
    validate_tags,
)


def _valid_tags() -> dict[str, str]:
    return {
        "validation_status": "passed",
        "source_commit": "a" * 40,
        "data_sha256": "b" * 64,
        "quality_report": "reports/prefect/lr9-success/04-evaluation.json",
        "owner_team": "team-2",
        "release_status": "candidate",
    }


def test_build_safe_input_example_shapes() -> None:
    early = build_safe_input_example(6)
    assert early.shape == (2, 6)

    late = build_safe_input_example(12)
    assert late.shape == (2, 12)

    with pytest.raises(ValueError, match="Unsupported model feature count"):
        build_safe_input_example(5)


def test_load_quality_summary_accepts_valid_and_rejects_failed(tmp_path: Path) -> None:
    lr4_report = tmp_path / "metrics.json"
    lr4_report.write_text(json.dumps({"macro_f1": 0.738775}), encoding="utf-8")
    assert load_quality_summary(lr4_report)["macro_f1"] == pytest.approx(0.738775)

    lr9_ok = tmp_path / "04-evaluation.json"
    lr9_ok.write_text(json.dumps({"macro_f1": 0.75, "passed": True}), encoding="utf-8")
    assert load_quality_summary(lr9_ok)["passed"] is True

    lr9_fail = tmp_path / "04-evaluation-fail.json"
    lr9_fail.write_text(json.dumps({"macro_f1": 0.25, "passed": False}), encoding="utf-8")
    with pytest.raises(ValueError, match="did not pass gate"):
        load_quality_summary(lr9_fail)

    bad_range = tmp_path / "bad.json"
    bad_range.write_text(json.dumps({"macro_f1": 1.5}), encoding="utf-8")
    with pytest.raises(ValueError, match="Invalid macro_f1"):
        load_quality_summary(bad_range)


def test_validate_tags_enforces_schema_and_safety() -> None:
    cleaned = validate_tags(_valid_tags())
    assert set(REQUIRED_TAGS).issubset(cleaned.keys())

    with pytest.raises(ValueError, match="Missing required registry tags"):
        validate_tags({k: v for k, v in _valid_tags().items() if k != "data_sha256"})

    with pytest.raises(ValueError, match="Invalid source_commit SHA-1"):
        validate_tags({**_valid_tags(), "source_commit": "abc123"})

    with pytest.raises(ValueError, match="Invalid data_sha256 SHA-256"):
        validate_tags({**_valid_tags(), "data_sha256": "deadbeef"})

    with pytest.raises(ValueError, match="Local absolute path forbidden"):
        validate_tags({**_valid_tags(), "quality_report": r"C:\Users\student\report.json"})

    with pytest.raises(ValueError, match="Potential secret detected"):
        validate_tags({**_valid_tags(), "validation_status": "ghp_secret123456"})


def test_normalize_relative_path(tmp_path: Path) -> None:
    assert normalize_relative_path(r"reports\prefect\04-evaluation.json") == (
        "reports/prefect/04-evaluation.json"
    )

    nested = tmp_path / "reports" / "eval.json"
    nested.parent.mkdir(parents=True)
    nested.write_text("{}", encoding="utf-8")
    assert normalize_relative_path(nested, base_dir=tmp_path) == "reports/eval.json"

    with pytest.raises(ValueError, match="outside workspace"):
        normalize_relative_path(tmp_path / "outside.json", base_dir=tmp_path / "subdir")


def test_compute_file_sha256_and_manifest_validation(tmp_path: Path) -> None:
    sample = tmp_path / "data.csv"
    sample.write_text("Age,Target\n20,2\n", encoding="utf-8")
    digest = compute_file_sha256(sample)
    assert len(digest) == 64

    manifest = {
        "model_name": DEFAULT_MODEL_NAME,
        "version": "1",
        "alias": "candidate",
        "tags": _valid_tags(),
    }
    validate_candidate_manifest(manifest)

    with pytest.raises(ValueError, match="Deprecated or invalid alias"):
        validate_candidate_manifest({**manifest, "alias": "Staging"})


def test_register_candidate_cli_end_to_end(tmp_path: Path) -> None:
    if importlib.util.find_spec("mlflow") is None:
        pytest.skip("mlflow is not installed")

    # Run in an isolated subprocess so SQLite handles close cleanly on Windows
    script = f"""
import json
from pathlib import Path
import numpy as np
import skops.io as sio
from mlflow.tracking import MlflowClient
import mlflow.sklearn
from sklearn.linear_model import LogisticRegression
from mlops_project.students.registry import main as registry_main

work = Path({str(tmp_path)!r})
X = np.array([
    [18, 1, 1, 0, 120, 125],
    [20, 0, 1, 1, 140, 145],
    [22, 1, 0, 0, 110, 115],
    [19, 0, 1, 1, 150, 155],
    [21, 1, 1, 0, 130, 132],
    [23, 0, 0, 1, 115, 118],
], dtype=float)
y = np.array([0, 2, 1, 2, 1, 0], dtype=int)
clf = LogisticRegression(max_iter=500).fit(X, y)

model_path = work / "model.skops"
sio.dump(clf, model_path)

report_dir = work / "reports" / "prefect" / "lr9-success"
report_dir.mkdir(parents=True)
report_path = report_dir / "04-evaluation.json"
report_path.write_text(json.dumps({{"macro_f1": 0.738775, "passed": True}}), encoding="utf-8")

data_path = work / "students_sample.csv"
data_path.write_text("Age,Target\\n20,2\\n", encoding="utf-8")

db_path = work / "mlflow.db"
tracking_uri = f"sqlite:///{{db_path.as_posix()}}"
out_manifest = work / "reports" / "registry" / "lr10-candidate-a.json"

rc = registry_main([
    "register",
    "--model", str(model_path),
    "--quality-report", "reports/prefect/lr9-success/04-evaluation.json",
    "--data", str(data_path),
    "--source-commit", "{'a' * 40}",
    "--tracking-uri", tracking_uri,
    "--output", str(out_manifest),
])
assert rc == 0, f"CLI returned {{rc}}"

manifest = json.loads(out_manifest.read_text(encoding="utf-8"))
assert manifest["model_name"] == {DEFAULT_MODEL_NAME!r}
assert manifest["alias"] == "candidate"
assert manifest["version"] == "1"
assert manifest["tags"]["owner_team"] == "team-2"
assert manifest["tags"]["release_status"] == "candidate"
assert len(manifest["model_sha256"]) == 64

client = MlflowClient(tracking_uri=tracking_uri)
mv_by_alias = client.get_model_version_by_alias({DEFAULT_MODEL_NAME!r}, "candidate")
assert str(mv_by_alias.version) == manifest["version"]
assert mv_by_alias.run_id == manifest["run_id"]
for key in {REQUIRED_TAGS!r}:
    assert mv_by_alias.tags.get(key) == manifest["tags"][key]

mlflow.set_tracking_uri(tracking_uri)
loaded = mlflow.sklearn.load_model(f"models:/{{{DEFAULT_MODEL_NAME!r}}}@candidate")
preds = loaded.predict(X[:2])
assert preds.shape == (2,)
assert set(int(p) for p in preds).issubset({{0, 1, 2}})
"""
    env = dict(os.environ)
    env["MLFLOW_DISABLE_AGENT_HINT"] = "1"
    proc = subprocess.run(
        [sys.executable, "-c", script],
        cwd=str(tmp_path),
        env=env,
        capture_output=True,
        text=True,
        check=False,
    )
    assert proc.returncode == 0, f"STDOUT:\n{proc.stdout}\nSTDERR:\n{proc.stderr}"
