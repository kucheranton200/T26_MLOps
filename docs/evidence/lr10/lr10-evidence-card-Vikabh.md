# Evidence Card ЛР10 — Бахарева Виктория (@Vikabh)

**Роль в ЛР10:** Gate & Rejected candidate owner  
**Команда:** team-2 (вариант 10, «Отчисление студентов»)  
**Репозиторий:** https://github.com/kucheranton200/T26_MLOps  
**Ветка:** `lab10/vikabh-work`  
**Issue:** #157 (https://github.com/kucheranton200/T26_MLOps/issues/157)
**PR:** #158 (https://github.com/kucheranton200/T26_MLOps/pull/158)
**Тег:** `lr10-v1` _(ставится координатором @GlooshSl после слияния всех PR ЛР10)_

---

## 1. Выполненные задачи

| Задача | Файл / Ссылка | Назначение |
|---|---|---|
| ADR по aliases и version tags | `docs/adr/0007-mlflow-aliases-not-stages.md` | Обоснование отказа от deprecated stages (`Staging`/`Production`/`transition_model_version_stage`), фиксация использования aliases (`candidate`, `champion`) и 6 обязательных version tags для модели `team-2-students-dropout-classifier` |
| Фиксация сценария rejected candidate | `reports/releases/lr10-rejected.json` | Фиксация результата проверки порога `--minimum-macro-f1 1.1` (отказ кандидата по порогу метрики) с подтверждением, что alias `champion` не изменён |
| Взаимное ревью по задаче `register` | https://github.com/kucheranton200/T26_MLOps/pull/136#pullrequestreview-6285940918 | Ревью PR #136 (`@Z0rko32`) по реализации команды `register`, тестам и карточке доказательств |

---

## 2. Проверка ограничений и безопасности

- Проверено отсутствие deprecated stages (`Staging`/`Production`/`transition_model_version_stage`), локальных абсолютных путей и секретов в артефактах и документации.
- Подтверждено, что при отказе кандидата по порогу `--minimum-macro-f1 1.1` alias `champion` остаётся без изменений.
- `mlflow.db` и `mlartifacts/` в `.gitignore`, в Git не коммитятся.

---

## 3. Ожидающие интеграционные проверки

- Сквозной прогон gate с `--minimum-macro-f1 1.1` на реальных кандидатах из Prefect runs (`@kerty0`) и интеграция с командами `promote`/`rollback` (`@GlooshSl`) выполняются после слияния соответствующих PR в ветку интеграции/тег `lr10-v1`.

---
