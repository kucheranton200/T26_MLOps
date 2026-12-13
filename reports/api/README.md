# Отчёты API ЛР7

`fixtures/lr7-contract-smoke-mock.json` — неизменённый исторический отчёт PR #101,
полученный от mock-сервера (`early-mock123`), а не от ML-модели. Он сохраняется
для истории подготовки и не является доказательством интеграции API.

Итоговый `lr7-contract-smoke.json` создаётся командой
`python scripts/api_contract_smoke.py --base-url http://127.0.0.1:8080 --output reports/api/lr7-contract-smoke.json`
после интеграции реального API. Значения отчёта вручную не редактируются.
