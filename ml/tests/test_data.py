"""Data tests for dataset synth-v1 (test plan layer "Дані"). The TC ID in each test name links it to the
test-case sheet: TC-DATA-01 ... TC-DATA-07."""
import numpy as np
import pandas as pd
import pytest

from src.pipeline_v2 import (CAT, CATEGORIES, CITIES, FEATURES, RANGES, SEED, add_features, corrupt, load_dataset,
                             make_data, split, validate_and_clean)


@pytest.fixture(scope='module')
def dataset():
    clean, report = load_dataset()
    return add_features(clean), report


def test_labels_are_binary_TC_DATA_01(dataset):
    df, _ = dataset
    assert set(df.target.unique()) <= {0, 1}
    assert df.target.notna().all()


def test_categories_from_allowed_vocabulary_TC_DATA_02(dataset):
    df, _ = dataset
    assert set(df.interest) <= set(CATEGORIES) and set(df.tour_category) <= set(CATEGORIES)
    assert set(df.departure_city) <= set(CITIES) and set(df.tour_city) <= set(CITIES)
    assert set(df.overnight_preference) <= {'yes', 'no', 'any'} and set(df.tour_overnight) <= {'yes', 'no'}


def test_class_balance_within_agreed_band_TC_DATA_03(dataset):
    """DR-03: the positive class share stays in [0.30, 0.60]; outside it the threshold policy must be revisited."""
    df, _ = dataset
    assert 0.30 <= df.target.mean() <= 0.60


def test_no_leakage_between_splits_TC_DATA_04(dataset):
    """No row (by index or by full feature content) appears in two of train / validation / test."""
    df, _ = dataset
    train, val, test = split(df, SEED)
    assert not (set(train.index) & set(val.index) or set(train.index) & set(test.index)
                or set(val.index) & set(test.index))
    key = lambda d: set(pd.util.hash_pandas_object(d[FEATURES], index=False))  # noqa: E731
    assert not (key(train) & key(test)) and not (key(val) & key(test))


def test_target_and_oracle_not_in_features_TC_DATA_05():
    """Leakage guard: neither the label nor the generator probability is a model input."""
    assert 'target' not in FEATURES and 'true_prob' not in FEATURES


def test_cleaning_fixes_injected_defects_TC_DATA_06():
    raw = corrupt(make_data(1000, SEED), SEED)
    clean, report = validate_and_clean(raw)
    assert report['duplicates_removed'] > 0 and len(clean) == 1000
    assert not clean[list(RANGES) + CAT].isna().any().any()
    for col, (lo, hi) in RANGES.items():
        assert clean[col].between(lo, hi).all(), col
    assert set(clean.tour_city) <= set(CITIES)


def test_dataset_is_reproducible_for_seed_TC_DATA_07():
    a, _ = load_dataset(500, SEED)
    b, _ = load_dataset(500, SEED)
    c, _ = load_dataset(500, SEED + 1)
    pd.testing.assert_frame_equal(a, b)
    assert not a.equals(c)


def test_split_is_stratified_and_repeatable_TC_DATA_04b(dataset):
    df, _ = dataset
    t1 = split(df, SEED)[2]
    t2 = split(df, SEED)[2]
    assert list(t1.index) == list(t2.index)
    assert abs(t1.target.mean() - df.target.mean()) < 0.01
    assert np.isclose(len(t1) / len(df), 0.2, atol=0.01)
