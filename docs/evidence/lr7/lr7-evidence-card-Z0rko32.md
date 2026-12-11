# Evidence Card ЛР7 — Кныш Радион (@Z0rko32)

**Роль в ЛР7:** API contract engineer  
**Команда:** team-2  
**Репозиторий:** https://github.com/kucheranton200/T26_MLOps  
**Ветка:** `lab7/zorko32-work`  
**Базовый коммит main:** `e76e3ff` (`lr6-v1`)  
**Проверяемый API commit кандидата ЛР7 (PR #75):** `f470d4d2284c124414af96ca8245faf069e740ec` (голова `c8f3ce8`)  
**Тег:** `lr7-v1` _(ставится координатором @GlooshSl после слияния всех PR ЛР7)_

---

## 1. Выполненные задачи и вклад в ЛР7

- **Независимое ревью PR коллег ЛР7 (одобрено без мерджа):**
  - [PR #101](https://github.com/kucheranton200/T26_MLOps/pull/101) (`@kucheranton200`, `scripts/api_contract_smoke.py`, тесты и evidence card) — `APPROVED`, CI `quality: SUCCESS`.
  - [PR #141](https://github.com/kucheranton200/T26_MLOps/pull/141) (`@Vikabh`, `ADR 0005`, `lifespan` в `serve.py`, `docs/reports/lr7-compatibility.md`, `README.md`, evidence card) — на первичном ревью выявлен и исправлен невидимый символ `U+200B` в пути файла `docs/reports/lr7-compatibility.md` и разобрано падение теста ЛР6 при смене контракта 503 на `ErrorResponse`; после исправлений — `APPROVED`, CI `quality: SUCCESS`.
- **Проверка интеграционного кандидата FastAPI `0.3.0` (`f470d4d` в PR #75):**
  - Подтверждён строгий контракт `PredictionRequest` (`extra="forbid"`, 6 ранних целочисленных признаков), `PredictionResponse`, `ErrorResponse` (422/503/500), сквозная корреляция `X-Request-ID` (header + JSON body) и JSON `/metrics`.
  - Отдельные правки `serve.py` не дублируются в этой ветке во избежание конфликтов с зафиксированным в `lr7-v1.md` проверенным коммитом `f470d4d` (PR #75).

---

## 2. Негативный сценарий (Defect Injection, раздел 5 плана ЛР7)

Выполнен в изолированном временном `git worktree` на коммите `c8f3ce8` (включающем `f470d4d`); дефект в Git не коммитился и полностью откатан.

- **Назначенный дефект `@Z0rko32`:** перестать возвращать заголовок `X-Request-ID` в ответе (`response.headers["X-Request-ID"] = request.state.request_id` в `src/mlops_project/students/serve.py`).
- **Заранее названные `test node ID`:**
  - `tests/test_students_api.py::test_healthz_readyz_and_predict_valid`
  - `tests/test_students_api.py::test_request_id_is_generated_for_absent_or_invalid_value[None]` (и остальные 4 параметризованных кейса).
- **До дефекта (baseline):** `6 passed, 58 deselected`.
- **С дефектом:** `6 failed, 58 deselected` — все 6 проверок упали с `KeyError: 'X-Request-ID'` в `httpx/_models.py:302` на проверке совпадения заголовка `response.headers["X-Request-ID"]` с `body["request_id"]`.
- **После отката дефекта:** `6 passed, 58 deselected`, временный worktree удалён.

---

## 3. Локальная проверка ветки

```powershell
python -m ruff check .
python -m pytest -q
```

- Окончания строк — строго LF, секреты и локальные абсолютные пути отсутствуют.
