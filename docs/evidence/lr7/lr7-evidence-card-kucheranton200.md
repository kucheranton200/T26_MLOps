# Evidence Card ЛР7 — Кучер Антон (@kucheranton200)

**Роль в ЛР7:** HTTP smoke & Repo reviewer  
**Команда:** team-2  
**Репозиторий:** https://github.com/kucheranton200/T26_MLOps  
**Ветка:** `lab7/kucheranton200-work`  
**Issue:** [#100](https://github.com/kucheranton200/T26_MLOps/issues/100)  
**Тег:** `lr7-v1` _(ставится координатором @GlooshSl после слияния всех PR ЛР7)_

---

## 1. Выполненные задачи (роль HTTP smoke & Repo reviewer)

| Задача | Файл | Назначение |
|---|---|---|
| HTTP contract smoke-скрипт | `scripts/api_contract_smoke.py` | Проверка `/healthz`, `/readyz` (polling с timeout), `/openapi.json` (`0.3.0`), `/metrics` и 4 кейсов `POST /predict` (`valid`, `out_of_range`, `unknown_field`, `wrong_type`), включая корреляцию `X-Request-ID` и `request_id` |
| Тесты HTTP smoke-скрипта | `tests/test_api_contract_smoke.py` | Изолированный mock HTTP-сервер контракта ЛР7, проверка успешного прохождения 4 кейсов и негативного сценария (Defect Injection) |
| Отчёт HTTP smoke | `reports/api/lr7-contract-smoke.json` | Сгенерированный отчёт по 4 кейсам контракта |

---

## 2. Локальная проверка и тесты

Примечание интеграции 10.12.2026 (Release lead): приведённые ниже результаты
относятся к исходной авторской проверке. Её mock-отчёт сохранён без правок в
`reports/api/fixtures/lr7-contract-smoke-mock.json`; настоящий HTTP-отчёт
формируется отдельно после интеграции API. Уточнены строковый predicted_class,
границы контракта и сохранение request/response headers в smoke-скрипте.

```bash
.venv/bin/ruff check .
.venv/bin/pytest -q
```

- `ruff check .` — `All checks passed!`
- `pytest -q` — `52 passed` (включая 2 новых теста в `tests/test_api_contract_smoke.py`).
- Поскольку `src/mlops_project/students/serve.py` от `@Z0rko32` и `@Vikabh` ещё не влит в `main`, отчёт `reports/api/lr7-contract-smoke.json` сформирован против локального mock HTTP-сервера, реализующего строгий контракт ЛР7 (`0.3.0`, `extra="forbid"`, `strict=True`, `X-Request-ID`, `ErrorResponse`).

---

## 3. Практика Defect Injection

В соответствии с матрицей дефектов `docs/plans/lr7-plan.md`:

- **Дефект:** отключение строгого режима типов (`strict_types=False`) — сервер принимает строку `"19"` вместо `int` в поле `Age`.
- **Целевой тест (Node ID):** `tests/test_api_contract_smoke.py::test_api_contract_smoke_fails_when_strict_types_disabled`
- **Зафиксированный сигнал об ошибке:**
  ```text
  AssertionError: Case 'wrong_type': expected status 422, got 200
  ```
- **Диагностика и восстановление:** без `strict=True` Pydantic/сервер неявно приводит `"19"` к `19` и возвращает `200 OK` вместо `422 Unprocessable Entity`. При включённом `strict_types=True` кейс `wrong_type` стабильно возвращает `422` (`error_code: "validation_error"`).
