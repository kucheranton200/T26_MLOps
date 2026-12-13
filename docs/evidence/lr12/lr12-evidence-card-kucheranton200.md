# Evidence Card ЛР12 — Кучер Антон (@kucheranton200)

**Роль в ЛР12:** Decision gate & CI tests owner  
**Команда:** team-2  
**Репозиторий:** https://github.com/kucheranton200/T26_MLOps  
**Ветка:** `lab12/kucheranton200-work`  
**Issue:** [#113](https://github.com/kucheranton200/T26_MLOps/issues/113)  
**Тег:** `lr12-v1` _(ставится координатором @GlooshSl после слияния всех PR ЛР12)_

---

## 1. Выполненные задачи (роль Decision gate & CI tests owner)

| Задача | Файл | Назначение |
|---|---|---|
| Модуль мониторинга и decision gate | `src/mlops_project/students/monitoring_gate.py` | Валидация до drift (`validate_feature_window`), числовой и категориальный PSI, фильтрация `mature cohort` и one-to-one join (`join_mature_cohort`), decision gate (`incident_review`, `hold`, `retraining_review`, `investigate`, `no_action`) |
| 8 тестов мониторинга | `tests/test_students_monitoring.py` | Проверка data quality incident (`Age=900`), PSI (reference bins + unseen category), mature cohort, дублирования `request_id`, `insufficient_evidence`, `investigate`, `retraining_review` и `no_action` |
| Шаг CI | `.github/workflows/ci.yml` | Добавлен прогон `python -m pytest tests/test_students_monitoring.py -q` |

---

## 2. Локальная проверка и тесты

```bash
.venv/bin/ruff check .
.venv/bin/pytest tests/test_students_monitoring.py -q
.venv/bin/pytest -q
```

- `ruff check .` — `All checks passed!`
- `pytest -q` — `58 passed` (включая 8 новых тестов в `tests/test_students_monitoring.py`).

---

## 3. Индивидуальный отказной сценарий (дублирование `request_id`)

В соответствии с разделом 5 плана `docs/plans/lr12-plan.md`:

- **Сценарий:** дублирование `request_id="dup-1"` в `labels.csv`.
- **Целевой тест:** `tests/test_students_monitoring.py::test_duplicate_request_id_in_labels_raises_error`
- **Ожидаемый и подтверждённый сигнал:**
  ```text
  ValueError: Duplicate request_id in labels: 'dup-1'
  ```
- **Вывод:** one-to-one контракт join немедленно отвергает дублирующиеся разметки, предотвращая искажение расчёта `macro_f1` и отложенного качества.
