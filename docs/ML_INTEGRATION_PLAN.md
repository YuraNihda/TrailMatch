# План інтеграції ML

Усі модулі: **SPECIFICATION_PENDING**. Відповідальна команда, транспорт, схеми, SLA — невідомі.

| Модуль | Відома мета | Точка в коді | Потрібно від ML-команди |
|---|---|---|---|
| Рекомендації за квізом (T-03/05/06) | топ-6 турів + причини | `RecommendationProvider.recommend` | Вхідні фічі, формат `reasons`, таймаут, версіонування, автентифікація, деплой |
| Схожі тури (T-10) | альтернативи | `RecommendationProvider.similar` | те саме |

Контракт порту: вхід — `UserProfile` + список `Candidate` (вже відфільтрований правилами); вихід — `Recommendation(tour_id, score, reasons)`. Помилки адаптера → `ProviderError` → HTTP 503 **лише** для ML-ендпоінта. Для HTTP-адаптера при появі контракту: таймаути, валідація схеми відповіді, обмежені ретраї (операції ідемпотентні), correlation-id, мінімізація даних (не передавати email/ПІБ).
Release 2/3 ML-модулі (T-21, T-23, T-26, T-36…) не аналізувались.

## Стан інтеграції TrailMatch-ML (HTTP-адаптер)

* `ML_MODE=http` → `app/ml/http_adapter.py` (`HttpRecommender`) викликає окремий сервіс `ml` (docker-compose, закріплений коміт репозиторію `AChervinska/TrailMatch-ML`). Налаштування: `ML_SERVICE_URL`, `ML_API_KEY`, `ML_API_KEY_HEADER`, `ML_TIMEOUT_SECONDS`, `ML_MAX_RETRIES`.
* Увесь формат обміну — в **одному файлі** `app/ml/wire.py`. ⚠ Імена полів і шляхи `/v1/recommendations`, `/v1/similar` **припущені** (відомий лише `/v1/popular`); звірити з pydantic-моделями в `trailmatch_ml/app/main.py`.
* ID: на межі адаптера int ↔ str. Персональні дані (email, ПІБ, user id) не передаються.
* Безпека: `apply_safety_rules` до виклику, `sanitize_output` після (відповідь ML не довіряється). Схожі/популярні тури для анонімів використовують `ANONYMOUS_PROFILE` (beginner) → лише `easy`; референсний тур передається як запит, але не повертається.
* Нове: `RecommendationProvider.popular`, `GET /api/v1/tours/popular`. Помилки ML → `ProviderError` → 503 лише для ML-ендпоінтів.

## Квіз і профіль для ML

Розподіл ролей: **ML-сервіс сам фільтрує та ранжує** за відповідями квізу (складність, бюджет, місто, дати, тривалість, ночівля, місця). Бекенд лише (1) передає відповіді, (2) застосовує правило безпеки «початківець → лише easy» до і після виклику, (3) перевіряє, що кожен повернений тур і виїзд — з нашого списку кандидатів. Каталог і його фільтри не змінювались.

Питання зберігаються в БД з `key`/`kind` (імпорт з JSON). Версія 1: обов'язкове `experience`; необов'язкові `budget`, `departure_city`, `travel_dates` (`YYYY-MM-DD/YYYY-MM-DD`), `interests`. Уточнення (парсер їх уже підтримує): `duration_days`, `accommodation`, `group_size`. Не питаємо те, що ML не використовує (дистанція, набір висоти) або бере з даних туру (статус, місця).
Варіанти `interests` мають збігатися з тегами турів (скрипт імпорту попереджає про розбіжності). Нові поля турів: `category`, `departure_city`, `accommodation` (міграція 0002).
⚠ Припущення: шкала складності `DIFFICULTY_SCORE` (`ports.py`) та імена полів у `wire.py` потрібно звірити з ML-сервісом.

## Локальна модель Sprint 4 (`ML_MODE=local`)

* Артефакти: `backend/app/ml/artifacts/model.joblib` (LogisticRegression, sklearn 1.8.0), `metrics.json`. Код навчання — `backend/app/ml/pipeline.py` (без змін), `backend/src/pipeline.py` — реекспорт для `test_pipeline.py` і Colab.
* `app/ml/features.py` — відображення домену на 21 ознаку моделі (UA/EN аліаси міст і категорій, `difficulty` → шкала 1–5, якщо в туру немає `difficulty_score`). Порожня відповідь квізу → NaN → `SimpleImputer` моделі.
* `app/ml/local_engine.py` — `LocalModelRecommender`: рядок ознак на кожну пару (тур, виїзд[, інтерес]); `hard_filter` з пайплайну (відсутній бюджет = без обмеження); найкращий виїзд на тур; пояснення (T-06) українською.
* ⚠ Обмеження моделі: лінійна модель на one-hot ознаках не може вивчити рівність «інтерес = категорія туру» та «місто старту = місто туру» — найсильніші доданки функції, що генерувала мітки (`make_data`). Тому за замовчуванням (`ML_PREFERENCE_ADJUSTMENT=true`) до логіта моделі додаються саме ці документовані коефіцієнти (+1.7, +0.6, центровані). Сира ймовірність моделі зберігається в `ml_prediction_items.features` / `details.model_probability`. Рекомендація на Sprint 5: додати в `add_features` ознаки `interest_match`, `city_match` і перенавчити.
* Таблиці (міграція 0003): `user_preferences`, `ml_model_versions`, `ml_prediction_logs`, `ml_prediction_items`, колонка `tours.difficulty_score`. Відкликання згоди (T-07) видаляє `user_preferences` і відв'язує логи від користувача.
