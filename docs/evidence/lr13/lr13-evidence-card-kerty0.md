# Evidence Card ЛР13 — Кабаков Григорий (@kerty0)

**Роль в ЛР13:** Environment engineer
**Команда:** team-2
**Репозиторий:** https://github.com/kucheranton200/T26_MLOps
**Ветка:** `lab13/kerty0-work`
**Issue / PR:** #181 / PR #182
**Тег:** `lr13-v1` _(ставится после слияния всех PR по ЛР13)_

---

## 1. Выполненные задачи (роль Environment engineer)

| Артефакт | Назначение |
|---|---|
| README.md | Добавлен раздел с таблицей training–serving parity для ЛР13. |
| src/mlops_project/students/features.py | Реализованы naive/PIT join, audit (coverage, feature_age) и CLI. |
| reports/features/lr13-team-baseline/audit.json | Итоговый audit: leakage, coverage, feature age, status. |
| reports/features/lr13-team-baseline/naive.csv | Отрицательный пример — leaky latest join. |
| reports/features/lr13-team-baseline/point-in-time.csv | Корректный PIT join (одна строка на request_id). |

---

## 2. Локальная проверка и CI

```bash
python -m ruff check .
python -m pytest -q
```

- `ruff check .` — `All checks passed!`
- `pytest -q` — `219 passed`
