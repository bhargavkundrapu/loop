"""Retarget real MediaPipe Holistic 3D landmarks from INCLUDE into VRM 0.x bone keyframes."""

from __future__ import annotations

import glob
import json
import math
import os
from pathlib import Path
from typing import Any

import numpy as np
import pyarrow.parquet as pq


def _normalize_gloss(name: str) -> str:
    return "".join(ch for ch in name if ch.isalpha()).lower()


def _quat_from_two_vectors(u: np.ndarray, v: np.ndarray) -> np.ndarray:
    """Return quaternion [x, y, z, w] rotating unit vector u to unit vector v."""
    u = u / (np.linalg.norm(u) + 1e-8)
    v = v / (np.linalg.norm(v) + 1e-8)
    dot = float(np.clip(np.dot(u, v), -1.0, 1.0))
    if dot > 0.9999:
        return np.array([0.0, 0.0, 0.0, 1.0], dtype=np.float64)
    if dot < -0.9999:
        ortho = np.array([0.0, 0.0, 1.0]) if abs(u[2]) < 0.9 else np.array([0.0, 1.0, 0.0])
        axis = np.cross(u, ortho)
        axis /= np.linalg.norm(axis) + 1e-8
        return np.array([axis[0], axis[1], axis[2], 0.0], dtype=np.float64)
    axis = np.cross(u, v)
    w = 1.0 + dot
    q = np.array([axis[0], axis[1], axis[2], w], dtype=np.float64)
    return q / (np.linalg.norm(q) + 1e-8)


def _quat_conj(q: np.ndarray) -> np.ndarray:
    return np.array([-q[0], -q[1], -q[2], q[3]], dtype=np.float64)


def _quat_mul(a: np.ndarray, b: np.ndarray) -> np.ndarray:
    ax, ay, az, aw = a
    bx, by, bz, bw = b
    return np.array([
        aw * bx + ax * bw + ay * bz - az * by,
        aw * by - ax * bz + ay * bw + az * bx,
        aw * bz + ax * by - ay * bx + az * bw,
        aw * bw - ax * bx - ay * by - az * bz,
    ], dtype=np.float64)


def _quat_rotate_vec(q: np.ndarray, v: np.ndarray) -> np.ndarray:
    qv = np.array([v[0], v[1], v[2], 0.0], dtype=np.float64)
    res = _quat_mul(_quat_mul(q, qv), _quat_conj(q))
    return res[:3]


def _quat_to_euler_xyz(q: np.ndarray) -> list[float]:
    """Convert quaternion [x, y, z, w] to Three.js intrinsic XYZ Euler [rx, ry, rz]."""
    x, y, z, w = q
    # Rotation matrix
    xx, yy, zz = x * x, y * y, z * z
    xy, xz, yz = x * y, x * z, y * z
    wx, wy, wz = w * x, w * y, w * z

    m11 = 1 - 2 * (yy + zz)
    m12 = 2 * (xy - wz)
    m13 = 2 * (xz + wy)
    m22 = 1 - 2 * (xx + zz)
    m23 = 2 * (yz - wx)
    m32 = 2 * (yz + wx)
    m33 = 1 - 2 * (xx + yy)

    sy = float(np.clip(m13, -1.0, 1.0))
    ry = math.asin(sy)
    if abs(sy) < 0.99999:
        rx = math.atan2(-m23, m33)
        rz = math.atan2(-m12, m11)
    else:
        rx = math.atan2(m32, m22)
        rz = 0.0
    return [round(rx, 4), round(ry, 4), round(rz, 4)]


def _mp_to_vrm0_vec(v_mp: np.ndarray) -> np.ndarray:
    """
    Convert MediaPipe vector (x right, y down, z away) to VRM 0.x local space:
      VRM0 local: +X = character right (viewer left = -x_mp), +Y = up (-y_mp), -Z = front (z_mp).
    """
    return np.array([-v_mp[0], -v_mp[1], v_mp[2]], dtype=np.float64)


def _classify_hand_shape(pts: np.ndarray | None) -> str:
    if pts is None or pts.shape != (21, 3) or np.isnan(pts).any():
        return "open"
    wrist = pts[0]
    palm_scale = float(np.linalg.norm(pts[9] - wrist)) + 1e-6

    def extended(tip_idx: int, pip_idx: int) -> bool:
        return float(np.linalg.norm(pts[tip_idx] - wrist)) > float(np.linalg.norm(pts[pip_idx] - wrist)) * 1.12

    thumb_ext = float(np.linalg.norm(pts[4] - pts[17])) / palm_scale > 0.72
    idx_ext = extended(8, 6)
    mid_ext = extended(12, 10)
    ring_ext = extended(16, 14)
    pinky_ext = extended(20, 18)

    pinch_dist = float(np.linalg.norm(pts[4] - pts[8])) / palm_scale
    if pinch_dist < 0.35 and not mid_ext:
        return "pinch"
    if idx_ext and not mid_ext and not ring_ext and not pinky_ext:
        return "point"
    if thumb_ext and pinky_ext and not idx_ext and not mid_ext and not ring_ext:
        return "phone"
    if thumb_ext and not idx_ext and not mid_ext and not ring_ext and not pinky_ext:
        return "thumbsUp"
    if not idx_ext and not mid_ext and not ring_ext and not pinky_ext:
        return "fist"
    return "open"


