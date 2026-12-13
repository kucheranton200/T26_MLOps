# ЛР7 — риски API и проверяемые критерии

Подготовлено 2026-12-10 в Draft PR #75 / Issue #143. Основа — разделы 11–17
[методички ЛР7](https://github.com/Irina-64/T26_MLOps/blob/270431d9c7f806a8804fa5402aaf20029228a19b/Лабораторные%20работы/ЛР7/ЛР7%20Сервис%20предсказаний%20и%20контракт%20API.md).
Критерии проверены на API-кандидате `f470d4d`: локально 170 тестов passed;
контейнерный результат и машинные артефакты фиксируются в релизной записке.

| Риск | Решение контракта | Проверка и ожидаемый результат | Ответственный |
|---|---|---|---|
| Клиент отправляет признак будущего | Pydantic extra=forbid; только 6 enrollment-признаков | Добавить Sem1Grade, Sem2Grade или Target: 422, validation_error; OpenAPI additionalProperties=false | API engineer / contract tests |
| Тип молча преобразован | Строгие integer, включая поля с enum 0/1 | Строка, bool и float для каждого integer-поля: 422; граничные допустимые целые принимаются | API engineer / contract tests |
| Диапазоны API расходятся с данными | Contract 2.0.0: Age 16–99, PrevGrade/AdmissionGrade 100–185 | Проверить обе границы и соседние значения; сопоставить OpenAPI minimum/maximum с JSON-контрактом | OpenAPI reviewer / contract tests |
| Ответ незаметно ломает клиента | PredictionResponse, строковый predicted_class, три именованные вероятности | Валидный запрос: 200, полный ответ; вероятности конечны и суммируются в 1; OpenAPI response model и версии согласованы | API engineer / OpenAPI reviewer |
| Процесс жив, но модель не готова | Lifespan загружает модель один раз; missing model -> not_ready | TestClient: healthz 200, readyz/predict 503 с ErrorResponse. Повреждённая модель — наблюдаемый отказ startup, без частичного состояния | Lifecycle engineer / contract tests |
| Нельзя связать ошибку с запросом | X-Request-ID и request_id совпадают; пустой/недопустимый ID заменяется UUID | Для успеха и ошибок проверить header/body; повторить без входного ID, с пустым и слишком длинным ID | API engineer / HTTP smoke |
| Клиент зависит от нестабильного текста ошибки | Стабильные error_code, location, status; без traceback/секретов | Проверять validation_error/not_ready и структуру details, не точную строку сообщения Pydantic | Contract tests / HTTP smoke |
| Schema или smoke не относятся к коду релиза | Экспорт из зафиксированного API commit; реальный HTTP smoke | info.version=0.3.0; схемы request/response/errors; минимум 4 HTTP cases; указаны commit/image ID. Mock-тесты не заменяют реальный отчёт | Release lead / HTTP smoke |

## Контроль собственного артефакта Release lead

`scripts/export_openapi.py` вызывает `app.openapi()` без HTTP и lifespan,
проверяет базовую структуру документа и `info.version=0.3.0`, сохраняет UTF-8/LF
без BOM. Автономные тесты `tests/test_export_openapi.py` проверяют экспорт,
некорректный import target, отсутствие app, ошибку импорта, неверную версию,
некорректный документ/NaN и сохранность предыдущего отчёта при этих отказах.

Экспортёр не заменяет contract tests: корректность шести полей, `$ref` к
PredictionRequest/PredictionResponse/ErrorResponse, статусов и endpoint-ов
проверяется на реальном FastAPI app тестом `test_openapi_contract_and_data_bounds`. Синтетическая schema
из unit-теста никогда не сохраняется как `reports/openapi/lr7-openapi.json`.

Назначенный отказ Release lead выполнен 10.12.2026. До инъекции указан node ID
`tests/test_students_api.py::test_openapi_contract_and_data_bounds`.
Локальный pytest-plugin вне репозитория удалил документированный 503 из OpenAPI
объекта тестового приложения; тест упал с `KeyError: '503'` (1 failed).
Повтор без plugin дал 1 passed. Исходники и сохранённая схема не изменялись
искусственным дефектом. Это schema-test, HTTP status/request ID к нему неприменимы.
