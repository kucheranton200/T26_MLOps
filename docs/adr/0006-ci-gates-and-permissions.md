# ADR 0006: Порядок gates, permissions и concurrency в GitHub Actions CI

- **Статус:** Accepted
- **Контекст:** ЛР8, вариант 10 («Отчисление студентов»), репозиторий `kucheranton200/T26_MLOps`.

## Решение
1. **Порядок gates:** сначала выполняется быстрый job `quality` (`ruff check`, `ruff format --check`, валидация `data/students_sample.csv` по `data/students_contract.json`, `pytest` с выгрузкой JUnit XML, экспорт OpenAPI, smoke training по `students/params.yaml`), и только после него — job `container` (`needs: quality`) со сборкой `mlops-students-dropout:${{ github.sha }}` без тега `latest`.
2. **Минимальные права и checkout:** задать `permissions: contents: read` и `persist-credentials: false` на `actions/checkout@v7`. Запретить `pull_request_target`.
3. **Конкурентность:** задать `concurrency` с группой `github.workflow-{{ github.ref }}` и `cancel-in-progress: true`.
4. **Диагностические артефакты:** загружать `reports/validation/ci.json`, `reports/tests/ci.xml` и `reports/openapi/ci-openapi.json` в `diagnostics-${{ github.run_id }}` шагом с `if: always()` на 14 дней без секретов и ПДн.

## Последствия
- Ошибки стиля, тестов или контракта данных останавливают сборку образа на этапе `quality`.
- Ограничиваются права доступа в CI и снижается риск утечки токенов или данных в артефакты.
