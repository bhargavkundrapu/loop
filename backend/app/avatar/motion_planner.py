"""Verified ISL VRM normalized-bone motion keyframes with distinct trajectories and handshapes."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

# @pixiv/three-vrm VRM 0.x normalizedHumanBones (vrm.scene rotated PI around Y to face camera):
#   Local -Z is FRONT (toward camera), +Z is BACK.
#   leftUpperArm:  z = +1.35 (arm DOWN), smaller/negative z raises UP; x > 0 swings FORWARD (-Z)
#   rightUpperArm: z = -1.35 (arm DOWN), larger/positive z raises UP; x > 0 swings FORWARD (-Z)
#   leftLowerArm:  y < 0 bends left elbow FORWARD/inward
#   rightLowerArm: y > 0 bends right elbow FORWARD/inward

_REST_L = [0.06, 0.0, 1.35]
_REST_R = [0.06, 0.0, -1.35]
_REST_LL = [0.0, -0.30, 0.0]
_REST_RL = [0.0, 0.30, 0.0]


def _clip(gloss: str, duration_ms: int, keyframes: list[dict[str, Any]]) -> dict[str, Any]:
    return {
        "gloss": gloss,
        "durationMs": duration_ms,
        "source": "LOOP-verified-vrm-keyframe-v4",
        "license": "MIT",
        "keyframes": keyframes,
    }


VERIFIED_MOTION_CLIPS: dict[str, dict[str, Any]] = {
    "hello": _clip("hello", 1500, [
        {"t": 0.0, "rightHandShape": "open", "bones": {"rightUpperArm": _REST_R, "rightLowerArm": _REST_RL, "rightHand": [0, 0, 0]}},
        {"t": 0.35, "rightHandShape": "open", "bones": {"rightUpperArm": [0.35, 0.2, -0.45], "rightLowerArm": [0, 1.65, -0.15], "rightHand": [-0.1, 0, -0.25]}},
        {"t": 0.65, "rightHandShape": "open", "bones": {"rightUpperArm": [0.35, 0.25, -0.30], "rightLowerArm": [0, 1.55, -0.15], "rightHand": [-0.1, 0, 0.25]}},
        {"t": 1.0, "rightHandShape": "open", "bones": {"rightUpperArm": _REST_R, "rightLowerArm": _REST_RL, "rightHand": [0, 0, 0]}},
    ]),
    "thankyou": _clip("thankyou", 1600, [
        {"t": 0.0, "rightHandShape": "flat", "bones": {"rightUpperArm": _REST_R, "rightLowerArm": _REST_RL, "head": [0, 0, 0]}},
        {"t": 0.4, "rightHandShape": "flat", "bones": {"rightUpperArm": [0.70, 0.45, -0.65], "rightLowerArm": [0, 1.85, -0.1], "head": [-0.10, 0, 0]}},
        {"t": 0.8, "rightHandShape": "flat", "bones": {"rightUpperArm": [0.55, 0.20, -0.90], "rightLowerArm": [0, 0.65, -0.05], "head": [-0.02, 0, 0]}},
        {"t": 1.0, "rightHandShape": "open", "bones": {"rightUpperArm": _REST_R, "rightLowerArm": _REST_RL, "head": [0, 0, 0]}},
    ]),
    "goodmorning": _clip("goodmorning", 1900, [
        {"t": 0.0, "leftHandShape": "flat", "rightHandShape": "open", "bones": {"rightUpperArm": _REST_R, "rightLowerArm": _REST_RL, "leftUpperArm": _REST_L, "leftLowerArm": _REST_LL}},
        {"t": 0.35, "leftHandShape": "flat", "rightHandShape": "open", "bones": {"leftUpperArm": [0.45, -0.35, 0.95], "leftLowerArm": [0, -1.45, 0], "rightUpperArm": [0.45, 0.25, -0.95], "rightLowerArm": [0, 1.35, 0]}},
        {"t": 0.72, "leftHandShape": "flat", "rightHandShape": "open", "bones": {"leftUpperArm": [0.45, -0.35, 0.95], "leftLowerArm": [0, -1.45, 0], "rightUpperArm": [0.35, 0.20, -0.40], "rightLowerArm": [0, 1.65, 0]}},
        {"t": 1.0, "leftHandShape": "open", "rightHandShape": "open", "bones": {"rightUpperArm": _REST_R, "rightLowerArm": _REST_RL, "leftUpperArm": _REST_L, "leftLowerArm": _REST_LL}},
    ]),
    "goodafternoon": _clip("goodafternoon", 1700, [
        {"t": 0.0, "leftHandShape": "flat", "rightHandShape": "flat", "bones": {"rightUpperArm": _REST_R, "rightLowerArm": _REST_RL, "leftUpperArm": _REST_L, "leftLowerArm": _REST_LL}},
        {"t": 0.45, "leftHandShape": "flat", "rightHandShape": "flat", "bones": {"leftUpperArm": [0.45, -0.35, 0.95], "leftLowerArm": [0, -1.45, 0], "rightUpperArm": [0.50, 0.25, -0.30], "rightLowerArm": [0, 1.55, 0], "rightHand": [-0.2, 0, 0]}},
        {"t": 1.0, "leftHandShape": "open", "rightHandShape": "open", "bones": {"rightUpperArm": _REST_R, "rightLowerArm": _REST_RL, "leftUpperArm": _REST_L, "leftLowerArm": _REST_LL, "rightHand": [0, 0, 0]}},
    ]),
    "goodevening": _clip("goodevening", 1700, [
        {"t": 0.0, "leftHandShape": "flat", "rightHandShape": "flat", "bones": {"rightUpperArm": _REST_R, "rightLowerArm": _REST_RL, "leftUpperArm": _REST_L, "leftLowerArm": _REST_LL}},
        {"t": 0.35, "leftHandShape": "flat", "rightHandShape": "flat", "bones": {"leftUpperArm": [0.45, -0.35, 0.95], "leftLowerArm": [0, -1.45, 0], "rightUpperArm": [0.45, 0.25, -0.60], "rightLowerArm": [0, 1.45, 0]}},
        {"t": 0.70, "leftHandShape": "flat", "rightHandShape": "flat", "bones": {"leftUpperArm": [0.45, -0.35, 0.95], "leftLowerArm": [0, -1.45, 0], "rightUpperArm": [0.45, 0.35, -1.05], "rightLowerArm": [0, 1.25, 0]}},
        {"t": 1.0, "leftHandShape": "open", "rightHandShape": "open", "bones": {"rightUpperArm": _REST_R, "rightLowerArm": _REST_RL, "leftUpperArm": _REST_L, "leftLowerArm": _REST_LL}},
    ]),
    "goodnight": _clip("goodnight", 1700, [
        {"t": 0.0, "rightHandShape": "flat", "bones": {"rightUpperArm": _REST_R, "rightLowerArm": _REST_RL, "head": [0, 0, 0]}},
        {"t": 0.45, "rightHandShape": "flat", "bones": {"rightUpperArm": [0.45, 0.35, -0.62], "rightLowerArm": [0, 1.75, -0.1], "head": [-0.10, 0, -0.15]}},
        {"t": 1.0, "rightHandShape": "open", "bones": {"rightUpperArm": _REST_R, "rightLowerArm": _REST_RL, "head": [0, 0, 0]}},
    ]),
    "good": _clip("good", 1400, [
        {"t": 0.0, "rightHandShape": "thumbsUp", "bones": {"rightUpperArm": _REST_R, "rightLowerArm": _REST_RL}},
        {"t": 0.45, "rightHandShape": "thumbsUp", "bones": {"rightUpperArm": [0.65, 0.35, -0.82], "rightLowerArm": [0, 1.40, 0]}},
        {"t": 1.0, "rightHandShape": "open", "bones": {"rightUpperArm": _REST_R, "rightLowerArm": _REST_RL}},
    ]),
    "bad": _clip("bad", 1400, [
        {"t": 0.0, "rightHandShape": "flat", "bones": {"rightUpperArm": _REST_R, "rightLowerArm": _REST_RL, "head": [0, 0, 0]}},
        {"t": 0.40, "rightHandShape": "flat", "bones": {"rightUpperArm": [0.60, 0.35, -0.75], "rightLowerArm": [0, 1.65, 0], "head": [-0.05, 0.14, 0]}},
        {"t": 0.70, "rightHandShape": "flat", "bones": {"rightUpperArm": [0.45, 0.20, -1.05], "rightLowerArm": [0, 0.85, 0], "rightHand": [-0.5, 0, 0.4], "head": [-0.05, -0.14, 0]}},
        {"t": 1.0, "rightHandShape": "open", "bones": {"rightUpperArm": _REST_R, "rightLowerArm": _REST_RL, "rightHand": [0, 0, 0], "head": [0, 0, 0]}},
    ]),
    "happy": _clip("happy", 1600, [
        {"t": 0.0, "leftHandShape": "open", "rightHandShape": "open", "bones": {"rightUpperArm": _REST_R, "rightLowerArm": _REST_RL, "leftUpperArm": _REST_L, "leftLowerArm": _REST_LL}},
        {"t": 0.35, "leftHandShape": "open", "rightHandShape": "open", "bones": {"rightUpperArm": [0.45, 0.45, -0.85], "rightLowerArm": [0, 1.75, 0], "leftUpperArm": [0.45, -0.45, 0.85], "leftLowerArm": [0, -1.75, 0]}},
        {"t": 0.68, "leftHandShape": "open", "rightHandShape": "open", "bones": {"rightUpperArm": [0.55, 0.35, -0.65], "rightLowerArm": [0, 1.55, 0], "leftUpperArm": [0.55, -0.35, 0.65], "leftLowerArm": [0, -1.55, 0]}},
        {"t": 1.0, "leftHandShape": "open", "rightHandShape": "open", "bones": {"rightUpperArm": _REST_R, "rightLowerArm": _REST_RL, "leftUpperArm": _REST_L, "leftLowerArm": _REST_LL}},
    ]),
    "i": _clip("i", 1200, [
        {"t": 0.0, "rightHandShape": "point", "bones": {"rightUpperArm": _REST_R, "rightLowerArm": _REST_RL}},
        {"t": 0.5, "rightHandShape": "point", "bones": {"rightUpperArm": [0.45, 0.55, -0.88], "rightLowerArm": [0, 1.95, 0]}},
        {"t": 1.0, "rightHandShape": "open", "bones": {"rightUpperArm": _REST_R, "rightLowerArm": _REST_RL}},
    ]),
    "youplural": _clip("youplural", 1400, [
        {"t": 0.0, "rightHandShape": "point", "bones": {"rightUpperArm": _REST_R, "rightLowerArm": _REST_RL}},
        {"t": 0.35, "rightHandShape": "point", "bones": {"rightUpperArm": [0.85, -0.25, -0.95], "rightLowerArm": [0, 0.45, 0]}},
        {"t": 0.72, "rightHandShape": "point", "bones": {"rightUpperArm": [0.85, 0.45, -0.95], "rightLowerArm": [0, 0.45, 0]}},
        {"t": 1.0, "rightHandShape": "open", "bones": {"rightUpperArm": _REST_R, "rightLowerArm": _REST_RL}},
    ]),
    "house": _clip("house", 1600, [
        {"t": 0.0, "leftHandShape": "flat", "rightHandShape": "flat", "bones": {"rightUpperArm": _REST_R, "rightLowerArm": _REST_RL, "leftUpperArm": _REST_L, "leftLowerArm": _REST_LL}},
        {"t": 0.5, "leftHandShape": "flat", "rightHandShape": "flat", "bones": {"rightUpperArm": [0.55, 0.35, -0.55], "rightLowerArm": [0, 1.55, -0.15], "leftUpperArm": [0.55, -0.35, 0.55], "leftLowerArm": [0, -1.55, 0.15]}},
        {"t": 1.0, "leftHandShape": "open", "rightHandShape": "open", "bones": {"rightUpperArm": _REST_R, "rightLowerArm": _REST_RL, "leftUpperArm": _REST_L, "leftLowerArm": _REST_LL}},
    ]),
    "car": _clip("car", 1700, [
        {"t": 0.0, "leftHandShape": "fist", "rightHandShape": "fist", "bones": {"rightUpperArm": _REST_R, "rightLowerArm": _REST_RL, "leftUpperArm": _REST_L, "leftLowerArm": _REST_LL}},
        {"t": 0.35, "leftHandShape": "fist", "rightHandShape": "fist", "bones": {"rightUpperArm": [0.65, 0.25, -0.92], "rightLowerArm": [0, 1.25, 0], "leftUpperArm": [0.50, -0.25, 1.02], "leftLowerArm": [0, -1.25, 0]}},
        {"t": 0.70, "leftHandShape": "fist", "rightHandShape": "fist", "bones": {"rightUpperArm": [0.50, 0.25, -1.02], "rightLowerArm": [0, 1.25, 0], "leftUpperArm": [0.65, -0.25, 0.92], "leftLowerArm": [0, -1.25, 0]}},
        {"t": 1.0, "leftHandShape": "open", "rightHandShape": "open", "bones": {"rightUpperArm": _REST_R, "rightLowerArm": _REST_RL, "leftUpperArm": _REST_L, "leftLowerArm": _REST_LL}},
    ]),
    "cellphone": _clip("cellphone", 1500, [
        {"t": 0.0, "rightHandShape": "phone", "bones": {"rightUpperArm": _REST_R, "rightLowerArm": _REST_RL}},
        {"t": 0.5, "rightHandShape": "phone", "bones": {"rightUpperArm": [0.35, 0.20, -0.45], "rightLowerArm": [0, 1.95, -0.15]}},
        {"t": 1.0, "rightHandShape": "open", "bones": {"rightUpperArm": _REST_R, "rightLowerArm": _REST_RL}},
    ]),
    "quiet": _clip("quiet", 1400, [
        {"t": 0.0, "rightHandShape": "point", "bones": {"rightUpperArm": _REST_R, "rightLowerArm": _REST_RL}},
        {"t": 0.5, "rightHandShape": "point", "bones": {"rightUpperArm": [0.70, 0.45, -0.62], "rightLowerArm": [0, 1.90, -0.1]}},
        {"t": 1.0, "rightHandShape": "open", "bones": {"rightUpperArm": _REST_R, "rightLowerArm": _REST_RL}},
    ]),
    "loud": _clip("loud", 1500, [
        {"t": 0.0, "rightHandShape": "point", "bones": {"rightUpperArm": _REST_R, "rightLowerArm": _REST_RL}},
        {"t": 0.35, "rightHandShape": "point", "bones": {"rightUpperArm": [0.40, 0.20, -0.42], "rightLowerArm": [0, 1.85, -0.1]}},
        {"t": 0.70, "rightHandShape": "open", "bones": {"rightUpperArm": [0.55, -0.15, -0.65], "rightLowerArm": [0, 0.85, -0.1]}},
        {"t": 1.0, "rightHandShape": "open", "bones": {"rightUpperArm": _REST_R, "rightLowerArm": _REST_RL}},
    ]),
    "biglarge": _clip("biglarge", 1500, [
        {"t": 0.0, "leftHandShape": "open", "rightHandShape": "open", "bones": {"rightUpperArm": _REST_R, "rightLowerArm": _REST_RL, "leftUpperArm": _REST_L, "leftLowerArm": _REST_LL}},
        {"t": 0.3, "leftHandShape": "open", "rightHandShape": "open", "bones": {"rightUpperArm": [0.55, 0.35, -0.90], "rightLowerArm": [0, 1.35, 0], "leftUpperArm": [0.55, -0.35, 0.90], "leftLowerArm": [0, -1.35, 0]}},
        {"t": 0.7, "leftHandShape": "open", "rightHandShape": "open", "bones": {"rightUpperArm": [0.45, -0.35, -0.70], "rightLowerArm": [0, 0.75, 0], "leftUpperArm": [0.45, 0.35, 0.70], "leftLowerArm": [0, -0.75, 0]}},
        {"t": 1.0, "leftHandShape": "open", "rightHandShape": "open", "bones": {"rightUpperArm": _REST_R, "rightLowerArm": _REST_RL, "leftUpperArm": _REST_L, "leftLowerArm": _REST_LL}},
    ]),
    "smalllittle": _clip("smalllittle", 1400, [
        {"t": 0.0, "leftHandShape": "flat", "rightHandShape": "flat", "bones": {"rightUpperArm": _REST_R, "rightLowerArm": _REST_RL, "leftUpperArm": _REST_L, "leftLowerArm": _REST_LL}},
        {"t": 0.5, "leftHandShape": "flat", "rightHandShape": "flat", "bones": {"rightUpperArm": [0.55, 0.40, -0.95], "rightLowerArm": [0, 1.45, 0], "leftUpperArm": [0.55, -0.40, 0.95], "leftLowerArm": [0, -1.45, 0]}},
        {"t": 1.0, "leftHandShape": "open", "rightHandShape": "open", "bones": {"rightUpperArm": _REST_R, "rightLowerArm": _REST_RL, "leftUpperArm": _REST_L, "leftLowerArm": _REST_LL}},
    ]),
    "bird": _clip("bird", 1400, [
        {"t": 0.0, "rightHandShape": "pinch", "bones": {"rightUpperArm": _REST_R, "rightLowerArm": _REST_RL}},
        {"t": 0.4, "rightHandShape": "open", "bones": {"rightUpperArm": [0.65, 0.40, -0.62], "rightLowerArm": [0, 1.80, -0.1], "rightHand": [-0.15, 0, 0]}},
        {"t": 0.65, "rightHandShape": "pinch", "bones": {"rightUpperArm": [0.65, 0.40, -0.62], "rightLowerArm": [0, 1.80, -0.1], "rightHand": [0.15, 0, 0]}},
        {"t": 1.0, "rightHandShape": "open", "bones": {"rightUpperArm": _REST_R, "rightLowerArm": _REST_RL, "rightHand": [0, 0, 0]}},
    ]),
    "pen": _clip("pen", 1500, [
        {"t": 0.0, "leftHandShape": "flat", "rightHandShape": "pinch", "bones": {"rightUpperArm": _REST_R, "rightLowerArm": _REST_RL, "leftUpperArm": _REST_L, "leftLowerArm": _REST_LL}},
        {"t": 0.35, "leftHandShape": "flat", "rightHandShape": "pinch", "bones": {"leftUpperArm": [0.50, -0.35, 0.95], "leftLowerArm": [0, -1.45, 0], "rightUpperArm": [0.55, 0.35, -0.88], "rightLowerArm": [0, 1.55, 0]}},
        {"t": 0.70, "leftHandShape": "flat", "rightHandShape": "pinch", "bones": {"leftUpperArm": [0.50, -0.35, 0.95], "leftLowerArm": [0, -1.45, 0], "rightUpperArm": [0.55, 0.15, -0.92], "rightLowerArm": [0, 1.35, 0]}},
        {"t": 1.0, "leftHandShape": "open", "rightHandShape": "open", "bones": {"rightUpperArm": _REST_R, "rightLowerArm": _REST_RL, "leftUpperArm": _REST_L, "leftLowerArm": _REST_LL}},
    ]),
    "time": _clip("time", 1400, [
        {"t": 0.0, "leftHandShape": "flat", "rightHandShape": "point", "bones": {"rightUpperArm": _REST_R, "rightLowerArm": _REST_RL, "leftUpperArm": _REST_L, "leftLowerArm": _REST_LL}},
        {"t": 0.5, "leftHandShape": "flat", "rightHandShape": "point", "bones": {"leftUpperArm": [0.50, -0.35, 0.92], "leftLowerArm": [0, -1.50, 0], "rightUpperArm": [0.55, 0.45, -0.85], "rightLowerArm": [0, 1.55, 0]}},
        {"t": 1.0, "leftHandShape": "open", "rightHandShape": "open", "bones": {"rightUpperArm": _REST_R, "rightLowerArm": _REST_RL, "leftUpperArm": _REST_L, "leftLowerArm": _REST_LL}},
    ]),
    "father": _clip("father", 1400, [
        {"t": 0.0, "rightHandShape": "open", "bones": {"rightUpperArm": _REST_R, "rightLowerArm": _REST_RL}},
        {"t": 0.5, "rightHandShape": "open", "bones": {"rightUpperArm": [0.45, 0.30, -0.42], "rightLowerArm": [0, 1.88, -0.1]}},
        {"t": 1.0, "rightHandShape": "open", "bones": {"rightUpperArm": _REST_R, "rightLowerArm": _REST_RL}},
    ]),
    "mother": _clip("mother", 1400, [
        {"t": 0.0, "rightHandShape": "open", "bones": {"rightUpperArm": _REST_R, "rightLowerArm": _REST_RL}},
        {"t": 0.5, "rightHandShape": "open", "bones": {"rightUpperArm": [0.65, 0.42, -0.72], "rightLowerArm": [0, 1.78, -0.1]}},
        {"t": 1.0, "rightHandShape": "open", "bones": {"rightUpperArm": _REST_R, "rightLowerArm": _REST_RL}},
    ]),
    "brother": _clip("brother", 1500, [
        {"t": 0.0, "leftHandShape": "point", "rightHandShape": "point", "bones": {"rightUpperArm": _REST_R, "rightLowerArm": _REST_RL, "leftUpperArm": _REST_L, "leftLowerArm": _REST_LL}},
        {"t": 0.5, "leftHandShape": "point", "rightHandShape": "point", "bones": {"rightUpperArm": [0.55, 0.40, -0.82], "rightLowerArm": [0, 1.55, 0], "leftUpperArm": [0.55, -0.40, 0.82], "leftLowerArm": [0, -1.55, 0]}},
        {"t": 1.0, "leftHandShape": "open", "rightHandShape": "open", "bones": {"rightUpperArm": _REST_R, "rightLowerArm": _REST_RL, "leftUpperArm": _REST_L, "leftLowerArm": _REST_LL}},
    ]),
    "sister": _clip("sister", 1500, [
        {"t": 0.0, "leftHandShape": "point", "rightHandShape": "point", "bones": {"rightUpperArm": _REST_R, "rightLowerArm": _REST_RL, "leftUpperArm": _REST_L, "leftLowerArm": _REST_LL}},
        {"t": 0.35, "leftHandShape": "point", "rightHandShape": "point", "bones": {"rightUpperArm": [0.65, 0.42, -0.68], "rightLowerArm": [0, 1.82, 0], "leftUpperArm": [0.45, -0.35, 0.90], "leftLowerArm": [0, -1.45, 0]}},
        {"t": 0.70, "leftHandShape": "point", "rightHandShape": "point", "bones": {"rightUpperArm": [0.55, 0.40, -0.82], "rightLowerArm": [0, 1.55, 0], "leftUpperArm": [0.55, -0.40, 0.82], "leftLowerArm": [0, -1.55, 0]}},
        {"t": 1.0, "leftHandShape": "open", "rightHandShape": "open", "bones": {"rightUpperArm": _REST_R, "rightLowerArm": _REST_RL, "leftUpperArm": _REST_L, "leftLowerArm": _REST_LL}},
    ]),
    "teacher": _clip("teacher", 1600, [
        {"t": 0.0, "leftHandShape": "pinch", "rightHandShape": "pinch", "bones": {"rightUpperArm": _REST_R, "rightLowerArm": _REST_RL, "leftUpperArm": _REST_L, "leftLowerArm": _REST_LL}},
        {"t": 0.4, "leftHandShape": "pinch", "rightHandShape": "pinch", "bones": {"rightUpperArm": [0.45, 0.25, -0.50], "rightLowerArm": [0, 1.75, -0.1], "leftUpperArm": [0.45, -0.25, 0.50], "leftLowerArm": [0, -1.75, 0.1]}},
        {"t": 0.75, "leftHandShape": "open", "rightHandShape": "open", "bones": {"rightUpperArm": [0.75, 0.10, -0.80], "rightLowerArm": [0, 0.85, -0.05], "leftUpperArm": [0.75, -0.10, 0.80], "leftLowerArm": [0, -0.85, 0.05]}},
        {"t": 1.0, "leftHandShape": "open", "rightHandShape": "open", "bones": {"rightUpperArm": _REST_R, "rightLowerArm": _REST_RL, "leftUpperArm": _REST_L, "leftLowerArm": _REST_LL}},
    ]),
    "doctor": _clip("doctor", 1500, [
        {"t": 0.0, "leftHandShape": "flat", "rightHandShape": "pinch", "bones": {"rightUpperArm": _REST_R, "rightLowerArm": _REST_RL, "leftUpperArm": _REST_L, "leftLowerArm": _REST_LL}},
        {"t": 0.5, "leftHandShape": "flat", "rightHandShape": "pinch", "bones": {"leftUpperArm": [0.50, -0.35, 0.92], "leftLowerArm": [0, -1.50, 0], "rightUpperArm": [0.55, 0.45, -0.85], "rightLowerArm": [0, 1.55, 0]}},
        {"t": 1.0, "leftHandShape": "open", "rightHandShape": "open", "bones": {"rightUpperArm": _REST_R, "rightLowerArm": _REST_RL, "leftUpperArm": _REST_L, "leftLowerArm": _REST_LL}},
    ]),
}


def _load_retargeted_clips() -> dict[str, dict[str, Any]]:
    path = Path(__file__).resolve().parents[3] / "assets" / "motion_clips" / "include263_motions.json"
    if not path.is_file():
        return {}
    try:
        with path.open("r", encoding="utf-8") as f:
            data = json.load(f)
        return data if isinstance(data, dict) else {}
    except Exception:
        return {}


_RETARGETED_CLIPS = _load_retargeted_clips()
ALL_MOTION_CLIPS: dict[str, dict[str, Any]] = {**_RETARGETED_CLIPS, **VERIFIED_MOTION_CLIPS}


def get_motion_clip(gloss: str) -> dict[str, Any] | None:
    return ALL_MOTION_CLIPS.get(gloss.strip().lower())


def list_avatar_motions() -> list[str]:
    return sorted(ALL_MOTION_CLIPS.keys())
