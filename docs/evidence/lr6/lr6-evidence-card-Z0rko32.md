# Evidence Card ЛР6 — Кныш Радион (@Z0rko32)

**Роль в ЛР6:** Smoke-test engineer  
**Команда:** team-2  
**Репозиторий:** https://github.com/kucheranton200/T26_MLOps  
**Ветка:** `lab6/zorko32-work`  
**Базовый коммит main:** `51b29fa` (после слияния `lr5-v1` и PR #127 `serve.py`)  
**Issue:** [#108](https://github.com/kucheranton200/T26_MLOps/issues/108)  
**Тег:** `lr6-v1` _(ставится координатором @GlooshSl после слияния всех PR ЛР6)_

---

## 1. Выполненные задачи (роль Smoke-test engineer)

| Задача | Файл | Назначение |
|---|---|---|
| Smoke-скрипт контейнера | `scripts/container_smoke.py` | Ожидание `GET /readyz` (200) с таймаутом, отправка `POST /predict` с 6 признаками ранней конфигурации, проверка `predicted_class` (`"Dropout"` / `"Enrolled"` / `"Graduate"` или `0/1/2`, отклонение `bool`), вероятностей в `[0, 1]` с суммой `1.0 ± 1e-5`, непустых `model_version` и `request_id`, запись компактного JSON без секретов |
| Unit-тесты smoke-скрипта | `tests/test_container_smoke.py` | 13 тестов валидации строковых/числовых классов, отклонения `bool`/невалидных вероятностей и записи JSON-отчёта |
| HTTP API-тесты `serve.py` | `tests/test_students_api.py` | 11 тестов на живом `ThreadingHTTPServer` с реальной `skops`-моделью: `/healthz` (200), `/readyz` (200 / 503 при отсутствии модели), `/predict` (200 / 422 для пропущенных/лишних/future-полей, выхода за границы, неверных типов и битого JSON / 503), `404` и сквозной прогон `scripts/container_smoke.py` против `serve.py` |
| Таблица ролей | `docs/team-roles.md` | Добавлена строка роли `@Z0rko32` для ЛР6 |

---

## 2. Локальная проверка

```powershell
python -m ruff check .
python -m pytest tests/test_container_smoke.py tests/test_students_api.py -v
python -m pytest -q
```

- `ruff check .` — `All checks passed!`
- `pytest tests/test_container_smoke.py tests/test_students_api.py -v` — `24 passed`
- Находки при тестировании `serve.py` ЛР6 (зафиксированы для исправления при переходе на FastAPI v0.3.0 в ЛР7):
  1. `_load_contract_bounds` в `serve.py` читает ключи `min`/`max`, тогда как в `data/students_contract.json` используются `minimum`/`maximum`.
  2. `load_model_state` не перехватывает `zipfile.BadZipFile` при повреждённом `.skops`-файле.

---

## 3. Ожидающие интеграционные проверки

- Живой прогон `scripts/container_smoke.py` против Docker Compose-стека (`reports/container/lr6-smoke.json`) выполняется после слияния `compose.yaml` (`@GlooshSl`, PR #69).

---

## 4. Использование ИИ

При подготовке `scripts/container_smoke.py`, `tests/test_container_smoke.py`, `tests/test_students_api.py` и оформлении карточки использовался ИИ-ассистент; код проверен линтером `ruff` и тестами `pytest`.
