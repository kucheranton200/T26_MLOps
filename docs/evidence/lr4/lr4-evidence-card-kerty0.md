# Evidence Card ЛР4 — Кабаков Григорий (@kerty0)

**Роль в ЛР4:** Environment engineer
**Команда:** team-2
**Репозиторий:** https://github.com/kucheranton200/T26_MLOps
**Ветка:** `docs/lr4-extra-tracking`, `docs/lr4-contract-v2`, `data/lr4-repro`
**Базовый коммит main:** `89e9b3c`
**Issue / PR:** #85 / PR #86, #88 / PR #89, #112 / PR #113
**Тег:** `lr4-v1` _(ставится после слияния всех PR по ЛР4)_

---

## 1. Выполненные задачи (роль Environment engineer)

| Артефакт | Назначение |
|---|---|
| pyproject.toml | Extra tracking (mlflow>=3.16,<4, skops); pip install -e ".[dev,tracking]" ставит MLflow 3.16, scikit-learn 1.9, skops |
| data/students_contract.json | Контракт v2.0.0 для student-expulsion-training-sample: 13 колонок, Target ∈ {0, 1, 2}, nullable: false, duplicate_rows: "forbid", allow_extra_columns: false |
| src/mlops_project/students/validate.py | Валидатор v2.0.0: required_columns, типы, minimum/maximum, allowed_values, дубликаты, minimum_rows, лишние столбцы; CLI → exit 0/1 |
| tests/test_students_contract.py | Позитив на референсе (все checks passed, contract_version == "2.0.0"); негативы: Target=3, пропуск Target, лишний столбец, дубликаты, rows < minimum_rows, отсутствующие файлы (CLI returncode=1) |
| students/params.yaml | Параметры стадий: prepare.feature_set (early/late), split (test_size=0.2, random_state=42, stratify), train (model_type), evaluate (метрики), validate (пути) |
| students/dvc.yaml | 5 стадий validate → preprocess → split → train → evaluate; validate зависит только от data+contract, без prepare.feature_set; повторный dvc repro — все стадии skipped |
| students/dvc.lock | Зафиксированные хэши cmd/deps/outs/params — воспроизводимость и корректный инкрементальный repro |
| students/reports/metrics.json | macro_f1, weighted_f1, f1_dropout, f1_enrolled, f1_graduate, confusion_matrix 3×3 — источник для CI и сравнения baseline vs logreg |
---

## 2. Локальная проверка и CI

```powershell
python -m ruff check .
python -m pytest -q
```

- `ruff check .` — `All checks passed!`
- `pytest -q` — `50 passed`
