# План ЛР12: Drift и отложенное качество модели (вариант 10, «Отчисление студентов»)

Координатор (Release lead): @GlooshSl  
Репозиторий команды: https://github.com/kucheranton200/T26_MLOps  
Контрольная точка: tag `lr12-v1`  
Внутренний срок команды: ориентировочно 4–7 дней после закрытия ЛР11 (`lr11-v1`).  
Основа: методичка «Лабораторная работа 12. Drift и отложенное качество модели» (учебный год 2026–2027) и спецификация варианта 10.

---

## 1. Цель и границы работы

Построить воспроизводимый мониторинг данных и отложенного качества модели варианта 10: проверить качество данных до статистики, сравнить окна `reference` и `current` через числовой и категориальный **PSI**, выполнить one-to-one join прогнозов и задержанных меток по `request_id` с учётом **mature cohort** (`as_of - expected_label_delay_hours`), оценить `label coverage` и `macro-F1`, а затем вынести управляемое решение (`no_action`, `hold`, `investigate`, `incident_review`, `retraining_review`) по version-controlled `monitoring/drift_policy.json`.

### Командный результат (по методичке, раздел 3)

1. Версионированная политика `monitoring/drift_policy.json`.
2. Модуль расчёта drift и delayed quality (`src/mlops_project/students/monitoring.py`).
3. Наборы `reference` и `current` с зафиксированными временными границами и числом строк.
4. Лог прогнозов (`predictions.csv`) и лог отложенных меток (`labels.csv`) с уникальным `request_id` (one-to-one join).
5. Машиночитаемый JSON-отчёт с PSI, coverage, метриками (в т.ч. `macro-F1`) и `decision`.
6. Минимум 4–8 автоматических тестов (`tests/test_students_monitoring.py`) и прогон в CI с сохранением JSON-артефакта.
7. Runbook реакции (`docs/runbooks/model-monitoring.md`) и учебный postmortem (`docs/reports/lr12-postmortem.md`).
8. Общий командный baseline report (`reports/monitoring/lr12-team-baseline.json`) и индивидуальные отчёты.
9. Issue, PR в `lab12/<логин>-work`, ревью, evidence cards, аннотированный tag `lr12-v1`.

### Что не входит в ЛР12

- автоматическое переобучение без человека (`automatic_retraining: false`);
- подгонка порогов policy или подбор `reference` после просмотра `current`;
- point-in-time Feature Store (ЛР13).

### Что меняем и что нет

| Категория | Что |
|---|---|
| Не меняем | Корневой конвейер ЛР3, `serve.py` ЛР11, эталонный `data/students_sample.csv`, теги `lr3-v1`..`lr11-v1` |
| Меняем только добавлением | `pyproject.toml` (опционально `monitoring` с `evidently>=0.7.23,<0.8`), `.github/workflows/ci.yml` (запуск `test_students_monitoring.py` и baseline мониторинга в artifact), `README.md` |
| Новое | `monitoring/drift_policy.json`, `data/monitoring/` (синтетические `reference.csv`, `current.csv`, `predictions.csv`, `labels.csv`), `src/mlops_project/students/monitoring.py`, `tests/test_students_monitoring.py`, `docs/runbooks/model-monitoring.md`, `docs/reports/lr12-postmortem.md`, `reports/monitoring/`, `docs/releases/lr12-v1.md`, `docs/evidence/lr12/` |

---

## 2. Роли команды (ротация относительно ЛР11)

| Роль в ЛР12 | Ответственный | Отличие от ЛР11 и зона ответственности |
|---|---|---|
| Release lead & Runbook/Postmortem owner | @GlooshSl | План, `docs/runbooks/model-monitoring.md`, учебный postmortem, релизная записка, тег `lr12-v1`, черновик ЛР13 |
| Windows & Data quality owner | @kerty0 | `monitoring/drift_policy.json`, синтетические окна `data/monitoring/*` (явные границы, 3 класса `Target`), валидация схемы до drift, `README.md` |
| Drift metric (PSI) owner | @Z0rko32 | Числовой PSI (quantile bins **только** по `reference`: `Age`, `PrevGrade`, `AdmissionGrade`) и категориальный PSI (`Gender`, `DaytimeAttendance`, `Scholarship`) |
| Delayed-label join & Coverage owner | @Vikabh | `mature cohort` (`as_of`, `eligible_cutoff`), one-to-one join по `request_id`, coverage gate (`insufficient_evidence`), сегментный анализ (например, по `Scholarship`/`DaytimeAttendance`) |
| Decision gate & CI tests owner | @kucheranton200 | Decision gate (`hold`/`investigate`/`incident_review`/`retraining_review`/`no_action`), `tests/test_students_monitoring.py`, шаг в CI |