def _retarget_parquet(parquet_path: str, gloss: str) -> dict[str, Any] | None:
    df = pq.read_table(parquet_path).to_pandas()
    frames = sorted(df["frame"].unique())
    if len(frames) < 4:
        return None

    # Sample up to 9 keyframes across the sign
    n_kf = min(9, len(frames))
    sample_indices = np.linspace(0, len(frames) - 1, n_kf, dtype=int)
    sampled_frames = [frames[i] for i in sample_indices]

    # Rest directions in VRM 0.x T-pose: leftUpperArm -> (-1,0,0), rightUpperArm -> (+1,0,0)
    t_left = np.array([-1.0, 0.0, 0.0], dtype=np.float64)
    t_right = np.array([1.0, 0.0, 0.0], dtype=np.float64)

    keyframes: list[dict[str, Any]] = []
    duration_ms = int(max(1200, min(2400, len(frames) * 40)))

    for k_idx, f_id in enumerate(sampled_frames):
        sub = df[df["frame"] == f_id]
        pose_df = sub[sub["type"] == "pose"].set_index("landmark_index")

        bones: dict[str, list[float]] = {}
        if all(idx in pose_df.index for idx in [11, 12, 13, 14, 15, 16]):
            p11 = pose_df.loc[11, ["x", "y", "z"]].to_numpy(dtype=np.float64)
            p12 = pose_df.loc[12, ["x", "y", "z"]].to_numpy(dtype=np.float64)
            p13 = pose_df.loc[13, ["x", "y", "z"]].to_numpy(dtype=np.float64)
            p14 = pose_df.loc[14, ["x", "y", "z"]].to_numpy(dtype=np.float64)
            p15 = pose_df.loc[15, ["x", "y", "z"]].to_numpy(dtype=np.float64)
            p16 = pose_df.loc[16, ["x", "y", "z"]].to_numpy(dtype=np.float64)

            if not (np.isnan(p11).any() or np.isnan(p13).any() or np.isnan(p15).any()):
                u_l = _mp_to_vrm0_vec(p13 - p11)
                l_l = _mp_to_vrm0_vec(p15 - p13)
                # Clamp z slightly forward so arms stay naturally in front of torso
                u_l[2] = min(u_l[2], -0.05)
                q_ul = _quat_from_two_vectors(t_left, u_l)
                # Lower arm target in upperArm local space
                u_l_local_target = _quat_rotate_vec(_quat_conj(q_ul), l_l)
                q_ll = _quat_from_two_vectors(t_left, u_l_local_target)
                bones["leftUpperArm"] = _quat_to_euler_xyz(q_ul)
                bones["leftLowerArm"] = _quat_to_euler_xyz(q_ll)

            if not (np.isnan(p12).any() or np.isnan(p14).any() or np.isnan(p16).any()):
                u_r = _mp_to_vrm0_vec(p14 - p12)
                l_r = _mp_to_vrm0_vec(p16 - p14)
                u_r[2] = min(u_r[2], -0.05)
                q_ur = _quat_from_two_vectors(t_right, u_r)
                u_r_local_target = _quat_rotate_vec(_quat_conj(q_ur), l_r)
                q_lr = _quat_from_two_vectors(t_right, u_r_local_target)
                bones["rightUpperArm"] = _quat_to_euler_xyz(q_ur)
                bones["rightLowerArm"] = _quat_to_euler_xyz(q_lr)

        # Hand shapes
        lh_df = sub[sub["type"] == "left_hand"].sort_values("landmark_index")
        rh_df = sub[sub["type"] == "right_hand"].sort_values("landmark_index")
        lh_pts = lh_df[["x", "y", "z"]].to_numpy(dtype=np.float64) if len(lh_df) == 21 else None
        rh_pts = rh_df[["x", "y", "z"]].to_numpy(dtype=np.float64) if len(rh_df) == 21 else None

        if bones:
            keyframes.append({
                "t": round(k_idx / max(n_kf - 1, 1), 3),
                "leftHandShape": _classify_hand_shape(lh_pts),
                "rightHandShape": _classify_hand_shape(rh_pts),
                "bones": bones,
            })

    if len(keyframes) < 2:
        return None

    return {
        "gloss": gloss,
        "durationMs": duration_ms,
        "source": "INCLUDE-holistic-retargeted-v1",
        "license": "MIT",
        "keyframes": keyframes,
    }


def main() -> None:
    root = Path(__file__).resolve().parents[2]
    label_map_path = root / "ml" / "manifests" / "label_map_include.json"
    with label_map_path.open("r", encoding="utf-8") as f:
        label_map = json.load(f)
    target_glosses = set(label_map.keys())

    parquet_files = glob.glob(
        str(root / "ml" / "datasets" / "include_holistic" / "**" / "*.parquet"),
        recursive=True,
    )
    by_gloss: dict[str, list[str]] = {}
    for p in parquet_files:
        folder = Path(p).parent.name
        g = _normalize_gloss(folder)
        if g in target_glosses:
            by_gloss.setdefault(g, []).append(p)

    print(f"Matched {len(by_gloss)}/{len(target_glosses)} INCLUDE-263 glosses in parquet dataset.")
    clips: dict[str, Any] = {}
    for gloss in sorted(by_gloss.keys()):
        for candidate in by_gloss[gloss][:3]:
            clip = _retarget_parquet(candidate, gloss)
            if clip is not None:
                clips[gloss] = clip
                break

    out_path = root / "assets" / "motion_clips" / "include263_motions.json"
    out_path.parent.mkdir(parents=True, exist_ok=True)
    with out_path.open("w", encoding="utf-8") as f:
        json.dump(clips, f)
    print(f"Saved {len(clips)} retargeted VRM motion clips to {out_path} ({out_path.stat().st_size} bytes)")


if __name__ == "__main__":
    main()
