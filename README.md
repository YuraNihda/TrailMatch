# TrailMatch

Платформа підбору походів/турів з ML-рекомендаціями.
Monorepo: **FastAPI-бекенд**, **React + Vite фронтенд**, **ML-експеримент (Sprint 4)** і документація.

## Структура репозиторію

```
Trailmatch/
├── backend/                 # FastAPI + SQLAlchemy + Alembic (API, БД, ML-інтеграція)
│   ├── app/                 #   код застосунку (api, services, ml, db, core)
│   │   └── ml/artifacts/    #   model.joblib + metrics.json, які використовує API (ML_MODE=local)
│   ├── migrations/          #   міграції Alembic
│   ├── scripts/             #   seed / імпорт даних
│   ├── src/                 #   тонкий re-export ML-пайплайна (сумісність зі Sprint 4)
│   ├── tests/               #   pytest
│   └── Dockerfile
├── frontend/                # React 18 + TypeScript + Vite + Tailwind
│   ├── src/
│   ├── public/
│   └── Dockerfile           #   build → nginx-unprivileged
├── ml/                      # ML-експеримент Sprint 4 (окремо від бекенду)
│   ├── src/pipeline.py      #   генерація синтетичних даних, навчання, оцінка
│   ├── tests/               #   pytest для пайплайна
│   ├── data/                #   synthetic_tours.csv
│   ├── artifacts/           #   model.joblib, metrics.json (результат навчання)
│   └── notebooks/           #   Colab-ноутбук
├── ml_service/              # (порожньо) місце для локального checkout TrailMatch-ML, ігнорується git
├── docs/                    # вимоги, трасування, ADR, ML-план, скриншоти UI
├── .github/workflows/ci.yml # CI (запуск вручну)
├── docker-compose.yml
└── .env.example
```

## Швидкий старт

### Через Docker

```bash
cp .env.example .env          # заповніть JWT_SECRET тощо
docker compose up --build     # API: http://127.0.0.1:8000/docs, фронтенд: http://localhost:3000
```

### Backend локально

```bash
cd backend
python3.12 -m venv .venv && source .venv/bin/activate
pip install -r requirements-dev.txt

export JWT_SECRET=$(python -c "import secrets;print(secrets.token_urlsafe(48))")
export ML_MODE=local PAYMENT_MODE=mock DATABASE_URL=sqlite:///./dev.db

alembic upgrade head
python scripts/seed.py              # повторно: python scripts/seed.py --reset

pytest -q                           # усі тести
uvicorn app.main:app --reload       # http://127.0.0.1:8000/docs
```

### Frontend локально

```bash
cd frontend
cp .env.example .env
npm install
npm run dev
```

Деталі — у [`frontend/README.md`](frontend/README.md).

### ML-експеримент (Sprint 4)

```bash
cd ml
pip install -r requirements.txt
python -m pytest -q
python -m src.pipeline --rows 6000 --output outputs   # перенавчання; outputs/ ігнорується git
```

### Якість ML (Sprint 5): тести, оцінка, журнал експериментів

Поточна модель у продукті: **v0.1** (`backend/app/ml/artifacts/model.joblib`). Кандидат: **v0.2**
(`ml/src/pipeline_v2.py`, +9 ознак збігу), дані `synth-v1`, тестовий набір `test-v1` (20%, seed 42).

```bash
cd ml
pip install -r requirements.txt
python -m pytest -q --junitxml=output/junitxml_report_ml.xml   # 20 тестів: дані, пайплайн, поведінкові (MFT/INV/DIR)
python -m src.experiments          # журнал reports/experiments.csv (лише train/validation, test не читається)
python -m src.pipeline_v2          # артефакт artifacts/v0.2/model.joblib + metrics.json (поріг 0.32)
python -m src.evaluate             # звіт reports/validation_v0.2.{md,json}: драбина базових ліній, 95% CI (бутстрап 1000),
                                   # зрізи, калібрування (ECE), 20 найвпевненіших помилок, ворота якості
```

