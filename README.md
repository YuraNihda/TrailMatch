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

## CI/CD

Workflow [`.github/workflows/ci.yml`](.github/workflows/ci.yml) містить jobs:
`backend` (ruff, pytest, bandit, pip-audit), `ml` (pytest), `frontend` (typecheck, vitest, build, audit)
та `docker` (збірка образів без push).

Зараз він **не запускається автоматично** — лише вручну (Actions → ci → Run workflow).
Щоб увімкнути запуск на push / pull request, розкоментуйте відповідні рядки в `on:`.

## Важливо

* **ML**: `ML_MODE=local` (рекомендовано) або `http` (зовнішній сервіс, `docker compose --profile ml-http up`). `ML_MODE=mock` — лише dev/test, у staging/production застосунок не стартує. Відповіді mock мають `is_mock: true`.
* **Оплата**: провайдер не обраний. `PAYMENT_MODE=mock` — лише dev/test; без нього `POST /bookings/{id}/payments` → 501.
* Правило T-04 (новачок → лише easy) виконується і до, і після ML.
* `model.joblib` збережено зі scikit-learn 1.8 — не оновлюйте мінорну версію без перенавчання.
* Ніколи не комітьте `.env` — лише `.env.example`.
* Документація: `docs/` (вимоги, трасування, відкриті питання, рішення, ML-план).
