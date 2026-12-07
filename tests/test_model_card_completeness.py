"""Completeness checks for docs/model-card.md (Lab 14)."""

from __future__ import annotations

import re
from pathlib import Path

MODEL_CARD_PATH = Path("docs/model-card.md")

REQUIRED_HEADINGS = (
    "## Intended Use",
    "## Out-of-Scope",
    "## Metrics & Limitations",
)

EXPECTED_DATASET_SHA256 = "0c383e205124527cde0931896b8df7b67e8d33dbc799ea0b2b1d7cad2220c64c"


def test_model_card_has_required_headings() -> None:
    text = MODEL_CARD_PATH.read_text(encoding="utf-8")
    for heading in REQUIRED_HEADINGS:
        assert heading in text, f"Missing required heading: {heading}"


def test_model_card_has_no_placeholders() -> None:
    text = MODEL_CARD_PATH.read_text(encoding="utf-8")
    assert not re.search(r"\b(TODO|TBD|FIXME)\b", text, flags=re.IGNORECASE)
    assert "PLACEHOLDER" not in text.upper()


def test_model_card_contains_provenance_and_disclaimer() -> None:
    text = MODEL_CARD_PATH.read_text(encoding="utf-8")
    assert EXPECTED_DATASET_SHA256 in text
    assert "skops" in text
    assert "Educational slice on synthetic data; does not prove fairness." in text
