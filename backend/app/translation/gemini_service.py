"""Gemini Developer API service with caching, strict schema validation, and offline fallback."""

from __future__ import annotations

import json
import logging
import re
import time
from typing import Any

from app.config import settings
from app.schemas.api import EnglishToIslResponse, GlossToEnglishResponse

logger = logging.getLogger(__name__)

GLOSS_TO_ENGLISH_SYSTEM_PROMPT_V1 = (
    "You are an assistant converting verified Indian Sign Language recognition results "
    "into natural English. Preserve the intended meaning of the recognized signs. "
    "Do not invent missing actions, names, people, locations, quantities or contextual facts. "
    "If information is uncertain, preserve that uncertainty. "
    "Do not silently replace recognized signs with unrelated words. "
    "Return concise structured JSON."
)

ENGLISH_TO_ISL_SYSTEM_PROMPT_V1 = (
    "You are an assistant converting English text into a sequence of Indian Sign Language (ISL) "
    "glosses strictly from the provided list of supported vocabulary glosses. "
    "Do not invent glosses that are not in the supported list. Put any words that cannot be "
    "mapped to supported glosses into unsupportedWords. Return concise structured JSON."
)


class GeminiTranslationService:
    """Optional cloud AI enhancer with deterministic local fallback."""

    def __init__(self) -> None:
        self._cache: dict[str, Any] = {}
        self._last_error: str | None = None
        self._cooldown_until: float = 0.0

    def is_configured(self) -> bool:
        return bool(settings.enable_cloud_ai and settings.gemini_api_key.strip())

    def _get_client(self):
        from google import genai  # lazy import

        return genai.Client(api_key=settings.gemini_api_key.strip())

    def gloss_to_english_local(self, glosses: list[str], request_id: int = 0) -> GlossToEnglishResponse:
        if not glosses:
            return GlossToEnglishResponse(
                recognizedGlosses=[],
                englishSentence="",
                uncertainParts=[],
                requiresClarification=False,
                source="local",
                request_id=request_id,
            )
        readable = []
        for g in glosses:
            pretty = _pretty_gloss(g)
            readable.append(pretty)
        sentence = " ".join(readable).strip()
        if sentence:
            sentence = sentence[0].upper() + sentence[1:] + "."
        return GlossToEnglishResponse(
            recognizedGlosses=list(glosses),
            englishSentence=sentence,
            uncertainParts=[],
            requiresClarification=False,
            source="local",
            request_id=request_id,
        )

    def gloss_to_english(
        self, glosses: list[str], request_id: int = 0, use_cloud_ai: bool = False
    ) -> GlossToEnglishResponse:
        if not glosses:
            return self.gloss_to_english_local(glosses, request_id)

        if not (use_cloud_ai and self.is_configured()):
            return self.gloss_to_english_local(glosses, request_id)

        if time.time() < self._cooldown_until:
            return self.gloss_to_english_local(glosses, request_id)

        cache_key = f"g2e:{'|'.join(glosses)}"
        if cache_key in self._cache:
            cached = self._cache[cache_key]
            return cached.model_copy(update={"request_id": request_id})

        try:
            from google.genai import types

            client = self._get_client()
            prompt = (
                f"Recognized ISL glosses in order: {json.dumps(glosses)}\n"
                "Return JSON with keys: recognizedGlosses (list of strings), "
                "englishSentence (string), uncertainParts (list of strings), "
                "requiresClarification (boolean)."
            )
            resp = client.models.generate_content(
                model=settings.gemini_model,
                contents=prompt,
                config=types.GenerateContentConfig(
                    system_instruction=GLOSS_TO_ENGLISH_SYSTEM_PROMPT_V1,
                    response_mime_type="application/json",
                    temperature=0.1,
                ),
            )
            parsed = json.loads(resp.text or "{}")
            result = GlossToEnglishResponse(
                recognizedGlosses=parsed.get("recognizedGlosses", glosses),
                englishSentence=str(parsed.get("englishSentence", "")).strip()
                or self.gloss_to_english_local(glosses, request_id).englishSentence,
                uncertainParts=list(parsed.get("uncertainParts", [])),
                requiresClarification=bool(parsed.get("requiresClarification", False)),
                source="gemini",
                request_id=request_id,
            )
            self._cache[cache_key] = result
            return result
        except Exception as exc:
            self._last_error = str(exc)
            # Backoff for 30s on quota/network error
            self._cooldown_until = time.time() + 30.0
            logger.warning("Gemini gloss_to_english fallback triggered: %s", type(exc).__name__)
            return self.gloss_to_english_local(glosses, request_id)

    def english_to_isl(
        self,
        text: str,
        supported_glosses: list[str],
        use_cloud_ai: bool = False,
    ) -> EnglishToIslResponse:
        local_res = self._english_to_isl_local(text, supported_glosses)
        if not (use_cloud_ai and self.is_configured()):
            return local_res
        if time.time() < self._cooldown_until:
            return local_res

        cache_key = f"e2i:{text.strip().lower()}:{len(supported_glosses)}"
        if cache_key in self._cache:
            return self._cache[cache_key]

        try:
            from google.genai import types

            client = self._get_client()
            prompt = (
                f"English text: {json.dumps(text)}\n"
                f"Supported ISL glosses: {json.dumps(supported_glosses)}\n"
                "Return JSON with keys: sourceText (string), glosses (list of supported glosses), "
                "nonManualMarkers (list of strings), unsupportedWords (list of strings), "
                "needsReview (boolean)."
            )
            resp = client.models.generate_content(
                model=settings.gemini_model,
                contents=prompt,
                config=types.GenerateContentConfig(
                    system_instruction=ENGLISH_TO_ISL_SYSTEM_PROMPT_V1,
                    response_mime_type="application/json",
                    temperature=0.1,
                ),
            )
            parsed = json.loads(resp.text or "{}")
            supported_set = {g.lower(): g for g in supported_glosses}
            valid_glosses: list[str] = []
            extra_unsupported: list[str] = list(parsed.get("unsupportedWords", []))
            for g in parsed.get("glosses", []):
                key = str(g).strip().lower()
                if key in supported_set:
                    valid_glosses.append(supported_set[key])
                else:
                    extra_unsupported.append(str(g))

            result = EnglishToIslResponse(
                sourceText=text,
                glosses=valid_glosses,
                nonManualMarkers=list(parsed.get("nonManualMarkers", [])),
                unsupportedWords=extra_unsupported,
                needsReview=bool(parsed.get("needsReview", len(extra_unsupported) > 0)),
                source="gemini",
            )
            self._cache[cache_key] = result
            return result
        except Exception as exc:
            self._last_error = str(exc)
            self._cooldown_until = time.time() + 30.0
            logger.warning("Gemini english_to_isl fallback triggered: %s", type(exc).__name__)
            return local_res

    def _english_to_isl_local(self, text: str, supported_glosses: list[str]) -> EnglishToIslResponse:
        # Deterministic phrase & token matcher against verified supported vocabulary
        supported_map = {g.lower(): g for g in supported_glosses}
        phrase_aliases = {
            "good morning": "goodmorning",
            "thank you": "thankyou",
            "thanks": "thankyou",
            "hi": "hello",
            "phone": "cellphone",
            "mobile": "cellphone",
            "big": "biglarge",
            "large": "biglarge",
            "small": "smalllittle",
            "little": "smalllittle",
            "shop": "storeorshop",
            "store": "storeorshop",
            "train ticket": "trainticket",
            "ticket": "trainticket",
            "t-shirt": "tshirt",
            "tshirt": "tshirt",
            "you": "youplural",
            "me": "i",
            "my": "i",
            "dad": "father",
            "home": "house",
        }
        cleaned = "".join(ch if ch.isalnum() or ch.isspace() else " " for ch in text.lower())
        for phrase, target in phrase_aliases.items():
            if target in supported_map:
                cleaned = re.sub(rf"\b{re.escape(phrase)}\b", f" {target} ", cleaned)

        tokens = [t for t in cleaned.split() if t]
        stop_words = {"is", "am", "are", "the", "a", "an", "to", "for", "of", "and", "in", "on"}
        glosses: list[str] = []
        unsupported: list[str] = []
        for tok in tokens:
            if tok in supported_map:
                glosses.append(supported_map[tok])
            elif tok not in stop_words:
                unsupported.append(tok)

        return EnglishToIslResponse(
            sourceText=text,
            glosses=glosses,
            nonManualMarkers=[],
            unsupportedWords=unsupported,
            needsReview=len(unsupported) > 0,
            source="local",
        )


def _pretty_gloss(gloss: str) -> str:
    mapping = {
        "goodmorning": "good morning",
        "thankyou": "thank you",
        "biglarge": "big",
        "smalllittle": "small",
        "storeorshop": "store",
        "trainticket": "train ticket",
        "youplural": "you",
        "tshirt": "t-shirt",
    }
    return mapping.get(gloss.lower(), gloss.lower())
