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

## 2. Локальная проверка

```powershell
python -m ruff check .
python -m pytest tests/test_students_registry_register.py -v
```

- `ruff check .` — `All checks passed!`
- `pytest tests/test_students_registry_register.py -v` — `6 passed`
- Проверено отсутствие deprecated stages (`Staging`/`Production`/`transition_model_version_stage`), локальных абсолютных путей и секретов в tags и manifest.
- `mlflow.db` и `mlartifacts/` в `.gitignore`, в Git не коммитятся.

---

## 3. Ожидающие интеграционные проверки

- Регистрация двух реальных Prefect-кандидатов (`C=0.5` и `C=1.0`), `promote`, `rejected` и `rollback` выполняются после слияния команд `promote`/`rollback` (`@GlooshSl`, `@Vikabh`) и прогонов Prefect (`@kerty0`).
