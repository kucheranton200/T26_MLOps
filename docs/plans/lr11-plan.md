# План ЛР11: Наблюдаемость ML-сервиса (вариант 10, «Отчисление студентов»)

Координатор (Release lead): @GlooshSl  
Репозиторий команды: https://github.com/kucheranton200/T26_MLOps  
Контрольная точка: tag `lr11-v1`  
Внутренний срок команды: ориентировочно 4–7 дней после закрытия ЛР10 (`lr10-v1`).  
Основа: методичка «Лабораторная работа 11. Наблюдаемость ML-сервиса» (учебный год 2026–2027) и спецификация варианта 10.

---

## 1. Цель и границы работы

Создать воспроизводимый контур наблюдаемости сервиса предсказаний варианта 10: ограниченные по cardinality HTTP-метрики (`Counter`, `Histogram`, `Gauge` в `/metrics`), структурированные JSON-логи с `request_id` и версией модели из ЛР10, стек Compose (`app` + `Prometheus` + `Grafana` без `latest`), version-controlled provisioned dashboard (>= 6 панелей), формализованные `SLI/SLO`, `alert rules` и проверяемый `runbook` с контролируемым инцидентом (`pending -> firing -> resolved`).

### Командный результат (по методичке, раздел 3)

1. FastAPI-сервис (`/healthz`, `/readyz`, `/predict`, `/metrics`) с `prometheus-client>=0.26,<1`.
2. Метрики: `http_requests_total`, `http_request_duration_seconds`, `prediction_outcomes_total`, `model_info`.
3. JSON-лог каждого запроса с `request_id`, `status`, `duration_ms`, `model_name`, `model_version` (без payload и секретов).
4. Compose-стек: `app` (8080) + `Prometheus v3.15.0` (9090) + `Grafana OSS 13.2.4` (3000) на loopback.
5. Version-controlled конфиги Prometheus (`scrape` и `alert rules`).
6. Provisioned Grafana datasource и dashboard минимум из 6 панелей в Git (ручные несохранённые дашборды не принимаются).
7. Документ `docs/observability/sli-slo.md` минимум с двумя SLI/SLO (Availability и Latency).
8. Минимум один alert и проверяемый runbook (`docs/runbooks/service-observability.md`).
9. Командный load report `reports/observability/lr11-team-baseline.json` и индивидуальные отчёты нагрузки/инцидента.
10. Тесты (включая защиту от high-cardinality labels) и проверка конфигов в CI.
11. Issue, PR в `lab11/<логин>-work`, ревью, evidence cards, аннотированный tag `lr11-v1`.

### Что не входит в ЛР11

- публикация Grafana в интернет и хранение `GRAFANA_ADMIN_PASSWORD` в Git;
- расчёт drift и отложенного качества (ЛР12);
- point-in-time Feature Store (ЛР13).

### Что меняем и что нет

| Категория | Что |
|---|---|
| Не меняем | Схему запроса/ответа `/predict` ЛР7, конвейер `students/dvc.yaml`, эталонный датасет, теги `lr3-v1`..`lr10-v1` |
| Меняем только добавлением | `pyproject.toml` (`prometheus-client>=0.26,<1` в `serve`), `.env.example` (шаблон `MODEL_NAME`, `MODEL_VERSION`, `SOURCE_COMMIT`, `GRAFANA_ADMIN_PASSWORD`), `compose.yaml` (сервисы `prometheus`, `grafana`), `src/mlops_project/students/serve.py` (метрики и JSON-логи), `README.md` |
| Новое | `monitoring/prometheus/prometheus.yml`, `monitoring/prometheus/alerts.yml`, `monitoring/grafana/provisioning/...`, `monitoring/grafana/dashboards/students-service.json`, `scripts/observability_load.py`, `docs/observability/sli-slo.md`, `docs/runbooks/service-observability.md`, `tests/test_students_observability.py`, `reports/observability/`, `docs/releases/lr11-v1.md`, `docs/evidence/lr11/` |

---

## 2. Роли команды (ротация относительно ЛР10)

| Роль в ЛР11 | Ответственный | Отличие от ЛР10 и зона ответственности |
|---|---|---|
| Release lead & SLI/SLO / Runbook owner | @GlooshSl | План, `docs/observability/sli-slo.md`, runbook, релизная записка, тег `lr11-v1`, черновик ЛР12 |
| Metrics & JSON logging owner | @Vikabh | Инструментация `serve.py`: 4 обязательные метрики, нормализация `route` template, JSON-лог без утечки payload/секретов, `.env.example` |
| Prometheus & Alert rules owner | @kucheranton200 | `monitoring/prometheus/prometheus.yml`, `alerts.yml` (Down, High5xxRatio, HighP95Latency), добавление сервисов в `compose.yaml` |
| Grafana provisioning & Dashboard owner | @Z0rko32 | Provisioning datasource/dashboard, JSON дашборда (6 обязательных панелей), `README.md` |
| Load & Cardinality tests owner | @kerty0 | `scripts/observability_load.py`, командный baseline `lr11-team-baseline.json`, `tests/test_students_observability.py` |

