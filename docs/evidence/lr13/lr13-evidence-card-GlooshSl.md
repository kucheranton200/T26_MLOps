# Evidence Card ЛР13 — Release lead & Feast/Docs owner

**Владелец:** `@GlooshSl`  
**Проект:** `@kucheranton200/T26_MLOps`  
**Лаборатория:** ЛР13, вариант 10  
**Статус:** draft

## Моя зона ответственности

- Feast demo definitions: entity `student`, view `student_history_stats`, service `students_dropout_v1`;
- документация `feature_time`, `available_time`, `event_time`, TTL и training-serving parity;
- release note, evidence и следующий draft LR14.

## Приёмочный протокол

1. Сверить Feast entity/view/service с `features/feature_contract.json`.
2. Проверить, что исторический запрос использует `get_historical_features`, а serving path — `get_online_features` только как демонстрационную семантику.
3. Проверить TTL 48 часов, UTC timestamps и отсутствие silent mean imputation.
4. Сверить `audit.json` с naive/point-in-time outputs и CI report.
5. Зафиксировать optional Feast scope и не выдавать наличие definition-файлов за успешный online-store запуск.

## Открытые пункты

Точные entity rows, leakage counts, coverage, feature age и audit SHA будут добавлены после командной реализации и запуска. Эта карточка не подменяет contract, algorithm, tests и parity evidence владельцев.
