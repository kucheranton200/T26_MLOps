# Evidence Card ЛР8 — Кабаков Григорий (@kerty0)

**Роль в ЛР8:** Environment engineer
**Команда:** team-2
**Репозиторий:** https://github.com/kucheranton200/T26_MLOps
**Ветка:** `lab8/kerty0-work`
**Issue / PR:** #167 / PR #168
**Тег:** `lr8-v1` _(ставится после слияния всех PR по ЛР8)_

---

## 1. Выполненные задачи (роль Environment engineer)

| Артефакт | Назначение |
|---|---|
| .github/workflows/ci.yml | Добавил job container, которая создаю докер образ после прохождения quality |
---

## 2. Локальная проверка и CI

```powershell
python -m ruff check .
python -m pytest -q
```

- `ruff check .` — `All checks passed!`
- `pytest -q` — `156 passed`
