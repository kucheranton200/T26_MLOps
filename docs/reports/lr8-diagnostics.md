# ЛР8: проверка diagnostic artifacts

Владелец: @GlooshSl, Issue #144, Draft PR #76. Документ описывает собственную
роль Diagnostic artifacts owner; реализация остальных gates остаётся у
назначенных в [плане](../plans/lr8-plan.md) участников.

## 1. Контракт загрузки

- Workflow: `.github/workflows/ci.yml`, step `Upload diagnostic reports`, `if: always()`.
- Action: `actions/upload-artifact@v4`, `retention-days: 14`.
- Имя: `diagnostics-<run_id>-<run_attempt>`; каждая попытка различима.
- Явный список: `reports/validation/ci.json`, `reports/tests/ci.xml`,
  `reports/openapi/ci-openapi.json`; скрытые файлы не включаются.
- В скачанном архиве корень — содержимое `reports/`, а не дополнительная папка `reports`.
- Эти три генерируемых пути исключены из Git; исторические reports не используются
  как результаты нового run. Источники данных остаются синтетическими учебными.

Выбор списка вместо всего `reports/` исключает старые evidence и произвольные
соседние файлы. Содержимое разрешённых файлов всё равно нужно просмотреть.
JUnit может включать assertion text: не использовать реальные данные и секреты
в тестовых входах. Указание `include-hidden-files: false` само по себе этого не решает.

