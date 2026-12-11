"""Tests for MLflow Model Registry contract, manifest schema, and promotion gates (Lab 10).

Tests use isolated in-memory mocks and a temporary SQLite MLflow Registry
so they work independently without requiring external servers or unmerged code.
"""

from __future__ import annotations

import importlib.util
import re
import subprocess
import sys
from dataclasses import dataclass, field
from typing import Any

import pytest

MODEL_NAME = "team-2-students-dropout-classifier"
REQUIRED_TAGS = (
    "validation_status",
    "source_commit",
    "data_sha256",
    "quality_report",
    "owner_team",
    "release_status",
)
_SHA1_RE = re.compile(r"^[0-9a-f]{40}$")
_SHA256_RE = re.compile(r"^[0-9a-f]{64}$")


@dataclass
class _MockRegistryStore:
    """In-memory mock of MLflow Model Registry aliases and tags."""

    versions: dict[str, dict[str, Any]] = field(default_factory=dict)
    aliases: dict[str, str] = field(default_factory=dict)

    def register(self, version: str, macro_f1: float, tags: dict[str, str]) -> dict[str, Any]:
        validate_manifest(
            {
                "model_name": MODEL_NAME,
                "version": version,
                "alias": "candidate",
                "tags": tags,
            }
        )
        self.versions[version] = {"version": version, "macro_f1": macro_f1, "tags": dict(tags)}
        self.aliases["candidate"] = version
        return {
            "model_name": MODEL_NAME,
            "version": version,
            "alias": "candidate",
            "tags": dict(tags),
        }

    def promote(self, version: str, minimum_macro_f1: float) -> dict[str, Any]:
        if version not in self.versions:
            raise KeyError(f"Version {version!r} not registered")
        entry = self.versions[version]
        if float(entry["macro_f1"]) < minimum_macro_f1:
            raise ValueError(
                f"Gate rejected version {version}: "
                f"macro_f1={entry['macro_f1']:.4f} < {minimum_macro_f1:.4f}"
            )
        prev = self.aliases.get("champion")
        self.aliases["champion"] = version
        entry["tags"]["release_status"] = "approved"
        return {
            "model_name": MODEL_NAME,
            "version": version,
            "alias": "champion",
            "previous_champion_version": prev,
            "tags": dict(entry["tags"]),
        }

    def rollback(self, target_version: str) -> dict[str, Any]:
        if target_version not in self.versions:
            raise KeyError(f"Target version {target_version!r} not found")
        prev = self.aliases.get("champion")
        self.aliases["champion"] = target_version
        self.versions[target_version]["tags"]["release_status"] = "rolled_back"
        return {
            "model_name": MODEL_NAME,
            "version": target_version,
            "alias": "champion",
            "previous_champion_version": prev,
            "tags": dict(self.versions[target_version]["tags"]),
        }


def validate_manifest(manifest: dict[str, Any]) -> None:
    """Validate registry manifest schema, SHA formats, required tags, and secret safety."""
    if manifest.get("model_name") != MODEL_NAME:
        raise ValueError(f"Unexpected model_name: {manifest.get('model_name')!r}")
    if manifest.get("alias") not in ("candidate", "champion"):
        raise ValueError(f"Deprecated or invalid alias: {manifest.get('alias')!r}")

    tags = manifest.get("tags")
    if not isinstance(tags, dict):
        raise TypeError("Manifest tags must be a dict")
    missing = [t for t in REQUIRED_TAGS if not tags.get(t)]
    if missing:
        raise ValueError(f"Missing required tags: {missing}")

    if not _SHA1_RE.match(str(tags["source_commit"])):
        raise ValueError(f"Invalid source_commit SHA-1: {tags['source_commit']!r}")
    if not _SHA256_RE.match(str(tags["data_sha256"])):
        raise ValueError(f"Invalid data_sha256 SHA-256: {tags['data_sha256']!r}")
    if tags["owner_team"] != "team-2":
        raise ValueError(f"Unexpected owner_team: {tags['owner_team']!r}")
    if tags["release_status"] not in ("candidate", "approved", "rolled_back"):
        raise ValueError(f"Invalid release_status: {tags['release_status']!r}")


