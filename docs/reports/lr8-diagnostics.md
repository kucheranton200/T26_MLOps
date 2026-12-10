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

## 2. Состояние до релиза ЛР7

База — опубликованный `lr6-v1/e76e3ff`. В #76 подключены свежие validation/JUnit
reports и upload. В этой базе ещё нет экспортера OpenAPI ЛР7: третий файл пока
не производится. Это открытая зависимость от `lr7-v1` и quality owner (#103),
а не полный положительный результат ЛР8. `container` и CI/security contract test
принадлежат другим ролям и здесь не реализованы.

## 3. Заранее назначенный controlled failure

В собственной ветке меняется только ожидание количества строк в
`tests/test_students_contract.py::test_reference_dataset_validity`: 1200 → 1201.
Dataset и его контракт не меняются. Ожидается первый failed step
`Run tests (pytest + JUnit XML)`, exit code 1, `assert 1200 == 1201`.
Upload должен выполниться после падения и сохранить JUnit с этим node ID.
Затем отдельный исправляющий commit возвращает ожидание 1200, не отключая тест.

Результаты runs будут добавлены после выполнения и скачивания настоящих artifacts.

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

- [ ] Полный positive run с тремя reports после подключения принятой ЛР7.
- [ ] Итоговые `quality` и `container`, rule проверки merge и независимый review.
- [ ] Карточка и записка дополнены итоговыми commit/tag после приёмки.

Индивидуальный preliminary failure/fix проверяет путь pytest → upload → download.
Он не заменяет командную проверку `quality` → `container` и required checks.
