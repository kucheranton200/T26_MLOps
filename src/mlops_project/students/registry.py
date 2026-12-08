"""MLflow Model Registry CLI for student dropout classifier (Lab 10, variant 10).

Implements the `register` command for `@Z0rko32` (Registry CLI `register` owner):
- loads a validated `skops` model (pickle is forbidden);
- verifies evaluation summary (`macro_f1`, `passed`), `data_sha256`, and `source_commit`;
- constructs a safe synthetic input example (6 early features, no PII) and MLflow signature;
- logs the model to MLflow Registry (`skops` serialization) and sets the 6 required
  version tags plus the `candidate` alias (deprecated stages are never used);
- writes the candidate manifest JSON (`reports/registry/lr10-candidate-<a|b>.json`).

Usage:
    python -m mlops_project.students.registry register \
        --model students/models/model.skops \
        --quality-report students/reports/metrics.json \
        --data data/students_sample.csv \
        --tracking-uri sqlite:///mlflow.db \
        --output reports/registry/lr10-candidate-a.json
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import subprocess
import sys
from pathlib import Path
from typing import Any

import numpy as np

from mlops_project.students.evaluate import _load_skops
from mlops_project.students.preprocess import DEFAULT_EARLY_FEATURES, DEFAULT_LATE_FEATURES

DEFAULT_MODEL_NAME = "team-2-students-dropout-classifier"
DEFAULT_EXPERIMENT_NAME = "students-dropout-registry"
DEFAULT_OWNER_TEAM = "team-2"
DEFAULT_TRACKING_URI = "sqlite:///mlflow.db"
DEFAULT_DATA_PATH = "data/students_sample.csv"

REQUIRED_TAGS = (
    "validation_status",
    "source_commit",
    "data_sha256",
    "quality_report",
    "owner_team",
    "release_status",
)
ALLOWED_ALIASES = ("candidate", "champion")
ALLOWED_RELEASE_STATUSES = ("candidate", "approved", "rolled_back")

_SHA1_RE = re.compile(r"^[0-9a-f]{40}$")
_SHA256_RE = re.compile(r"^[0-9a-f]{64}$")
_WIN_ABS_RE = re.compile(r"^[A-Za-z]:[\\/]")
_SECRET_TOKEN_RE = re.compile(r"(ghp_|gho_|sk-|AKIA|Bearer\s+)", re.IGNORECASE)

# Safe synthetic rows for the 6 early features:
# [Age, Gender, DaytimeAttendance, Scholarship, PrevGrade, AdmissionGrade]
_SAFE_EARLY_ROWS = [
    [19.0, 0.0, 1.0, 1.0, 135.0, 140.0],
    [22.0, 1.0, 0.0, 0.0, 118.0, 122.0],
]
# Extra 6 synthetic semester features if a `late` model (12 features) is registered:
# [Sem1Enrolled, Sem1Approved, Sem1Grade, Sem2Enrolled, Sem2Approved, Sem2Grade]
_SAFE_LATE_SUFFIX = [
    [6.0, 5.0, 13.0, 6.0, 5.0, 13.0],
    [6.0, 2.0, 10.0, 6.0, 1.0, 9.0],
]


def compute_file_sha256(path: str | Path) -> str:
    """Compute lowercase SHA-256 hex digest of a file."""
    file_path = Path(path)
    if not file_path.exists():
        raise FileNotFoundError(f"File not found for SHA-256: {file_path}")
    digest = hashlib.sha256()
    with open(file_path, "rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            digest.update(chunk)
    return digest.hexdigest()


def resolve_git_commit(repo_root: Path | None = None) -> str:
    """Resolve current full 40-char git HEAD commit SHA."""
    cmd = ["git", "rev-parse", "HEAD"]
    proc = subprocess.run(
        cmd,
        cwd=str(repo_root) if repo_root else None,
        capture_output=True,
        text=True,
        check=False,
    )
    sha = proc.stdout.strip().lower()
    if proc.returncode != 0 or not _SHA1_RE.match(sha):
        raise ValueError(
            "Unable to resolve full 40-char git commit SHA; pass --source-commit explicitly"
        )
    return sha


def normalize_relative_path(path: str | Path, base_dir: Path | None = None) -> str:
    """Convert a path to a clean relative POSIX path without local absolute prefixes."""
    raw = str(path).strip()
    if not raw:
        raise ValueError("Path must not be empty")
    candidate = Path(raw)
    if candidate.is_absolute():
        root = (base_dir or Path.cwd()).resolve()
        try:
            rel = candidate.resolve().relative_to(root)
        except ValueError as exc:
            raise ValueError(
                f"Absolute path outside workspace is forbidden in registry tags: {raw!r}"
            ) from exc
        normalized = rel.as_posix()
    else:
        normalized = raw.replace("\\", "/").lstrip("./")

    if not normalized or normalized.startswith("/") or _WIN_ABS_RE.match(normalized):
        raise ValueError(f"Tag path must be relative, got: {raw!r}")
    return normalized


def build_safe_input_example(n_features: int = len(DEFAULT_EARLY_FEATURES)) -> np.ndarray:
    """Build a safe synthetic input example without PII or future leakage."""
    if n_features == len(DEFAULT_EARLY_FEATURES):
        return np.asarray(_SAFE_EARLY_ROWS, dtype=float)
    if n_features == len(DEFAULT_LATE_FEATURES):
        combined = [a + b for a, b in zip(_SAFE_EARLY_ROWS, _SAFE_LATE_SUFFIX, strict=True)]
        return np.asarray(combined, dtype=float)
    raise ValueError(
        f"Unsupported model feature count {n_features}: "
        f"expected {len(DEFAULT_EARLY_FEATURES)} (early) or {len(DEFAULT_LATE_FEATURES)} (late)"
    )


def load_quality_summary(report_path: str | Path) -> dict[str, Any]:
    """Load and validate evaluation summary JSON (LR4 metrics.json or LR9 04-evaluation.json)."""
    path = Path(report_path)
    if not path.exists():
        raise FileNotFoundError(f"Quality report not found: {path}")

    data = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        raise TypeError(f"Quality report must be a JSON object: {path}")

    if "macro_f1" not in data:
        raise ValueError(f"Quality report missing required 'macro_f1' field: {path}")
    macro_f1 = float(data["macro_f1"])
    if not (0.0 <= macro_f1 <= 1.0):
        raise ValueError(f"Invalid macro_f1={macro_f1!r} in {path} (expected [0.0, 1.0])")

    if "passed" in data and data["passed"] is not True:
        raise ValueError(
            f"Quality report {path} did not pass gate (passed={data['passed']!r}); "
            "refusing to register failed candidate"
        )

    return data


def validate_tags(tags: dict[str, str]) -> dict[str, str]:
    """Validate the 6 required registry version tags for schema and secret/path safety."""
    if not isinstance(tags, dict):
        raise TypeError("Registry tags must be a dict")

    missing = [key for key in REQUIRED_TAGS if not str(tags.get(key, "")).strip()]
    if missing:
        raise ValueError(f"Missing required registry tags: {missing}")

    cleaned: dict[str, str] = {}
    for key, val in tags.items():
        text = str(val).strip()
        if _SECRET_TOKEN_RE.search(text):
            raise ValueError(f"Potential secret detected in tag {key!r}")
        if _WIN_ABS_RE.match(text) or text.startswith(("/Users/", "/home/", "/root/")):
            raise ValueError(f"Local absolute path forbidden in tag {key!r}: {text!r}")
        cleaned[key] = text

    if not _SHA1_RE.match(cleaned["source_commit"]):
        raise ValueError(f"Invalid source_commit SHA-1: {cleaned['source_commit']!r}")
    if not _SHA256_RE.match(cleaned["data_sha256"]):
        raise ValueError(f"Invalid data_sha256 SHA-256: {cleaned['data_sha256']!r}")
    if cleaned["owner_team"] != DEFAULT_OWNER_TEAM:
        raise ValueError(f"Unexpected owner_team: {cleaned['owner_team']!r}")
    if cleaned["release_status"] not in ALLOWED_RELEASE_STATUSES:
        raise ValueError(f"Invalid release_status: {cleaned['release_status']!r}")

    return cleaned


def validate_candidate_manifest(manifest: dict[str, Any]) -> None:
    """Validate candidate manifest schema before writing to disk."""
    if manifest.get("model_name") != DEFAULT_MODEL_NAME:
        raise ValueError(f"Unexpected model_name: {manifest.get('model_name')!r}")
    if manifest.get("alias") not in ALLOWED_ALIASES:
        raise ValueError(f"Deprecated or invalid alias: {manifest.get('alias')!r}")
    if not str(manifest.get("version", "")).strip():
        raise ValueError("Manifest missing model version")
    validate_tags(manifest["tags"])


def register_candidate(
    model_path: str | Path,
    quality_report_path: str | Path,
    *,
    tracking_uri: str = DEFAULT_TRACKING_URI,
    model_name: str = DEFAULT_MODEL_NAME,
    experiment_name: str = DEFAULT_EXPERIMENT_NAME,
    data_path: str | Path | None = DEFAULT_DATA_PATH,
    data_sha256: str | None = None,
    source_commit: str | None = None,
    validation_status: str = "passed",
    owner_team: str = DEFAULT_OWNER_TEAM,
    output_path: str | Path | None = None,
    workspace_root: Path | None = None,
) -> dict[str, Any]:
    """Register a validated skops model as a `candidate` in MLflow Model Registry."""
    import mlflow
    from mlflow.models import infer_signature
    from mlflow.tracking import MlflowClient

    m_path = Path(model_path)
    if not m_path.exists():
        raise FileNotFoundError(f"Model artifact not found: {m_path}")

    model = _load_skops(m_path)
    model_sha256 = compute_file_sha256(m_path)
    summary = load_quality_summary(quality_report_path)
    macro_f1 = round(float(summary["macro_f1"]), 6)

    resolved_data_sha = (
        data_sha256.strip().lower()
        if data_sha256
        else compute_file_sha256(data_path or DEFAULT_DATA_PATH)
    )
    resolved_commit = (
        source_commit.strip().lower() if source_commit else resolve_git_commit(workspace_root)
    )
    rel_quality_report = normalize_relative_path(quality_report_path, base_dir=workspace_root)

    tags = validate_tags(
        {
            "validation_status": validation_status,
            "source_commit": resolved_commit,
            "data_sha256": resolved_data_sha,
            "quality_report": rel_quality_report,
            "owner_team": owner_team,
            "release_status": "candidate",
        }
    )

    n_features = int(getattr(model, "n_features_in_", len(DEFAULT_EARLY_FEATURES)))
    input_example = build_safe_input_example(n_features=n_features)
    sample_pred = np.asarray(model.predict(input_example), dtype=int)
    signature = infer_signature(input_example, sample_pred)

    mlflow.set_tracking_uri(tracking_uri)
    mlflow.set_experiment(experiment_name)
    client = MlflowClient(tracking_uri=tracking_uri)

    with mlflow.start_run(run_name="lr10-register-candidate") as run:
        mlflow.log_metric("macro_f1", macro_f1)
        mlflow.log_param("model_sha256", model_sha256)
        mlflow.log_param("n_features", n_features)
        model_info = mlflow.sklearn.log_model(
            model,
            name="model",
            serialization_format="skops",
            signature=signature,
            input_example=input_example,
            registered_model_name=model_name,
        )
        run_id = run.info.run_id

    version = str(model_info.registered_model_version)
    if not version or version == "None":
        versions = client.search_model_versions(f"name='{model_name}'")
        matching = [mv for mv in versions if mv.run_id == run_id]
        if not matching:
            raise RuntimeError(f"Registered model version not found for run_id={run_id}")
        version = str(matching[0].version)

    for tag_key, tag_val in tags.items():
        client.set_model_version_tag(model_name, version, tag_key, tag_val)

    client.set_registered_model_alias(model_name, "candidate", version)
    resolved = client.get_model_version_by_alias(model_name, "candidate")
    if str(resolved.version) != version:
        raise RuntimeError(
            f"Alias 'candidate' resolved to version {resolved.version!r}, expected {version!r}"
        )

    manifest: dict[str, Any] = {
        "model_name": model_name,
        "version": version,
        "alias": "candidate",
        "run_id": run_id,
        "model_uri": f"models:/{model_name}/{version}",
        "alias_uri": f"models:/{model_name}@candidate",
        "model_sha256": model_sha256,
        "macro_f1": macro_f1,
        "tags": tags,
    }
    validate_candidate_manifest(manifest)

    if output_path is not None:
        out_path = Path(output_path)
        out_path.parent.mkdir(parents=True, exist_ok=True)
        with open(out_path, "w", encoding="utf-8", newline="\n") as f:
            json.dump(manifest, f, indent=2, ensure_ascii=False)
            f.write("\n")

    return manifest


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="MLflow Model Registry CLI for student dropout classifier (Lab 10)"
    )
    subparsers = parser.add_subparsers(dest="command", required=True)

    reg = subparsers.add_parser(
        "register",
        help="Register a validated skops model with signature, tags, and `candidate` alias",
    )
    reg.add_argument("--model", required=True, help="Path to validated model.skops")
    reg.add_argument(
        "--quality-report",
        required=True,
        help="Relative path to evaluation JSON (e.g. reports/prefect/.../04-evaluation.json)",
    )
    reg.add_argument("--data", default=DEFAULT_DATA_PATH, help="Path to reference dataset CSV")
    reg.add_argument("--data-sha256", default=None, help="Explicit dataset SHA-256 (optional)")
    reg.add_argument("--source-commit", default=None, help="Explicit 40-char git commit SHA")
    reg.add_argument("--validation-status", default="passed", help="Validation status tag value")
    reg.add_argument("--model-name", default=DEFAULT_MODEL_NAME, help="Registered model name")
    reg.add_argument("--tracking-uri", default=DEFAULT_TRACKING_URI, help="MLflow tracking URI")
    reg.add_argument("--experiment", default=DEFAULT_EXPERIMENT_NAME, help="MLflow experiment")
    reg.add_argument("--output", default=None, help="Output path for candidate manifest JSON")
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = _build_parser()
    args = parser.parse_args(argv)

    if args.command == "register":
        try:
            manifest = register_candidate(
                model_path=args.model,
                quality_report_path=args.quality_report,
                tracking_uri=args.tracking_uri,
                model_name=args.model_name,
                experiment_name=args.experiment,
                data_path=args.data,
                data_sha256=args.data_sha256,
                source_commit=args.source_commit,
                validation_status=args.validation_status,
                output_path=args.output,
            )
        except (OSError, ValueError, TypeError, KeyError, RuntimeError, ImportError) as exc:
            print(f"ERROR: {exc}", file=sys.stderr)
            return 1

        print(
            f"Registered {manifest['model_name']} v{manifest['version']} "
            f"(alias={manifest['alias']}, macro_f1={manifest['macro_f1']:.6f}, "
            f"run_id={manifest['run_id']})"
        )
        return 0

    return 2


if __name__ == "__main__":
    sys.exit(main())
