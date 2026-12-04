# Evidence Card ЛР13 — Кучер Антон (@kucheranton200)

**Роль в ЛР13:** Point-in-time algorithm owner  
**Команда:** team-2  
**Репозиторий:** https://github.com/kucheranton200/T26_MLOps  
**Ветка:** `lab13/kucheranton200-work`  
**Issue:** [#116](https://github.com/kucheranton200/T26_MLOps/issues/116)  
**Тег:** `lr13-v1` _(ставится координатором @GlooshSl после слияния всех PR ЛР13)_

---

## 1. Выполненные задачи (роль Point-in-time algorithm owner)

| Задача | Файл | Назначение |
|---|---|---|
| Реализация `naive_latest_join` и `point_in_time_join` | `src/mlops_project/students/features.py` | Жёсткие ограничения `feature_time <= event_time`, `available_time <= event_time`, `0 <= age <= TTL` (48ч), сохранение `None` без молчаливого заполнения, расчёт аудита `compute_leakage_audit` |
| Тесты point-in-time join | `tests/test_students_pit_join.py` | Проверка утечек в `naive_latest_join`, 0 утечек в `point_in_time_join`, fixture `07:00`/`09:00` для `08:00`, TTL, дубликатов `request_id` и отказного сценария |

---

## 2. Локальная проверка и тесты

```bash
.venv/bin/ruff check .
.venv/bin/pytest tests/test_students_pit_join.py -q
.venv/bin/pytest -q
```

- `ruff check .` — `All checks passed!`
- `pytest -q` — `53 passed` (включая 3 новых теста в `tests/test_students_pit_join.py`).

---

## 3. Отказной сценарий (отключение фильтра `feature_time <= event_time`)

В соответствии с разделом 4 плана `docs/plans/lr13-plan.md`:

- **Сценарий:** вызов `point_in_time_join(..., enforce_feature_time=False)`.
- **Тест:** `tests/test_students_pit_join.py::test_failure_scenario_disabling_feature_time_filter_causes_leakage`
- **Наблюдаемый результат:** `compute_leakage_audit` фиксирует `point_in_time_leakage_rows > 0` (выбрана будущая запись `10:00` для события `08:00`), тогда как при `enforce_feature_time=True` `point_in_time_leakage_rows == 0`.
