# Evidence Card ЛР12 — Бахарева Виктория (@Vikabh)

**Роль в ЛР12:** Delayed-label join & Coverage owner  
**Вариант:** 10 («Отчисление студентов»)  
**Команда:** team-2  
**Issue:** `#161` (https://github.com/kucheranton200/T26_MLOps/issues/161)
**PR:** `#162` (https://github.com/kucheranton200/T26_MLOps/pull/162)
**Репозиторий:** https://github.com/kucheranton200/T26_MLOps  
**Ветка:** `lab12/Vikabh-work`  
**Ревью коллеги:** https://github.com/kucheranton200/T26_MLOps/pull/132#pullrequestreview-6288553546  
**Тег:** `lr12-v1` _(ставится координатором @GlooshSl после слияния всех PR ЛР12)_

---

## 1. Выполненные задачи

| Задача | Файл | Назначение |
|---|---|---|
| Зрелая когорта, join, покрытие и метрики | `src/mlops_project/students/monitoring.py` | Расчёт `eligible_cutoff` по `as_of` и `expected_label_delay_hours`, строгий one-to-one join по `request_id` с проверкой дубликатов, проверка покрытия метками (`status: "insufficient_evidence"`, `decision: "hold"`), расчёт `macro_f1`, `f1_dropout` и разбивка по сегментам (`Scholarship`, `DaytimeAttendance`) |
| Peer review | PR `#132` (`@Z0rko32`) | Проведено ревью PR `#132` (`lab12/zorko32-work` -> `main`) по роли Drift metric (PSI) owner: https://github.com/kucheranton200/T26_MLOps/pull/132#pullrequestreview-6288553546 |

---

## 2. Проверка сценариев

- Нормальный запуск на тестовом наборе (24 строки, покрытие `1.0`): возвращает `status: "ok"`, `decision: "no_action"` и метрики качества.
- Отказной сценарий (удаление зрелых меток, оставлено 2 размеченные строки, покрытие `0.0833`): покрытие падает ниже порога, возвращается `status: "insufficient_evidence"` и `decision: "hold"`.
- Зависимость от `@kerty0`: на момент оформления карточки файлы `data/monitoring/*.csv` и `monitoring/drift_policy.json` от `@kerty0` ещё не были готовы; после их появления будет выполнена сверка форматов колонок и порогов политики.
