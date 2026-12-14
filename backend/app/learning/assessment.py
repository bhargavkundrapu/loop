"""Dynamic Time Warping (DTW) and real motion assessment for ISL practice."""

from __future__ import annotations

import numpy as np


def _dtw_distance(seq_a: np.ndarray, seq_b: np.ndarray) -> float:
    """Compute normalized DTW distance between two (T, D) sequences."""
    n, m = len(seq_a), len(seq_b)
    if n == 0 or m == 0:
        return float("inf")
    dp = np.full((n + 1, m + 1), np.inf, dtype=np.float32)
    dp[0, 0] = 0.0
    for i in range(1, n + 1):
        for j in range(1, m + 1):
            cost = float(np.linalg.norm(seq_a[i - 1] - seq_b[j - 1]))
            dp[i, j] = cost + min(dp[i - 1, j], dp[i, j - 1], dp[i - 1, j - 1])
    return float(dp[n, m] / (n + m))


def _normalize_hand_positions(seq: np.ndarray) -> np.ndarray:
    """Center around shoulder midpoint (pose 11 & 12) and scale by shoulder width."""
    arr = np.nan_to_num(seq.astype(np.float32), nan=0.0)
    if arr.shape[1] != 134:
        return arr
    # Pose landmarks are 0..49 (25 * 2). Left shoulder=11 (22,23), Right shoulder=12 (24,25)
    ls = arr[:, 22:24]
    rs = arr[:, 24:26]
    center = (ls + rs) * 0.5
    width = np.linalg.norm(ls - rs, axis=-1, keepdims=True)
    width = np.where(width < 1e-4, 1.0, width)
    # Extract wrist positions (pose 15 -> 30:32, pose 16 -> 32:34) + hand1/hand2 centroids
    left_wrist = (arr[:, 30:32] - center) / width
    right_wrist = (arr[:, 32:34] - center) / width
    return np.concatenate([left_wrist, right_wrist], axis=-1)


def evaluate_practice_motion(
    user_seq: np.ndarray,
    target_gloss: str,
    model_recognized: bool,
    recognized_gloss: str | None,
    model_score: float,
    reference_seq: np.ndarray | None = None,
) -> dict:
    """Evaluate user's practice signing using real recognition + landmark motion features."""
    feedback: list[str] = []

    if len(user_seq) < 6:
        return {
            "dtwDistance": None,
            "feedback": ["Hold or perform the sign a little longer so enough frames are captured."],
            "detailedAssessmentAvailable": False,
        }

    # Check hand visibility in user sequence (indices 50..134 are hand1 + hand2)
    hands_part = user_seq[:, 50:134]
    visible_ratio = float(np.mean(~np.isnan(hands_part).all(axis=1)))
    if visible_ratio < 0.4:
        feedback.append("Keep both hands clearly visible inside the camera frame.")

    if model_recognized and recognized_gloss == target_gloss and model_score >= 0.75:
        feedback.append(f"The sign '{target_gloss}' appears clearly recognized (score {model_score:.2f}).")
    elif model_recognized and recognized_gloss != target_gloss:
        feedback.append(
            f"The model leaned toward '{recognized_gloss}' instead of '{target_gloss}'. "
            "Check hand position and movement trajectory."
        )
    else:
        feedback.append("Sign not confidently recognized yet. Perform the full motion steadily.")

    dtw_dist: float | None = None
    detailed = False
    if reference_seq is not None and len(reference_seq) >= 6:
        norm_user = _normalize_hand_positions(user_seq)
        norm_ref = _normalize_hand_positions(reference_seq)
        dtw_dist = round(_dtw_distance(norm_user, norm_ref), 4)
        detailed = True
        # Compare vertical height difference of wrists
        mean_user_y = float(np.mean(norm_user[:, [1, 3]]))
        mean_ref_y = float(np.mean(norm_ref[:, [1, 3]]))
        if mean_user_y - mean_ref_y > 0.25:
            feedback.append("Move your hands slightly higher relative to your shoulders.")
        elif mean_ref_y - mean_user_y > 0.25:
            feedback.append("Lower your hands slightly closer to chest/shoulder level.")
    else:
        feedback.append(
            "Detailed trajectory DTW comparison is unavailable because no reference landmark clip is attached for this sign."
        )

    return {
        "dtwDistance": dtw_dist,
        "feedback": feedback,
        "detailedAssessmentAvailable": detailed,
    }
