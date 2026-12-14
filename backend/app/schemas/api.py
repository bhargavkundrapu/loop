"""Pydantic schemas for LOOP API contracts."""

from __future__ import annotations

from typing import Any
from pydantic import BaseModel, Field


class GlossToEnglishRequest(BaseModel):
    glosses: list[str] = Field(default_factory=list, max_length=64)
    request_id: int = 0
    use_cloud_ai: bool = False


class GlossToEnglishResponse(BaseModel):
    recognizedGlosses: list[str]
    englishSentence: str
    uncertainParts: list[str] = Field(default_factory=list)
    requiresClarification: bool = False
    source: str = "local"
    request_id: int = 0


class EnglishToIslRequest(BaseModel):
    text: str = Field(..., min_length=1, max_length=500)
    use_cloud_ai: bool = False


class EnglishToIslResponse(BaseModel):
    sourceText: str
    glosses: list[str]
    nonManualMarkers: list[str] = Field(default_factory=list)
    unsupportedWords: list[str] = Field(default_factory=list)
    needsReview: bool = False
    source: str = "local"


class HistoryEntryCreate(BaseModel):
    glosses: list[str]
    englishSentence: str
    direction: str = "isl_to_english"
    consentGiven: bool = False


class HistoryEntry(BaseModel):
    id: str
    createdAt: str
    glosses: list[str]
    englishSentence: str
    direction: str


class PracticeStartRequest(BaseModel):
    signId: str


class PracticeEvaluateRequest(BaseModel):
    signId: str
    sequence: list[list[float]] = Field(..., min_length=1, max_length=250)
    referenceSequence: list[list[float]] | None = None


class PracticeEvaluateResponse(BaseModel):
    signId: str
    gloss: str
    modelRecognized: bool
    recognizedGloss: str | None = None
    modelScore: float = 0.0
    dtwDistance: float | None = None
    feedback: list[str]
    detailedAssessmentAvailable: bool


class DisambiguateSignRequest(BaseModel):
    candidates: list[dict[str, Any]] = Field(default_factory=list, max_length=10)
    geometrySummary: dict[str, Any] = Field(default_factory=dict)
    use_cloud_ai: bool = False


class DisambiguateSignResponse(BaseModel):
    gloss: str | None = None
    confident: bool = False
    reason: str = ""
    source: str = "local"
