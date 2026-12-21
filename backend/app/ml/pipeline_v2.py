# ruff: noqa: I001, C408, RUF046, ISC004  -- body kept identical to ml/src/pipeline_v2.py
# Copy of ml/src/pipeline_v2.py (candidate model v0.2): the local engine computes the SAME match features
# at inference as at training. Keep in sync with ml/src/pipeline_v2.py (test_contract_ml checks it).
"""TrailMatch candidate model v0.2 (pipeline v2 from Sprint 4, kept in the repo since Sprint 5):
validation, cleaning, match features, benchmarks, threshold selection on validation data.

Versions used by the test documentation (test plan, test cases, RTM, bug reports):
    MODEL_VERSION = 0.2.0   (candidate)      current production model = 0.1.0 (ml/src/pipeline.py)
    DATA_VERSION  = synth-v1 (make_data(6000, seed 42) + corrupt + validate_and_clean)
    test set      = test-v1  (stratified 20% of synth-v1, split seed 42; see evaluate.py)

All labels are synthetic. Results validate the pipeline, not real-world quality.

    python -m src.pipeline_v2 --output artifacts/v0.2      # retrain the candidate
"""
import argparse
import json
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (accuracy_score, brier_score_loss, f1_score,
                             precision_score, recall_score, roc_auc_score)
from sklearn.model_selection import train_test_split
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler

SEED = 42
MODEL_VERSION = '0.2.0'
DATA_VERSION = 'synth-v1'
CATEGORIES = ['mountains', 'lakes', 'forests', 'waterfalls', 'culture']
CITIES = ['Chernivtsi', 'Lviv', 'Ivano-Frankivsk', 'Kyiv']

RAW_NUM = ['experience', 'budget_uah', 'desired_days', 'max_distance_km', 'group_size',
           'tour_difficulty', 'tour_price_uah', 'tour_days', 'tour_distance_km',
           'tour_elevation_m', 'available_seats']
RATIO_NUM = ['budget_ratio', 'difficulty_gap', 'distance_ratio', 'duration_gap']
MATCH = ['m_interest', 'm_city', 'm_duration', 'm_price', 'm_distance',
         'm_difficulty', 'm_easy_elevation', 'm_overnight', 'm_seats']
CAT = ['interest', 'tour_category', 'departure_city', 'tour_city',
       'overnight_preference', 'tour_overnight']
NUM_V1 = RAW_NUM + RATIO_NUM
NUM_V2 = NUM_V1 + MATCH
FEATURES_V1 = NUM_V1 + CAT
FEATURES = NUM_V2 + CAT

# Valid ranges used by the validator (min, max), inclusive.
RANGES = {
    'experience': (1, 3), 'budget_uah': (300, 50000), 'desired_days': (1, 14),
    'max_distance_km': (1, 60), 'group_size': (1, 20), 'tour_difficulty': (1, 5),
    'tour_price_uah': (100, 60000), 'tour_days': (1, 14), 'tour_distance_km': (1, 80),
    'tour_elevation_m': (0, 3000), 'available_seats': (0, 40),
}


def add_features(df):
    """Ratio features (as in v1) and binary match features (new in v2)."""
    df = df.copy()
    df['budget_ratio'] = df['tour_price_uah'] / df['budget_uah'].clip(lower=1)
    df['difficulty_gap'] = df['tour_difficulty'] - df['experience']
    df['distance_ratio'] = df['tour_distance_km'] / df['max_distance_km'].clip(lower=1)
    df['duration_gap'] = (df['tour_days'] - df['desired_days']).abs()
    df['m_interest'] = (df['interest'] == df['tour_category']).astype(int)
    df['m_city'] = (df['departure_city'] == df['tour_city']).astype(int)
    df['m_duration'] = (df['duration_gap'] <= 1).astype(int)
    df['m_price'] = (df['tour_price_uah'] <= df['budget_uah']).astype(int)
    df['m_distance'] = (df['tour_distance_km'] <= df['max_distance_km']).astype(int)
    df['m_difficulty'] = (df['tour_difficulty'] <= df['experience'] + 1).astype(int)
    df['m_easy_elevation'] = (df['tour_elevation_m'] < 900).astype(int)
    df['m_overnight'] = ((df['overnight_preference'] == 'any') |
                         (df['overnight_preference'] == df['tour_overnight'])).astype(int)
    df['m_seats'] = (df['available_seats'] >= df['group_size']).astype(int)
    return df


