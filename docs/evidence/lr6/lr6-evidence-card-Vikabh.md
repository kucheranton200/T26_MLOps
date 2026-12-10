# Evidence Card — ЛР6 (Вариант 10: Отчисление студентов)

- **Автор:** `@Vikabh`
- **Рабочая ветка:** `lab6/Vikabh-work`
- **Связанный Issue:** `#126`
- **Мой Pull Request:** `#127` — `[ЛР6] Model artifact engineer: ADR 0004 и сервис serve.py` (`https://github.com/kucheranton200/T26_MLOps/pull/127`, ревьюеры: `Z0rko32`, `GlooshSl`, `kerty0`)
- **Код-ревью коллеги:** ревью в PR `#69` (`GlooshSl` — Release lead: план, `compose.yaml`, `contract`/`params`, повреждённый `skops`, отчёты `inspect`/`smoke` и релизные артефакты) — `https://github.com/kucheranton200/T26_MLOps/pull/69#pullrequestreview-6265934546`

## 1. Выполненные задачи и артефакты
- Зафиксирован **ADR 0004** (сборка модели в стадии `quality`, формат `skops` вместо `joblib`).
- Реализован HTTP-сервис `src/mlops_project/students/serve.py` на порту `8080` с эндпоинтами `/healthz`, `/readyz` и `/predict` (проверка `skops`, валидация `feature_names_in_` и диапазонов контракта, `model_version`, `request_id`).
- Выполнено ревью PR `#69` для `GlooshSl` (`https://github.com/kucheranton200/T26_MLOps/pull/69#pullrequestreview-6265934546`).
- Оформлена личная карточка доказательств `docs/evidence/lr6/lr6-evidence-card-Vikabh.md`.

## 2. Проверка готовности и дефект (`DEF-LAB6-01`)
- **Сценарий:** запуск сервера с переменной `MODEL_PATH=no_such_model.skops` (файл модели отсутствует) и проверка эндпоинтов по `http://127.0.0.1:8080`.
- **Результат проверки:**
  - `GET /healthz` -> `200 OK` (`{"status":"ok"}`)
  - `GET /readyz` -> `503 Service Unavailable` (`model not ready`), так как файл модели по `MODEL_PATH` отсутствует
- **Ожидаемое поведение:** `/healthz` возвращает `200 OK` при живом процессе, а `/readyz` возвращает `503 Service Unavailable`, пока модель не доступна по `MODEL_PATH`.
