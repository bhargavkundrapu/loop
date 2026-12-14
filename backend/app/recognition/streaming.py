"""Connection-scoped bounded temporal ring buffer for live landmark streaming."""

from __future__ import annotations

from collections import deque
from dataclasses import dataclass, field
from typing import Deque

import numpy as np


@dataclass
class LandmarkFrame:
    sequence: int
    timestamp_ms: int
    features: np.ndarray  # shape (134,) float32 with NaN for missing landmarks
    has_hands: bool


class TemporalLandmarkBuffer:
    """Bounded ring buffer storing timestamped 134-d landmark frames."""

    def __init__(self, max_frames: int = 169, window_ms: int = 2400) -> None:
        self.max_frames = max_frames
        self.window_ms = window_ms
        self._frames: Deque[LandmarkFrame] = deque(maxlen=max_frames)

    def append(self, frame: LandmarkFrame) -> None:
        self._frames.append(frame)
        # Evict frames older than window_ms relative to latest frame
        cutoff = frame.timestamp_ms - self.window_ms
        while len(self._frames) > 1 and self._frames[0].timestamp_ms < cutoff:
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

    def to_array(self) -> np.ndarray:
        if not self._frames:
            return np.zeros((0, 134), dtype=np.float32)
        return np.stack([f.features for f in self._frames], axis=0)
