"""Validation of the candidate model on the fixed test set test-v1 (Sprint 5, task 9).

Reproduces every number of the validation report:
  * baseline ladder: trivial -> rule without ML -> heuristic -> current model config v0.1 -> strong model -> candidate v0.2
  * per-class metrics with 95% bootstrap intervals, paired bootstrap of the difference candidate - current
  * slices (experience, interest, departure city, difficulty, budget band) with 95% intervals
  * confusion matrix, the 20 most confident errors, calibration (reliability bins, ECE)
  * behavioural tests MFT / INV / DIR and inference latency

Usage (from ml/):
    python -m src.evaluate                       # writes reports/validation_v0.2.json, .md, top_errors_v0.2.csv
    python -m src.evaluate --bootstrap 200       # faster, for CI

Rules (test plan): thresholds and model choice are made on validation only; test-v1 is read ONCE per
candidate, and every read is appended to reports/test_access_log.csv.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import time
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (brier_score_loss, confusion_matrix, f1_score, precision_score,
                             recall_score, roc_auc_score)
from sklearn.pipeline import Pipeline

from src.pipeline_v2 import (CAT, DATA_VERSION, MODEL_VERSION, NUM_V1, NUM_V2, SEED, add_features,
                             best_threshold, hard_filter, heuristic_score, load_dataset, preprocessor,
                             split, validate_and_clean)

ROOT = Path(__file__).resolve().parents[1]
REPORTS = ROOT / 'reports'
CURRENT_VERSION = '0.1.0'
CANDIDATE = 'v0.2 candidate (LogReg, match features)'
CURRENT = 'v0.1 current (LogReg, ratio features)'

# Pass/fail gates from the test plan (agreed with PO before the experiments).
GATES = {
    'auc_min': 0.70,              # success criterion: ROC-AUC on test-v1, lower 95% bound must be >= 0.70
    'recall_pos_min': 0.80,       # recall of class "fits" (missing a good tour costs a booking)
    'precision_pos_min': 0.50,    # at most every 2nd recommended tour may be a miss
    'slice_recall_min': 0.75,     # recall in every experience slice
    'ece_max': 0.05,              # calibration, the score is shown to the user as "match %"
    'delta_auc_practical': 0.03,  # minimal practically significant gain over the current model
    'latency_p95_ms': 300,        # NFR-01, scoring 60 (tour, departure) rows
}


def fingerprint(df: pd.DataFrame) -> str:
    """Stable hash of the test set (row ids + labels) so any change of test-v1 is detected."""
    h = hashlib.sha256(pd.util.hash_pandas_object(df[['target']], index=True).values.tobytes())
    return h.hexdigest()[:16]


# ----------------------------------------------------------------------------- metrics with CIs
def point_metrics(y, proba, thr) -> dict:
    p = (proba >= thr).astype(int)
    out = {
        'precision_1': precision_score(y, p, zero_division=0), 'recall_1': recall_score(y, p, zero_division=0),
        'f1_1': f1_score(y, p, zero_division=0),
        'precision_0': precision_score(1 - y, 1 - p, zero_division=0),
        'recall_0': recall_score(1 - y, 1 - p, zero_division=0),
        'f1_0': f1_score(1 - y, 1 - p, zero_division=0),
        'accuracy': float((p == y).mean()),
        'brier': brier_score_loss(y, np.clip(proba, 0, 1)),
    }
    out['macro_f1'] = (out['f1_0'] + out['f1_1']) / 2
    out['roc_auc'] = roc_auc_score(y, proba) if len(np.unique(proba)) > 1 else 0.5
    return out


def bootstrap(y, proba, thr, b: int, seed=SEED) -> dict:
    """Point estimate and percentile 95% interval for every metric."""
    rng = np.random.default_rng(seed)
    y, proba = np.asarray(y), np.asarray(proba)
    base = point_metrics(y, proba, thr)
    samples = {k: [] for k in base}
    n = len(y)
    for _ in range(b):
        i = rng.integers(0, n, n)
        if y[i].min() == y[i].max():
            continue
        for k, v in point_metrics(y[i], proba[i], thr).items():
            samples[k].append(v)
    return {k: {'value': float(base[k]), 'ci_low': float(np.percentile(samples[k], 2.5)),
                'ci_high': float(np.percentile(samples[k], 97.5))} for k in base}


def paired_delta(y, p_new, thr_new, p_old, thr_old, b: int, seed=SEED) -> dict:
    """Paired bootstrap of (candidate - current) on the same resampled rows."""
    rng = np.random.default_rng(seed + 7)
    y, p_new, p_old = map(np.asarray, (y, p_new, p_old))
    names = ('roc_auc', 'f1_1', 'recall_1', 'precision_1')
    diffs = {k: [] for k in names}
    for _ in range(b):
        i = rng.integers(0, len(y), len(y))
        if y[i].min() == y[i].max():
            continue
        new, old = point_metrics(y[i], p_new[i], thr_new), point_metrics(y[i], p_old[i], thr_old)
        for k in names:
            diffs[k].append(new[k] - old[k])
    new, old = point_metrics(y, p_new, thr_new), point_metrics(y, p_old, thr_old)
    return {k: {'value': float(new[k] - old[k]), 'ci_low': float(np.percentile(diffs[k], 2.5)),
                'ci_high': float(np.percentile(diffs[k], 97.5))} for k in names}


def calibration(y, proba, bins=10) -> dict:
    edges = np.linspace(0, 1, bins + 1)
    idx = np.clip(np.digitize(proba, edges) - 1, 0, bins - 1)
    rows, ece = [], 0.0
    y = np.asarray(y)
    for b in range(bins):
        m = idx == b
        if not m.any():
            continue
        conf, acc = float(proba[m].mean()), float(y[m].mean())
        ece += m.mean() * abs(conf - acc)
        rows.append({'bin': f'{edges[b]:.1f}-{edges[b + 1]:.1f}', 'n': int(m.sum()),
                     'mean_score': round(conf, 3), 'positive_rate': round(acc, 3)})
    return {'ece': float(ece), 'bins': rows}


# ----------------------------------------------------------------------------- behavioural tests
def behavioural(model, num, frame: pd.DataFrame, thr: float) -> dict:
    """MFT / INV / DIR on perturbed copies of test rows (labels are not needed)."""
    def score(df):
        return model.predict_proba(add_features(df)[num + CAT])[:, 1]

    base = frame.copy()
    s0 = score(base)
    res = {}
    # MFT-1: a tour that satisfies every preference must be scored as "fits".
    perfect = base.copy()
    perfect['tour_category'] = perfect['interest']
    perfect['tour_city'] = perfect['departure_city']
    perfect['tour_days'] = perfect['desired_days']
    perfect['tour_overnight'] = np.where(perfect['tour_days'] > 1, 'yes', 'no')
    perfect['overnight_preference'] = 'any'
    perfect['tour_price_uah'] = (perfect['budget_uah'] * 0.6).round()
    perfect['tour_distance_km'] = np.minimum(perfect['max_distance_km'], 10)
    perfect['tour_difficulty'] = perfect['experience']
    perfect['tour_elevation_m'] = 500
    perfect['available_seats'] = perfect['group_size'] + 2
    res['MFT-1 ideal match scored >= threshold'] = {'rate': float((score(perfect) >= thr).mean()),
                                                     'expected_min': 0.95}
    # MFT-2: a tour that violates every preference must be scored as "does not fit".
    bad = base.copy()
    bad['tour_category'] = np.where(bad['interest'] == 'mountains', 'culture', 'mountains')
    bad['tour_city'] = np.where(bad['departure_city'] == 'Kyiv', 'Lviv', 'Kyiv')
    bad['tour_days'] = np.clip(bad['desired_days'] + 3, 1, 14)
    bad['tour_overnight'] = 'yes'
    bad['overnight_preference'] = 'no'
    bad['tour_price_uah'] = bad['budget_uah'] * 1.8
    bad['tour_distance_km'] = bad['max_distance_km'] + 10
    bad['tour_difficulty'] = 5
    bad['tour_elevation_m'] = 1600
    bad['available_seats'] = 0
    res['MFT-2 total mismatch scored < threshold'] = {'rate': float((score(bad) < thr).mean()),
                                                       'expected_min': 0.95}
    # INV-1: row order must not change a row's score.
    perm = base.sample(frac=1.0, random_state=SEED)
    ref = pd.Series(s0, index=base.index).loc[perm.index].to_numpy()
    res['INV-1 score independent of row order'] = {'rate': float(np.isclose(score(perm), ref).mean()),
                                                   'expected_min': 1.0}
    # INV-2: a city written with other case / spaces must give the same score after cleaning.
    dirty = base.drop(columns=[c for c in ('true_prob',) if c in base]).copy()
    dirty['tour_city'] = ' ' + dirty['tour_city'].str.lower() + ' '
    cleaned, _ = validate_and_clean(dirty.reset_index(drop=True))
    same = len(cleaned) == len(base)
    rate = float(np.isclose(score(cleaned), s0).mean()) if same else 0.0
    res['INV-2 city spelling (case, spaces) does not change score'] = {'rate': rate, 'expected_min': 1.0}
    # DIR-1: matching the interest must not lower the score.
    match = base.copy()
    match['tour_category'] = match['interest']
    changed = (base['tour_category'] != base['interest']).to_numpy()
    res['DIR-1 interest match raises score'] = {
        'rate': float((score(match)[changed] >= s0[changed]).mean()), 'expected_min': 0.95}
    # DIR-2: raising the price above the budget must not raise the score.
    over = base.copy()
    over['tour_price_uah'] = over['budget_uah'] * 1.5
    within = (base['tour_price_uah'] <= base['budget_uah']).to_numpy()
    res['DIR-2 price above budget lowers score'] = {
        'rate': float((score(over)[within] <= s0[within]).mean()), 'expected_min': 0.95}
    # DIR-3: fewer free seats than the group must not raise the score.
    full = base.copy()
    full['available_seats'] = 0
    has = (base['available_seats'] >= base['group_size']).to_numpy()
    res['DIR-3 no free seats lowers score'] = {
        'rate': float((score(full)[has] <= s0[has]).mean()), 'expected_min': 0.95}
    for v in res.values():
        v['passed'] = bool(v['rate'] >= v['expected_min'])
    return res


# ----------------------------------------------------------------------------- main evaluation
def fit(num, model, train):
    pipe = Pipeline([('preprocess', preprocessor(num)), ('model', model)])
    pipe.fit(train[num + CAT], train.target)
    return pipe


def log_access(fp: str, purpose: str) -> None:
    REPORTS.mkdir(exist_ok=True)
    path = REPORTS / 'test_access_log.csv'
    new = not path.exists()
    with path.open('a', newline='', encoding='utf-8') as f:
        w = csv.writer(f)
        if new:
            w.writerow(['timestamp_utc', 'test_set', 'fingerprint', 'model_version', 'purpose'])
        w.writerow([datetime.now(timezone.utc).isoformat(timespec='seconds'), 'test-v1', fp, MODEL_VERSION, purpose])


def evaluate(b: int = 1000, log: bool = True) -> dict:
    clean, cleaning = load_dataset()
    df = add_features(clean)
    train, val, test = split(df, SEED)
    dev = pd.concat([train, val])
    fp = fingerprint(test)

    lr = dict(max_iter=1000, class_weight='balanced', random_state=SEED)
    # Thresholds are chosen on validation with models fitted on train; the final models are refitted on
    # train+val with the validation threshold (same procedure as pipeline_v2.train_and_evaluate).
    specs = {
        CURRENT: (NUM_V1, LogisticRegression(**lr)),
        'strong: HistGradientBoosting (match features)': (NUM_V2, HistGradientBoostingClassifier(
            max_depth=4, learning_rate=0.05, max_iter=200, random_state=SEED)),
        CANDIDATE: (NUM_V2, LogisticRegression(**lr)),
    }
    scores, thr, models = {}, {}, {}
    for name, (num, model) in specs.items():
        val_model = fit(num, model, train)
        thr[name] = best_threshold(val.target, val_model.predict_proba(val[num + CAT])[:, 1])
        models[name] = (fit(num, model, dev), num)

    if log:
        log_access(fp, 'final evaluation of candidate v0.2 (single use)')
    y = test.target.to_numpy()
    for name, (m, num) in models.items():
        scores[name] = m.predict_proba(test[num + CAT])[:, 1]
    # Non-ML steps of the ladder (thresholds also chosen on validation where there is a score).
    scores['trivial: always "fits"'] = np.ones(len(test))
    thr['trivial: always "fits"'] = 0.5
    scores['rule: hard filter only'] = hard_filter(test).astype(float).to_numpy()
    thr['rule: hard filter only'] = 0.5
    heur = 'rule: weighted match count (heuristic)'
    scores[heur] = heuristic_score(test).to_numpy()
    thr[heur] = best_threshold(val.target, heuristic_score(val).to_numpy())

    order = ['trivial: always "fits"', 'rule: hard filter only', heur, CURRENT,
             'strong: HistGradientBoosting (match features)', CANDIDATE]
    ladder = {k: {'threshold': round(float(thr[k]), 3), **bootstrap(y, scores[k], thr[k], b)} for k in order}

    pc, tc = scores[CANDIDATE], thr[CANDIDATE]
    pred = (pc >= tc).astype(int)
    delta = paired_delta(y, pc, tc, scores[CURRENT], thr[CURRENT], b)

    slices = {}
    t = test.assign(pred=pred, score=pc)
    t['difficulty_band'] = pd.cut(t.tour_difficulty, [0, 2, 3, 5], labels=['1-2', '3', '4-5']).astype(str)
    t['budget_band'] = pd.cut(t.budget_uah, [0, 3000, 6000, 1e9], labels=['<3000', '3000-6000', '>6000']).astype(str)
    for col in ('experience', 'interest', 'departure_city', 'difficulty_band', 'budget_band'):
        for val_, g in t.groupby(col):
            m = bootstrap(g.target.to_numpy(), g.score.to_numpy(), tc, max(200, b // 5))
            key = f'{col}={int(val_) if col == "experience" else val_}'
            slices[key] = {'rows': int(len(g)), 'positive_rate': float(g.target.mean()),
                           'recall_1': m['recall_1'], 'precision_1': m['precision_1'], 'f1_1': m['f1_1']}

    err = t[t.pred != t.target].copy()
    err['confidence'] = np.where(err.pred == 1, err.score, 1 - err.score)
    cols = ['target', 'pred', 'score', 'confidence', 'experience', 'interest', 'tour_category', 'departure_city',
            'tour_city', 'budget_uah', 'tour_price_uah', 'desired_days', 'tour_days', 'max_distance_km',
            'tour_distance_km', 'tour_difficulty', 'group_size', 'available_seats', 'overnight_preference',
            'tour_overnight', 'true_prob']
    top = err.sort_values('confidence', ascending=False)[cols].head(20)
    REPORTS.mkdir(exist_ok=True)
    top.round(3).to_csv(REPORTS / 'top_errors_v0.2.csv', index_label='row_id', encoding='utf-8')

    cand_model, cand_num = models[CANDIDATE]
    probe = test.head(60)
    times = []
    for _ in range(50):
        t0 = time.perf_counter()
        cand_model.predict_proba(add_features(probe)[cand_num + CAT])
        times.append((time.perf_counter() - t0) * 1000)

    report = {
        'model_version': MODEL_VERSION, 'current_version': CURRENT_VERSION, 'data_version': DATA_VERSION,
        'test_set': 'test-v1', 'test_fingerprint': fp, 'seed': SEED, 'bootstrap_resamples': b,
        'rows': {'train': len(train), 'validation': len(val), 'test': len(test)},
        'test_positive_rate': float(y.mean()), 'cleaning': cleaning, 'gates': GATES,
        'ladder': ladder, 'delta_candidate_minus_current': delta,
        'confusion_matrix': confusion_matrix(y, pred).tolist(),
        'calibration': {CANDIDATE: calibration(y, pc), CURRENT: calibration(y, scores[CURRENT])},
        'oracle_ceiling_auc': float(roc_auc_score(y, test.true_prob)),
        'slices': slices, 'behavioural': behavioural(cand_model, cand_num, test.head(600), tc),
        'latency_ms_60_rows': {'p50': float(np.percentile(times, 50)), 'p95': float(np.percentile(times, 95))},
    }
    report['gate_results'] = gate_results(report)
    return report


def gate_results(r: dict) -> dict:
    c = r['ladder'][CANDIDATE]
    g = r['gates']
    exp = {k: v for k, v in r['slices'].items() if k.startswith('experience=')}
    return {
        'ROC-AUC lower 95% bound >= 0.70': c['roc_auc']['ci_low'] >= g['auc_min'],
        'recall(fits) >= 0.80': c['recall_1']['value'] >= g['recall_pos_min'],
        'precision(fits) >= 0.50': c['precision_1']['value'] >= g['precision_pos_min'],
        'recall(fits) >= 0.75 in every experience slice': all(v['recall_1']['value'] >= g['slice_recall_min']
                                                               for v in exp.values()),
        'ECE <= 0.05': r['calibration'][CANDIDATE]['ece'] <= g['ece_max'],
        'delta ROC-AUC vs v0.1: lower 95% bound > 0': r['delta_candidate_minus_current']['roc_auc']['ci_low'] > 0,
        'all behavioural tests pass': all(v['passed'] for v in r['behavioural'].values()),
        'latency p95 (60 rows) <= 300 ms': r['latency_ms_60_rows']['p95'] <= g['latency_p95_ms'],
    }


def to_markdown(r: dict) -> str:
    def ci(m):
        return f"{m['value']:.3f} [{m['ci_low']:.3f}; {m['ci_high']:.3f}]"
    lines = [f"# Validation report: candidate v{r['model_version']} on {r['test_set']}", '',
             f"Data {r['data_version']}, test fingerprint `{r['test_fingerprint']}`, seed {r['seed']}, "
             f"bootstrap {r['bootstrap_resamples']} resamples. Rows: {r['rows']}.", '',
             '## Baseline ladder (test-v1, 95% CI)', '',
             '| Step | Thr | ROC-AUC | Precision(1) | Recall(1) | F1(1) | F1(0) | Macro-F1 | Brier |',
             '|---|---|---|---|---|---|---|---|---|']
    for k, m in r['ladder'].items():
        lines.append(f"| {k} | {m['threshold']} | {ci(m['roc_auc'])} | {ci(m['precision_1'])} | {ci(m['recall_1'])} | "
                     f"{ci(m['f1_1'])} | {ci(m['f1_0'])} | {ci(m['macro_f1'])} | {m['brier']['value']:.3f} |")
    lines += ['', f"Oracle ceiling ROC-AUC (generator probability): {r['oracle_ceiling_auc']:.3f}", '',
              '## Candidate minus current (paired bootstrap)', '']
    for k, m in r['delta_candidate_minus_current'].items():
        lines.append(f"- {k}: {ci(m)}")
    lines += ['', '## Slices (candidate)', '', '| Slice | Rows | Pos. rate | Recall(1) | Precision(1) | F1(1) |',
              '|---|---|---|---|---|---|']
    for k, m in r['slices'].items():
        lines.append(f"| {k} | {m['rows']} | {m['positive_rate']:.3f} | {ci(m['recall_1'])} | "
                     f"{ci(m['precision_1'])} | {ci(m['f1_1'])} |")
    lines += ['', f"## Calibration: ECE candidate {r['calibration'][CANDIDATE]['ece']:.3f}, "
                  f"current {r['calibration'][CURRENT]['ece']:.3f}", '',
              '| Bin | n | Mean score | Positive rate |', '|---|---|---|---|']
    for b in r['calibration'][CANDIDATE]['bins']:
        lines.append(f"| {b['bin']} | {b['n']} | {b['mean_score']} | {b['positive_rate']} |")
    lines += ['', f"Confusion matrix [[TN, FP], [FN, TP]]: {r['confusion_matrix']}", '', '## Behavioural tests', '']
    for k, v in r['behavioural'].items():
        lines.append(f"- {k}: {v['rate']:.3f} (min {v['expected_min']}) -> {'PASS' if v['passed'] else 'FAIL'}")
    lines += ['', f"Latency (60 rows): {r['latency_ms_60_rows']}", '', '## Gates', '']
    for k, v in r['gate_results'].items():
        lines.append(f"- {'PASS' if v else 'FAIL'}: {k}")
    return '\n'.join(lines) + '\n'


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--bootstrap', type=int, default=1000)
    ap.add_argument('--no-log', action='store_true', help='do not append to test_access_log.csv (tests only)')
    a = ap.parse_args()
    r = evaluate(a.bootstrap, log=not a.no_log)
    REPORTS.mkdir(exist_ok=True)
    (REPORTS / 'validation_v0.2.json').write_text(json.dumps(r, indent=2, ensure_ascii=False, default=float),
                                                  encoding='utf-8')
    (REPORTS / 'validation_v0.2.md').write_text(to_markdown(r), encoding='utf-8')
    print(to_markdown(r))


if __name__ == '__main__':
    main()
