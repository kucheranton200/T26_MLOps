# Evidence Card ЛР9 — Release lead & Orchestration tests owner

**Владелец:** `@GlooshSl`  
**Проект:** `kucheranton200/T26_MLOps`  
**Лаборатория:** ЛР9, вариант 10  
**Статус:** draft, не является доказательством завершения лабораторной

## Моя зона ответственности

- тесты stage-контрактов, retry policy и quality gate;
- проверка повторяемости и структуры run-артефактов;
- release note и итоговая трассируемость.

## Проверяемый протокол

```powershell
python -m ruff check .
python -m pytest -q tests/test_students_orchestration.py
python -m mlops_project.students.orchestration `
  --data data/students_sample.csv `
  --contract data/students_contract.json `
  --run-dir reports/prefect/lr9-success `
  --model students/models/lr9-model.skops `
  --feature-config early `
  --random-state 42 `
  --minimum-macro-f1 0.40
```

## Что зафиксировано на 2026-12-11

- `ruff check .`: `All checks passed!`.
- `pytest -q tests/test_students_orchestration.py` (с `prefect 3.9.8`): `4 passed, 1 skipped`.
- `pytest -q` (полный локальный прогон): `185 passed, 1 skipped` (до установки `prefect`).
- Hosted CI на `73360dc` (PR #77): `quality` и `container` — `SUCCESS`.

## Открытые пункты

Ожидается ревью команды по PR #77 (`REVIEW_REQUIRED`).
