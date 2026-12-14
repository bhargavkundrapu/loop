"""Prediction stabilization, idle-trough segmentation, cooldown, and duplicate suppression."""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from typing import Any


class PredictionState(str, Enum):
    INITIALIZING = "INITIALIZING"
    MODEL_NOT_AVAILABLE = "MODEL_NOT_AVAILABLE"
    NO_HANDS = "NO_HANDS"
    OBSERVING = "OBSERVING"
    CANDIDATE = "CANDIDATE"
    CONFIRMED = "CONFIRMED"
    UNCERTAIN = "UNCERTAIN"
    RECONNECTING = "RECONNECTING"
    ERROR = "ERROR"


@dataclass
class StabilizationConfig:
    confidence_threshold: float = 0.28
    stability_count: int = 3
    release_duration_ms: int = 350
    min_observation_frames: int = 14
    min_top2_margin: float = 0.04
    post_confirm_cooldown_ms: int = 450
    idle_velocity_threshold: float = 0.008
    idle_duration_ms: int = 350
    fast_confirm_threshold: float = 0.55
    fast_confirm_margin: float = 0.15


@dataclass
class PredictionStabilizer:
    """Connection-scoped state machine for continuous ISL recognition."""

    config: StabilizationConfig = field(default_factory=StabilizationConfig)
    consecutive_gloss: str | None = None
    consecutive_count: int = 0
    active_confirmed_gloss: str | None = None
    last_hand_seen_ms: int = 0
    release_started_ms: int | None = None
    idle_started_ms: int | None = None
    cooldown_until_ms: int = 0

    def reset(self) -> None:
        self.consecutive_gloss = None
        self.consecutive_count = 0
        self.active_confirmed_gloss = None
        self.release_started_ms = None
        self.idle_started_ms = None
        self.cooldown_until_ms = 0

    def update_no_hands(self, timestamp_ms: int) -> dict[str, Any]:
        if self.release_started_ms is None:
            self.release_started_ms = timestamp_ms
        if timestamp_ms - self.release_started_ms >= self.config.release_duration_ms:
            self.active_confirmed_gloss = None
            self.consecutive_gloss = None
            self.consecutive_count = 0
        self.idle_started_ms = None
        return {
            "state": PredictionState.NO_HANDS.value,
            "gloss": None,
            "modelScore": 0.0,
            "isNewConfirmation": False,
            "topCandidates": [],
        }

    def update_idle(self, timestamp_ms: int) -> dict[str, Any]:
        """Edge case #2 & #3: hands resting still in-frame resets held lock cleanly."""
        if self.idle_started_ms is None:
            self.idle_started_ms = timestamp_ms
        if timestamp_ms - self.idle_started_ms >= self.config.idle_duration_ms:
            self.active_confirmed_gloss = None
            self.consecutive_gloss = None
            self.consecutive_count = 0
        return {
            "state": PredictionState.OBSERVING.value,
            "gloss": None,
            "modelScore": 0.0,
            "isNewConfirmation": False,
            "topCandidates": [],
        }

    def update_observing(self, timestamp_ms: int) -> dict[str, Any]:
        self.last_hand_seen_ms = timestamp_ms
        self.release_started_ms = None
        self.idle_started_ms = None
        return {
            "state": PredictionState.OBSERVING.value,
            "gloss": None,
            "modelScore": 0.0,
            "isNewConfirmation": False,
            "topCandidates": [],
        }

    def update_prediction(
        self,
        gloss: str,
        score: float,
        top_candidates: list[dict[str, Any]],
        timestamp_ms: int,
    ) -> dict[str, Any]:
        self.last_hand_seen_ms = timestamp_ms
        self.release_started_ms = None
        self.idle_started_ms = None

        # Edge case #4: post-confirmation refractory cooldown prevents lowering-hand ghosts
        if timestamp_ms < self.cooldown_until_ms:
            return {
                "state": PredictionState.OBSERVING.value,
                "gloss": None,
                "modelScore": round(score, 4),
                "isNewConfirmation": False,
                "topCandidates": top_candidates,
            }

        margin = score - (top_candidates[1]["score"] if len(top_candidates) > 1 else 0.0)
        if score < self.config.confidence_threshold or margin < self.config.min_top2_margin:
            self.consecutive_gloss = None
            self.consecutive_count = 0
            if self.release_started_ms is None:
                self.release_started_ms = timestamp_ms
            if timestamp_ms - self.release_started_ms >= self.config.release_duration_ms:
                self.active_confirmed_gloss = None
            return {
                "state": PredictionState.UNCERTAIN.value,
                "gloss": gloss if score >= 0.30 else None,
                "modelScore": round(score, 4),
                "isNewConfirmation": False,
                "topCandidates": top_candidates,
            }

        if gloss == self.consecutive_gloss:
            self.consecutive_count += 1
        else:
            if self.active_confirmed_gloss and gloss != self.active_confirmed_gloss:
                self.active_confirmed_gloss = None
            self.consecutive_gloss = gloss
            self.consecutive_count = 1

        # Edge case #8: fast-confirm very high confidence & high margin signs in 2 ticks
        required_count = self.config.stability_count
        if (
            score >= self.config.fast_confirm_threshold
            and margin >= self.config.fast_confirm_margin
            and required_count > 2
        ):
            required_count = required_count - 1

        if self.consecutive_count >= required_count:
            is_new = gloss != self.active_confirmed_gloss
            self.active_confirmed_gloss = gloss
            if is_new:
                self.cooldown_until_ms = timestamp_ms + self.config.post_confirm_cooldown_ms
            return {
                "state": PredictionState.CONFIRMED.value,
                "gloss": gloss,
                "modelScore": round(score, 4),
                "isNewConfirmation": is_new,
                "topCandidates": top_candidates,
            }

        return {
            "state": PredictionState.CANDIDATE.value,
            "gloss": gloss,
            "modelScore": round(score, 4),
            "isNewConfirmation": False,
            "topCandidates": top_candidates,
        }