def make_data(n=6000, seed=SEED):
    """Synthetic user-tour pairs. Latent utility is the same as in v1.
    Column `true_prob` is the generator's own probability: used only to
    compute an oracle ceiling, never as a model feature."""
    rng = np.random.default_rng(seed)
    cat = np.array(CATEGORIES)
    cit = np.array(CITIES)
    experience = rng.integers(1, 4, n)
    budget = rng.integers(900, 8500, n)
    days = rng.integers(1, 6, n)
    distance = rng.integers(5, 26, n)
    group = rng.integers(1, 7, n)
    interest = rng.choice(cat, n)
    city = rng.choice(cit, n)
    overnight = rng.choice(['yes', 'no', 'any'], n)
    difficulty = rng.integers(1, 6, n)
    price = rng.integers(600, 9000, n)
    tour_days = rng.integers(1, 6, n)
    tour_distance = rng.integers(4, 29, n)
    elevation = rng.integers(50, 1700, n)
    seats = rng.integers(0, 12, n)
    category = rng.choice(cat, n)
    tour_city = rng.choice(cit, n)
    tour_overnight = np.where(tour_days > 1, 'yes', 'no')
    df = pd.DataFrame(dict(
        experience=experience, budget_uah=budget, desired_days=days,
        max_distance_km=distance, group_size=group, interest=interest,
        departure_city=city, overnight_preference=overnight,
        tour_difficulty=difficulty, tour_price_uah=price, tour_days=tour_days,
        tour_distance_km=tour_distance, tour_elevation_m=elevation,
        available_seats=seats, tour_category=category, tour_city=tour_city,
        tour_overnight=tour_overnight))
    utility = (1.7 * (interest == category) + 0.6 * (city == tour_city)
               + 0.7 * (np.abs(days - tour_days) <= 1) + 0.7 * (price <= budget)
               + 0.6 * (tour_distance <= distance) + 0.6 * (difficulty <= experience + 1)
               + 0.3 * (elevation < 900)
               + 0.5 * ((overnight == 'any') | (overnight == tour_overnight))
               + 0.6 * (seats >= group) - 3.1)
    prob = 1 / (1 + np.exp(-utility))
    df['target'] = rng.binomial(1, prob)
    df['true_prob'] = prob
    return df


def corrupt(df, seed=SEED, frac=0.03):
    """Inject realistic defects (missing values, outliers, duplicates, bad
    categories) so the cleaning step has something to do and can be tested."""
    rng = np.random.default_rng(seed + 1)
    d = df.copy()
    n = len(d)
    k = max(1, int(n * frac))
    for col in ['budget_uah', 'tour_price_uah', 'tour_elevation_m']:
        d.loc[rng.choice(n, k, replace=False), col] = np.nan
    d.loc[rng.choice(n, k, replace=False), 'interest'] = None
    d.loc[rng.choice(n, k, replace=False), 'experience'] = 9          # out of range
    d.loc[rng.choice(n, k, replace=False), 'tour_price_uah'] = -500   # impossible
    d.loc[rng.choice(n, k, replace=False), 'tour_city'] = 'lviv '     # dirty label
    dup = d.sample(k, random_state=seed)
    return pd.concat([d, dup], ignore_index=True)


def validate_and_clean(df):
    """Returns (clean_df, report). Order: strip text, drop duplicates, null out
    out-of-range values, then median/mode imputation with fitted-on-input stats.
    Rows with a missing target are dropped when a target column exists."""
    report = {'rows_in': int(len(df))}
    d = df.copy()
    for c in CAT:
        if c in d:
            d[c] = d[c].astype('string').str.strip()
    city_fix = {c.lower(): c for c in CITIES}
    for c in ['departure_city', 'tour_city']:
        d[c] = d[c].str.lower().map(city_fix).where(d[c].notna())
    before = len(d)
    d = d.drop_duplicates().reset_index(drop=True)
    report['duplicates_removed'] = int(before - len(d))
    out_of_range = {}
    for col, (lo, hi) in RANGES.items():
        bad = d[col].notna() & ((d[col] < lo) | (d[col] > hi))
        out_of_range[col] = int(bad.sum())
        d.loc[bad, col] = np.nan
    report['out_of_range_to_nan'] = {k: v for k, v in out_of_range.items() if v}
    bad_cat = {}
    allowed = {'interest': CATEGORIES, 'tour_category': CATEGORIES,
               'departure_city': CITIES, 'tour_city': CITIES,
               'overnight_preference': ['yes', 'no', 'any'], 'tour_overnight': ['yes', 'no']}
    for col, ok in allowed.items():
        bad = d[col].notna() & ~d[col].isin(ok)
        bad_cat[col] = int(bad.sum())
        d.loc[bad, col] = pd.NA
    report['unknown_categories_to_nan'] = {k: v for k, v in bad_cat.items() if v}
    report['missing_before_imputation'] = {c: int(d[c].isna().sum())
                                           for c in RAW_NUM + CAT if d[c].isna().any()}
    for c in RAW_NUM:
        d[c] = d[c].fillna(d[c].median())
    for c in CAT:
        d[c] = d[c].fillna(d[c].mode().iloc[0]).astype(str)
    report['rows_out'] = int(len(d))
    return d, report


