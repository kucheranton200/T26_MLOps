# Evidence Card ЛР12 — Кабаков Григорий (@kerty0)

**Роль в ЛР12:** Environment engineer
**Команда:** team-2
**Репозиторий:** https://github.com/kucheranton200/T26_MLOps
**Ветка:** `lab12/kerty0-work`
**Issue / PR:** #178 / PR #179
**Тег:** `lr12-v1` _(ставится после слияния всех PR по ЛР12)_

---

## 1. Выполненные задачи (роль Environment engineer)

| Артефакт | Назначение |
|---|---|
| monitoring/drift_policy.json | Версионируемая policy с порогами PSI, coverage, macro-F1/F1_dropout и допустимыми диапазонами признаков — единый источник правды для валидации и decision gate. |
| data/monitoring/reference.csv | Срез исходного датасета за раннее окно — эталон для построения bins и категорий PSI. |
| data/monitoring/current.csv | Срез исходного датасета за позднее окно с теми же колонками — объект сравнения для drift. |

---

## 2. Локальная проверка и CI

```bash
python -m ruff check .
python -m pytest -q
```

- `ruff check .` — `All checks passed!`
- `pytest -q` — `207 passed`
