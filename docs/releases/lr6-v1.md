# ЛР6 v1 — релизная записка (draft)

Обновлено: 2026-12-10. Проект: `kucheranton200/T26_MLOps`, вариант 10.

## Актуальный кандидат — проверка 2026-12-10

Commit сборки: `14ac53f1aa9c0009b0adf10046d760422e141bc0`, ветка
`lab6/glooshsl-work`. Образ: `mlops-students-dropout:lr6-14ac53f`.
Image ID: `sha256:0810ccb938596833ab6d0ef1883ae2f29aa0f820c1522a5e69b863d97ac7e18a`.
Размер: 571788997 байт. Docker Desktop 4.102.0, Engine 29.10.1.

Машинные отчёты: [inspect](../../reports/container/lr6-inspect.txt),
[smoke](../../reports/container/lr6-smoke.json); получены командами без ручного
редактирования значений. Model version: `early-fa35824e69c0`.

Внутри Linux-образа прошли Ruff, validation, preprocess, split, train и полный
pytest: **93 passed**, 19 предупреждений об устаревании API зависимостей.
Контейнер `healthy`; UID/GID `10001:10001`; `/app` read-only, запись в `/tmp`
успешна; `CapDrop=ALL`, `no-new-privileges:true`. `/readyz` и `/predict` вернули
HTTP 200. Smoke предсказал `Enrolled`; три вероятности в [0,1], сумма 1.

Воспроизведение из корня checkout указанного commit:

```powershell
$env:IMAGE_TAG = "lr6-$(git rev-parse --short HEAD)"
$env:APP_PORT = "8080"
docker compose build --pull
docker compose up --detach --wait --wait-timeout 90
python scripts/container_smoke.py --base-url http://127.0.0.1:8080 --output reports/container/lr6-smoke.json
docker compose exec -T app id
```

После интеграции PR #109 обнаружен дефект Dockerfile: в quality-стадии не было
`scripts/`. Исправление добавляет `COPY scripts ./scripts` и запускает тесты
через `python -m pytest -q`, чтобы корень проекта был доступен для импорта.
Падающие проверки остановили build до исправления; тесты не отключались.

Подтверждены non-root, ограничения записи, healthcheck, tag с commit и машинный
smoke. Дополнительно проверены состав runtime и история образа: секреты в
просмотренных инструкциях не найдены, лишние dev-пакеты отсутствуют.
Без модели healthz=200, readyz=503. Это проверка состава и поведения, не полный
аудит всех сторонних слоёв. Подготовлены [карточка Release lead](../evidence/lr6/lr6-evidence-card-GlooshSl.md)
и [протокол проверки](../reports/lr6-release-verification.md).

Вся подготовка кандидата выполняется до финального review. Перед выпуском нужны
независимое approval, зелёный CI последнего HEAD, интеграция PR LR6 и сверка
исходников `main` с commit сборки `14ac53f`. Если различия только в `docs/` и
`reports/` (исключены из build context), существующие образ и отчёты сохраняются:
отдельный PR отчётов и новая сборка из-за одного merge-коммита не требуются.
GitHub Release укажет commit выпуска на main и отдельно реальный commit сборки
с image ID. При изменении входов сборки/проверок нужны соответствующие повторные
проверки и фактическое обновление отчётов до тега.
Плавающие версии зависимостей могут изменить image ID и model version при повторной сборке.

Поздние LR4 PR #71 и #91 входят в базу этого кандидата; тег `lr4-v1` не изменялся
и этих исправлений не содержит. Тег `lr6-v1` пока не создан.

## Историческая проверка 2026-12-09

Ниже сохранены результаты предыдущего образа; актуальный кандидат описан выше.

## Состав

Релиз посвящён контейнеризации ML-сервиса рекомендаций студентов. В состав входят многостадийная сборка Docker-образа, безопасный runtime-контейнер и HTTP-проверки готовности и предсказаний.

## Фактическая проверка

Проверка выполнена на ветке `lab6/compose-integration`, commit `c254539`, с образом `mlops-students-dropout:lr6-c254539`.

```powershell
docker compose build --pull
docker compose up --build --detach
docker compose ps
docker compose exec app id
```

Результаты:

- `docker compose build --pull` завершился успешно: все 35 build-шагов пройдены.
- Контейнер `t26_mlops-app-1` запущен и после периода запуска перешёл в состояние `healthy`.
- Порт `8080` опубликован как `0.0.0.0:8080->8080/tcp`.
- Runtime работает от `uid=10001(app) gid=10001(app)`, не от root.
- Запись в `/app` отклонена с `Read-only file system`.
- Запись во временный `/tmp` разрешена.
- `CapDrop`: `ALL`.
- `SecurityOpt`: `no-new-privileges:true`.

## HTTP smoke

`GET /readyz` вернул HTTP 200:

```json
{"status":"ready","model_version":"early-407af949bf5e"}
```

`POST /predict` с шестью контрактными признаками вернул HTTP 200 и полный ответ:

```json
{
  "predicted_class": "Dropout",
  "probabilities": {
    "Dropout": 0.999999985272281,
    "Enrolled": 1.4727717480371327e-08,
    "Graduate": 1.5111581743225038e-15
  },
  "model_version": "early-407af949bf5e",
  "request_id": "a0ada33a-ad52-4f20-b114-bdc6c22476c8"
}
```

## Локальные quality checks

```powershell
python -m ruff check .
python -m pytest -q
```

Результат: Ruff успешен, `62 passed`.

## Документы

- [Таблица рисков LR6](../reports/lr6-risks-table.md)
- [Evidence card @kucheranton200](../evidence/lr6/lr6-evidence-card-kucheranton200.md)
- [Evidence card @kerty0](../evidence/lr6/lr6-evidence-card-kerty0.md)

## Ограничения и статус выпуска

- На момент проверки 2026-12-09 в checkout отсутствовал `scripts/container_smoke.py`; тот HTTP smoke выполнен вручную. Для кандидата 2026-12-10 скрипт уже присутствует и машинный отчёт создан.
- Тег `lr6-v1` ещё не создан.
- Записка является draft до синхронизации итоговой ветки, ревью, слияния PR и проверки критериев Issue LR6.
