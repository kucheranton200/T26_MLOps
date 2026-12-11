# Feast demo repository (LR13 draft)

Это демонстрационное описание Feast-слоя для LR13, а не доказательство запущенного online store.

## Contract

- Entity: `student`, join key `student_id`.
- Feature view: `student_history_stats`.
- Service: `students_dropout_v1`.
- Historical TTL: 48 hours.
- All timestamps are UTC and must preserve `feature_time` and `available_time` semantics.

The concrete Feast definitions are added only after the team feature contract and fixture schema are integrated. This boundary prevents the optional Feast demo from silently inventing fields or bypassing the point-in-time audit.
