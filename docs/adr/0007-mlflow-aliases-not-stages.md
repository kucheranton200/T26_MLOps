# ADR 0007: Использование aliases и version tags в MLflow Model Registry вместо stages

- **Статус:** Принято
- **Контекст:** ЛР10, вариант 10 («Отчисление студентов»), модель `team-2-students-dropout-classifier` (`mlflow>=3.16,<4`, SQLite backend, `skops`).
- **Команда:** team-2 (`@Vikabh` — Gate & Rejected candidate owner).

## Решение

1. **Не использовать stages и `transition_model_version_stage()`.** Механизм stages (`Staging`, `Production`, `Archived`) является устаревшим (deprecated) в актуальном MLflow (`>=3.16`) и не обеспечивает явного управляемого указателя на актуальную рабочую версию модели при наличии нескольких версий.
2. **Использовать aliases (`candidate`, `champion`).**
   - `candidate` — назначается при регистрации (`register`) версии модели, которая проходит проверку перед выпуском.
   - `champion` — назначается только после успешного прохождения всех проверок gate (`promote`) и указывает на актуальную принятую версию модели.
   - При отказе gate (`rejected candidate`, например при `--minimum-macro-f1 1.1`) alias `champion` остаётся без изменений на предыдущей принятой версии.
   - При откате (`rollback`) alias `champion` переводится на `--target-version` без повторного обучения модели.
3. **Фиксировать происхождение и статус через version tags.** Для каждой версии модели задаются обязательные теги:
   - `validation_status`
   - `source_commit` (полный SHA коммита)
   - `data_sha256`
   - `quality_report`
   - `owner_team` (`team-2`)
   - `release_status` (`candidate` / `approved` / `rolled_back`)

## Последствия

- **Плюсы:** однозначная привязка `champion` и `candidate` к конкретным версиям модели, полная трассируемость до коммита, данных и отчёта качества, безопасный откат без переобучения.
- **Ограничения / риски:** требуется соблюдать единый формат тегов, фиксировать результаты в `reports/releases/lr10-*.json` и не допускать попадания `mlflow.db` и `mlartifacts/` в Git.
