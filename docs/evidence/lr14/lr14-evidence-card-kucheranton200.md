# Evidence Card ЛР14 — Кучер Антон (@kucheranton200)

**Роль в ЛР14:** Grouped metrics & Policy owner  
**Команда:** team-2  
**Репозиторий:** https://github.com/kucheranton200/T26_MLOps  
**Ветка:** `lab14/kucheranton200-work`  
**Issue:** [#118](https://github.com/kucheranton200/T26_MLOps/issues/118)  
**Тег:** `lr14-v1` _(ставится координатором @GlooshSl после слияния всех PR ЛР14)_

---

## 1. Выполненные задачи (роль Grouped metrics & Policy owner)

| Задача | Файл | Назначение |
|---|---|---|
| Политика Responsible AI | `governance/responsible_ai_policy.json` | Пороги `minimum_macro_f1=0.65`, `maximum_macro_f1_gap=0.15`, `minimum_group_rows=10`, срез `DaytimeAttendance`, обязательные секции `model-card.md` |
| Учебный датасет оценки | `data/governance/evaluation.csv` | Синтетическая выборка для группового аудита по `DaytimeAttendance` (`0` и `1`) |
| Модуль governance-аудита | `src/mlops_project/students/governance.py` | Расчёт общих/групповых метрик, `insufficient_sample`, `macro_f1_gap`, проверка H2/H3 в `model-card.md`, `release_decision` |
| Тесты политики и edge-сценариев | `tests/test_students_governance_policy.py` | Проверка `approved`, `hold_insufficient_sample`, `rejected_model_card`, `rejected_gap` и CLI |

---

## 2. Локальная проверка и edge-сценарии

```bash
.venv/bin/ruff check .
.venv/bin/pytest tests/test_students_governance_policy.py -q
.venv/bin/pytest -q
```

- `ruff check .` — `All checks passed!`
- `pytest -q` — `55 passed` (включая 5 новых тестов в `tests/test_students_governance_policy.py`).
- Подтверждён edge-сценарий малой группы (`3 < 10` строк): статус группы `insufficient_sample`, `release_decision: "hold_insufficient_sample"`.
- Отчёт содержит явный дисклеймер: учебный срез на синтетических данных не доказывает fairness модели.
