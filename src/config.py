SHOTS = 1000

NOISE_PROBABILITY = 0.02

# Verification accuracy threshold (1 - THRESHOLD)
VERIFICATION_ACCURACY_THRESHOLD = 0.95


STATES = ["Z", "X", "Y"]

BASES = ["Z", "X", "Y"]

# Calibrated limits for the aggregate cross-basis score (multi_state_detector).
NOISE_THRESHOLDS = {
    0.00: 0.0133,
    0.01: 0.0187,
    0.02: 0.0186,
    0.05: 0.0255,
    0.10: 0.0331
}

# Maximum legitimate single-state error rate per depolarizing noise level.
# A depolarizing parameter p flips a same-basis measurement with probability
# p / 2, so each threshold is p/2 plus 4 standard deviations at 1000 shots.
# The noiseless entry leaves a small non-zero margin.
SINGLE_STATE_THRESHOLDS = {
    0.00: 0.0050,
    0.01: 0.0139,
    0.02: 0.0226,
    0.05: 0.0447,
    0.10: 0.0776
}

# Threshold for the configured noise level.
# Keep this derived from the calibration table so the detector and
# dataset generation use the same noise-aware threshold.
THRESHOLD = SINGLE_STATE_THRESHOLDS[NOISE_PROBABILITY]