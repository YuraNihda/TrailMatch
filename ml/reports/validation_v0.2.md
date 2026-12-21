# Validation report: candidate v0.2.0 on test-v1

Data synth-v1, test fingerprint `05f243916c016573`, seed 42, bootstrap 1000 resamples. Rows: {'train': 3840, 'validation': 960, 'test': 1200}.

## Baseline ladder (test-v1, 95% CI)

| Step | Thr | ROC-AUC | Precision(1) | Recall(1) | F1(1) | F1(0) | Macro-F1 | Brier |
|---|---|---|---|---|---|---|---|---|
| trivial: always "fits" | 0.5 | 0.500 [0.500; 0.500] | 0.426 [0.399; 0.453] | 1.000 [1.000; 1.000] | 0.597 [0.571; 0.624] | 0.000 [0.000; 0.000] | 0.299 [0.285; 0.312] | 0.574 |
| rule: hard filter only | 0.5 | 0.556 [0.536; 0.578] | 0.618 [0.543; 0.690] | 0.205 [0.173; 0.244] | 0.308 [0.264; 0.356] | 0.726 [0.703; 0.749] | 0.517 [0.488; 0.548] | 0.393 |
| rule: weighted match count (heuristic) | 0.37 | 0.738 [0.709; 0.766] | 0.550 [0.515; 0.582] | 0.822 [0.788; 0.855] | 0.659 [0.629; 0.686] | 0.613 [0.579; 0.647] | 0.636 [0.607; 0.661] | 0.206 |
| v0.1 current (LogReg, ratio features) | 0.43 | 0.615 [0.582; 0.645] | 0.483 [0.448; 0.516] | 0.759 [0.720; 0.794] | 0.590 [0.558; 0.620] | 0.503 [0.464; 0.540] | 0.547 [0.518; 0.575] | 0.240 |
| strong: HistGradientBoosting (match features) | 0.25 | 0.733 [0.703; 0.763] | 0.508 [0.476; 0.539] | 0.888 [0.857; 0.915] | 0.646 [0.618; 0.674] | 0.501 [0.464; 0.539] | 0.573 [0.546; 0.601] | 0.205 |
| v0.2 candidate (LogReg, match features) | 0.32 | 0.740 [0.712; 0.767] | 0.519 [0.486; 0.551] | 0.865 [0.833; 0.895] | 0.649 [0.619; 0.676] | 0.539 [0.500; 0.574] | 0.594 [0.564; 0.620] | 0.206 |

Oracle ceiling ROC-AUC (generator probability): 0.754

## Candidate minus current (paired bootstrap)

- roc_auc: 0.126 [0.097; 0.157]
- f1_1: 0.059 [0.036; 0.083]
- recall_1: 0.106 [0.066; 0.145]
- precision_1: 0.037 [0.018; 0.056]

## Slices (candidate)

