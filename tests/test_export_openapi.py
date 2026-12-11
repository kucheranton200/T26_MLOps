"""Exporter tests use synthetic documents, never release evidence or a live server."""

from __future__ import annotations

import json
from types import SimpleNamespace

import pytest

from scripts import export_openapi


@pytest.fixture
def document():
    return {
        "openapi": "3.1.0",
        "info": {"title": "Учебный API", "version": "0.3.0"},
        "paths": {},
    }


def install_app(monkeypatch, document):
    def forbidden_lifespan():
        raise AssertionError("Export must not start HTTP or model lifespan")

    app = SimpleNamespace(openapi=lambda: document, lifespan=forbidden_lifespan)
    monkeypatch.setattr(
        export_openapi.importlib, "import_module", lambda name: SimpleNamespace(app=app)
    )


def test_export_writes_generated_document_as_utf8_lf(tmp_path, monkeypatch, document):
    install_app(monkeypatch, document)
    output = tmp_path / "nested" / "schema.json"
    assert export_openapi.main(["--output", str(output)]) == 0
    raw = output.read_bytes()
    assert not raw.startswith(b"\xef\xbb\xbf")
    assert b"\r" not in raw
    assert raw.endswith(b"\n")
    assert json.loads(raw) == document


@pytest.mark.parametrize("version", ["0.2.0", "", None])
def test_wrong_version_preserves_previous_evidence(tmp_path, monkeypatch, document, version):
    document["info"]["version"] = version
    install_app(monkeypatch, document)
    output = tmp_path / "schema.json"
    output.write_text("previous evidence", encoding="utf-8")
    assert export_openapi.main(["--output", str(output)]) == 1
    assert output.read_text(encoding="utf-8") == "previous evidence"


def test_missing_api_reports_failure_without_creating_evidence(tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(
        export_openapi.importlib, "import_module", lambda name: SimpleNamespace()
    )
    output = tmp_path / "schema.json"
    assert export_openapi.main(["--output", str(output)]) == 1
    assert not output.exists()
    assert "openapi()" in capsys.readouterr().err


def test_import_failure_reports_failure_without_creating_evidence(tmp_path, monkeypatch):
    def missing_module(name):
        raise ModuleNotFoundError(name)

    monkeypatch.setattr(export_openapi.importlib, "import_module", missing_module)
    output = tmp_path / "schema.json"
    assert export_openapi.main(["--output", str(output)]) == 1
    assert not output.exists()


@pytest.mark.parametrize("target", ["missing_separator", ":app", "module:"])
def test_invalid_import_target_is_rejected(tmp_path, target):
    with pytest.raises(ValueError, match="module:attribute"):
        export_openapi.export_openapi(target, tmp_path / "schema.json")


@pytest.mark.parametrize("bad_document", [None, {}, {"info": {}}, {"info": [], "paths": {}}])
def test_non_schema_does_not_create_evidence(tmp_path, monkeypatch, bad_document):
    install_app(monkeypatch, bad_document)
    output = tmp_path / "schema.json"
    assert export_openapi.main(["--output", str(output)]) == 1
    assert not output.exists()


def test_non_finite_json_preserves_previous_evidence(tmp_path, monkeypatch, document):
    document["invalid"] = float("nan")
    install_app(monkeypatch, document)
    output = tmp_path / "schema.json"
    output.write_text("previous evidence", encoding="utf-8")
    assert export_openapi.main(["--output", str(output)]) == 1
    assert output.read_text(encoding="utf-8") == "previous evidence"
