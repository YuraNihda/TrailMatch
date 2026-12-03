"""Thin re-export of the canonical ML pipeline (single source of truth: app/ml/pipeline.py).

Kept so that the original Sprint 4 entry points work unchanged:
    python -m src.pipeline --rows 6000 --output outputs     (retrain, as in the Colab notebook)
    pytest tests/test_pipeline.py                           (from src.pipeline import ...)
"""
from app.ml.pipeline import (  # noqa: F401
    CAT,
    FEATURES,
    NUM,
    add_features,
    hard_filter,
    main,
    make_data,
    preprocessor,
    train_and_evaluate,
)

if __name__ == "__main__":
    main()
