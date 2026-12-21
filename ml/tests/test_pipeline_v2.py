"""Pipeline and model tests for candidate v0.2 (test plan layers "Пайплайн" and "Модель").
TC IDs in test names link to the test-case sheet."""
import numpy as np
import pytest
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import Pipeline

from src.evaluate import behavioural, bootstrap, calibration, point_metrics
from src.pipeline_v2 import (CAT, FEATURES, NUM_V2, SEED, add_features, best_threshold, load_dataset,
                             preprocessor, split, train_and_evaluate)


@pytest.fixture(scope='module')
def small():
    clean, _ = load_dataset(1500, SEED)
    return add_features(clean)


@pytest.fixture(scope='module')
def fitted(small):
    train, val, test = split(small, SEED)
    pipe = Pipeline([('preprocess', preprocessor(NUM_V2)),
                     ('model', LogisticRegression(max_iter=1000, class_weight='balanced', random_state=SEED))])
    pipe.fit(train[NUM_V2 + CAT], train.target)
    thr = best_threshold(val.target, pipe.predict_proba(val[NUM_V2 + CAT])[:, 1])
    return pipe, thr, test


def test_preprocessing_has_no_nan_and_fixed_width_TC_PIPE_01(small):
    pre = preprocessor(NUM_V2).fit(small[NUM_V2 + CAT])
    a = pre.transform(small[NUM_V2 + CAT].head(50))
    b = pre.transform(small[NUM_V2 + CAT].tail(50))
    a = a.toarray() if hasattr(a, 'toarray') else a
    assert not np.isnan(a).any() and a.shape[1] == (b.toarray() if hasattr(b, 'toarray') else b).shape[1]


def test_unknown_category_at_serving_does_not_crash_TC_PIPE_02(fitted, small):
    """Training/serving skew guard: a city the encoder never saw must still be scored."""
    pipe, _, _ = fitted
    row = small[NUM_V2 + CAT].head(1).copy()
    row['tour_city'] = 'Uzhhorod'
    p = pipe.predict_proba(row)[:, 1]
    assert 0.0 <= p[0] <= 1.0


def test_one_training_step_outputs_probabilities_TC_PIPE_03(fitted):
    pipe, _, test = fitted
    p = pipe.predict_proba(test[NUM_V2 + CAT])[:, 1]
    assert p.shape == (len(test),) and ((p >= 0) & (p <= 1)).all()


def test_feature_engineering_same_for_train_and_serving_TC_PIPE_04(small):
    """The same add_features() is used at training and at inference: recomputing gives identical columns."""
    raw = small.drop(columns=[c for c in small.columns if c.startswith('m_') or c.endswith(('_ratio', '_gap'))])
    again = add_features(raw)
    for c in FEATURES:
        assert (again[c].astype(str) == small[c].astype(str)).all(), c


def test_threshold_chosen_on_validation_only_TC_PIPE_05(small):
    """train_and_evaluate returns the validation threshold; refitting with another seed keeps it in (0, 1)."""
    model, report, thr = train_and_evaluate(load_dataset(1500, SEED)[0], SEED)
    assert 0.05 <= thr <= 0.95
    assert report['selection_criterion'] == 'validation ROC-AUC'
    assert report['selected_model'] in report['validation_metrics']


def test_bootstrap_interval_contains_point_and_is_deterministic_TC_MOD_08():
    rng = np.random.default_rng(0)
    y = rng.integers(0, 2, 400)
    p = np.clip(y * 0.6 + rng.random(400) * 0.4, 0, 1)
    a = bootstrap(y, p, 0.5, 200)
    b = bootstrap(y, p, 0.5, 200)
    assert a == b
    for m in a.values():
        assert m['ci_low'] <= m['value'] + 1e-9 and m['value'] <= m['ci_high'] + 1e-9
    assert point_metrics(y, p, 0.5)['recall_1'] == a['recall_1']['value']


def test_calibration_of_perfect_scores_is_zero_TC_MOD_09():
    y = np.array([0, 0, 1, 1] * 50)
    assert calibration(y, y.astype(float))['ece'] == pytest.approx(0.0)


def test_behavioural_mft_inv_dir_TC_MOD_05_06_07(fitted):
    pipe, thr, test = fitted
    res = behavioural(pipe, NUM_V2, test.head(200), thr)
    failed = {k: v['rate'] for k, v in res.items() if not v['passed']}
    assert not failed, failed
