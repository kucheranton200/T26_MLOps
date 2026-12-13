# Evidence Card ЛР11 — Release lead & SLI/SLO / Runbook owner

**Владелец:** `@GlooshSl`  
**Проект:** `@kucheranton200/T26_MLOps`  
**Лаборатория:** ЛР11, вариант 10  
**Статус:** draft

## Моя зона ответственности

- определить SLI/SLO и error budget;
- описать runbook для down, 5xx и latency alerts;
- сверить metrics, dashboards, labels и доказательства;
- подготовить release note и следующий LR12 draft.

## Приёмочный протокол

1. Записать baseline на чистом сервисе.
2. Проверить отсутствие payload/cardinality leakage в logs и labels.
3. Воспроизвести каждый alert в изолированном сценарии.
4. Проверить переход firing → resolved после восстановления.
5. Сверить dashboard panels с именами metrics и SLI/SLO.

## Открытые пункты

Числа baseline, alert IDs и Grafana screenshots/exports будут добавлены после командных runtime-проверок. Эта карточка не подменяет evidence владельцев instrumentation, Prometheus, Grafana и load tests.
