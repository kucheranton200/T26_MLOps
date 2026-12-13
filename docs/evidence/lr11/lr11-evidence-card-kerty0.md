# Evidence Card ЛР11 — Кабаков Григорий (@kerty0)

**Роль в ЛР11:** Environment engineer
**Команда:** team-2
**Репозиторий:** https://github.com/kucheranton200/T26_MLOps
**Ветка:** `lab11/kerty0-work`
**Issue / PR:** #176 / PR #177
**Тег:** `lr11-v1` _(ставится после слияния всех PR по ЛР11)_

---

## 1. Выполненные задачи (роль Environment engineer)

| Артефакт | Назначение |
|---|---|
| scripts/observability_load.py | Скрипт создающий вопроизводимую нагрузку |
---

## 2. Локальная проверка и CI

```powershell
python -m ruff check .
python -m pytest -q
```

- `ruff check .` — `All checks passed!`
- `pytest -q` — `207 passed`
