# Evidence Card ЛР5 — Кабаков Григорий (@kerty0)

**Роль в ЛР5:** Environment engineer
**Команда:** team-2
**Репозиторий:** https://github.com/kucheranton200/T26_MLOps
**Ветка:** `data/lr5-conftest`
**Issue / PR:** #124 / PR #125
**Тег:** `lr4-v1` _(ставится после слияния всех PR по ЛР4)_

---

## 1. Выполненные задачи (роль Environment engineer)

| Артефакт | Назначение |
|---|---|
| tests/conftest.py | Содержит общие fixtures |
| tests/test_students_contract.py | Использует новые общие fixtures для негативных проверок |
---

## 2. Локальная проверка и CI

```powershell
python -m ruff check .
python -m pytest -q
```

- `ruff check .` — `All checks passed!`
- `pytest -q` — `49 passed`
