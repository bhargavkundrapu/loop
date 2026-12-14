"""Shared distance-invariant & position-invariant landmark preprocessing (training + inference)."""

from __future__ import annotations

import numpy as np

# Selected 9 upper-body BlazePose indices: nose(0), shoulders(11,12), elbows(13,14), wrists(15,16), hips(23,24)
_UPPER_POSE_INDICES = (0, 11, 12, 13, 14, 15, 16, 23, 24)
FEATURE_DIM = 216  # 108 base + 108 velocity
TARGET_SEQ_LEN = 36


def _interpolate_nans(arr: np.ndarray) -> np.ndarray:
    out = arr.copy()
    t_len = out.shape[0]
    t_idx = np.arange(t_len)
    for col in range(out.shape[1]):
        vals = out[:, col]
        valid = ~np.isnan(vals)
        if not np.any(valid):
            out[:, col] = 0.0
        elif not np.all(valid):
            out[:, col] = np.interp(t_idx, t_idx[valid], vals[valid])
    return out


def _resample_sequence(arr: np.ndarray, target_len: int) -> np.ndarray:
    t_len = arr.shape[0]
    if t_len == target_len:
        return arr
    if t_len == 0:
        return np.zeros((target_len, arr.shape[1]), dtype=np.float32)
    if t_len == 1:
        return np.repeat(arr, target_len, axis=0)
    src_t = np.linspace(0.0, 1.0, t_len)
    dst_t = np.linspace(0.0, 1.0, target_len)
    out = np.empty((target_len, arr.shape[1]), dtype=np.float32)
    for col in range(arr.shape[1]):
        out[:, col] = np.interp(dst_t, src_t, arr[:, col])
    return out


def normalize_raw_134_to_216(
    sequence: np.ndarray,
    target_len: int = TARGET_SEQ_LEN,
) -> np.ndarray:
    """
    Convert (T, 134) normalized MediaPipe [0, 1] keypoints (with NaNs for missing parts)
    into (target_len, 216) distance-invariant & position-invariant features.
    """
    raw = np.asarray(sequence, dtype=np.float32)
    if raw.ndim != 2 or raw.shape[1] != 134:
        raise ValueError(f"Expected (T, 134) array, got {raw.shape}")
    if raw.shape[0] == 0:
        return np.zeros((target_len, FEATURE_DIM), dtype=np.float32)

    # Hand validity masks BEFORE interpolation (1.0 if at least 1 landmark present in frame)
    h1_valid = (~np.isnan(raw[:, 50:92]).all(axis=1)).astype(np.float32)
    h2_valid = (~np.isnan(raw[:, 92:134]).all(axis=1)).astype(np.float32)

    clean = _interpolate_nans(raw)
    t_len = clean.shape[0]

    pose = clean[:, :50].reshape(t_len, 25, 2)
    h1 = clean[:, 50:92].reshape(t_len, 21, 2)
    h2 = clean[:, 92:134].reshape(t_len, 21, 2)

    # Body frame: origin = shoulder midpoint (11 & 12), scale = shoulder width
    ls = pose[:, 11, :]
    rs = pose[:, 12, :]
    shoulder_mid = 0.5 * (ls + rs)
    shoulder_width = np.linalg.norm(ls - rs, axis=-1, keepdims=True)
    # Fallback to 0.25 if shoulders are missing/zero
    shoulder_width = np.where(shoulder_width < 0.05, 0.25, shoulder_width)

    pose_sel = (pose[:, _UPPER_POSE_INDICES, :] - shoulder_mid[:, None, :]) / shoulder_width[:, None, :]
    pose_flat = pose_sel.reshape(t_len, 18)

    # Wrist positions in body frame (pose 15, 16)
    wrists_body = ((pose[:, [15, 16], :] - shoulder_mid[:, None, :]) / shoulder_width[:, None, :]).reshape(t_len, 4)

    # Hand-local shapes: origin = hand wrist (0), scale = wrist -> middle MCP (9)
    def _hand_local(hand: np.ndarray, valid: np.ndarray) -> np.ndarray:
        wrist = hand[:, 0:1, :]
        palm = np.linalg.norm(hand[:, 9, :] - hand[:, 0, :], axis=-1, keepdims=True)
        palm = np.where(palm < 0.015, 0.08, palm)
        local = ((hand - wrist) / palm[:, None, :]).reshape(t_len, 42)
        return local * valid[:, None]

    h1_local = _hand_local(h1, h1_valid)
    h2_local = _hand_local(h2, h2_valid)
    valid_pair = np.stack([h1_valid, h2_valid], axis=-1)

    base = np.concatenate([pose_flat, h1_local, h2_local, wrists_body, valid_pair], axis=-1)  # (T, 108)
    base_resampled = _resample_sequence(base, target_len)

    vel = np.zeros_like(base_resampled)
    vel[1:] = base_resampled[1:] - base_resampled[:-1]

    return np.concatenate([base_resampled, vel], axis=-1).astype(np.float32)
