# ЛР6 v1 — релизная записка (draft)

Дата подготовки: 2026-12-09. Проект: `kucheranton200/T26_MLOps`, вариант 10.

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

- В текущей ветке отсутствует `scripts/container_smoke.py`; поэтому отдельный JSON-отчёт этого скрипта не создан. HTTP smoke выполнен вручную через PowerShell и зафиксирован выше.
- Тег `lr6-v1` ещё не создан.
- Записка является draft до синхронизации итоговой ветки, ревью, слияния PR и проверки критериев Issue LR6.
