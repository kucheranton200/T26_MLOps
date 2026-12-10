# ЛР8: непрерывная интеграция и quality gates — черновик релизной записки

**Статус: подготовка, не выпуск.** `lr8-v1` не создан; до `lr7-v1` PR ЛР8 не
сливаются в `main`. Эта записка готовится до review и будет уточняться по
фактическим результатам, без вымышленных commit, checks или личного вклада.

## 1. Цель и границы

Для варианта 10 («Отчисление студентов») CI должен проверять код, формат,
контракт данных, тесты, OpenAPI и smoke training до дорогой сборки контейнера.
Командная приёмка требует `quality` → `container`, SHA-tag образа, сохранённых
reports, required checks и отдельного failure/fix каждого участника.
Публикация image в registry в ЛР8 не выполняется.

Первоисточник и распределение ответственности:
[план ЛР8](../plans/lr8-plan.md). Изменения API ЛР7 и других ролей здесь
не объявляются личной реализацией Release lead.

## 2. Подготовленный вклад Release lead

- Draft [#76](https://github.com/kucheranton200/T26_MLOps/pull/76),
  Issue [#144](https://github.com/kucheranton200/T26_MLOps/issues/144).
- Свежие validation/JUnit reports и upload по явному списку с `if: always()`.
- Artifact `diagnostics-<run_id>-<run_attempt>`, хранение 14 дней; исключены
  исторические reports и скрытые файлы, свежие `ci.*` не хранятся в Git.
- [Отчёт диагностики](../reports/lr8-diagnostics.md),
  [собственная карточка](../evidence/lr8/lr8-evidence-card-GlooshSl.md),
  актуализация плана, границ роли и зависимостей.

Промежуточная база — принятый `lr6-v1/e76e3ff`. В ней пока нет exporter ЛР7:
OpenAPI report остаётся открытой зависимостью, а два доступных отчёта позволяют
проверить сохранение диагностики после pytest failure уже в черновике.

## 3. Командная готовность

| Часть | Владелец / PR | Состояние до приёмки |
|---|---|---|
| Diagnostic artifacts, release coordination | @GlooshSl / #76 | Реализация загрузки подготовлена; полный трёхфайловый artifact ещё требуется |
| Quality job | @kucheranton200 / #103 | Есть реализация; нужны принятая база ЛР7, OpenAPI export и полный format check |
| Container job | @kerty0 | Требуются `needs: quality`, SHA image tag и успешная сборка |
| Branch rules, ADR, security report | @Vikabh / #153 | Документы подготовлены; проверка фактических required checks после интеграции |
| CI/security contract test | @Z0rko32 | Требуется итоговый тест workflow и его проверка |

## 4. Проверки и evidence

Предварительный hosted positive `9c1d920` /
[48524033719](https://github.com/kucheranton200/T26_MLOps/actions/runs/48524033719):
93 passed, validation/JUnit скачаны и проверены. Назначенный negative
`ddf0c72` / [48524419524](https://github.com/kucheranton200/T26_MLOps/actions/runs/48524419524):
pytest exit 1, **1 failed, 92 passed**, upload успешен, JUnit сохранён и прочитан.
Исправление `e37e962` отдельным commit возвращает правильное ожидание строки,
не меняя dataset. [Hosted fix 48524834113](https://github.com/kucheranton200/T26_MLOps/actions/runs/48524834113)
успешен: **93 passed**, artifact `16392579584` скачан и проверен; PR run
[48524849062](https://github.com/kucheranton200/T26_MLOps/actions/runs/48524849062)
также успешен. Подробные artifact IDs,
сроки хранения и хэши — в отчёте и карточке.

Локально Ruff и 93 tests прошли, а целевой тест после fix прошёл повторно.
Отдельный read-only `ruff 0.17.1 format --check .` выявил 17 файлов базы,
требующих форматирования; это открытая задача владельца quality, не скрытая
успешным lint. Неполный preliminary artifact и прежний quality workflow
не закрывают требование всего положительного pipeline ЛР8.

## 5. Риски и оставшиеся критерии выпуска

- [ ] `lr7-v1` выпущен, рабочие ветки синхронизированы с принятой ЛР7.
- [ ] Все роли завершены, полный artifact скачан и проверен до review.
- [ ] У каждого участника свои negative/fix runs и честная Evidence card.
- [ ] Независимые approval актуальных HEAD, успешные checks и разрешённые обсуждения.
- [ ] Итоговые `quality` и `container` относятся к принимаемому commit; ruleset проверен.
- [ ] Принятый main, annotated `lr8-v1`, GitHub Release и итоговые ссылки зафиксированы.

Action major tag может изменяться; полная SHA-фиксация даёт более строгую
неизменяемость. Артефакты имеют конечный срок хранения, а JUnit может содержать
текст ошибок: проверяются реальные файлы, не только зелёный статус upload.
Записка не требует искусственного повторного PR отчётов после merge; повторные
проверки определяются изменениями входов и критериями принимаемой версии.
