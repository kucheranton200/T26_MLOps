# Evidence Card ЛР12 — Release lead & Runbook/Postmortem owner

**Владелец:** `@GlooshSl`  
**Проект:** `kucheranton200/T26_MLOps`  
**Лаборатория:** ЛР12, вариант 10  
**Статус:** draft

## Моя зона ответственности

- runbook реакции на drift и delayed-quality decisions;
- учебный postmortem с таймлайном, причиной и corrective actions;
- release traceability и следующий draft LR13.

## Приёмочный протокол

1. Зафиксировать policy version, reference/current boundaries и `as_of`.
2. Проверить schema gate до расчёта PSI.
3. Проверить mature cohort и coverage.
4. Сопоставить decision с policy, PSI, quality и coverage.
5. Для каждого отказного сценария зафиксировать сигнал, impact, action и recovery.

## Открытые пункты

Конкретные PSI, coverage, macro-F1, decision и baseline SHA добавляются только после реального расчёта командным кодом. Postmortem должен оставаться явно учебной симуляцией, если не было production incident.
