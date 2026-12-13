# План ЛР7: Сервис предсказаний и контракт API (вариант 10, «Отчисление студентов»)

Координатор (Release lead): @GlooshSl  
Репозиторий команды: https://github.com/kucheranton200/T26_MLOps  
Контрольная точка: tag `lr7-v1`  
Внутренний срок команды: ориентировочно 4–7 дней после закрытия ЛР6 (`lr6-v1`). Точные даты фиксируются при старте этапа.  
Основа: [оригинальная методичка ЛР7](https://github.com/Irina-64/T26_MLOps/blob/270431d9c7f806a8804fa5402aaf20029228a19b/Лабораторные%20работы/ЛР7/ЛР7%20Сервис%20предсказаний%20и%20контракт%20API.md), учебный год 2026–2027; сверена 10.12.2026. Адаптация признаков сверена с `data/students_contract.json` версии 2.0.0 из кандидата ЛР6 `14ac53f`; отдельная спецификация варианта 10 в этой проверке не использовалась.

Статус: **Draft, интеграция ЛР7 разрешена после выпуска ЛР6.**
ЛР6 выпущена 10.12.2026: [lr6-v1](https://github.com/kucheranton200/T26_MLOps/releases/tag/lr6-v1),
commit `e76e3ffe66e814b20426dca5c45321a3607e3f92`. Ветка Release lead синхронизирована
с этой базой обычным merge без переписывания истории; готовность FastAPI и итоговых
API-артефактов проверяется отдельно до финального review.
Release lead: Issue [#143](https://github.com/kucheranton200/T26_MLOps/issues/143),
PR [#75](https://github.com/kucheranton200/T26_MLOps/pull/75).

---

## 1. Цель и границы работы

Сформировать явный и тестируемый HTTP-контракт сервиса предсказаний варианта 10 на базе контейнерной границы ЛР6: строгие Pydantic-схемы запроса и ответа без неявных преобразований и лишних полей, единый `ErrorResponse` для 422/503, сквозной `X-Request-ID` (header + body), корректный `lifespan` загрузки модели `skops`, сохранённая OpenAPI-спецификация и набор contract + HTTP smoke тестов.

### Командный результат (по методичке, раздел 3)

1. FastAPI-сервис версии `0.3.0` (`src/mlops_project/students/serve.py`).
2. Строгая модель запроса `PredictionRequest` без неизвестных полей (`extra="forbid"`, `strict=True`).
3. Типизированная модель ответа `PredictionResponse` с `predicted_class`, вероятностями 3 классов, `model_version` и `request_id`.
4. Единая модель ошибки `ErrorResponse` (`error_code`, `message`, `request_id`, `details`) для статусов 422 и 503.
5. Сквозной `X-Request-ID` в header ответа и поле `request_id` в JSON-теле (`/predict` и ошибки).
6. Эндпоинты `/healthz`, `/readyz`, `/predict`, `/metrics`, `/openapi.json`, `/docs`.
7. Сохранённая OpenAPI-схема `reports/openapi/lr7-openapi.json` (из принимаемого коммита).
8. Pytest contract tests (`tests/test_students_api.py`): OpenAPI, входы, выходы, readiness 503, `X-Request-ID`.
9. HTTP-отчёт `reports/api/lr7-contract-smoke.json` минимум с четырьмя кейсами (`valid`, `out_of_range`, `unknown_field`, `wrong_type`).
10. Таблица совместимости изменений API (`docs/reports/lr7-compatibility.md`) и таблица рисков (`docs/reports/lr7-risks-table.md`).
11. Issue, сквозные PR по веткам `lab7/<логин>-work`, ревью, индивидуальные evidence cards, аннотированный tag `lr7-v1`.

### Что не входит в ЛР7

- разделение GitHub Actions на `quality` и `container` gates (ЛР8);
- оркестрация обучения в Prefect 3 (ЛР9);
- MLflow Model Registry и управляемый выпуск (ЛР10);
- полноценные Prometheus-дашборды и алерты (ЛР11): в ЛР7 `/metrics` остаётся базовым техническим эндпоинтом.

### Что меняем и что нет

| Категория | Что |
|---|---|
| Не меняем | `students/dvc.yaml`, `students/dvc.lock`, `students/params.yaml`; модули `preprocess.py`, `split_data.py`, `train.py`, `evaluate.py`; `data/students_sample.csv`, `data/students_contract.json`; тесты ЛР4–ЛР5; порт 8080 и базовые пути `/healthz`, `/readyz`, `/predict`; теги `lr3-v1`..`lr6-v1` |
| Согласованно изменяем | `src/mlops_project/students/serve.py` (переход на FastAPI 0.3.0 вместо stdlib HTTP server), `tests/test_students_api.py` (переход на TestClient с сохранением проверяемых инвариантов), `pyproject.toml` (FastAPI/Pydantic/uvicorn и тестовый HTTP-клиент), Dockerfile/CMD при необходимости запуска ASGI, `README.md`, `docs/adr/` |
| Новое | `scripts/export_openapi.py`, `scripts/api_contract_smoke.py`, `reports/openapi/lr7-openapi.json`, `reports/api/lr7-contract-smoke.json`, `docs/reports/lr7-compatibility.md`, `docs/reports/lr7-risks-table.md`, `docs/releases/lr7-v1.md`, `docs/evidence/lr7/` |

---

## 2. Роли команды (ротация относительно ЛР6)

В ЛР6: `@GlooshSl` (Release lead & Runtime security), `@Vikabh` (Service engineer), `@Z0rko32` (API test & Smoke), `@kerty0` (Container build), `@kucheranton200` (Repo & Security reviewer). В ЛР7 роли ротируются:

| Роль в ЛР7 | Ответственный | Отличие от ЛР6 и зона ответственности |
|---|---|---|
| Release lead & OpenAPI reviewer | @GlooshSl | План, экспорт и проверка `reports/openapi/lr7-openapi.json`, таблица рисков `docs/reports/lr7-risks-table.md`, релизная записка, тег `lr7-v1`, черновик ЛР8 |
| API contract engineer | @Z0rko32 | Переход от тестов к реализации контракта: `PredictionRequest`, `PredictionResponse`, `ErrorResponse`, middleware `X-Request-ID`, `/metrics` и версия `0.3.0` в `serve.py` |
| Compatibility & Lifecycle engineer | @Vikabh | Реализация `lifespan` загрузки `skops`-модели (503 при отсутствии, отказ при порче), таблица совместимости изменений, ADR по строгости контракта, `README.md` |
| Contract test engineer | @kerty0 | Расширение `tests/test_students_api.py` (8+ обязательных contract tests с параметризацией и проверкой OpenAPI schema) |
| HTTP smoke & Repo reviewer | @kucheranton200 | `scripts/api_contract_smoke.py`, `reports/api/lr7-contract-smoke.json`, проверка на чистом клоне в Docker Compose |

---

## 3. Таблица задач

Ветки: существующие `lab7/<логин>-work`; черновики готовятся до `lr6-v1`, после выпуска синхронизируются с интегрированной ЛР6. Коммиты по Conventional Commits. Готовность отдельных артефактов не разрешает раннее слияние.

| № | Задача | Ответственный | Файлы | Ревью | Срок | Готово, когда |
|---|---|---|---|---|---|---|
| 0 | Предусловия: проверка стенда | вся команда | - | - | D1 | `docker compose version`, `python -m pytest -q` зелёные на `lr6-v1` |
| 1 | План ЛР7 | @GlooshSl | `docs/plans/lr7-plan.md` | @kucheranton200, @Z0rko32 | D1 | Draft PR открыт в ЛР6, влит после `lr6-v1`, у каждого своя issue |
| 2 | ADR «Строгость API-контракта и версия 0.3.0» | @Vikabh | `docs/adr/NNNN-api-contract-strictness.md` | @GlooshSl | D2 | Обоснованы `extra="forbid"`, `strict=True` (запрет `"9"`, `bool`, `float`), единый `ErrorResponse` |
| 3 | Контракт API в `serve.py` | @Z0rko32 | `src/mlops_project/students/serve.py` | @Vikabh, @kerty0 | D2 | Pydantic `PredictionRequest`/`PredictionResponse`/`ErrorResponse`, middleware `X-Request-ID`, `GET /metrics`, `version="0.3.0"` |
| 4 | Lifespan модели и обработка 503 | @Vikabh | `src/mlops_project/students/serve.py` | @Z0rko32 | D2 | Модель грузится 1 раз в `lifespan`; при отсутствии -> `/readyz` и `/predict` дают 503 (`error_code="not_ready"`); при порче startup падает наблюдаемо |
| 5 | Скрипт экспорта OpenAPI | @GlooshSl | `scripts/export_openapi.py`, `tests/test_export_openapi.py` | @Z0rko32 | D2 | Импортирует `serve:app`, вызывает `app.openapi()` без HTTP/lifespan; проверяет version 0.3.0, пишет UTF-8/LF без BOM; при отсутствии API завершает с ошибкой и не подменяет отчёт |
| 6 | Unit contract tests (pytest) | @kerty0 | `tests/test_students_api.py` | @Z0rko32, @Vikabh | D3 | Покрыты все 8 обязательных кейсов раздела 12 методички (без Docker и сети, `TestClient` + `tmp_path`) |
| 7 | HTTP smoke-скрипт | @kucheranton200 | `scripts/api_contract_smoke.py` | @Z0rko32 | D3 | Выполняет минимум 4 кейса (`valid`, `out_of_range`, `unknown_field`, `wrong_type`), пишет `reports/api/lr7-contract-smoke.json` |
| 8 | Таблица совместимости и README | @Vikabh | `docs/reports/lr7-compatibility.md`, `README.md` | @GlooshSl | D3 | Описаны правила совместимости (раздел 15 методички) и команды проверки OpenAPI/`/docs`/smoke |
| 9 | Таблица рисков API | @GlooshSl | `docs/reports/lr7-risks-table.md` | @kucheranton200 | D3 | 6 рисков из методички связаны с конкретными тестами и проверками |
| 10 | Фиксация кода кандидата, экспорт OpenAPI и HTTP smoke до review | @GlooshSl (OpenAPI), @kucheranton200 (smoke) | `reports/openapi/lr7-openapi.json`, `reports/api/lr7-contract-smoke.json` | @Z0rko32 | D4 | Артефакты созданы командами из зафиксированного принимаемого commit, без ручной правки и без выдачи mock-результатов за реальный сервис; сборка только из main не требуется |
| 11 | Негативные сценарии (defect injection) | вся команда | локальная ветка / копия (не коммитится) | другой участник | D4 | Каждый воспроизвёл свой отказ (раздел 5), назвал падающий тест до правки, снял `status`/`request_id`/`node ID`, откатил |
| 12 | Проверка на чистом клоне и ревью | @kucheranton200, вся команда | - | - | D4 | Compose собирает 0.3.0, smoke проходит, `git ls-files --eol` без CRLF, все PR влиты |
| 13 | Релизная записка и evidence cards | @GlooshSl, все | `docs/releases/lr7-v1.md`, `docs/evidence/lr7/lr7-evidence-card-<логин>.md` | взаимное ревью | D4 | Заполнены все поля методички (раздел 18), включая image ID и диагностику |
| 14 | Тег `lr7-v1`, Release, ДО.СКИФ, черновик ЛР8 | @GlooshSl, все | `main`, `lab8/glooshsl-work` | - | D4 | Тег на `main`, Release опубликован, ссылки сданы, открыт Draft PR ЛР8 |

---

## 4. Договорённости по интерфейсу для параллельной работы

### 4.1 Эндпоинты и статусы

| Метод и путь | Назначение | Успех | Основные ошибки |
|---|---|---|---|
| `GET /healthz` | процесс отвечает (без прогноза) | 200 | 5xx |
| `GET /readyz` | модель `skops` загружена и готова | 200 | 503 (`ErrorResponse`) |
| `POST /predict` | предсказание риска отчисления | 200 | 422, 503 (`ErrorResponse`) |
| `GET /metrics` | базовые технические метрики процесса/запросов | 200 | 5xx |
| `GET /openapi.json` | машиночитаемый контракт (version `0.3.0`) | 200 | 5xx |
| `GET /docs` | Swagger UI | 200 | 5xx |

### 4.2 Схемы (адаптация под вариант 10)

**Request (`PredictionRequest`, `extra="forbid"`, `strict=True`):**
6 целых признаков ранней конфигурации (`enrollment`); границы из контракта данных 2.0.0:
- `Age`: integer, `16 <= Age <= 99`
- `Gender`: integer, `0` или `1`
- `DaytimeAttendance`: integer, `0` или `1`
- `Scholarship`: integer, `0` или `1`
- `PrevGrade`: integer, `100 <= PrevGrade <= 185`
- `AdmissionGrade`: integer, `100 <= AdmissionGrade <= 185`

При интеграции сверить JSON Schema с контрактом данных; не вводить вторые,
несовпадающие границы в API. Валидный пример: Age=20, Gender=1,
DaytimeAttendance=1, Scholarship=0, PrevGrade=130, AdmissionGrade=125.

Строки (`"19"`), `bool`, `float`, неизвестные поля и признаки будущего (`Sem1*`, `Sem2*`, `Target`) **строго отвергаются с 422**.

**Response (`PredictionResponse`):**
- `predicted_class`: строковый enum `Dropout` / `Enrolled` / `Graduate`, как в фактическом ответе ЛР6; неоднозначное «integer и/или label» исключено
- `probabilities`: объект с ключами `Dropout`, `Enrolled`, `Graduate` (значения в `[0, 1]`, сумма `1 ± 1e-5`)
- `model_version`: непустая строка (совпадает с bundle)
- `request_id`: непустая строка, **строго совпадает с заголовком `X-Request-ID`**

**Error (`ErrorResponse` для 422 и 503):**
- `error_code`: стабильный машинный код (`validation_error`, `not_ready`)
- `message`: краткое описание без stack trace и секретов
- `request_id`: совпадает с `X-Request-ID`
- `details`: список диагностических элементов (`location`, `message`, `error_type`)

Для всех ошибок JSON обеспечить тот же request ID в header/body. Ограничение длины
входящего `X-Request-ID` и обработку пустого значения зафиксировать тестами;
безопасный UUID создаётся при отсутствии допустимого идентификатора.
Отсутствующий файл модели даёт 503, повреждённый файл — наблюдаемый отказ startup
(раздел 10 методички). Это осознанное отличие от поведения повреждённой модели ЛР6;
совместимость и новые ожидания тестов должны быть описаны в ADR.

### 4.3 Подготовка артефактов и доказательства

Экспортёр согласован с будущей точкой импорта `mlops_project.students.serve:app`;
альтернативный объект задаётся через `--app module:attribute`. В ветке Release lead
реализованы FastAPI app и ASGI lifespan. Экспорт не требует загрузки модели;
отчёт создаётся после фиксации API-кода. Unit-тесты экспортёра используют
синтетический объект в tmp_path и не являются доказательством API-контракта.

Сначала зафиксировать API-код коммитом, затем экспортировать OpenAPI и выполнить
HTTP smoke. В release note указать commit и image ID этого прогона. До review все
отчёты и документы готовы; после merge сверить входы проверок с проверенным commit.
Изменения только docs/reports не требуют автоматического второго PR отчётов.
При изменении API, зависимостей или конфигурации обновить проверки и отчёты.

### 4.4 Команды проверки (PowerShell, после интеграции API)

```powershell
python scripts/export_openapi.py --output reports/openapi/lr7-openapi.json
python -m ruff check .
python -m pytest -q
$env:IMAGE_TAG = "lr7-$(git rev-parse --short HEAD)"
docker compose up --build --detach
python scripts/api_contract_smoke.py --base-url http://127.0.0.1:8080 --output reports/api/lr7-contract-smoke.json
docker compose down
```

---

## 5. Риски и индивидуальные негативные сценарии (defect injection)

Выполняется в локальной ветке/копии, **в `lr7-v1` не попадает**. До изменения каждый называет `test node ID`, который должен упасть.

| Участник | Дефект (методичка, раздел 16) | Ожидаемый сигнал |
|---|---|---|
| @GlooshSl | Убрать документированный response `503` из OpenAPI | Падает OpenAPI schema test |
| @Z0rko32 | Перестать возвращать `X-Request-ID` в header ответа | Падает тест совпадения `X-Request-ID` и `request_id` |
| @Vikabh | Сделать `/readyz` успешным (200) без загруженной модели | Падает readiness 503 test |
| @kerty0 | Разрешить неизвестные поля (`extra="ignore"`) | Падает `unknown_field` (возвращает 200 вместо 422) |
| @kucheranton200 | Убрать `strict=True` и принять строку `"19"` вместо `int` | Падает `wrong_type` (возвращает 200 вместо 422) |

---

## 6. Порядок слияния PR

| Очередь | Что вливается | Кто | Зависит от |
|---|---|---|---|
| 1 | План ЛР7 | @GlooshSl | тег `lr6-v1` |
| 2 | ADR строгости контракта, `serve.py` (контракт + `lifespan`), `export_openapi.py` | @Vikabh, @Z0rko32, @GlooshSl | №1 |
| 3 | `tests/test_students_api.py`, `scripts/api_contract_smoke.py`, `lr7-compatibility.md`, `lr7-risks-table.md`, `README.md` | @kerty0, @kucheranton200, @Vikabh, @GlooshSl | №2 |
| 4 | Фиксация принимаемого commit → OpenAPI и HTTP smoke до финального review | @GlooshSl, @kucheranton200 | №3 |
| 5 | Релизная записка и evidence cards | все | №4 |

---

## 7. График выполнения (ориентировочно D1–D4)

| День | Контрольное событие | Ответственные |
|---|---|---|
| **D1** | План ЛР7 влит, созданы issue, проверены предусловия | @GlooshSl, все |
| **D2** | ADR, обновление `serve.py` (контракт + `lifespan`), `export_openapi.py` | @Vikabh, @Z0rko32, @GlooshSl |
| **D3** | Contract tests, smoke-скрипт, таблица совместимости, таблица рисков, README | вся команда |
| **D4 (утро)** | Фиксация кандидата, генерация `lr7-openapi.json` и `lr7-contract-smoke.json`, чистый клон | @GlooshSl, @kucheranton200 |
| **D4 (день)** | Defect injection у каждого, ревью, релизная записка, evidence cards | вся команда |
| **D4 (вечер)** | Слияние PR, тег `lr7-v1`, Release, ссылки в ДО.СКИФ, Draft PR ЛР8 | @GlooshSl, все |

---

## 8. Сдача в ДО.СКИФ

Регламент как в ЛР5–ЛР6: единая рабочая ветка `lab7/<логин>-work` → сквозной PR в `main` → CI + ревью → слияние в `main` → ссылка на влитый PR в ДО.СКИФ (для тимлида `@kucheranton200` — ссылка на `main`).

---

## 9. Адаптация методички под вариант 10

| В методичке (flights) | В нашем проекте (вариант 10, students) |
|---|---|
| Поля `dep_hour`, `is_weekend` | 6 целых полей ранней конфигурации (`Age`, `Gender`, `DaytimeAttendance`, `Scholarship`, `PrevGrade`, `AdmissionGrade`) |
| Признаки будущего `actual_delay`, `ArrDelay` | Признаки будущего `Sem1Enrolled..Sem2Grade`, `Target` |
| Бинарный ответ (`delay_probability`, `delayed`, `threshold`) | Многоклассовый ответ (`predicted_class`, `probabilities` по `Dropout`, `Enrolled`, `Graduate`) |

---

## 10. Стоп-факторы методички (самопроверка перед тегом `lr7-v1`)

- Endpoint принимает произвольный `dict` вместо Pydantic-модели;
- Признак будущего (`Sem1*`, `Sem2*`, `Target`) принимается без 422;
- Ошибка возвращается со статусом 200;
- `/readyz` возвращает 200 без загруженной модели;
- `X-Request-ID` отсутствует, не совпадает с `request_id` или содержит секрет;
- `reports/openapi/lr7-openapi.json` не соответствует принимаемому commit;
- Negative tests отсутствуют или всегда зелёные;
- Отчёт `lr7-contract-smoke.json` отредактирован вручную.

---

## 11. Отклонения от плана

| Дата | Задача | Было | Стало | Причина | Кто согласовал |
|---|---|---|---|---|---|
| 10.12.2026 | Подготовка до ЛР6 | Только черновик плана | Экспортёр OpenAPI, unit-тесты и таблица рисков готовятся в #75 до lr6-v1; merge по-прежнему запрещён до выпуска ЛР6 | Независимую работу можно выполнить заранее | @GlooshSl |
| 10.12.2026 | Request/Response | Age 17–60, оценки 0–200; predicted_class integer и/или label | Границы 16–99 и 100–185 по contract 2.0.0; строковый predicted_class как в ЛР6 | Ошибка плана могла нарушить совместимость и проверки | Уточнение по фактическому контракту ЛР6 |
| 10.12.2026 | Порядок отчётов | Генерация только из main после заморозки | Зафиксированный принимаемый commit и отчёты до review | Методичка требует соответствия commit; дополнительного второго PR после merge не требует | @GlooshSl |
| 10.12.2026 | Интеграция #101 / #141 | Старые базы; smoke ожидал числовой класс; lifecycle не запускался и разрешал неизвестные skops-типы | В исходных ветках выполнена синхронизация с lr6-v1, исправлены совместимость smoke и lifecycle, добавлены регрессионные тесты | Проверка реальных частей выявила несовместимости | Release lead по поручению продолжить доступную работу; новые HEAD требуют review |
| 10.12.2026 | Недостающие API и contract tests | Отдельных PR API engineer и Contract test engineer нет | Интеграционный код FastAPI/Pydantic и TestClient подготовлен в #75 с сохранением авторских commits #101/#141 | Можно довести общий проверяемый кандидат без ожидания отсутствующих PR | Работа агента под @GlooshSl; не приписывается другим участникам, ожидает независимого review |

## 12. Фактическое состояние и ближайшие шаги (2026-12-10)

| Часть | Источник | Подтверждено | Следующее действие |
|---|---|---|---|
| Release lead / OpenAPI | Issue #143, Draft PR #75 | API commit f470d4d; OpenAPI совпала с реальным сервером, Docker smoke 4/4, negative case подтверждён; release note и карточка подготовлены | Проверить окончательный CI документов, независимый review и личные доказательства команды |
| HTTP smoke | Issue #100, PR #101, HEAD 9dfb08a | Строковый класс, границы контракта, проверка версии, request и response headers; 7 целевых тестов passed | Повторить против реального API; текущий HEAD должен получить независимое review |
| Lifecycle / compatibility | Issue #139, PR #141, HEAD da666e8 | Безопасный model_lifespan, отказ corrupted/untrusted, запуск и cleanup; 17 целевых тестов passed | Текущий HEAD требует review; в #75 подключён ASGI lifespan |
| API contract | Интеграционное дополнение Release lead в #75 | FastAPI 0.3.0; strict request, response/errors, X-Request-ID, metrics; реальный Compose healthy | Независимый review команды |
| Contract tests | Интеграционное дополнение Release lead в #75 | Полный набор 170 passed локально и в Docker; negative case убранного 503 дал ожидаемое падение | Review; личный вклад других участников не заявляется |

Текущая ветка #75 основана на lr6-v1; #101 и #141 включены обычными merge-коммитами
для проверки совместного кандидата с сохранением авторства. Их исходные PR
остаются отдельными и требуют review актуальных HEAD до финальной интеграции
в main. Это не опубликованная ЛР7: машинные артефакты, review и личные
подтверждения участников проверяются отдельно перед lr7-v1.
