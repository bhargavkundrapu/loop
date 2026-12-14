"""Connection-scoped bounded temporal ring buffer with velocity & hand-count tracking."""

from __future__ import annotations

from collections import deque
from dataclasses import dataclass
from typing import Deque

import numpy as np


@dataclass
class LandmarkFrame:
    sequence: int
    timestamp_ms: int
    features: np.ndarray  # shape (134,) float32 with NaN for missing landmarks
    has_hands: bool
    hand_count: int = 0


class TemporalLandmarkBuffer:
    """Bounded ring buffer storing timestamped 134-d landmark frames."""

    def __init__(self, max_frames: int = 169, window_ms: int = 2400) -> None:
        self.max_frames = max_frames
        self.window_ms = window_ms
        self._frames: Deque[LandmarkFrame] = deque(maxlen=max_frames)

    def append(self, frame: LandmarkFrame) -> None:
        # Edge case #9: if a 2nd hand just entered after 1-hand frames, trim stale 1-hand prefix
        if (
            self._frames
            and self._frames[-1].hand_count == 1
            and frame.hand_count == 2
        ):
            cutoff = frame.timestamp_ms - 250
            while self._frames and self._frames[0].timestamp_ms < cutoff:
                self._frames.popleft()

        self._frames.append(frame)
        cutoff = frame.timestamp_ms - self.window_ms
        while len(self._frames) > 1 and self._frames[0].timestamp_ms < cutoff:
            self._frames.popleft()

    def trim_after_confirmation(self, now_ms: int, keep_ms: int = 250) -> None:
        """Edge case #1: evict Sign-1 frames so Sign-2 starts with a clean window."""
        cutoff = now_ms - keep_ms
        while self._frames and self._frames[0].timestamp_ms < cutoff:
            self._frames.popleft()

    def clear(self) -> None:
        self._frames.clear()

    def __len__(self) -> int:
        return len(self._frames)

    def has_recent_hands(self, now_ms: int, grace_ms: int = 300) -> bool:
        for f in reversed(self._frames):
            if now_ms - f.timestamp_ms > grace_ms:
                break
            if f.has_hands:
                return True
        return False

    def recent_wrist_velocity(self, now_ms: int, window_ms: int = 300) -> float:
        """Edge case #2: mean frame-to-frame wrist displacement in normalized [0,1] coords."""
        recent = [f for f in self._frames if now_ms - f.timestamp_ms <= window_ms]
        if len(recent) < 3:
            return 1.0  # Not enough frames to declare idle yet
        # Pose wrists are indices 15 (30,31) and 16 (32,33); fallback to hand1/2 wrist (50,51 / 92,93)
        displacements: list[float] = []
        for i in range(1, len(recent)):
            a, b = recent[i - 1].features, recent[i].features
            frame_diffs: list[float] = []
            for x_idx, y_idx in ((30, 31), (32, 33), (50, 51), (92, 93)):
                if not (
                    np.isnan(a[x_idx])
                    or np.isnan(a[y_idx])
                    or np.isnan(b[x_idx])
                    or np.isnan(b[y_idx])
                ):
                    d = float(np.hypot(b[x_idx] - a[x_idx], b[y_idx] - a[y_idx]))
                    frame_diffs.append(d)
            if frame_diffs:
                displacements.append(max(frame_diffs))
        if not displacements:
            return 0.0
        return float(np.mean(displacements))

    def to_array(self) -> np.ndarray:
        if not self._frames:
            return np.zeros((0, 134), dtype=np.float32)
        return np.stack([f.features for f in self._frames], axis=0)
