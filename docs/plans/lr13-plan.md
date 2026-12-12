# План ЛР13: Point-in-time признаки и Feature Store (вариант 10, «Отчисление студентов»)

Координатор (Release lead): @GlooshSl  
Репозиторий команды: https://github.com/kucheranton200/T26_MLOps  
Контрольная точка: tag `lr13-v1`  
Внутренний срок команды: ориентировочно 4–7 дней после закрытия ЛР12 (`lr12-v1`).  
Основа: методичка «Лабораторная работа 13. Point-in-time признаки и Feature Store» (учебный год 2026–2027) и спецификация варианта 10.

---

## 1. Цель и границы работы

Сформировать исторически корректную выборку признаков для варианта 10, доказать утечку данных в наивном `latest join`, реализовать **point-in-time join** с учётом `feature_time`, `available_time` и `TTL`, рассчитать `coverage` и `feature age` в `audit.json`, зафиксировать training-serving parity и связать контракт с демонстрационным **Feast** repository (`feature_repo/`).

### Командный результат (по методичке, раздел 3)

1. `features/feature_contract.json` (версия, entity key `student_id`, три timestamp-семантики, TTL 48ч, допустимые пропуски).
2. Синтетические `data/features/entities.csv` и `data/features/history.csv` с UTC timestamps (включая обязательный `available_time` fixture).
3. `naive.csv` (отрицательный baseline с утечкой) и `point-in-time.csv`.
4. `audit.json` (`naive_leakage_rows`, `point_in_time_leakage_rows`, `rows_changed_vs_naive`, `coverage`, `max_feature_age_hours`, `status`).
5. Минимум 8 автоматических тестов (`tests/test_students_features.py`) и CI CLI-аудит (`reports/features/lr13-ci`).
6. Демо-определения Feast (`feature_repo/`) как необязательное расширение (`feast>=0.67,<0.68`).
7. Документация временной семантики и training-serving parity (`docs/reports/lr13-feature-semantics.md`).
8. Общий командный baseline и отдельный audit каждого участника.
9. Issue, PR в `lab13/<логин>-work`, ревью, evidence cards, аннотированный tag `lr13-v1`.

### Что не входит в ЛР13

- обязательный запуск Feast online store в основном CI job (Feast — опциональное расширение);
- молчаливое заполнение пропусков средним (запрещено методичкой);
- model/data cards и threat model (ЛР14).

### Что меняем и что нет

| Категория | Что |
|---|---|
| Не меняем | Корневой конвейер ЛР3, `serve.py`, мониторинг ЛР12, эталонный `data/students_sample.csv`, теги `lr3-v1`..`lr12-v1` |
| Меняем только добавлением | `pyproject.toml` (опциональный `feature_store` с `feast>=0.67,<0.68`), `.github/workflows/ci.yml` (запуск `test_students_features.py` и CLI-аудит в `reports/features/lr13-ci`), `README.md` |
| Новое | `features/feature_contract.json`, `data/features/entities.csv`, `data/features/history.csv`, `src/mlops_project/students/features.py`, `tests/test_students_features.py`, `feature_repo/`, `docs/reports/lr13-feature-semantics.md`, `reports/features/`, `docs/releases/lr13-v1.md`, `docs/evidence/lr13/` |

---

## 2. Роли команды (ротация относительно ЛР12)

| Роль в ЛР13 | Ответственный | Отличие от ЛР12 и зона ответственности |
|---|---|---|
| Release lead & Feast/Docs owner | @GlooshSl | План, определения `feature_repo/` (entity `student`, view `student_history_stats`, service `students_dropout_v1`), документация семантики, релизная записка, тег `lr13-v1`, черновик ЛР14 |
| Entity contract & Input quality owner | @Vikabh | `features/feature_contract.json`, синтетические `entities.csv` и `history.csv` (с `available_time` fixture), проверки до join (UTC, уникальность `request_id`, дубликаты) |
| Point-in-time algorithm owner | @kucheranton200 | `src/mlops_project/students/features.py`: `naive_latest_join` (демонстрация утечки) и `point_in_time_join` (`feature_time <= event_time`, `available_time <= event_time`, `0 <= age <= TTL`) |
| Leakage fixtures & Tests owner | @Z0rko32 | `tests/test_students_features.py` (8 обязательных тестов, включая fixture 07:00/09:00 для события 08:00), шаг CLI-аудита в CI |
| Parity & Coverage audit owner | @kerty0 | Расчёт `audit.json` (`coverage`, `feature_age`), таблица training-serving parity, `README.md` |

