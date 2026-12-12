# Evidence Card ЛР13 — Кныш Радион (@Z0rko32)

**Роль в ЛР13:** Leakage fixtures & Tests owner  
**Команда:** team-2  
**Репозиторий:** https://github.com/kucheranton200/T26_MLOps  
**Ветка:** `lab13/zorko32-work`  
**Тег:** `lr13-v1` _(ставится координатором @GlooshSl после слияния всех PR ЛР13)_

---

## 1. Выполненные задачи

| Задача | Файл | Назначение |
|---|---|---|
| Набор автоматических тестов утечек и PIT-join | `tests/test_students_features.py` | 9 тестов (превышает минимум 8 по методичке): демонстрация утечки в `naive_latest_join`, строго 1 строка на `request_id` и 0 утечек в `point_in_time_join`, обязательный `available_time` fixture (`feature_time=07:00Z`, `available_time=09:00Z` при `event_time=08:00Z`), TTL-истечение (`48h` vs `6h`) без молчаливого заполнения средним, отказ при дублировании `request_id`, отказ при дубликатах в `history`, отказ при наивных timestamps без UTC, сценарий отключения фильтра `feature_time` и `student_id` mismatch, интеграционная проверка командных `features/feature_contract.json` и `data/features/*.csv` |

---

## 2. Индивидуальный отказной сценарий (@Z0rko32)

- **Сценарий (раздел 4 плана ЛР13):** дублировать `request_id` в таблице `entities` до выполнения join.
- **Ожидаемый и фактический результат:** обе проверки контракта (`point_in_time_join` и `validate_inputs_before_join`) завершаются явным отказом `ValueError` (`Duplicate request_id in entities` / `Duplicate 'request_id' found in entities`) до объединения признаков.
- Покрыто тестом `test_duplicate_request_id_rejected_before_join`.

---

## 3. Локальная проверка против объединённого `features.py` (`lab13/glooshsl-work`)

```powershell
python -m ruff check tests/test_students_features.py
python -m ruff format --check tests/test_students_features.py
python -m pytest tests/test_students_features.py -v
```

- `ruff check` и `ruff format --check` — `All checks passed!`
- Интеграционный прогон против `features.py`, `features/feature_contract.json`, `data/features/entities.csv` и `data/features/history.csv` из `origin/lab13/glooshsl-work`: **`9 passed`**.
- До слияния `features.py` в `main` тест-модуль корректно использует `pytest.importorskip("mlops_project.students.features")`, не ломая CI в `main` и Docker `container` job; после слияния с `lab13/glooshsl-work` все 9 тестов выполняются автоматически.
