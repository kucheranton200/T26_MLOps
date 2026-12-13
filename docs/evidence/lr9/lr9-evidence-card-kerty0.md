# Evidence Card ЛР9 — Кабаков Григорий (@kerty0)

**Роль в ЛР6:** Environment engineer
**Команда:** team-2
**Репозиторий:** https://github.com/kucheranton200/T26_MLOps
**Ветка:** `lab9/kerty0-work`
**Issue / PR:** #169 / PR #170
**Тег:** `lr9-v1` _(ставится после слияния всех PR по ЛР9)_

---

## 1. Выполненные задачи (роль Environment engineer)

| Артефакт | Назначение |
|---|---|
| pyptoject.toml | Добавлена orchestration зависимость prefect |
| src/mlops_project/students/orchestration.py | Добалены preprocess_stage + task preprocess |
---

## 2. Локальная проверка и CI

```powershell
python -m ruff check .
python -m pytest -q
```

- `ruff check .` — `All checks passed!`
- `pytest -q` — `156 passed`
