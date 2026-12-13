# Evidence Card ЛР10 — Кныш Радион (@Z0rko32)

**Роль в ЛР10:** Registry CLI `register` owner  
**Команда:** team-2  
**Репозиторий:** https://github.com/kucheranton200/T26_MLOps  
**Ветка:** `lab10/zorko32-work`  
**Тег:** `lr10-v1` _(ставится координатором @GlooshSl после слияния всех PR ЛР10)_

---

## 1. Выполненные задачи

| Задача | Файл | Назначение |
|---|---|---|
| Команда `register` MLflow Model Registry | `src/mlops_project/students/registry.py` | Загрузка `skops`-модели (без pickle), проверка отчёта качества (`macro_f1`, `passed`), `data_sha256` и `source_commit`, генерация безопасного `input_example` (6 ранних признаков без ПДн) и `signature`, логирование в MLflow Registry (`skops`), установка 6 обязательных version tags и alias `candidate` (без deprecated stages), запись candidate manifest JSON |
| Unit- и e2e-тесты `register` | `tests/test_students_registry_register.py` | 6 тестов: форма `input_example`, валидация отчётов ЛР4/ЛР9, проверка 6 tags/SHA/запрета секретов и абсолютных путей, нормализация относительных путей, сквозная регистрация и загрузка `models:/team-2-students-dropout-classifier@candidate` в изолированном SQLite MLflow Registry |

---

## 2. Локальная проверка и контрольный прогон `register`

```powershell
python -m ruff check src/mlops_project/students/registry.py tests/test_students_registry_register.py
python -m ruff format --check src/mlops_project/students/registry.py tests/test_students_registry_register.py
python -m pytest tests/test_students_registry_register.py -v
python -m mlops_project.students.registry register `
  --model students/models/model.skops `
  --quality-report students/reports/metrics.json `
  --data data/students_sample.csv `
  --tracking-uri sqlite:///mlflow.db `
  --output reports/registry/lr10-candidate-verify.json
```

- `ruff check` и `ruff format --check` — `All checks passed!` / `2 files already formatted`
- `pytest tests/test_students_registry_register.py -v` — `6 passed`
- Среда проверки: `mlflow==3.18.0`, `skops==0.16.0`, SQLite backend (`sqlite:///mlflow.db`).
- Зафиксированный результат контрольного запуска CLI `register`:
  - `model_name`: `team-2-students-dropout-classifier`
  - `version`: `1` (`models:/team-2-students-dropout-classifier/1`)
  - `alias`: `candidate` (`models:/team-2-students-dropout-classifier@candidate`)
  - `run_id`: `ac7771f3d63743d79af06c3a1d4bc7c7`
  - `model_sha256`: `06904c8ee73b46df6458a4917dc8b467e8936166c6339c3e009375ec00bc574a`
  - `data_sha256`: `0c383e205124527cde0931896b8df7b67e8d33dbc799ea0b2b1d7cad2220c64c`
  - `macro_f1`: `0.738775`
  - `source_commit`: `e5c4610849067a606e7dc20da43e63aed5bd092b`
  - Обязательные 6 version tags: `validation_status=passed`, `source_commit`, `data_sha256`, `quality_report=students/reports/metrics.json`, `owner_team=team-2`, `release_status=candidate`.
- Проверено отсутствие deprecated stages (`Staging`/`Production`/`transition_model_version_stage`), локальных абсолютных путей и секретов в tags и manifest.
- `mlflow.db` и `mlartifacts/` в `.gitignore`, в Git не коммитятся.

---

## 3. Ожидающие интеграционные проверки

- Регистрация двух реальных Prefect-кандидатов (`C=0.5` и `C=1.0`), `promote`, `rejected` и `rollback` выполняются после слияния команд `promote`/`rollback` (`@GlooshSl`, `@Vikabh`) и прогонов Prefect (`@kerty0`).
