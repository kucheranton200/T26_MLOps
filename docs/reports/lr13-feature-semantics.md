# LR13 Feature Semantics (draft)

## Временные поля

- `event_time` — момент, для которого строится обучающая или serving-строка.
- `feature_time` — время, к которому относится значение признака.
- `available_time` — момент, когда значение стало доступно системе.
- `TTL` — максимальный возраст признака в момент `event_time`; плановый предел — 48 часов.

Корректная историческая выборка допускает только записи, для которых одновременно выполняются:

```text
feature_time <= event_time
available_time <= event_time
0 <= event_time - feature_time <= TTL
```

Одна запись должна быть выбрана на `student_id`/request entity. Будущие или ещё недоступные значения не заполняются молча и не подменяются средним.

## Training-serving parity

Training path должен использовать ту же временную семантику, что и serving path: одинаковый entity key, feature names, transformations, units и TTL. Различия между `get_historical_features` и `get_online_features` документируются как различия источника времени и материалации, а не как два разных контракта признаков.

## Leakage audit

Audit должен отдельно показывать baseline naive join и point-in-time join:

- `naive_leakage_rows`;
- `point_in_time_leakage_rows`;
- `rows_changed_vs_naive`;
- `coverage`;
- `max_feature_age_hours`;
- `status`.

До интеграции командных fixtures и алгоритма численные значения намеренно не указываются.
