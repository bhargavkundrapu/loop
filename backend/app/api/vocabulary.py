"""Centralized ISL vocabulary registry populated from verified INCLUDE labels."""

from __future__ import annotations

from typing import Any
from app.avatar.motion_planner import ALL_MOTION_CLIPS

# Metadata for the 50 verified AI4Bharat/INCLUDE50 ISL signs
_INCLUDE50_METADATA: dict[str, tuple[str, str, str]] = {
    "hello": ("Hello", "greetings", "Raise open hand near forehead/temple and wave outward gently."),
    "goodmorning": ("Good morning", "greetings", "Sign GOOD near chin/chest followed by morning rising arc."),
    "thankyou": ("Thank you", "greetings", "Touch chin/lips with flat fingers and move hand forward."),
    "good": ("Good", "daily_life", "Flat hand at chin moves forward into open palm or thumbs-up."),
    "happy": ("Happy", "feelings", "Brush open palm upward on chest repeatedly with smiling expression."),
    "i": ("I / Me", "daily_life", "Point index finger toward the center of your own chest."),
    "youplural": ("You (plural)", "daily_life", "Point outward and sweep horizontally across listeners."),
    "it": ("It", "daily_life", "Point index finger slightly downward/forward to refer to an object."),
    "father": ("Father", "family", "Tap forehead/chin with open/bent hand according to ISL regional form."),
    "brother": ("Brother", "family", "Indicate male sibling using ISL family sign."),
    "boy": ("Boy", "family", "Indicate male person at chin/head level."),
    "girl": ("Girl", "family", "Indicate female person near nose/cheek."),
    "teacher": ("Teacher", "education", "Two-handed sign indicating imparting knowledge forward."),
    "priest": ("Priest", "daily_life", "Traditional ISL sign for priest."),
    "house": ("House", "daily_life", "Bring fingertips of both hands together in a peaked roof shape."),
    "window": ("Window", "daily_life", "Two flat hands stacked/aligned representing window frame opening."),
    "car": ("Car", "travel", "Hold and turn an imaginary steering wheel with both hands."),
    "trainticket": ("Train ticket", "travel", "Sign TRAIN followed by pinching/punching a ticket."),
    "bank": ("Bank", "daily_life", "ISL sign for bank / money institution."),
    "court": ("Court", "daily_life", "Two-handed balance/scales motion for court."),
    "storeorshop": ("Store / Shop", "daily_life", "ISL sign for shop or market exchange."),
    "cellphone": ("Cellphone", "daily_life", "Hold hand in C/Y shape near ear as holding a mobile phone."),
    "pen": ("Pen", "education", "Mime writing with a pen on the opposite palm."),
    "hat": ("Hat", "daily_life", "Pat or place hand on top of head."),
    "shoes": ("Shoes", "daily_life", "Tap both fists together representing shoes."),
    "tshirt": ("T-shirt", "daily_life", "Outline shirt sleeves and torso with both hands."),
    "fan": ("Fan", "daily_life", "Rotate index finger overhead or wave hand like a fan."),
    "bird": ("Bird", "daily_life", "Pinch thumb and index finger near mouth like a beak."),
    "cow": ("Cow", "daily_life", "Place hands/fingers near sides of head like horns."),
    "dog": ("Dog", "daily_life", "Snap fingers or pat thigh as calling a dog."),
    "biglarge": ("Big / Large", "daily_life", "Move both hands outward apart to show large size."),
    "smalllittle": ("Small / Little", "daily_life", "Bring both palms close together to show small size."),
    "long": ("Long", "daily_life", "Trace length along forearm or between hands."),
    "short": ("Short", "daily_life", "Hold hands close together vertically or horizontally."),
    "hot": ("Hot", "feelings", "Wave hand away from mouth/face as if feeling heat."),
    "dry": ("Dry", "daily_life", "Wipe index finger across chin/mouth."),
    "loud": ("Loud", "daily_life", "Point to ear and shake hands outward."),
    "quiet": ("Quiet", "daily_life", "Place index finger vertically over lips."),
    "new": ("New", "daily_life", "Brush back of one hand across palm of the other."),
    "black": ("Black", "daily_life", "Touch hair or eyebrow to indicate black color."),
    "red": ("Red", "daily_life", "Touch lower lip with index finger."),
    "white": ("White", "daily_life", "Touch teeth or pull flat hand away from chest."),
    "monday": ("Monday", "daily_life", "ISL sign for Monday."),
    "summer": ("Summer", "daily_life", "Wipe brow as if wiping sweat in summer."),
    "time": ("Time", "daily_life", "Tap wrist where a watch is worn."),
    "year": ("Year", "daily_life", "Circle one fist around the other to show a full year."),
    "election": ("Election", "daily_life", "Mime dropping a ballot into a box."),
    "fall": ("Fall", "common_actions", "Tip hand downward off opposite palm."),
    "paint": ("Paint", "common_actions", "Sweep flat hand back and forth like a paintbrush."),
    "death": ("Death", "emergency", "Turn both flat hands over simultaneously."),
}


def build_vocabulary_registry(supported_model_signs: list[str]) -> list[dict[str, Any]]:
    supported_set = {s.lower() for s in supported_model_signs}
    entries: list[dict[str, Any]] = []
    # Include all model signs + any extra metadata entries
    all_glosses = sorted(set(_INCLUDE50_METADATA.keys()) | supported_set)
    for gloss in all_glosses:
        meaning, category, desc = _INCLUDE50_METADATA.get(
            gloss, (gloss.capitalize(), "daily_life", f"Verified INCLUDE ISL sign for '{gloss}'.")
        )
        rec_ok = gloss in supported_set
        avatar_ok = gloss in ALL_MOTION_CLIPS
        entries.append(
            {
                "id": f"isl_{gloss}",
                "gloss": gloss,
                "englishMeaning": meaning,
                "category": category,
                "description": desc,
                "recognitionSupported": rec_ok,
                "avatarSupported": avatar_ok,
                "practiceSupported": rec_ok,
                "referenceVideo": None,
                "motionClip": f"/api/motions/{gloss}" if avatar_ok else None,
                "source": "AI4Bharat/INCLUDE-50",
                "license": "MIT",
            }
        )
    return entries
