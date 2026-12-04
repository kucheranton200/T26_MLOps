# Evidence Card ЛР6 — Кныш Радион (@Z0rko32)

**Роль в ЛР6:** Smoke-test engineer  
**Команда:** team-2  
**Репозиторий:** https://github.com/kucheranton200/T26_MLOps  
**Ветка:** `lab6/zorko32-work`  
**Базовый коммит main:** `8735ae2`  
**Issue:** [#108](https://github.com/kucheranton200/T26_MLOps/issues/108)  
**Тег:** `lr6-v1` _(ставится координатором @GlooshSl после слияния всех PR ЛР6)_

---

## 1. Выполненные задачи (роль Smoke-test engineer)

| Задача | Файл | Назначение |
|---|---|---|
| Smoke-скрипт контейнера | `scripts/container_smoke.py` | Ожидание `GET /readyz` (200) с таймаутом, отправка `POST /predict` с 6 признаками ранней конфигурации, проверка `predicted_class` in `{0, 1, 2}`, вероятностей `Dropout`/`Enrolled`/`Graduate` в `[0, 1]` с суммой `1.0 ± 1e-5`, непустых `model_version` и `request_id`, запись компактного JSON без секретов |
| Unit-тесты smoke-скрипта | `tests/test_container_smoke.py` | 7 изолированных тестов валидации ответа `/predict` и записи JSON-отчёта через `unittest.mock` и `tmp_path` |
| Таблица ролей | `docs/team-roles.md` | Добавлена строка роли `@Z0rko32` для ЛР6 |

---

## 2. Локальная проверка

```powershell
python -m ruff check .
python -m pytest tests/test_container_smoke.py -v
python -m pytest -q
```

- `ruff check .` — `All checks passed!`
- `pytest tests/test_container_smoke.py -v` — `7 passed`
- `pytest -q` — `57 passed`

---

## 3. Ожидающие зависимости (дополняются после слияния коллег)

- `tests/test_students_api.py` и живой `reports/container/lr6-smoke.json` (включая Defect Injection по контейнеру) будут добавлены в эту же ветку после появления `src/mlops_project/students/serve.py` (`@Vikabh`), `Dockerfile` (`@kerty0`) и `compose.yaml` (`@GlooshSl`).

---

## 4. Использование ИИ

При подготовке `scripts/container_smoke.py`, `tests/test_container_smoke.py` и оформлении карточки использовался ИИ-ассистент; код проверен линтером `ruff` и тестами `pytest`.