def hard_filter(df):
    """Safety and business constraints, independent of ML scores."""
    return ((df.tour_price_uah <= df.budget_uah) & (df.available_seats >= df.group_size) &
            (df.tour_difficulty <= df.experience + 1) &
            ((df.overnight_preference == 'any') | (df.overnight_preference == df.tour_overnight)))


def preprocessor(num_cols, cat_cols=CAT):
    return ColumnTransformer([
        ('numeric', Pipeline([('impute', SimpleImputer(strategy='median')),
                              ('scale', StandardScaler())]), num_cols),
        ('categorical', Pipeline([('impute', SimpleImputer(strategy='most_frequent')),
                                  ('encode', OneHotEncoder(handle_unknown='ignore'))]), cat_cols)])


def heuristic_score(df):
    """Transparent benchmark: weighted count of satisfied matches. Weights are
    expert guesses (interest counts double), not fitted to the target."""
    w = {'m_interest': 2, 'm_city': 1, 'm_duration': 1, 'm_price': 1, 'm_distance': 1,
         'm_difficulty': 1, 'm_overnight': 1, 'm_seats': 1, 'm_easy_elevation': 0.5}
    return sum(df[k] * v for k, v in w.items()) / sum(w.values())


def best_threshold(y, proba):
    """Threshold that maximises F1 on the given (validation) data."""
    grid = np.linspace(0.05, 0.95, 91)
    scores = [f1_score(y, proba >= t, zero_division=0) for t in grid]
    return float(grid[int(np.argmax(scores))])


def metrics(y, proba, thr):
    p = (proba >= thr).astype(int)
    return {'threshold': round(float(thr), 3), 'accuracy': accuracy_score(y, p),
            'precision': precision_score(y, p, zero_division=0),
            'recall': recall_score(y, p, zero_division=0),
            'f1': f1_score(y, p, zero_division=0), 'roc_auc': roc_auc_score(y, proba),
            'brier': brier_score_loss(y, proba)}


def split(df, seed=SEED):
    """Repeatable 64/16/20 stratified split. Same seed gives same rows."""
    dev, test = train_test_split(df, test_size=0.2, stratify=df.target, random_state=seed)
    train, val = train_test_split(dev, test_size=0.2, stratify=dev.target, random_state=seed)
    return train, val, test


def train_and_evaluate(df, seed=SEED):
    df = add_features(df)
    train, val, test = split(df, seed)
    candidates = {
        'v1_logreg_ratio_features': (LogisticRegression(max_iter=1000, class_weight='balanced',
                                                        random_state=seed), NUM_V1),
        'v2_logreg_match_features': (LogisticRegression(max_iter=1000, class_weight='balanced',
                                                        random_state=seed), NUM_V2),
        'v2_hist_gradient_boosting': (HistGradientBoostingClassifier(
            max_depth=4, learning_rate=0.05, max_iter=200, random_state=seed), NUM_V2),
    }
    fitted, val_res, thresholds = {}, {}, {}
    for name, (model, num) in candidates.items():
        pipe = Pipeline([('preprocess', preprocessor(num)), ('model', model)])
        pipe.fit(train[num + CAT], train.target)
        pv = pipe.predict_proba(val[num + CAT])[:, 1]
        thresholds[name] = best_threshold(val.target, pv)
        val_res[name] = metrics(val.target, pv, thresholds[name])
        fitted[name] = (pipe, num)
    best = max(val_res, key=lambda k: val_res[k]['roc_auc'])
    # Refit the winner on train+val, keep the threshold chosen on validation.
    model, num = candidates[best]
    final = Pipeline([('preprocess', preprocessor(num)), ('model', model)])
    dev = pd.concat([train, val])
    final.fit(dev[num + CAT], dev.target)
    test_res = {}
    for name, (pipe, nm) in fitted.items():
        pt = pipe.predict_proba(test[nm + CAT])[:, 1]
        test_res[name] = metrics(test.target, pt, thresholds[name])
    pt_final = final.predict_proba(test[num + CAT])[:, 1]
    test_res['selected_final_refit'] = metrics(test.target, pt_final, thresholds[best])
    # Benchmarks
    hs_val, hs_test = heuristic_score(val), heuristic_score(test)
    h_thr = best_threshold(val.target, hs_val.values)
    test_res['heuristic_benchmark'] = metrics(test.target, hs_test.values, h_thr)
    o_thr = best_threshold(val.target, val.true_prob.values)
    test_res['oracle_ceiling'] = metrics(test.target, test.true_prob.values, o_thr)
    # Slice check (Fairness Lens analogue): F1 by experience level on test.
    p = (pt_final >= thresholds[best]).astype(int)
    slices = {}
    for lvl, g in test.assign(pred=p).groupby('experience'):
        slices[f'experience={int(lvl)}'] = {
            'rows': int(len(g)), 'positive_rate': float(g.target.mean()),
            'f1': float(f1_score(g.target, g.pred, zero_division=0))}
    report = {
        'dataset_rows': int(len(df)), 'positive_rate': float(df.target.mean()),
        'train_rows': len(train), 'validation_rows': len(val), 'test_rows': len(test),
        'selected_model': best, 'selection_criterion': 'validation ROC-AUC',
        'validation_metrics': val_res, 'test_metrics': test_res,
        'slice_f1_by_experience': slices,
        'warning': 'Synthetic labels generated by rules that match the match features. '
                   'Gains validate the pipeline, not real booking behaviour.'}
    return final, report, thresholds[best]


