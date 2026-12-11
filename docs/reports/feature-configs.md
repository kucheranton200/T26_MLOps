# Сравнение конфигураций признаков: `dvc metrics diff` (ЛР4, вариант 10)

Конвейер: `students/dvc.yaml`  
Данные: `data/students_sample.csv` (1200 строк, SHA-256 `0c383e205124527cde0931896b8df7b67e8d33dbc799ea0b2b1d7cad2220c64c`, 960 train / 240 test, `random_state=42`)  
Модель: `LogisticRegression` + `StandardScaler`, `class_weight="balanced"`, `C=1.0`, `seed=42` (`skops`)

---

## 1. Команды воспроизведения

Базовая конфигурация в `main` (`features.config: early`):

```powershell
dvc repro students/dvc.yaml
```

Сравнение с поздней конфигурацией (`features.config: late` в `students/params.yaml`):

```powershell
dvc repro students/dvc.yaml
dvc metrics diff --targets students/reports/metrics.json
```

При смене `features.config` с `early` на `late` стадия `validate` была пропущена (`didn't change, skipping`), перезапустились `preprocess`, `split`, `train` и `evaluate`.

---

## 2. Вывод `dvc metrics diff`

```text
Path                           Metric       HEAD     workspace    Change
students\reports\metrics.json  f1_dropout   0.8855   1.0          0.1145
students\reports\metrics.json  f1_enrolled  0.46808  0.97143      0.50334
students\reports\metrics.json  f1_graduate  0.86274  0.9927       0.12996
students\reports\metrics.json  macro_f1     0.73877  0.98804      0.24927
students\reports\metrics.json  weighted_f1  0.81328  0.99176      0.17847
```

---

## 3. Сводная таблица метрик

| Метрика | `early` (6 признаков, `enrollment`) | `late` (12 признаков, `after_sem2`) | Разница (`late - early`) |
|---|---|---|---|
| `macro_f1` (основная) | `0.738775` | `0.988043` | `+0.24927` |
| `f1_dropout` | `0.885496` | `1.000000` | `+0.11450` |
| `f1_enrolled` | `0.468085` | `0.971429` | `+0.50334` |
| `f1_graduate` | `0.862745` | `0.992701` | `+0.12996` |
| `weighted_f1` (справочно) | `0.813281` | `0.991755` | `+0.17847` |
| `n_test` | `240` | `240` | `0` |

Точка отсчёта (константный baseline мажоритарного класса `Graduate`, доля 0,573): `macro_f1 ≈ 0.243`.

---

## 4. Два вывода

1. **Лучшее качество:** поздняя конфигурация **`late`** (`macro_f1 = 0.988043`, прирост `+0.24927` к `early`, `f1_enrolled` вырастает с `0.468` до `0.971`). Прирост обусловлен тем, что модель получает фактическую успеваемость за 1-й и 2-й семестры (`Sem1*`, `Sem2*`), которые напрямую отражают академический статус студента.
2. **Пригодно для раннего сигнала:** **только ранняя конфигурация `early`** (`Age`, `Gender`, `DaytimeAttendance`, `Scholarship`, `PrevGrade`, `AdmissionGrade`, `macro_f1 = 0.738775`, что существенно выше baseline `≈ 0.243`). Поздняя конфигурация недоступна куратору в момент зачисления; цена раннего прогноза составляет `0.24927` по `macro_f1` (особенно по классу `Enrolled`), но именно `early` закреплена по умолчанию в `main` (ADR 0003).
