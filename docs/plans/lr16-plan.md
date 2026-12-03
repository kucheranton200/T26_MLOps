# План ЛР16: Интеграция, release manifest и защита проекта (вариант 10, «Отчисление студентов»)

Координатор (Release lead): @GlooshSl  
Репозиторий команды: https://github.com/kucheranton200/T26_MLOps  
Контрольная точка: tag `course-final-v1`  
Внутренний срок команды: за 24 часа до итоговой защиты проекта фиксируется content freeze.  
Основа: методичка «Лабораторная работа 16. Интеграция, release manifest и защита проекта» (учебный год 2026–2027) и спецификация варианта 10.

---

## 1. Цель и границы работы

Собрать проверяемый итоговый выпуск сквозного ML-проекта варианта 10 без переписывания готовых конвейеров ЛР1–ЛР15: проинвентаризировать точные identities (40-символьный `source_commit`, dataset SHA-256, `resolved_uri` модели в MLflow по alias `champion`, immutable image ref, OpenAPI `0.3.0`, CI run URL), собрать и верифицировать `reports/releases/lr16-manifest.json` по 7 обязательным gates, провести независимое одобрение (`approved_by != prepared_by`), выполнить финальный container/API smoke и rollback drill с post-rollback проверкой, подготовить итоговый `README.md` и сценарий 10–12 минутной защиты.

### Командный результат (по методичке, раздел 3)

1. Работающий end-to-end репозиторий без несогласованностей между ЛР1–ЛР15.
2. `release/release_spec.json`, `release/release_policy.json` и верифицированный `reports/releases/lr16-manifest.json` (`ready` или `ready_with_exception`).
3. Успешный CI run на release commit и immutable image identity (`mlops-students-dropout:<full-sha>` или digest).
4. Exact MLflow model version и проверенный alias `champion` (`team-2-students-dropout-classifier`).
5. Актуальные `model-card.md`, `data-card.md`, security, monitoring, PIT и capacity evidence (все 7 gates).
6. Проверенный rollback drill (`champion` на предыдущую совместимую версию + post-rollback `/readyz`, `/predict` smoke + возврат состояния).
7. Итоговый `README.md` (раздел 25 методички) и сценарий демонстрации `docs/final-demo-script.md`.
8. Отдельная evidence card каждого участника (`docs/evidence/lr16/lr16-evidence-card-<логин>.md`) и итоговый tag `course-final-v1`.

### Что не входит в ЛР16

- повторное написание с нуля конвейеров ЛР1–ЛР15;
- использование `latest`, «последний run» или ручная подмена `status` на `success`;
- переписывание истории Git после сборки `lr16-manifest.json`.

### Что меняем и что нет

| Категория | Что |
|---|---|
| Не меняем | Стабильные модули и теги `lr1-v1`..`lr15-v1` (исправляются только найденные несогласованности identities/версий через отдельные PR) |
| Меняем только добавлением | `README.md` (итоговый сводный отчёт проекта), `.github/workflows/ci.yml` (проверка `release verify` и опционально `gh attestation`) |
| Новое | `release/release_spec.json`, `release/release_policy.json`, `src/mlops_project/students/release.py`, `tests/test_students_release.py`, `reports/releases/lr16-manifest.json`, `reports/releases/lr16-rollback-drill.json`, `docs/final-demo-script.md`, `docs/releases/course-final-v1.md`, `docs/evidence/lr16/` |

---

## 2. Роли команды (ротация относительно ЛР15)

| Роль в ЛР16 | Ответственный | Отличие от ЛР15 и зона ответственности |
|---|---|---|
| Release lead & Identity/Manifest owner | @GlooshSl | План, `release/release_spec.json`, `release/release_policy.json`, сборка `lr16-manifest.json` (`prepared_by`), финальная записка, тег `course-final-v1` |
| API / Container / Integration owner | @Vikabh | Сквозной container/API smoke (`healthz`, `readyz`, `metrics`, `api_contract_smoke.py`), экспорт OpenAPI из release commit |
| CI / Evidence / Verification owner | @kerty0 | Модуль `src/mlops_project/students/release.py` (`build`, `verify` с SHA-256 всех evidence), `tests/test_students_release.py`, фиксация CI run URL (и опционально `gh attestation`) |
| Rollback / Security / Demo reviewer | @Z0rko32 | Независимое одобрение (`approved_by`), rollback drill (`champion` -> previous -> smoke -> restore), `docs/final-demo-script.md` |
| Gates & Final README owner | @kucheranton200 | Инвентаризация всех 7 обязательных gates (data, PIT, monitoring, RAI, capacity, model card, security), итоговый `README.md`, проверка на чистом клоне |