def model_card(report, thr):
    t = report['test_metrics']
    sel = t['selected_final_refit']
    lines = [
        '# Model Card: TrailMatch compatibility classifier (v2)', '',
        '## Purpose',
        'Estimate whether a tour fits a tourist profile, as a score used to rank '
        'tours after hard filters (budget, seats, difficulty, overnight).', '',
        '## Data',
        f"Synthetic user-tour pairs, {report['dataset_rows']} rows, positive rate "
        f"{report['positive_rate']:.3f}. No real users or bookings.", '',
        '## Model',
        f"{report['selected_model']}, chosen by {report['selection_criterion']}. "
        f"Decision threshold {thr:.2f}, chosen on validation data for best F1.", '',
        '## Test metrics (held-out 20%)',
        f"F1 {sel['f1']:.3f}, ROC-AUC {sel['roc_auc']:.3f}, precision {sel['precision']:.3f}, "
        f"recall {sel['recall']:.3f}, Brier {sel['brier']:.3f}.",
        f"Heuristic benchmark: F1 {t['heuristic_benchmark']['f1']:.3f}, "
        f"ROC-AUC {t['heuristic_benchmark']['roc_auc']:.3f}.",
        f"Oracle ceiling (true generator probability): F1 {t['oracle_ceiling']['f1']:.3f}, "
        f"ROC-AUC {t['oracle_ceiling']['roc_auc']:.3f}.", '',
        '## Limits',
        '- Labels are synthetic and derived from the same rules as the match features, '
        'so absolute numbers are optimistic.',
        '- Not validated on real bookings. Re-train and re-evaluate on organizer and '
        'quiz data before any user-facing launch.',
        '- Slice F1 by experience level is reported in metrics.json.', '',
        '## Responsible use',
        'Hard filters run before the model. The service must show a reason for each '
        'recommendation and fall back to popular tours when the model is unavailable.']
    return '\n'.join(lines)


def load_dataset(rows=6000, seed=SEED):
    """Dataset version synth-v1: generate, inject defects, clean. Deterministic for a given seed."""
    clean, cleaning = validate_and_clean(corrupt(make_data(rows, seed), seed))
    return clean, cleaning


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--rows', type=int, default=6000)
    ap.add_argument('--seed', type=int, default=SEED)
    ap.add_argument('--output', default='artifacts/v0.2')
    a = ap.parse_args()
    out = Path(a.output)
    out.mkdir(parents=True, exist_ok=True)
    clean, cleaning = load_dataset(a.rows, a.seed)
    model, report, thr = train_and_evaluate(clean, a.seed)
    report['cleaning'] = cleaning
    report['model_version'] = MODEL_VERSION
    report['data_version'] = DATA_VERSION
    report['threshold'] = thr
    # Plain sklearn Pipeline (predict_proba) so the backend can load it like model.joblib v0.1.
    joblib.dump(model, out / 'model.joblib')
    (out / 'metrics.json').write_text(json.dumps(report, indent=2, ensure_ascii=False, default=float),
                                         encoding='utf-8')
    (out / 'MODEL_CARD.md').write_text(model_card(report, thr), encoding='utf-8')
    print(json.dumps({k: report[k] for k in ('selected_model', 'cleaning')}, indent=2, ensure_ascii=False))
    for k, v in report['test_metrics'].items():
        print(f"{k:28s} F1 {v['f1']:.3f}  AUC {v['roc_auc']:.3f}  P {v['precision']:.3f}  R {v['recall']:.3f}")


if __name__ == '__main__':
    main()