`if-no-files-found: warn` не подавляет ошибку предыдущего gate и сохраняет её
диагностику. На раннем отказе artifact может отсутствовать или быть неполным.
Успешный upload не доказывает, что в нём все три файла.
Семантика путей, хранения и отсутствующих файлов сверена с
[документацией action](https://github.com/actions/upload-artifact/tree/v4).

## 2. Состояние после релиза ЛР7

База — опубликованный `lr7-v1` на `7ef9c4d`. После синхронизации #76 с этой
базой quality run [48749757718](https://github.com/kucheranton200/T26_MLOps/actions/runs/48749757718)
завершился успешно. Artifact `diagnostics-48749757718-1` скачан и проверен:
в нём есть `validation/ci.json` и `tests/ci.xml`, но отсутствует
`openapi/ci-openapi.json`. Поэтому это успешная проверка сохранения двух
диагностических отчётов, но ещё не полный положительный artifact ЛР8. Экспорт
OpenAPI и остальные jobs остаются зависимостями владельцев #103, #168 и
CI/security contract test; их результаты не подменяются этим PR.

## 3. Заранее назначенный controlled failure

В собственной ветке меняется только ожидание количества строк в
`tests/test_students_contract.py::test_reference_dataset_validity`: 1200 → 1201.
Dataset и его контракт не меняются. Ожидается первый failed step
`Run tests (pytest + JUnit XML)`, exit code 1, `assert 1200 == 1201`.
Upload должен выполниться после падения и сохранить JUnit с этим node ID.
Затем отдельный исправляющий commit возвращает ожидание 1200, не отключая тест.

Предварительный положительный run:
[48524033719](https://github.com/kucheranton200/T26_MLOps/actions/runs/48524033719),
push, commit `9c1d92013b90af1f5330b942d03c286f63e074f9`.
PR run [48524044503](https://github.com/kucheranton200/T26_MLOps/actions/runs/48524044503)
того же HEAD также успешен. Локально Ruff и 93 tests прошли (один warning MLflow/SQLAlchemy).

Скачан artifact `diagnostics-48524033719-1`, ID `16394326361`, 2647 bytes в ZIP,
создан `2026-12-10T10:22:20Z`, истекает `2026-12-24T10:22:20Z` (14 дней).
Внутри ровно `validation/ci.json` (5128 bytes) и `tests/ci.xml` (11038 bytes).
JSON: passed=true, 1200 строк, contract 2.0.0, все checks passed;
SHA256 dataset совпал с фактическим CSV
`0c383e205124527cde0931896b8df7b67e8d33dbc799ea0b2b1d7cad2220c64c`.
JUnit: tests=93, failures/errors/skipped=0. Посторонних файлов, credential
шаблонов и реальных персональных записей в проверенных reports не обнаружено;
это проверка конкретных файлов, не универсальная гарантия secret scanning.

| Файл положительного archive | SHA256 скачанного файла |
|---|---|
| `validation/ci.json` | `0b847e19e77db929f22d89b00eb99aeabce71a4e861b8d32a5ed095233942638` |
| `tests/ci.xml` | `548cdeabba5dfdb92363772dd72747e7001fca3c4c91feaef0353428d4230613` |

`openapi/ci-openapi.json` отсутствует по открытой зависимости раздела 2.

Отрицательный commit: `ddf0c72eae1d9742a15bd8df043bed576bf74320`.
[Push run 48524419524](https://github.com/kucheranton200/T26_MLOps/actions/runs/48524419524)
и [PR run 48524429731](https://github.com/kucheranton200/T26_MLOps/actions/runs/48524429731)
завершились failure. Первый упавший step — `Run tests (pytest + JUnit XML)`,
exit code 1, **1 failed, 92 passed**; остальные gates до него успешны.
`Upload diagnostic reports` после отказа **success**.

Скачан `diagnostics-48524419524-1`, artifact ID `16391974058`, ZIP 2936 bytes.
API возвращает created `2026-12-10T10:24:48Z`, expires `2026-12-24T10:24:47Z`
(retention 14 дней; секундная разница timestamps сохранена как в API).
В нём те же два разрешённых пути: validation по-прежнему passed=true, а
JUnit содержит ровно один failure, classname `tests.test_students_contract`,
name `test_reference_dataset_validity`, message **`assert 1200 == 1201`**;
tests=93, failures=1, errors/skipped=0. Ошибка в ожидании теста, не в данных.

| Файл отрицательного archive | Bytes | SHA256 скачанного файла |
|---|---:|---|
| `validation/ci.json` | 5128 | `0b847e19e77db929f22d89b00eb99aeabce71a4e861b8d32a5ed095233942638` |
| `tests/ci.xml` | 11663 | `070da43d85338a66d6992486a4f300bf2c5721661ac58f1eec9bc95b53ad87d0` |

Исправляющий commit `e37e962ba9397634c76b60088c1820f8017b284e` восстановил
только ожидание 1200. Локальный повтор node ID: **1 passed**; Ruff успешен.
Итоговый файл теста побайтно соответствует принятому main, dataset не изменён.
Hosted fix подтверждён: [push 48524834113](https://github.com/kucheranton200/T26_MLOps/actions/runs/48524834113)
и [PR 48524849062](https://github.com/kucheranton200/T26_MLOps/actions/runs/48524849062)
успешны на `e37e962ba9397634c76b60088c1820f8017b284e`.
Скачан `diagnostics-48524834113-1`, artifact ID `16392579584`, ZIP 2670 bytes.
Created `2026-12-10T10:27:21Z`, expires `2026-12-24T10:27:20Z` по API.
Проверены ровно два разрешённых файла: validation passed=true, 1200 строк,
SHA dataset совпадает с CSV; JUnit tests=93, failures/errors/skipped=0.

| Файл исправленного archive | Bytes | SHA256 скачанного файла |
|---|---:|---|
| `validation/ci.json` | 5128 | `0b847e19e77db929f22d89b00eb99aeabce71a4e861b8d32a5ed095233942638` |
| `tests/ci.xml` | 11038 | `18aee60882c3582827e676b441ca858a9bc24f779cbc8ec9974506cf752a7c47` |

Проверка конкретных скачанных файлов не выявила посторонних файлов или credential
шаблонов. OpenAPI остаётся отдельной открытой зависимостью; этот успешный fix
подтверждает индивидуальную цепочку pytest → upload → download, а не весь workflow ЛР8.

## 4. Как проверить скачанный artifact

Выбрать конкретный run и attempt из карточки, сверить его branch, head SHA,
event и первый failed step через `gh run view`. Пример PowerShell (значения
подставляются из фактического run; это не команда запуска фиктивного evidence):

```powershell
$runId = '<run-id>'
$attempt = '1'
$artifactDir = Join-Path $env:TEMP "lr8-diagnostics-$runId-$attempt"
gh run view $runId --repo kucheranton200/T26_MLOps --json headSha,event,conclusion,jobs
gh run download $runId --repo kucheranton200/T26_MLOps --name "diagnostics-$runId-$attempt" --dir $artifactDir
Get-ChildItem -LiteralPath $artifactDir -Recurse -File
$validation = Get-Content (Join-Path $artifactDir 'validation/ci.json') -Raw | ConvertFrom-Json
[xml]$junit = Get-Content (Join-Path $artifactDir 'tests/ci.xml') -Raw
$validation | Select-Object passed,rows,contract_version,sha256
$junit.testsuites.testsuite | Select-Object tests,failures,errors,skipped
$junit.SelectNodes('//testcase[failure or error]') | Select-Object classname,name,InnerText
Get-ChildItem -LiteralPath $artifactDir -Recurse -File | Get-FileHash -Algorithm SHA256
```

Для полного положительного результата после интеграции дополнительно разобрать
`openapi/ci-openapi.json`: `openapi` задан, `info.version=0.3.0`, есть `/predict`
и responses 200/422/503. У validation должны быть `passed=true`, версия контракта
2.0.0 и SHA256 фактического students sample; в JUnit нет failure/error и число
тестов соответствует логу. Проверить ровно три допустимых файла и просмотреть
их содержимое на лишние входные данные. Зафиксировать run, head SHA, artifact ID,
created/expires timestamps и хэши скачанных файлов. На отрицательном run указать
ожидаемую причину отсутствующих последующих reports, не копировать их из другого run.

## 5. Оставшаяся приёмка

- [ ] Полный positive run с тремя reports после подключения exporter в quality job.
- [ ] Итоговые `quality` и `container`, rule проверки merge и независимый review.
- [ ] Карточка и записка дополнены итоговыми commit/tag после приёмки.

Индивидуальный preliminary failure/fix проверяет путь pytest → upload → download.
Он не заменяет командную проверку `quality` → `container` и required checks.
