# Model Card: TrailMatch compatibility classifier (v2)

## Purpose
Estimate whether a tour fits a tourist profile, as a score used to rank tours after hard filters (budget, seats, difficulty, overnight).

## Data
Synthetic user-tour pairs, 6000 rows, positive rate 0.426. No real users or bookings.

## Model
v2_logreg_match_features, chosen by validation ROC-AUC. Decision threshold 0.32, chosen on validation data for best F1.

## Test metrics (held-out 20%)
F1 0.649, ROC-AUC 0.740, precision 0.519, recall 0.865, Brier 0.206.
Heuristic benchmark: F1 0.659, ROC-AUC 0.738.
Oracle ceiling (true generator probability): F1 0.663, ROC-AUC 0.754.

## Limits
- Labels are synthetic and derived from the same rules as the match features, so absolute numbers are optimistic.
- Not validated on real bookings. Re-train and re-evaluate on organizer and quiz data before any user-facing launch.
- Slice F1 by experience level is reported in metrics.json.

## Responsible use
Hard filters run before the model. The service must show a reason for each recommendation and fall back to popular tours when the model is unavailable.