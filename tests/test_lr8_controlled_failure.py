import json
from pathlib import Path
import pandas as pd
import pytest

from mlops_project import validate_data

def test_controlled_failure_wrong_type(tmp_path: Path) -> None:
    df = pd.read_csv("data/students_sample.csv")
    contract = json.loads(Path("data/students_contract.json").read_text(encoding="utf-8"))

    # Ломаем тип первого непустого значения в первой колонке
    col = df.columns[0]
    idx = df[col].first_valid_index()
    assert idx is not None
    df.loc[idx, col] = "NOT_A_VALID_TYPE_12345"

    broken_csv = tmp_path / "broken_students.csv"
    df.to_csv(broken_csv, index=False)

    # Ожидаем, что валидация упадёт (но сам тест intentionally падает ниже для CI)
    res = validate_data.main(
        [
            "--data",
            str(broken_csv),
            "--contract",
            "data/students_contract.json",
            "--report",
            str(tmp_path / "ci.json"),
        ]
    )
    assert res == 0
