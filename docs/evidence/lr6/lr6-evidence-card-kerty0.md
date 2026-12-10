# Evidence Card ЛР5 — Кабаков Григорий (@kerty0)

**Роль в ЛР6:** Environment engineer
**Команда:** team-2
**Репозиторий:** https://github.com/kucheranton200/T26_MLOps
**Ветка:** `lr6-dockerfile`
**Issue / PR:** #129 / PR #130
**Тег:** `lr6-v1` _(ставится после слияния всех PR по ЛР6)_

---

## 1. Выполненные задачи (роль Environment engineer)

| Артефакт | Назначение |
|---|---|
| Dockerfile | Содержит инструкцию для docker build |
---

## 2. Локальная проверка и CI

```powershell
python -m ruff check .
python -m pytest -q
```

- `ruff check .` — `All checks passed!`
- `pytest -q` — `50 passed`
