"""Experiment journal (Sprint 5, task 6): every attempt, including failed ones, on train/validation only.

    python -m src.experiments            # re-runs all experiments and rewrites reports/experiments.csv

The test set is never touched here. "val_roc_auc_std" is the bootstrap standard deviation on validation
(300 resamples), so two runs can be compared with their spread, not just a point value.
"""
from __future__ import annotations

import csv
import time
from datetime import date
from pathlib import Path

import numpy as np
from sklearn.calibration import CalibratedClassifierCV
from sklearn.ensemble import HistGradientBoostingClassifier, RandomForestClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import f1_score, roc_auc_score
from sklearn.pipeline import Pipeline

from src.evaluate import calibration
from src.pipeline_v2 import (CAT, DATA_VERSION, NUM_V1, NUM_V2, SEED, add_features, best_threshold, heuristic_score,
                             load_dataset, preprocessor, split)

OUT = Path(__file__).resolve().parents[1] / 'reports' / 'experiments.csv'
LR = dict(max_iter=1000, class_weight='balanced', random_state=SEED)

# id: (model label, feature set, estimator factory, params text, conclusion written after the run)
EXPERIMENTS = {
    'E01': ('LogReg ratio features (v0.1 config)', NUM_V1, lambda: LogisticRegression(**LR),
            'C=1.0, class_weight=balanced',
            'Baseline of the current production model. Linear model cannot learn interest==category from one-hot.'),
    'E02': ('RandomForest ratio features', NUM_V1,
            lambda: RandomForestClassifier(n_estimators=100, min_samples_leaf=5, class_weight='balanced',
                                           random_state=SEED, n_jobs=-1),
            'n_estimators=100, min_samples_leaf=5',
            'FAILED: no gain over E01 and slower; non-linearity alone does not recover the match signal. Dropped.'),
    'E03': ('LogReg + 9 match features (v0.2 candidate)', NUM_V2, lambda: LogisticRegression(**LR),
            'C=1.0, class_weight=balanced',
            'Clear gain over E01 (+0.09 ROC-AUC on validation, far beyond the ±0.02 spread). Chosen as candidate v0.2.'),
    'E04': ('HistGradientBoosting + match features', NUM_V2,
            lambda: HistGradientBoostingClassifier(max_depth=4, learning_rate=0.05, max_iter=200,
                                                   random_state=SEED),
            'max_depth=4, lr=0.05, max_iter=200',
            'FAILED: not better than E03 within the spread; harder to explain. Kept only as "strong" ladder step.'),
    'E05': ('LogReg + match features, C=0.1', NUM_V2,
            lambda: LogisticRegression(**{**LR, 'C': 0.1}), 'C=0.1, class_weight=balanced',
            'FAILED: stronger regularisation changes nothing beyond noise. Keep C=1.0.'),
    'E06': ('LogReg + match features, no class_weight', NUM_V2,
            lambda: LogisticRegression(max_iter=1000, random_state=SEED), 'C=1.0, class_weight=None',
            'Same ranking quality; better calibrated (class_weight=balanced shifts scores up). '
            'Input for BUG on ECE: candidate for v0.2.1.'),
    'E07': ('LogReg + match features + sigmoid calibration (cv=5)', NUM_V2,
            lambda: CalibratedClassifierCV(LogisticRegression(**LR), method='sigmoid', cv=5),
            'Platt scaling on 5 folds of train',
            'Fix candidate for the ECE defect: ranking unchanged, ECE on validation down. '
            'Needs a fresh test set (test-v2) before release, test-v1 is already used for v0.2.'),
}


def run() -> list[dict]:
    df = add_features(load_dataset()[0])
    train, val, _ = split(df, SEED)  # the test part is deliberately discarded
    rows = []
    rng = np.random.default_rng(SEED)
    idx = [rng.integers(0, len(val), len(val)) for _ in range(300)]
    yv = val.target.to_numpy()

    def spread(p):
        return float(np.std([roc_auc_score(yv[i], p[i]) for i in idx]))

    # E00: the transparent rule, so the journal shows what ML has to beat.
    hv = heuristic_score(val).to_numpy()
    rows.append({'id': 'E00', 'model': 'Heuristic: weighted match count (no ML)', 'params': 'expert weights',
                 'features': '9 match flags', 'val_roc_auc': roc_auc_score(yv, hv), 'val_roc_auc_std': spread(hv),
                 'val_f1': f1_score(yv, hv >= best_threshold(yv, hv)), 'val_ece': None, 'train_time_s': 0.0,
                 'status': 'baseline',
                 'conclusion': 'Rule without ML is almost as good as the best model on synthetic labels: '
                               'the labels are generated from the same matches.'})
    for eid, (label, num, factory, params, conclusion) in EXPERIMENTS.items():
        t0 = time.perf_counter()
        pipe = Pipeline([('preprocess', preprocessor(num)), ('model', factory())])
        pipe.fit(train[num + CAT], train.target)
        secs = time.perf_counter() - t0
        p = pipe.predict_proba(val[num + CAT])[:, 1]
        rows.append({'id': eid, 'model': label, 'params': params,
                     'features': f'{len(num)} numeric + {len(CAT)} categorical',
                     'val_roc_auc': roc_auc_score(yv, p), 'val_roc_auc_std': spread(p),
                     'val_f1': f1_score(yv, p >= best_threshold(yv, p)),
                     'val_ece': calibration(yv, p)['ece'], 'train_time_s': secs,
                     'status': 'failed' if conclusion.startswith('FAILED') else 'kept', 'conclusion': conclusion})
    return rows


def main():
    rows = run()
    OUT.parent.mkdir(exist_ok=True)
    fields = ['id', 'date', 'data_version', 'model', 'params', 'features', 'seed', 'val_roc_auc',
              'val_roc_auc_std', 'val_f1', 'val_ece', 'train_time_s', 'status', 'conclusion']
    with OUT.open('w', newline='', encoding='utf-8') as f:
        w = csv.DictWriter(f, fieldnames=fields)
        w.writeheader()
        for r in rows:
            w.writerow({**r, 'date': date.today().isoformat(), 'data_version': DATA_VERSION, 'seed': SEED,
                        **{k: (round(r[k], 4) if isinstance(r[k], float) else r[k])
                           for k in ('val_roc_auc', 'val_roc_auc_std', 'val_f1', 'val_ece', 'train_time_s')}})
    for r in rows:
        ece = '-' if r['val_ece'] is None else f"{r['val_ece']:.3f}"
        print(f"{r['id']} {r['model'][:45]:45s} AUC {r['val_roc_auc']:.3f}±{r['val_roc_auc_std']:.3f} "
              f"F1 {r['val_f1']:.3f} ECE {ece} {r['train_time_s']:.2f}s {r['status']}")


if __name__ == '__main__':
    main()
