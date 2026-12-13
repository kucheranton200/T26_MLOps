# Evidence Card ЛР13 — Бахарева Виктория (@Vikabh)

**Роль в ЛР13:** Entity contract & Input quality owner  
**Вариант:** 10 («Отчисление студентов»)  
**Команда:** team-2  
**Issue:** `163` (https://github.com/kucheranton200/T26_MLOps/issues/163)  
**Репозиторий:** https://github.com/kucheranton200/T26_MLOps  
**Ветка:** `lab13/Vikabh-work`  
**Ревью коллеги:** ССЫЛКА_НА_РЕВЬЮ  
**Тег:** `lr13-v1` _(ставится координатором @GlooshSl после слияния всех PR ЛР13)_

---

## 1. Выполненные задачи

| Задача | Файл | Назначение |
|---|---|---|
| Контракт признаков | `features/feature_contract.json` | Версия `1.0.0`, entity key `student_id`, семантика `event_time`, `feature_time`, `available_time` в UTC, TTL `48` часов |
| Синтетические таблицы | `data/features/entities.csv`, `data/features/history.csv` | 6 строк сущностей и исторические признаки (`prev_sem_approved_ratio`, `prev_sem_avg_grade`), включая кейс `07:00Z / 09:00Z` для события `08:00Z` |
| Валидация до join | `src/mlops_project/students/features.py` | Проверка UTC-меток, обязательных колонок и отклонение дубликатов `request_id` до join |
| Отказной сценарий | `reports/features/lr13-Vikabh/failure_no_available_time_filter.json` | Фиксация утечки записи `07:00Z` (`available_time = 09:00Z`) в событие `08:00Z` без фильтра по `available_time` |
| Peer review | PR `@kerty0` | Проверены `audit.json` и training-serving parity: ССЫЛКА_НА_РЕВЬЮ |

---

## 2. Проверка сценариев

- В Colab проверено отклонение дубликатов `request_id` и выбор признаков для события `req_1001_0800` (`2026-12-01T08:00:00Z`).
- При отключении фильтра `available_time <= event_time` выбирается запись `2026-12-01T07:00:00Z` (`available_time = 2026-12-01T09:00:00Z`) вместо корректной `2026-12-01T06:00:00Z` (`available_time = 2026-12-01T06:30:00Z`).
