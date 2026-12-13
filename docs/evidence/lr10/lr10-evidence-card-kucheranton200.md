# Evidence Card ЛР10 — Кучер Антон (@kucheranton200)

**Роль в ЛР10:** Registry tests & CI owner  
**Команда:** team-2  
**Репозиторий:** https://github.com/kucheranton200/T26_MLOps  
**Ветка:** `lab10/kucheranton200-work`  
**Issue:** [#106](https://github.com/kucheranton200/T26_MLOps/issues/106)  
**Тег:** `lr10-v1` _(ставится координатором @GlooshSl после слияния всех PR ЛР10)_

---

## 1. Выполненные задачи (роль Registry tests & CI owner)

| Задача | Файл | Назначение |
|---|---|---|
| Тесты контракта Registry и gates | `tests/test_students_registry.py` | Проверка схемы manifest (`team-2-students-dropout-classifier`), 6 обязательных tags, формата SHA-1 (40 hex) и SHA-256 (64 hex), отказа gate (`macro_f1 < minimum_macro_f1`), сохранности alias `champion` при rejected candidate, rollback и сквозного теста `MlflowClient` (`candidate` → `champion`) |
| Шаг CI для Registry тестов | `.github/workflows/ci.yml` | Добавлен шаг `python -m pytest tests/test_students_registry.py -q` |

---

## 2. Локальная проверка и тесты

```bash
.venv/bin/ruff check .
.venv/bin/pytest tests/test_students_registry.py -q
.venv/bin/pytest -q
```

- `ruff check .` — `All checks passed!`
- `pytest -q` — `54 passed` (включая 4 новых теста в `tests/test_students_registry.py`).
- Поскольку `src/mlops_project/students/registry.py` от `@Z0rko32` ещё не влит в `main`, unit-тесты используют изолированный in-memory мок реестра `_MockRegistryStore` и реальный `MlflowClient` на временной SQLite базе (`tmp_path / "mlflow.db"`).

---

## 3. Диагностика реестра и aliases

- **Имя модели:** `team-2-students-dropout-classifier`
- **Проверенные aliases:** `candidate`, `champion` (без deprecated stages `Staging`/`Production`).
- **Обязательные tags:** `validation_status`, `source_commit`, `data_sha256`, `quality_report`, `owner_team=team-2`, `release_status` (`candidate`/`approved`/`rolled_back`).
- **Сохранность `champion` при отказе:** при подаче кандидата v2 с `macro_f1 < minimum_macro_f1` gate выбрасывает `ValueError`, а alias `champion` остаётся на версии `1`.