| Slice | Rows | Pos. rate | Recall(1) | Precision(1) | F1(1) |
|---|---|---|---|---|---|
| experience=1 | 384 | 0.396 | 0.803 [0.738; 0.869] | 0.469 [0.406; 0.526] | 0.592 [0.533; 0.643] |
| experience=2 | 426 | 0.423 | 0.872 [0.826; 0.919] | 0.523 [0.473; 0.583] | 0.654 [0.608; 0.699] |
| experience=3 | 390 | 0.459 | 0.911 [0.868; 0.948] | 0.560 [0.502; 0.622] | 0.694 [0.643; 0.743] |
| interest=culture | 222 | 0.414 | 0.826 [0.742; 0.900] | 0.514 [0.436; 0.590] | 0.633 [0.562; 0.698] |
| interest=forests | 236 | 0.419 | 0.879 [0.802; 0.927] | 0.527 [0.440; 0.600] | 0.659 [0.571; 0.722] |
| interest=lakes | 225 | 0.440 | 0.909 [0.851; 0.960] | 0.545 [0.461; 0.605] | 0.682 [0.606; 0.728] |
| interest=mountains | 239 | 0.427 | 0.873 [0.783; 0.939] | 0.530 [0.450; 0.598] | 0.659 [0.579; 0.719] |
| interest=waterfalls | 278 | 0.428 | 0.840 [0.773; 0.900] | 0.488 [0.423; 0.549] | 0.617 [0.562; 0.673] |
| departure_city=Chernivtsi | 291 | 0.430 | 0.840 [0.772; 0.896] | 0.544 [0.478; 0.604] | 0.660 [0.597; 0.705] |
| departure_city=Ivano-Frankivsk | 300 | 0.443 | 0.895 [0.845; 0.945] | 0.527 [0.447; 0.590] | 0.663 [0.592; 0.717] |
| departure_city=Kyiv | 337 | 0.427 | 0.819 [0.760; 0.873] | 0.515 [0.454; 0.578] | 0.633 [0.574; 0.688] |
| departure_city=Lviv | 272 | 0.401 | 0.917 [0.867; 0.966] | 0.493 [0.428; 0.559] | 0.641 [0.578; 0.698] |
| difficulty_band=1-2 | 484 | 0.502 | 0.930 [0.894; 0.959] | 0.574 [0.511; 0.620] | 0.710 [0.659; 0.743] |
| difficulty_band=3 | 229 | 0.428 | 0.898 [0.828; 0.950] | 0.515 [0.436; 0.581] | 0.654 [0.577; 0.711] |
| difficulty_band=4-5 | 487 | 0.349 | 0.753 [0.686; 0.805] | 0.448 [0.393; 0.500] | 0.561 [0.513; 0.604] |
| budget_band=3000-6000 | 508 | 0.425 | 0.852 [0.807; 0.896] | 0.518 [0.473; 0.569] | 0.644 [0.608; 0.684] |
| budget_band=<3000 | 328 | 0.405 | 0.850 [0.776; 0.912] | 0.516 [0.449; 0.581] | 0.642 [0.577; 0.696] |
| budget_band=>6000 | 364 | 0.445 | 0.895 [0.851; 0.940] | 0.523 [0.468; 0.572] | 0.661 [0.610; 0.701] |

## Calibration: ECE candidate 0.062, current 0.070

| Bin | n | Mean score | Positive rate |
|---|---|---|---|
| 0.0-0.1 | 23 | 0.077 | 0.13 |
| 0.1-0.2 | 113 | 0.156 | 0.15 |
| 0.2-0.3 | 176 | 0.251 | 0.222 |
| 0.3-0.4 | 166 | 0.349 | 0.277 |
| 0.4-0.5 | 179 | 0.447 | 0.408 |
| 0.5-0.6 | 167 | 0.547 | 0.479 |
| 0.6-0.7 | 112 | 0.651 | 0.518 |
| 0.7-0.8 | 123 | 0.747 | 0.675 |
| 0.8-0.9 | 99 | 0.853 | 0.727 |
| 0.9-1.0 | 42 | 0.932 | 0.952 |

Confusion matrix [[TN, FP], [FN, TP]]: [[280, 409], [69, 442]]

## Behavioural tests

- MFT-1 ideal match scored >= threshold: 1.000 (min 0.95) -> PASS
- MFT-2 total mismatch scored < threshold: 1.000 (min 0.95) -> PASS
- INV-1 score independent of row order: 1.000 (min 1.0) -> PASS
- INV-2 city spelling (case, spaces) does not change score: 1.000 (min 1.0) -> PASS
- DIR-1 interest match raises score: 1.000 (min 0.95) -> PASS
- DIR-2 price above budget lowers score: 1.000 (min 0.95) -> PASS
- DIR-3 no free seats lowers score: 1.000 (min 0.95) -> PASS

Latency (60 rows): {'p50': 7.887100000061764, 'p95': 8.464205000245784}

## Gates

- PASS: ROC-AUC lower 95% bound >= 0.70
- PASS: recall(fits) >= 0.80
- PASS: precision(fits) >= 0.50
- PASS: recall(fits) >= 0.75 in every experience slice
- FAIL: ECE <= 0.05
- PASS: delta ROC-AUC vs v0.1: lower 95% bound > 0
- PASS: all behavioural tests pass
- PASS: latency p95 (60 rows) <= 300 ms
