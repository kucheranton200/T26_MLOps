# ЛР7 v1 — кандидат релиза

Обновлено: 10.12.2026. Команда team-2, вариант 10 «Отчисление студентов».
ЛР6 выпущена как lr6-v1; ЛР7 ещё не опубликована и остаётся кандидатом в PR #75.

## Исходники и состав

Проверяемый API commit: `f470d4d2284c124414af96ca8245faf069e740ec`.
Ветка `lab7/glooshsl-work`, Issue #143 / PR #75. Исходные части #101
(`9dfb08a`) и #141 (`da666e8`) включены обычными merge-коммитами с сохранением
истории; их отдельные PR ещё требуют независимого review.

- FastAPI app `mlops_project.students.serve:app`, версия API 0.3.0; штатный
  `python -m mlops_project.students.serve` запускает Uvicorn.
- Шесть строгих integer-полей, extra forbid; диапазоны сверены с contract 2.0.0.
- Типизированный ответ со строковым классом, тремя вероятностями, model version
  и request ID; инварианты суммы вероятностей и выбранного класса проверяются.
- Единые ошибки 422/503, корреляция X-Request-ID, безопасный 500 без внутренних
  путей/payload/traceback в HTTP. Допустимый входящий ID — 1–128 ASCII-символов
  `[A-Za-z0-9._:-]`, иначе UUID.
- ASGI lifespan загружает модель один раз. Missing model → 503; corrupted или
  untrusted skops → отказ startup. `/healthz`, `/readyz`, `/predict`, JSON
  `/metrics`, `/openapi.json`, `/docs` реализованы.
- Экспорт OpenAPI, контрактные TestClient-тесты и реальный HTTP smoke.

## Проверки до review

Локально: Ruff passed, полный pytest **170 passed**, 2 предупреждения
об устаревании API зависимостей (Starlette/httpx и SQLAlchemy/MLflow).
Отдельный targeted-прогон API/lifecycle/export: 84 passed.

Назначенный negative case Release lead:
`tests/test_students_api.py::test_openapi_contract_and_data_bounds`.
Вне репозитория подключён временный pytest-plugin, убирающий только 503 из
schema объекта тестового приложения. Получено **1 failed, KeyError: '503'**;
без plugin — **1 passed**. Искусственный дефект в код и экспорт не попадал.
HTTP status/request ID к этому schema-test неприменимы.

Linux Docker build завершён: Ruff, валидация, preprocess/split/train и
**170 passed, 20 warnings** (Starlette/httpx, scikit-learn C, SQLAlchemy/MLflow).
Образ `mlops-students-dropout:lr7-f470d4d`:

- Image ID: `sha256:b4bdc466b86d6a029a257b40c1b78a252d307edd8c5d5a0b980c8f8fc88117ed`.
- Размер: 596452021 байт; UID/GID 10001:10001.
- Compose: healthy, read-only rootfs, CapDrop ALL, no-new-privileges.
- Настоящий HTTP smoke: valid 200, out_of_range 422, unknown_field 422,
  wrong_type 422; request ID совпадает в header и body каждого ответа.
- Model version: `early-9bb914497048`; valid case — `Enrolled`,
  request ID `smoke-valid-2b58338b`.
- Сохранённая OpenAPI структурно точно совпала с `/openapi.json` работающего
  образа; `/docs` вернул HTTP 200.

Сверка происхождения: контейнер собран из commit f470d4d, отчёты сгенерированы
после фиксации этого кода. Дополнение документов и reports не меняет входы
сборки; новая сборка после review не назначается автоматически.

CI API commit f470d4d успешен: [push](https://github.com/kucheranton200/T26_MLOps/actions/runs/48520400170),
[pull_request](https://github.com/kucheranton200/T26_MLOps/actions/runs/48520413551).
Последующие commits документов/отчётов дополнительно проверяются обычным CI.

Дополнительное воспроизведение: чистый клон f470d4d без локального model.skops
заново прошёл установку quality-зависимостей, обучение и **170 passed**.
Образ `mlops-students-dropout:lr7-f470d4d-clean`, image ID
`sha256:824900c9d509a6c892ca7fbb3749cd0bdd1524f4377b2d286106cfe44a6b9d52`,
также прошёл четыре HTTP-кейса на отдельном loopback-порту. Временный контейнер
удалён после проверки; основной экземпляр кандидата работает на 8081.

## Воспроизведение

В отдельном checkout указанного API commit, из корня проекта:

```powershell
python -m pip install -e ".[dev,tracking]"
python -m ruff check .
python -m pytest -q
python scripts/export_openapi.py --output reports/openapi/lr7-openapi.json
$env:IMAGE_TAG = "lr7-f470d4d"
$env:APP_PORT = "8081"
docker compose -p t26-mlops-lr7 build --pull
docker compose -p t26-mlops-lr7 up --detach --wait --wait-timeout 90
python scripts/api_contract_smoke.py --base-url http://127.0.0.1:8081 --output reports/api/lr7-contract-smoke.json
```

Порт 8081 выбран для отдельного экземпляра ЛР7; внутри контейнера по-прежнему
8080. Зависимости не полностью закреплены: повторная сборка может изменить
image ID и model version. Локальный image ID не является registry digest.

## Артефакты и границы

- [OpenAPI](../../reports/openapi/lr7-openapi.json) создаётся из app командой.
- [HTTP smoke](../../reports/api/lr7-contract-smoke.json) создан реальным HTTP-скриптом.
- [Исторический mock](../../reports/api/fixtures/lr7-contract-smoke-mock.json)
  содержит `early-mock123` и не является проверкой ML-модели.
- [Риски и negative case](../reports/lr7-risks-table.md),
  [совместимость](../reports/lr7-compatibility.md),
  [план](../plans/lr7-plan.md), [ADR](../adr/0005-api-contract-strictness.md).

Исходная работа участников сохранена. Исправления интеграции и недостающий
API/TestClient-код выполнены агентом под @GlooshSl; это не личные результаты
других участников. Их отсутствующие подтверждения не заполняются вымышленными
проверками. До lr7-v1 нужны актуальные независимые approval, зелёный CI,
завершение личных доказательств и интеграция PR. После merge сверяются входы
с проверенным commit; изменения только docs/reports не требуют второго PR
отчётов и автоматической пересборки.