---

## 3. Таблица задач

Ветки: `lab12/<логин>-work` от `main` после тега `lr11-v1`.

| № | Задача | Ответственный | Файлы | Ревью | Срок | Готово, когда |
|---|---|---|---|---|---|---|
| 0 | Предусловия | вся команда | - | - | D1 | `main` на `lr11-v1`, `pytest` зелёный |
| 1 | План ЛР12 | @GlooshSl | `docs/plans/lr12-plan.md` | @kucheranton200, @Z0rko32 | D1 | Draft PR открыт в ЛР11, влит после `lr11-v1`, созданы issue |
| 2 | `drift_policy.json` и данные `data/monitoring/` | @kerty0 | `monitoring/drift_policy.json`, `data/monitoring/*.csv`, `README.md` | @Vikabh | D2 | Границы окон задокументированы; строгая валидация до расчёта PSI |
| 3 | Числовой и категориальный PSI | @Z0rko32 | `src/mlops_project/students/monitoring.py` | @kerty0 | D2 | Bins строятся только на `reference`; новая категория учитывается; сглаживание нулей |
| 4 | Mature cohort, join, метрики и сегменты | @Vikabh | `src/mlops_project/students/monitoring.py` | @Z0rko32 | D2 | Исключены свежие прогнозы; при < `minimum_labeled_rows` или одном классе — `insufficient_evidence`; one-to-one join |
| 5 | Decision gate, тесты и CI | @kucheranton200 | `src/mlops_project/students/monitoring.py`, `tests/test_students_monitoring.py`, `.github/workflows/ci.yml` | @GlooshSl, @Z0rko32 | D3 | Покрыты 8 обязательных тестов (раздел 21 методички); CI сохраняет baseline JSON в artifact |
| 6 | Runbook и учебный Postmortem | @GlooshSl | `docs/runbooks/model-monitoring.md`, `docs/reports/lr12-postmortem.md` | @Vikabh | D3 | Postmortem явно помечен как моделирование; указаны таймлайн, первопричина, corrective action |
| 7 | Baseline отчёт и индивидуальные отказные сценарии | вся команда | `reports/monitoring/lr12-*.json` | взаимное ревью | D4 | Каждый выполнил свой отказной сценарий (раздел 5) на отдельной копии данных |
| 8 | Ревью, записка, evidence cards, тег `lr12-v1`, черновик ЛР13 | @GlooshSl, все | `docs/releases/lr12-v1.md`, `docs/evidence/lr12/*`, `lab13/glooshsl-work` | взаимное ревью | D4 | Тег на `main`, Release, ссылки в ДО.СКИФ, Draft PR ЛР13 |

---

## 4. Адаптация под вариант 10

- Признаки окон: 6 ранних признаков (`Age`, `Gender`, `DaytimeAttendance`, `Scholarship`, `PrevGrade`, `AdmissionGrade`) — числовой PSI для `Age`, `PrevGrade`, `AdmissionGrade`; категориальный для `Gender`, `DaytimeAttendance`, `Scholarship`.
- В `labels.csv`: `request_id`, `label_time`, `Target` (`0`/`1`/`2`).
- Quality gate в policy: вместо `minimum_roc_auc` используется **`minimum_macro_f1`** (плюс `minimum_f1_dropout`).
- В `predictions.csv`: `request_id`, `event_time`, `predicted_class`, `prob_dropout`, `prob_enrolled`, `prob_graduate`, `model_version` (из `lr10-release.json`).

---

## 5. Индивидуальные отказные сценарии (раздел 18 методички)

| Участник | Сценарий | Ожидаемый результат |
|---|---|---|
| @Vikabh | Удалить зрелые labels | `label_coverage` падает → `insufficient_evidence`, `decision: "hold"` |
| @kerty0 | Добавить недопустимый `Age = 900` | Data quality incident **до** расчёта drift |
| @Z0rko32 | Изменить только распределение `current` (качество в норме) | PSI alert → `decision: "investigate"` (без auto-retraining) |
| @kucheranton200 | Дублировать `request_id` в `labels.csv` | Явная ошибка нарушения one-to-one контракта |
| @GlooshSl | Сдвинуть `--as-of` назад | Меняется `eligible_cutoff` и `mature cohort` |

---

## 6. Отклонения от плана

| Дата | Задача | Было | Стало | Причина | Кто согласовал |
|---|---|---|---|---|---|
| | | | | | |
