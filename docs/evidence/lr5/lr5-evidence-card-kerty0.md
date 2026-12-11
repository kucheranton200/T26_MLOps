# Evidence Card ЛР5 — Кабаков Григорий (@kerty0)

**Роль в ЛР5:** Environment engineer
**Команда:** team-2
**Репозиторий:** https://github.com/kucheranton200/T26_MLOps
**Ветка:** `data/lr5-conftest`
**Issue / PR:** #124 / PR #125
**Тег:** [`lr5-v1`](https://github.com/kucheranton200/T26_MLOps/releases/tag/lr5-v1)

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
- Role-specific run before final integration: `49 passed`; final integrated run on `main`: `62 passed` (see `reports/tests/lr5-pass.xml`).
- Итоговый прогон LR5 после объединения всех тестовых PR: `62 passed`; JUnit XML сохранён в `reports/tests/lr5-pass.xml`.
