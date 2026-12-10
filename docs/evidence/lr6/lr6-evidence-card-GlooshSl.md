# Evidence Card ЛР6 — Глущенко Вячеслав (@GlooshSl)

## 1. Идентификация и задача

- Команда: team-2; вариант 10 — «Отчисление студентов».
- Учебная группа: Т26УПМО-Т.МО41 (источник: личные Evidence cards ЛР1–ЛР4).
- Роль ЛР6: Release lead & Runtime security engineer. В ЛР5 — Release lead & Quality reviewer; новая инженерная зона — ограничения контейнера и проверка runtime.
- Issue [#68](https://github.com/kucheranton200/T26_MLOps/issues/68), PR [#69](https://github.com/kucheranton200/T26_MLOps/pull/69), ветка `lab6/glooshsl-work`.
- Код образа: `14ac53f1aa9c0009b0adf10046d760422e141bc0`.
- Image: `mlops-students-dropout:lr6-14ac53f`.
- Image ID: `sha256:0810ccb938596833ab6d0ef1883ae2f29aa0f820c1522a5e69b863d97ac7e18a`.
- `lr6-v1` ещё не выпущен; карточка относится к проверенному кандидату.

## 2. Артефакты и вклад

| Артефакт | Результат |
|---|---|
| `compose.yaml` | обязательный IMAGE_TAG; настраиваемый порт; readiness healthcheck; read_only, tmpfs, cap_drop, no-new-privileges |
| `reports/container/lr6-inspect.txt` | машинный image ID, размер, user, healthcheck, commit сборки |
| `reports/container/lr6-smoke.json` | машинные результаты HTTP и проверки контракта ответа |
| `docs/releases/lr6-v1.md` | воспроизведение, проверенный кандидат, границы подтверждённого и условия выпуска |
| `docs/reports/lr6-release-verification.md` | дополнительные runtime-проверки и разбор связанных PR |
| `Dockerfile` | интеграционное исправление импорта smoke-модуля в quality-стадии |

## 3. Инженерное решение

Корневая файловая система runtime доступна только для чтения; временная запись
разрешена в ограниченном tmpfs `/tmp`. Числовой UID/GID 10001, сброс capabilities
и запрет новых привилегий ограничивают последствия ошибок приложения.
Альтернатива — root и writable rootfs — не нужна HTTP-сервису и отвергнута.
Модель создаётся в quality-стадии, а не берётся из локального каталога автора.

## 4. Диагностика и назначенный отказ

```powershell
docker compose exec -T app id
docker compose exec -T app sh -c 'touch /app/lr6-probe'
docker compose exec -T app sh -c 'touch /tmp/lr6-probe && rm /tmp/lr6-probe'
```

Фактические результаты 2026-12-10: `uid=10001(app) gid=10001(app)`;
`touch: cannot touch '/app/lr6-probe': Read-only file system`; проверка `/tmp`
успешна. Неуспешная запись — ожидаемый сигнал защиты, исправлять `read_only`
не требуется. Дефект в исходники не вносился.

Интеграционный build сначала остановился на Ruff I001, затем на
`ModuleNotFoundError: No module named 'scripts'`. Причины: каталог скриптов
не копировался в quality и запуск pytest не включал корень проекта в import path.
Исправление: `COPY scripts ./scripts` и `python -m pytest -q`.

## 5. Проверенные результаты

Ruff, валидация данных и обучение прошли; полный pytest в Linux-образе —
93 passed. Контейнер healthy; `/readyz` и `/predict` — 200; вероятности
в диапазоне [0,1] и суммируются в 1. Модель: `early-fa35824e69c0`.
Дополнительная изолированная проверка без модели: healthz 200, readyz 503.
Runtime не содержит pytest, Ruff, MLflow и DVC; в `/app` только модель,
контракт и параметры. Ссылки на машинные отчёты находятся в релизной записке.

## 6. Использование ИИ и личное подтверждение

Codex помог с Compose, диагностикой Dockerfile, запуском команд и документами.
Результаты 2026-12-10 получены агентом на машине автора реальными командами,
а не сгенерированы как ожидаемый вывод. Ранее автор самостоятельно запускал
Compose, id, проверки записи и HTTP-запросы для образа lr6-c254539.
Это не означает личное повторение автором всех команд нового кандидата:
перед защитой автору требуется воспроизвести его и объяснить ограничения.
Независимое review коллеги и выпуск тега пока не выполнены.