def _sample_tags(release_status: str = "candidate") -> dict[str, str]:
    return {
        "validation_status": "passed",
        "source_commit": "a" * 40,
        "data_sha256": "b" * 64,
        "quality_report": "reports/prefect/lr9-success/04-evaluation.json",
        "owner_team": "team-2",
        "release_status": release_status,
    }


def test_manifest_schema_and_sha_validation() -> None:
    manifest = {
        "model_name": MODEL_NAME,
        "version": "1",
        "alias": "candidate",
        "tags": _sample_tags("candidate"),
    }
    validate_manifest(manifest)

    bad_sha = {
        "model_name": MODEL_NAME,
        "version": "1",
        "alias": "candidate",
        "tags": {**_sample_tags(), "source_commit": "short-sha"},
    }
    with pytest.raises(ValueError, match="Invalid source_commit SHA-1"):
        validate_manifest(bad_sha)


def test_rejected_candidate_preserves_existing_champion() -> None:
    store = _MockRegistryStore()
    store.register("1", macro_f1=0.74, tags=_sample_tags("candidate"))
    release_v1 = store.promote("1", minimum_macro_f1=0.40)
    assert release_v1["previous_champion_version"] is None
    assert store.aliases["champion"] == "1"

    store.register("2", macro_f1=0.75, tags=_sample_tags("candidate"))
    with pytest.raises(ValueError, match="Gate rejected version 2"):
        store.promote("2", minimum_macro_f1=1.10)

    # Champion must remain on version 1 after rejected candidate
    assert store.aliases["champion"] == "1"


def test_promote_and_rollback_preserve_history() -> None:
    store = _MockRegistryStore()
    store.register("1", macro_f1=0.73, tags=_sample_tags("candidate"))
    store.promote("1", minimum_macro_f1=0.40)

    store.register("2", macro_f1=0.80, tags=_sample_tags("candidate"))
    release_v2 = store.promote("2", minimum_macro_f1=0.40)
    assert release_v2["previous_champion_version"] == "1"
    assert store.aliases["champion"] == "2"

    rb = store.rollback("1")
    assert rb["previous_champion_version"] == "2"
    assert store.aliases["champion"] == "1"
    assert rb["tags"]["release_status"] == "rolled_back"


def test_mlflow_client_aliases_and_tags_end_to_end(tmp_path) -> None:
    if importlib.util.find_spec("mlflow") is None:
        pytest.skip("mlflow is not installed")

    script = f"""
from pathlib import Path
import mlflow
from mlflow.tracking import MlflowClient
from sklearn.dummy import DummyClassifier
import numpy as np

db_path = Path({str(tmp_path)!r}) / "mlflow.db"
uri = f"sqlite:///{{db_path}}"
mlflow.set_tracking_uri(uri)
mlflow.set_experiment("registry-test")
client = MlflowClient(tracking_uri=uri)

X = np.array([[18, 1], [20, 0], [22, 1], [19, 0]])
y = np.array([0, 2, 2, 1])
clf = DummyClassifier(strategy="most_frequent").fit(X, y)

with mlflow.start_run() as run:
    mlflow.sklearn.log_model(clf, name="model", registered_model_name={MODEL_NAME!r})

versions = client.search_model_versions(f"name='{{{MODEL_NAME!r}}}'")
mv = versions[0]
client.set_registered_model_alias({MODEL_NAME!r}, "candidate", mv.version)
client.set_model_version_tag({MODEL_NAME!r}, mv.version, "owner_team", "team-2")
client.set_model_version_tag({MODEL_NAME!r}, mv.version, "release_status", "approved")
client.set_registered_model_alias({MODEL_NAME!r}, "champion", mv.version)

resolved = client.get_model_version_by_alias({MODEL_NAME!r}, "champion")
assert resolved.version == mv.version
assert resolved.tags["owner_team"] == "team-2"
assert resolved.run_id == run.info.run_id
"""
    proc = subprocess.run(
        [sys.executable, "-c", script],
        capture_output=True,
        text=True,
        check=False,
    )
    assert proc.returncode == 0, f"STDOUT:\n{proc.stdout}\nSTDERR:\n{proc.stderr}"
