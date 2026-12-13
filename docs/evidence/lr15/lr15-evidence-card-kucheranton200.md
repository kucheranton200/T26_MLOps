# Evidence Card ЛР15 — Кучер Антон (@kucheranton200)

**Роль в ЛР15:** Workload / Protocol & Generator owner  
**Команда:** team-2  
**Репозиторий:** https://github.com/kucheranton200/T26_MLOps  
**Ветка:** `lab15/kucheranton200-work`  
**Issue:** [#120](https://github.com/kucheranton200/T26_MLOps/issues/120)  
**Тег:** `lr15-v1` _(ставится координатором @GlooshSl после слияния всех PR ЛР15)_

---

## 1. Выполненные задачи (роль Workload / Protocol & Generator owner)

| Задача | Файл | Назначение |
|---|---|---|
| План ёмкости и нагрузки | `docs/capacity-plan.md` | Модель нагрузки (`steady` / `burst`), прогрев (`5` warm-up запросов), объяснение coordinated omission и SLO |
| Генератор нагрузки | `scripts/load_profile.py` | Отправка раннего payload варианта 10 на `POST /predict`, отделение `5` warm-up запросов от замеров, `ThreadPoolExecutor`, запись raw JSON (`latency_ms`, `status_code`, `wall_duration_s`) |
| Тесты генератора нагрузки | `tests/test_load_profile.py` | Проверка отделения warm-up, режимов `steady` и `burst` и структуры raw JSON на локальном mock HTTP-сервере |

---

## 2. Локальная проверка и тесты

```bash
.venv/bin/ruff check .
.venv/bin/pytest tests/test_load_profile.py -q
.venv/bin/pytest -q
```

- `ruff check .` — `All checks passed!`
- `pytest -q` — `51 passed` (включая тест в `tests/test_load_profile.py`).
- Подтверждено: `warmup_count=5` не попадает в массив `results` (`len(results) == requests_count`), фиксируются все статусы и `wall_duration_s`.