Очікувані числа (seed 42): ROC-AUC кандидата 0.740 [0.712; 0.767], recall(«підходить») 0.865, ECE 0.062.
Кожне звернення до `test-v1` дописується в `ml/reports/test_access_log.csv` (у тестах і CI - `--no-log`).

Бекенд (контракт моделі, 91 тест: 90 passed + 1 очікуваний xfail BUG-05):

```bash
cd backend
pytest -q --junitxml=output/junitxml_report_backend.xml    # tests/test_contract_ml.py - тести контракту TC-SRV-01…09
```

Модель v0.2 вмикається змінними `ML_MODEL_PATH=app/ml/artifacts/v0.2/model.joblib` і
`ML_METRICS_PATH=app/ml/artifacts/v0.2/metrics.json` (див. `.env.example`); порожні значення = відкат на v0.1.
Якщо жоден тур не досягає порогу моделі, `POST /quiz/submissions` повертає популярні тури з `"fallback": "low_confidence"`.

## Реліз MVP (v1.0.0): запуск і повторення оцінки моделі

Версія застосунку `v1.0.0` = модель **v0.2.0** (`synth-v1`, поріг 0.32) + бекенд + фронтенд.
Рішення про випуск моделі - «з умовами» (див. модельну картку); затверджує PO.

**Запуск (Docker, найпростіше):**

```bash
cp .env.example .env                    # у .env уже вказано ML_MODEL_PATH на v0.2; задайте JWT_SECRET
docker compose up --build               # API http://127.0.0.1:8000/docs, фронтенд http://localhost:3000
docker compose exec api python scripts/seed.py   # демо-дані (тури, відправлення)
```

Без Docker - розділи «Backend локально» і «Frontend локально» вище (потрібні Python 3.12 і Node 20).

**Повторити оцінку моделі** (відтворюється з seed 42, ~1–2 хв):

```bash
cd ml
pip install -r requirements.txt
python -m src.pipeline_v2                       # навчання -> artifacts/v0.2/{model.joblib,metrics.json}
python -m src.evaluate --no-log                 # -> reports/validation_v0.2.{md,json}; --no-log не дописує журнал звернень до test-v1
```

Очікується: ROC-AUC 0.740 [0.712; 0.767], recall 0.865, ECE 0.062 (ворота ECE ≤ 0.05 не пройдено - тому відсотки в UI не показуються).
Артефакти для API (`backend/app/ml/artifacts/v0.2/`) збігаються з `ml/artifacts/v0.2/` (перевіряє тест TC_SRV_06).

**Регресія перед релізом:** `cd backend && pytest -q` (90 passed, 1 xfailed), `cd ml && pytest -q` (20 passed), `cd frontend && npm test` (3 passed).

## CI/CD

Workflow [`.github/workflows/ci.yml`](.github/workflows/ci.yml) містить jobs:
`backend` (ruff, pytest, bandit, pip-audit), `ml` (pytest), `frontend` (typecheck, vitest, build, audit)
та `docker` (збірка образів без push).

Він запускається на кожен **pull request**, push у `main` і вручну (Actions -> ci -> Run workflow).
Крок `ruff` поки не блокує (BUG-04: 48 зауважень базового коду); `pytest` усіх шарів блокує.

## Важливо

* **ML**: `ML_MODE=local` (рекомендовано) або `http` (зовнішній сервіс, `docker compose --profile ml-http up`). `ML_MODE=mock` — лише dev/test, у staging/production застосунок не стартує. Відповіді mock мають `is_mock: true`.
* **Оплата**: провайдер не обраний. `PAYMENT_MODE=mock` — лише dev/test; без нього `POST /bookings/{id}/payments` → 501.
* Правило T-04 (новачок → лише easy) виконується і до, і після ML.
* `model.joblib` збережено зі scikit-learn 1.8 — не оновлюйте мінорну версію без перенавчання.
* Ніколи не комітьте `.env` — лише `.env.example`.
* Документація: `docs/` (вимоги, трасування, відкриті питання, рішення, ML-план).
