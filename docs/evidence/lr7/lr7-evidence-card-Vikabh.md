# Evidence Card ЛР7 — Бахарева Виктория (@Vikabh)

**Роль в ЛР7:** Compatibility & Lifecycle engineer  
**Команда:** team-2  
**Репозиторий:** https://github.com/kucheranton200/T26_MLOps  
**Ветка:** `lab7/Vikabh-work`  
**Issue:** [#139](https://github.com/kucheranton200/T26_MLOps/issues/139)  
**PR:** [#141](https://github.com/kucheranton200/T26_MLOps/pull/141)
**Ревью коллеги:** [Ревью PR #101 (@kucheranton200)](https://github.com/kucheranton200/T26_MLOps/pull/101#pullrequestreview-6267266672)  
**Тег:** `lr7-v1` *(ставится координатором @GlooshSl после слияния всех PR ЛР7)*  
**Image ID / тег образа:** `[укажи sha256 или тег образа, если собирался]`

---

## 1. Выполненные задачи (роль Compatibility & Lifecycle engineer)

| Задача | Файл | Назначение |
|---|---|---|
| ADR по строгости контракта и версии `0.3.0` | `docs/adr/0005-api-contract-strictness.md` | Обоснование `extra="forbid"`, `strict=True` (запрет `"9"`, `bool`, `float` и признаков будущего), единого `ErrorResponse`, сквозного `X-Request-ID` и поведения `lifespan` |
| `lifespan` загрузки `skops`-модели и `503` `not_ready` | `src/mlops_project/students/serve.py` | Однократная загрузка модели при старте, возврат `503` (`error_code="not_ready"`) при отсутствии файла модели, наблюдаемое падение при битом артефакте и прокидка `X-Request-ID` |
| Таблица совместимости изменений API | `docs/reports/lr7-compatibility.md` | Правила MAJOR / MINOR / PATCH и матрица влияния изменений контракта v0.3.0 |
| Обновление документации | `README.md` | Описание эндпоинтов, контракта `0.3.0`, OpenAPI и команд проверки |

---

## 2. Локальная проверка и ревью

- Ревью PR `#101` (`@kucheranton200`): https://github.com/kucheranton200/T26_MLOps/pull/101#pullrequestreview-6267266672
- `ruff check .`: `[укажи результат, например: All checks passed!]`
- `pytest -q`: `[укажи результат, например: passed]`
- `X-Request-ID` / `request_id`: `[укажи фактический request_id из ответа /readyz или /predict]`

---

## 3. Практика Defect Injection / проверка неготовности

В соответствии с матрицей дефектов `docs/plans/lr7-plan.md` и ролью Compatibility & Lifecycle engineer:

- **Сценарий / дефект:** `/readyz` (и `/predict`) при отсутствии модели по `MODEL_PATH` или при отключённой проверке готовности.
- **Ожидаемый сигнал:** статус `503 Service Unavailable` с `error_code="not_ready"` и совпадением `request_id` с заголовком `X-Request-ID` (а при повреждённом файле модели — наблюдаемая ошибка загрузки при старте).
- **Фактический результат:** `[вставь статус, код ошибки и request_id / вывод проверки]`.
- **Диагностика и восстановление:** временные проверки не коммитились в `lab7/Vikabh-work`, в ветке оставлены только целевые изменения ЛР7.
