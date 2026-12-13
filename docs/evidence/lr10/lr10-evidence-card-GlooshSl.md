# Evidence Card ЛР10 — Release lead & Rollback/Manifest owner

**Владелец:** `@GlooshSl`  
**Проект:** `kucheranton200/T26_MLOps`  
**Лаборатория:** ЛР10, вариант 10  
**Статус:** draft

## Моя зона ответственности

- release manifest;
- rejected-candidate manifest;
- rollback manifest и проверка восстановления alias;
- release note и контроль merge gate.

## Приёмочный протокол

1. Зафиксировать исходный `champion` и два candidate run IDs.
2. Выполнить `promote` принятой версии и сохранить `lr10-release.json`.
3. Выполнить rejected gate с порогом качества и сохранить `lr10-rejected.json`.
4. Доказать неизменность `champion` после rejected gate.
5. Выполнить rollback и сохранить `lr10-rollback.json`.
6. Проверить загрузку восстановленной версии и совпадение manifest hashes.

## Открытые пункты

Конкретные model version IDs, aliases, hashes и run URLs появятся только после реального MLflow backend/candidate workflow. До этого карточка описывает протокол, но не объявляет LR10 готовой.