---

## 3. Таблица задач

Ветки: `lab13/<логин>-work` от `main` после тега `lr12-v1`.

| № | Задача | Ответственный | Файлы | Ревью | Срок | Готово, когда |
|---|---|---|---|---|---|---|
| 0 | Предусловия | вся команда | - | - | D1 | `main` на `lr12-v1`, `pytest` зелёный |
| 1 | План ЛР13 | @GlooshSl | `docs/plans/lr13-plan.md` | @kucheranton200, @Z0rko32 | D1 | Draft PR открыт в ЛР12, влит после `lr12-v1`, созданы issue |
| 2 | Контракт, данные и проверки до join | @Vikabh | `features/feature_contract.json`, `data/features/*.csv`, `src/mlops_project/students/features.py` | @kerty0 | D2 | Минимум 6 entity rows; есть строка 07:00 с `available_time` 09:00 при событии 08:00; дубликаты отклоняются |
| 3 | `naive_latest_join` и `point_in_time_join` | @kucheranton200 | `src/mlops_project/students/features.py` | @Z0rko32 | D2 | `naive.csv` показывает leakage, `point-in-time.csv` — 0 leakage и 1 строку на `request_id` |
| 4 | `audit.json`, parity и `README.md` | @kerty0 | `src/mlops_project/students/features.py`, `README.md` | @Vikabh | D2 | Аудит считает `naive_leakage_rows`, `point_in_time_leakage_rows`, `coverage`, `max_feature_age`; parity описана |
| 5 | Тесты и шаг CI | @Z0rko32 | `tests/test_students_features.py`, `.github/workflows/ci.yml` | @kucheranton200 | D3 | Покрыты 8 обязательных проверок (раздел 21 методички); CI сохраняет `reports/features/lr13-ci` |
| 6 | Feast demo и документация семантики | @GlooshSl | `feature_repo/**`, `pyproject.toml`, `docs/reports/lr13-feature-semantics.md` | @kerty0 | D3 | Описаны `get_historical_features` vs `get_online_features`, TTL 48ч, units и transformations |
| 7 | Baseline + индивидуальные сценарии (TTL / отказы) | вся команда | `reports/features/lr13-*` | взаимное ревью | D4 | У каждого отдельный `--output-dir` и отказной сценарий (раздел 4) |
| 8 | Записка, evidence cards, тег `lr13-v1`, черновик ЛР14 | @GlooshSl, все | `docs/releases/lr13-v1.md`, `docs/evidence/lr13/*`, `lab14/glooshsl-work` | взаимное ревью | D4 | Тег на `main`, Release, ссылки в ДО.СКИФ, Draft PR ЛР14 |

---

## 4. Адаптация под вариант 10 и отказные сценарии

- Entity key: **`student_id`** (вместо `airport_id`); отложенная цель `Target`.
- Исторические признаки: например, `prev_sem_approved_ratio` и `prev_sem_avg_grade` (вычисляемые к моменту зачисления/проверки с задержкой публикации `available_time`).

| Участник | Отказной сценарий (раздел 20 методички) | Ожидаемый результат |
|---|---|---|
| @kucheranton200 | Убрать фильтр `feature_time <= event_time` | Audit обнаруживает будущее (`point_in_time_leakage_rows > 0`) |
| @Vikabh | Убрать фильтр `available_time <= event_time` | Для события 08:00 неверно выбирается запись 07:00 (доступная в 09:00) |
| @kerty0 | Уменьшить TTL (например, с 48ч до 6ч) | `coverage` падает; пропуски объяснены, а не замаскированы |
| @Z0rko32 | Дублировать `request_id` | Явный отказ контракта до join |
| @GlooshSl | Изменить `student_id` (mismatch) | Появляются пропуски / падает coverage |

---

## 5. Отклонения от плана

| Дата | Задача | Было | Стало | Причина | Кто согласовал |
|---|---|---|---|---|---|
| | | | | | |
