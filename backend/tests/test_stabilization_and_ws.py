"""Tests for sliding-window stabilization, duplicate suppression, and WebSocket isolation."""

import numpy as np
from fastapi.testclient import TestClient
from app.main import app
from app.recognition.stabilization import (
    PredictionStabilizer,
    PredictionState,
    StabilizationConfig,
)
from app.recognition.streaming import LandmarkFrame, TemporalLandmarkBuffer

client = TestClient(app)


def _cands(g1: str, s1: float, g2: str = "other", s2: float = 0.05):
    return [{"gloss": g1, "score": s1}, {"gloss": g2, "score": s2}]


def test_hold_sign_5_seconds_confirms_once():
    stab = PredictionStabilizer(StabilizationConfig(confidence_threshold=0.80, stability_count=3))
    new_confirmations = 0
    for i in range(30):  # ~5 seconds at 150ms interval
        res = stab.update_prediction("hello", 0.92, _cands("hello", 0.92), timestamp_ms=i * 150)
        if res["isNewConfirmation"]:
            new_confirmations += 1
    assert new_confirmations == 1


def test_rapid_switch_between_signs():
    stab = PredictionStabilizer(
        StabilizationConfig(confidence_threshold=0.80, stability_count=3, post_confirm_cooldown_ms=0)
    )
    confirmed = []
    for i in range(4):
        r = stab.update_prediction("hello", 0.91, _cands("hello", 0.91), i * 150)
        if r["isNewConfirmation"]:
            confirmed.append(r["gloss"])
    for i in range(4, 8):
        r = stab.update_prediction("thankyou", 0.90, _cands("thankyou", 0.90), i * 150)
        if r["isNewConfirmation"]:
            confirmed.append(r["gloss"])
    assert confirmed == ["hello", "thankyou"]


def test_intentional_repetition_via_release_and_reentry():
    stab = PredictionStabilizer(
        StabilizationConfig(confidence_threshold=0.80, stability_count=3, release_duration_ms=350)
    )
    confirmed = []
    for i in range(3):
        r = stab.update_prediction("hello", 0.92, _cands("hello", 0.92), i * 150)
        if r["isNewConfirmation"]:
            confirmed.append(r["gloss"])

    # Remove hands for >= 350ms
    stab.update_no_hands(1000)
    stab.update_no_hands(1400)

    for i in range(3):
        r = stab.update_prediction("hello", 0.93, _cands("hello", 0.93), 1600 + i * 150)
        if r["isNewConfirmation"]:
            confirmed.append(r["gloss"])

    assert confirmed == ["hello", "hello"]


def test_uncertain_and_low_margin_rejected():
    stab = PredictionStabilizer(
        StabilizationConfig(confidence_threshold=0.80, stability_count=3, min_top2_margin=0.12)
    )
    r_low = stab.update_prediction("hello", 0.55, _cands("hello", 0.55, "good", 0.20), 100)
    assert r_low["state"] == PredictionState.UNCERTAIN.value
    assert r_low["isNewConfirmation"] is False

    # High score but ambiguous top-2 margin
    r_ambig = stab.update_prediction("hello", 0.82, _cands("hello", 0.82, "good", 0.78), 250)
    assert r_ambig["state"] == PredictionState.UNCERTAIN.value
    assert r_ambig["isNewConfirmation"] is False


def test_websocket_connection_and_invalid_payload():
    with client.websocket_connect("/ws/recognition") as ws:
        init_msg = ws.receive_json()
        assert init_msg["type"] == "status"

        ws.send_json({"type": "ping", "clientTs": 123})
        pong = ws.receive_json()
        assert pong["type"] == "pong"
        assert pong["clientTs"] == 123

        # Invalid feature length
        ws.send_json({"type": "landmarks", "features": [0.1, 0.2]})
        err = ws.receive_json()
        assert err["type"] == "error"


def test_websocket_buffer_isolation_between_clients():
    with client.websocket_connect("/ws/recognition") as ws1, client.websocket_connect("/ws/recognition") as ws2:
        _ = ws1.receive_json()
        _ = ws2.receive_json()

        ws1.send_json({"type": "landmarks", "sequence": 1, "timestampMs": 1000, "hasHands": True, "features": [0.5] * 134})
        pred1 = ws1.receive_json()
        assert pred1["type"] == "prediction"

        ws1.send_json({"type": "reset"})
        msg1 = ws1.receive_json()
        assert msg1["type"] == "status"

        ws2.send_json({"type": "ping", "clientTs": 456})
        msg2 = ws2.receive_json()
        assert msg2["type"] == "pong"


def test_post_confirm_cooldown_blocks_ghost_transition():
    stab = PredictionStabilizer(
        StabilizationConfig(confidence_threshold=0.60, stability_count=3, post_confirm_cooldown_ms=450)
    )
    for i in range(3):
        stab.update_prediction("hello", 0.80, _cands("hello", 0.80), i * 150)
    # Within 450ms cooldown after confirmation at t=300, ghost signs are suppressed to OBSERVING
    r_ghost = stab.update_prediction("good", 0.85, _cands("good", 0.85), 500)
    assert r_ghost["state"] == PredictionState.OBSERVING.value
    assert r_ghost["isNewConfirmation"] is False


def test_idle_resting_hands_unlocks_repetition():
    stab = PredictionStabilizer(
        StabilizationConfig(confidence_threshold=0.28, stability_count=3, idle_duration_ms=350, post_confirm_cooldown_ms=0)
    )
    first = []
    for i in range(3):
        r = stab.update_prediction("hello", 0.78, _cands("hello", 0.78), i * 150)
        if r["isNewConfirmation"]:
            first.append(r["gloss"])
    assert first == ["hello"]

    # Hands rest still in-frame for >= 350ms
    stab.update_idle(1000)
    stab.update_idle(1400)

    confirmed = []
    for i in range(3):
        r = stab.update_prediction("hello", 0.78, _cands("hello", 0.78), 1600 + i * 150)
        if r["isNewConfirmation"]:
            confirmed.append(r["gloss"])
    assert confirmed == ["hello"]


def test_fast_confirm_high_confidence_and_margin():
    stab = PredictionStabilizer(
        StabilizationConfig(confidence_threshold=0.60, stability_count=3, fast_confirm_threshold=0.86, fast_confirm_margin=0.25)
    )
    r1 = stab.update_prediction("hello", 0.91, _cands("hello", 0.91, "good", 0.05), 0)
    r2 = stab.update_prediction("hello", 0.92, _cands("hello", 0.92, "good", 0.04), 150)
    assert r1["state"] == PredictionState.CANDIDATE.value
    assert r2["state"] == PredictionState.CONFIRMED.value
    assert r2["isNewConfirmation"] is True


def test_buffer_trim_and_two_hand_entry():
    buf = TemporalLandmarkBuffer(max_frames=169, window_ms=2400)
    f1 = np.zeros(134, dtype=np.float32)
    buf.append(LandmarkFrame(sequence=1, timestamp_ms=100, features=f1, has_hands=True, hand_count=1))
    buf.append(LandmarkFrame(sequence=2, timestamp_ms=500, features=f1, has_hands=True, hand_count=2))
    # 100ms frame (> 250ms old before 2nd hand entry) was trimmed
    assert len(buf) == 1
    buf.append(LandmarkFrame(sequence=3, timestamp_ms=900, features=f1, has_hands=True, hand_count=2))
    buf.trim_after_confirmation(now_ms=900, keep_ms=250)
    assert len(buf) == 1