---

## 3. Таблица задач

Ветки: `lab16/<логин>-work` от `main` после тега `lr15-v1`.

| № | Задача | Ответственный | Файлы | Ревью | Срок | Готово, когда |
|---|---|---|---|---|---|---|
| 0 | Content freeze (за 24ч до защиты) | вся команда | - | - | D1 | Новые фичи заморожены; исправления идут только через PR с повтором затронутых gates |
| 1 | План ЛР16 | @GlooshSl | `docs/plans/lr16-plan.md` | @kucheranton200, @Z0rko32 | D1 | Draft PR открыт в ЛР15, влит после `lr15-v1`, созданы issue |
| 2 | Инвентаризация identities и 7 gates | @kucheranton200, @GlooshSl | `release/release_spec.json`, `release/release_policy.json` | @Z0rko32 | D2 | Вписаны 40-символьный `source_commit`, `data_sha256`, `resolved_uri` `champion`, image SHA, OpenAPI `0.3.0`, CI URL |
| 3 | `release.py` (`build`, `verify`) и тесты | @kerty0 | `src/mlops_project/students/release.py`, `tests/test_students_release.py`, `.github/workflows/ci.yml` | @Vikabh | D2 | Проверяет наличие всех 7 gates, считает SHA-256 evidence-файлов, падает при изменении любого файла |
| 4 | Сборка manifest и независимое ревью | @GlooshSl (`build`), @Z0rko32 (`approve`) | `reports/releases/lr16-manifest.json` | @Z0rko32 (`approved_by`) | D3 | `release verify` проходит со статусом `ready` (или `ready_with_exception` с `owner` и `expires_at`) |
| 5 | Сквозной Container/API smoke | @Vikabh | `reports/releases/lr16-smoke.json` | @kerty0 | D3 | `/healthz`, `/readyz`, `/metrics`, `api_contract_smoke.py` пройдены на release image |
| 6 | Rollback drill и post-rollback smoke | @Z0rko32 | `reports/releases/lr16-rollback-drill.json` | @GlooshSl | D3 | `champion` откачен на предыдущую версию, проверены `/readyz` и `/predict`, затем возвращён обратно; есть timestamps |
| 7 | Итоговый `README.md` и `final-demo-script.md` | @kucheranton200, @Z0rko32 | `README.md`, `docs/final-demo-script.md` | @Vikabh, @GlooshSl | D4 | В README отражены задача, архитектура, quick start, контракты, мониторинг, ограничения, rollback, ссылки и вклад; сценарий демо на 10–12 мин |
| 8 | Финальная записка, evidence cards, тег `course-final-v1`, ДО.СКИФ | @GlooshSl, все | `docs/releases/course-final-v1.md`, `docs/evidence/lr16/*`, `main` | взаимное ревью | D4 | Тег `course-final-v1` на `main`, GitHub Release опубликован, ссылки сданы |

---

## 4. Семь обязательных gates в `release_policy.json`

1. `data_contract` (`data/students_contract.json`)
2. `point_in_time_features` (`reports/features/lr13-*/audit.json`)
3. `monitoring_decision` (`reports/monitoring/lr12-team-baseline.json`)
4. `responsible_ai` (`reports/governance/lr14-team-baseline.json`)
5. `capacity` (`reports/capacity/lr15-team-baseline.json`)
6. `model_card` (`docs/model-card.md`)
7. `security` (`docs/security/threat-model.md`, `SECURITY.md`, `docs/security/licenses.md`)

---

## 5. Стоп-факторы перед защитой

- `prepared_by` совпадает с `approved_by`;
- В manifest указано `latest`, «последний run» или короткий SHA вместо 40 hex-символов;
- `release verify` падает после правки любого evidence;
- Отсутствует проверенный rollback или совместимая предыдущая пара model/image;
- История Git переписана после формирования manifest.

---

## 6. Отклонения от плана

| Дата | Задача | Было | Стало | Причина | Кто согласовал |
|---|---|---|---|---|---|
| | | | | | |