---

## 3. Таблица задач

Ветки: `lab11/<логин>-work` от `main` после тега `lr10-v1`.

| № | Задача | Ответственный | Файлы | Ревью | Срок | Готово, когда |
|---|---|---|---|---|---|---|
| 0 | Предусловия | вся команда | - | - | D1 | `.env` создан локально из `.env.example` с `MODEL_NAME`/`MODEL_VERSION`/`SOURCE_COMMIT` из `lr10-release.json` |
| 1 | План ЛР11 | @GlooshSl | `docs/plans/lr11-plan.md` | @kucheranton200, @Z0rko32 | D1 | Draft PR открыт в ЛР10, влит после `lr10-v1`, созданы issue |
| 2 | Метрики и JSON-логи в `serve.py` | @Vikabh | `pyproject.toml`, `.env.example`, `src/mlops_project/students/serve.py` | @Z0rko32 | D2 | `/metrics` отдаёт `http_requests_total`, `http_request_duration_seconds`, `prediction_outcomes_total`, `model_info`; `route` шаблонный (`unmatched` для неизвестных) |
| 3 | Prometheus, Alerts и Compose | @kucheranton200 | `compose.yaml`, `monitoring/prometheus/*` | @kerty0 | D2 | Target `students-dropout-api` в состоянии `UP`, 3 alert rules валидны |
| 4 | Grafana provisioning и dashboard | @Z0rko32 | `monitoring/grafana/**`, `README.md` | @Vikabh | D2 | При старте Compose автоматически появляется папка `MLOps` и дашборд из 6 панелей |
| 5 | SLI/SLO и Runbook | @GlooshSl | `docs/observability/sli-slo.md`, `docs/runbooks/service-observability.md` | @kucheranton200 | D3 | Зафиксированы population, good/bad event, window, PromQL и пошаговый runbook |
| 6 | Скрипт нагрузки и тесты | @kerty0 | `scripts/observability_load.py`, `tests/test_students_observability.py`, `reports/observability/lr11-team-baseline.json` | @Z0rko32, @GlooshSl | D3 | Тест доказывает, что разные `X-Request-ID` не плодят series; baseline report сформирован |
| 7 | Индивидуальная нагрузка + alert сценарий | вся команда | индивидуальные `reports/observability/lr11-<логин>.json` | взаимное ревью | D4 | Каждый снял PromQL (rate, 5xx ratio, p95), провёл свой отказной сценарий (`pending -> firing -> resolved`) по runbook |
| 8 | Ревью, записка, evidence cards, тег `lr11-v1`, черновик ЛР12 | @GlooshSl, все | `docs/releases/lr11-v1.md`, `docs/evidence/lr11/*`, `lab12/glooshsl-work` | взаимное ревью | D4 | Тег на `main`, Release, ссылки в ДО.СКИФ, Draft PR ЛР12 |

---

## 4. Адаптация под вариант 10 и запрещённые labels

- Имена target/дашборда/алертов: `students-dropout-api`, `Students Dropout Service`, `StudentsDropoutServiceDown`, `StudentsDropoutHigh5xxRatio`, `StudentsDropoutHighP95Latency`.
- `prediction_outcomes_total` считает исходы классификации (`Dropout`, `Enrolled`, `Graduate`) и ошибки (`not_ready`, `validation_error`).
- **Строго запрещённые labels:** `request_id`, `student_id`, `user_id`, полный URL, timestamp, текст ошибки, значения признаков и вероятности.

---

## 5. Индивидуальные контролируемые сценарии (раздел 19 методички)

| Участник | Сценарий | Ожидаемый сигнал | Восстановление |
|---|---|---|---|
| @GlooshSl | Остановить только контейнер `app` | `up == 0`, `ServiceDown` pending → firing | `docker compose up -d app`, дождаться resolved |
| @Vikabh | Неверный `MODEL_PATH` | `/readyz` 503, рост `not_ready` outcomes | Вернуть `MODEL_PATH` и перезапустить |
| @kucheranton200 | Временный тестовый `500` endpoint в отдельной ветке | Рост `5xx ratio`, `High5xxRatio` firing | Откатить тестовый commit |
| @Z0rko32 | Контролируемая задержка в отдельной ветке | Рост `p95 latency`, `HighP95Latency` firing | Убрать задержку |
| @kerty0 | Prometheus не видит target (в отдельной копии) | `up == 0` / scrape failure | Восстановить конфиг scrape |

---

## 6. Отклонения от плана

| Дата | Задача | Было | Стало | Причина | Кто согласовал |
|---|---|---|---|---|---|
| | | | | | |
