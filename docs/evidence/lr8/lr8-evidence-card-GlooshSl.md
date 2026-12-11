# Evidence Card ЛР8 — Глущенко Вячеслав (@GlooshSl)

## 1. Идентификация и задача

- Группа: Т26УПМО-Т.МО41; team-2, вариант 10.
- Роль: **Release lead & Diagnostic artifacts owner**. В ЛР7 — Release lead &
  OpenAPI reviewer; теперь предмет личной реализации — сохранение и чтение CI reports.
- Issue [#144](https://github.com/kucheranton200/T26_MLOps/issues/144),
  Draft PR [#76](https://github.com/kucheranton200/T26_MLOps/pull/76).
- База после синхронизации: опубликованный `lr7-v1` на `7ef9c4d`.
- Итоговые commit/tag ЛР8: пока отсутствуют; PR #76 остаётся Draft до завершения командных критериев.

## 2. Собственный артефакт

В `.github/workflows/ci.yml` настроены пути `ci.json` / `ci.xml` и upload по
явному списку трёх файлов с `if: always()`, retention 14 дней и именем
`diagnostics-<run_id>-<run_attempt>`. Свежие CI reports исключены из Git.
Подготовлены [план](../../plans/lr8-plan.md),
[отчёт диагностики](../../reports/lr8-diagnostics.md) и
[черновик релизной записки](../../releases/lr8-v1.md).

Полноценные quality/container jobs, CI/security test и правила `main` остаются
за другими участниками. OpenAPI report зависит от принятого exporter ЛР7 и его
подключения владельцем quality. Предварительный artifact из двух файлов не
объявляется полным командным результатом.

## 3. Controlled failure → fix

До запуска назначен node ID
`tests/test_students_contract.py::test_reference_dataset_validity`.
Обратимый дефект: ожидание 1201 строки вместо 1200 при неизменном CSV.
Ожидаемый step: `Run tests (pytest + JUnit XML)`, exit code 1.
Причина: неверный тестовый инвариант, а не невалидный dataset.
Исправление: вернуть 1200 отдельным commit, сохранить тест и все gates.

| Этап | Commit / Actions | Проверенный результат |
|---|---|---|
| Предварительный positive | `9c1d92013b90af1f5330b942d03c286f63e074f9`, [run 48524033719](https://github.com/kucheranton200/T26_MLOps/actions/runs/48524033719) | 93 passed, artifact скачан |
| Negative | `ddf0c72eae1d9742a15bd8df043bed576bf74320`, [run 48524419524](https://github.com/kucheranton200/T26_MLOps/actions/runs/48524419524) | Первый failed step — pytest, exit 1; 1 failed, 92 passed; upload success |
| Fix | `e37e962ba9397634c76b60088c1820f8017b284e`, [run 48524834113](https://github.com/kucheranton200/T26_MLOps/actions/runs/48524834113) | Отдельный commit восстановил 1200; hosted 93 passed, artifact скачан и проверен |

Из negative run скачан `diagnostics-48524419524-1`, artifact ID `16391974058`,
срок хранения 14 дней (до 24.12.2026). JUnit содержит нужный node ID,
`assert 1200 == 1201`, tests=93, failures=1, errors=0. Validation того же run
успешна: данные не повреждены. В предварительном positive скачан
`diagnostics-48524033719-1`, ID `16394326361`, 93 теста без failures/errors.
Состав, точные timestamps и SHA256 файлов сохранены в отчёте диагностики.
После fix скачан `diagnostics-48524834113-1`, ID `16392579584`: validation
passed=true, JUnit tests=93, failures/errors/skipped=0. PR run
[48524849062](https://github.com/kucheranton200/T26_MLOps/actions/runs/48524849062)
также успешен на том же исправляющем commit. Тест полностью восстановлен,
данные и проверки не отключались. Все три скачанных archive пока содержат только validation/JUnit по открытой зависимости
OpenAPI; полный положительный результат остаётся незакрытым.

## 4. Инженерное решение и риск

Список конкретных файлов выбран вместо всего `reports/`, чтобы исключить
исторические evidence и случайные соседние файлы. Содержимое скачанных JSON/XML
проверяется отдельно. Отказавшие tests должны оставить JUnit, поэтому upload
выполняется с `always()`. При раннем отказе допускается неполный artifact;
полный положительный результат требует всех трёх файлов и проверки их содержания.

Срок хранения 14 дней ограничивает доступность GitHub artifact. В карточке
сохраняются идентификаторы run/commit и ссылка на проверку; перед защитой
проверяется доступность archive. Повторный запуск различается через run_attempt
и не выдаётся за исправление детерминированной ошибки без commit.

## 5. Использование ИИ и личное подтверждение

Изменения и проверки выполняет Codex по поручению @GlooshSl. Здесь отражаются
реальные результаты агента, а не утверждение, что студент лично уже повторил
все шаги. Перед защитой участнику нужно самостоятельно связать run с commit,
найти первый failed step, прочитать JUnit и объяснить политику artifacts.
Независимый review и итоговый командный результат ЛР8 пока не получены.
