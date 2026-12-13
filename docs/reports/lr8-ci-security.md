# Отчёт по безопасности CI — ЛР8 (вариант 10, «Отчисление студентов»)

## 1. Защита ветки `main` и required checks
- Для ветки `main` настраиваются обязательные проверки (`required status checks`): `quality` и `container` (либо фиксируется ограничение тарифа репозитория, если ветка/правила ограничены планом).
- Слияние при красных проверках запрещено.

## 2. Безопасность workflow, токенов и артефактов
- **Триггеры:** используются только `pull_request`, `push` в `main` и `workflow_dispatch`; небезопасный триггер `pull_request_target` не применяется.
- **Права и checkout:** на уровне workflow задано `permissions: contents: read`, а при `actions/checkout@v7` используется `persist-credentials: false`, чтобы не оставлять лишних прав и учётных данных в окружении.
- **Concurrency:** включена группа `github.workflow-{{ github.ref }}` с `cancel-in-progress: true`, чтобы устаревшие прогоны на ветке отменялись автоматически.
- **Образ контейнера:** `container` запускается после `needs: quality` и собирает локальный образ с тегом `mlops-students-dropout:${{ github.sha }}` (без `latest` и без публикации во внешний container registry).
- **Диагностические артефакты (`reports/`):** шаг загрузки `diagnostics-${{ github.run_id }}` выполняется с `if: always()` и хранением 14 дней (`reports/validation/ci.json`, `reports/tests/ci.xml`, `reports/openapi/ci-openapi.json`). В отчётах и логах не хранятся секреты, токены и персональные данные (ПДн).
