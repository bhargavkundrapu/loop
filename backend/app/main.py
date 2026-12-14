"""LOOP 2.0 FastAPI backend application."""

from __future__ import annotations

import json
import struct
import time
from contextlib import asynccontextmanager
from typing import Any

import numpy as np
from fastapi import FastAPI, HTTPException, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from app.api.vocabulary import build_vocabulary_registry
from app.avatar.motion_planner import get_motion_clip, list_avatar_motions
from app.config import settings
from app.database.sqlite_store import SQLiteStore
from app.learning.assessment import evaluate_practice_motion
from app.recognition.engine import RecognitionEngine
from app.recognition.stabilization import (
    PredictionStabilizer,
    PredictionState,
    StabilizationConfig,
)
from app.recognition.streaming import LandmarkFrame, TemporalLandmarkBuffer
from app.schemas.api import (
    DisambiguateSignRequest,
    DisambiguateSignResponse,
    EnglishToIslRequest,
    EnglishToIslResponse,
    GlossToEnglishRequest,
    GlossToEnglishResponse,
    HistoryEntryCreate,
    PracticeEvaluateRequest,
    PracticeEvaluateResponse,
    PracticeStartRequest,
)
from app.translation.gemini_service import GeminiTranslationService

engine = RecognitionEngine()
translator = GeminiTranslationService()
store = SQLiteStore(settings.resolve_path(settings.db_path))


@asynccontextmanager
async def lifespan(_app: FastAPI):
    model_path = settings.resolve_path(settings.model_path)
    manifest_path = settings.resolve_path(settings.model_manifest_path)
    engine.load_model(model_path, manifest_path)
    yield


app = FastAPI(
    title="LOOP 2.0 API",
    description="Bidirectional Indian Sign Language translation and learning platform API",
    version="0.1.0",
    lifespan=lifespan,
)

allowed_origins = [
    settings.frontend_origin,
    "http://localhost:5173",
    "http://127.0.0.1:5173",
]
app.add_middleware(
    CORSMiddleware,
    allow_origins=list(dict.fromkeys(allowed_origins)),
    allow_origin_regex=r"^https://.*\.(onrender\.com|vercel\.app)$",
    allow_credentials=True,
    allow_methods=["GET", "POST", "DELETE", "OPTIONS"],
    allow_headers=["*"],
)


def _get_vocabulary() -> list[dict[str, Any]]:
    return build_vocabulary_registry(engine.get_supported_signs())


@app.get("/api/health")
def health() -> dict[str, Any]:
    return {
        "status": "ok",
        "app": settings.app_name,
        "modelLoaded": engine.loaded,
        "cloudAiEnabled": translator.is_configured(),
        "timestampMs": int(time.time() * 1000),
    }


@app.get("/api/model/status")
def model_status() -> dict[str, Any]:
    return {
        **engine.health_check(),
        "manifest": engine.manifest if engine.loaded else None,
        "config": {
            "recognitionIntervalMs": settings.recognition_interval_ms,
            "confidenceThreshold": settings.confidence_threshold,
            "stabilityCount": settings.stability_count,
            "releaseDurationMs": settings.release_duration_ms,
            "maxWindowFrames": settings.max_window_frames,
        },
    }


@app.get("/api/model/vocabulary")
def model_vocabulary() -> dict[str, Any]:
    signs = engine.get_supported_signs()
    return {
        "count": len(signs),
        "signs": signs,
        "modelLoaded": engine.loaded,
    }


@app.get("/api/dictionary")
def get_dictionary(category: str | None = None, q: str | None = None) -> dict[str, Any]:
    items = _get_vocabulary()
    if category and category != "all":
        items = [i for i in items if i["category"] == category]
    if q:
        ql = q.strip().lower()
        items = [
            i
            for i in items
            if ql in i["gloss"].lower()
            or ql in i["englishMeaning"].lower()
            or ql in i["description"].lower()
        ]
    return {
        "total": len(items),
        "recognitionSupportedCount": sum(1 for i in items if i["recognitionSupported"]),
        "avatarSupportedCount": sum(1 for i in items if i["avatarSupported"]),
        "items": items,
    }


@app.get("/api/dictionary/{sign_id}")
def get_dictionary_item(sign_id: str) -> dict[str, Any]:
    for item in _get_vocabulary():
        if item["id"] == sign_id or item["gloss"] == sign_id:
            return item
    raise HTTPException(status_code=404, detail="Sign not found in vocabulary")


@app.post("/api/translate/gloss-to-english", response_model=GlossToEnglishResponse)
def translate_gloss_to_english(req: GlossToEnglishRequest) -> GlossToEnglishResponse:
    return translator.gloss_to_english(
        glosses=req.glosses,
        request_id=req.request_id,
        use_cloud_ai=req.use_cloud_ai,
    )


@app.post("/api/translate/english-to-isl", response_model=EnglishToIslResponse)
def translate_english_to_isl(req: EnglishToIslRequest) -> EnglishToIslResponse:
    return translator.english_to_isl(
        text=req.text,
        supported_glosses=engine.get_supported_signs() or [i["gloss"] for i in _get_vocabulary()],
        use_cloud_ai=req.use_cloud_ai,
    )


@app.post("/api/translate/disambiguate-sign", response_model=DisambiguateSignResponse)
def disambiguate_sign(req: DisambiguateSignRequest) -> DisambiguateSignResponse:
    return translator.disambiguate_sign(
        candidates=req.candidates,
        geometry_summary=req.geometrySummary,
        use_cloud_ai=req.use_cloud_ai,
    )


@app.get("/api/avatars")
def get_avatars() -> dict[str, Any]:
    return {
        "avatars": [
            {
                "id": "loop_default_vrm",
                "name": "Aarav / Ananya (Procedural VRM-Ready)",
                "style": "neutral",
                "license": "MIT",
                "supportedMotions": list_avatar_motions(),
                "note": "Uses verified keyframed bone rotations; drop custom .vrm models into apps/web/public/avatars/ to customize.",
            }
        ],
        "supportedMotions": list_avatar_motions(),
    }


@app.get("/api/motions/{gloss}")
def get_motion(gloss: str) -> dict[str, Any]:
    clip = get_motion_clip(gloss)
    if clip is None:
        raise HTTPException(
            status_code=404,
            detail=f"No verified 3D motion clip available for '{gloss}'.",
        )
    return clip


@app.post("/api/practice/start")
def practice_start(req: PracticeStartRequest) -> dict[str, Any]:
    item = next(
        (i for i in _get_vocabulary() if i["id"] == req.signId or i["gloss"] == req.signId),
        None,
    )
    if not item:
        raise HTTPException(status_code=404, detail="Sign not found")
    return {
        "sign": item,
        "motionClip": get_motion_clip(item["gloss"]),
        "recognitionSupported": item["recognitionSupported"],
    }


@app.post("/api/practice/evaluate", response_model=PracticeEvaluateResponse)
def practice_evaluate(req: PracticeEvaluateRequest) -> PracticeEvaluateResponse:
    item = next(
        (i for i in _get_vocabulary() if i["id"] == req.signId or i["gloss"] == req.signId),
        None,
    )
    if not item:
        raise HTTPException(status_code=404, detail="Sign not found")

    arr = np.asarray(req.sequence, dtype=np.float32)
    if arr.ndim != 2 or arr.shape[1] != 134:
        raise HTTPException(status_code=422, detail="Sequence must have shape (T, 134)")

    model_recognized = False
    recognized_gloss: str | None = None
    model_score = 0.0

    if engine.loaded and item["recognitionSupported"]:
        pred = engine.predict(arr)
        recognized_gloss = pred["gloss"]
        model_score = float(pred["score"])
        model_recognized = model_score >= 0.50

    ref_arr = (
        np.asarray(req.referenceSequence, dtype=np.float32)
        if req.referenceSequence is not None
        else None
    )
    assessment = evaluate_practice_motion(
        user_seq=arr,
        target_gloss=item["gloss"],
        model_recognized=model_recognized,
        recognized_gloss=recognized_gloss,
        model_score=model_score,
        reference_seq=ref_arr,
    )
    store.log_practice(item["id"], item["gloss"], model_score, assessment["feedback"])
    return PracticeEvaluateResponse(
        signId=item["id"],
        gloss=item["gloss"],
        modelRecognized=model_recognized,
        recognizedGloss=recognized_gloss,
        modelScore=round(model_score, 4),
        dtwDistance=assessment["dtwDistance"],
        feedback=assessment["feedback"],
        detailedAssessmentAvailable=assessment["detailedAssessmentAvailable"],
    )


@app.get("/api/practice/progress")
def practice_progress() -> dict[str, Any]:
    return {"items": store.get_practice_summary()}


@app.get("/api/history")
def list_history() -> dict[str, Any]:
    return {"items": store.list_history()}


@app.post("/api/history")
def create_history(req: HistoryEntryCreate) -> dict[str, Any]:
    if not req.consentGiven and not settings.save_conversation_history:
        raise HTTPException(
            status_code=403,
            detail="History saving requires explicit user consent or SAVE_CONVERSATION_HISTORY=true",
        )
    return store.add_history(req.glosses, req.englishSentence, req.direction)


@app.delete("/api/history/{entry_id}")
def delete_history_item(entry_id: str) -> dict[str, Any]:
    deleted = store.delete_history(entry_id)
    if not deleted:
        raise HTTPException(status_code=404, detail="History entry not found")
    return {"deleted": True, "id": entry_id}


@app.delete("/api/history")
def clear_history() -> dict[str, Any]:
    count = store.clear_history()
    return {"deletedCount": count}


def _origin_allowed(ws: WebSocket) -> bool:
    origin = ws.headers.get("origin")
    if not origin:
        return True
    return (
        origin in allowed_origins
        or origin.startswith("http://localhost:")
        or origin.startswith("http://127.0.0.1:")
        or origin.endswith(".onrender.com")
        or origin.endswith(".vercel.app")
    )


@app.websocket("/ws/recognition")
async def ws_recognition(ws: WebSocket) -> None:
    if not _origin_allowed(ws):
        await ws.close(code=1008)
        return
    await ws.accept()

    buf = TemporalLandmarkBuffer(max_frames=settings.max_window_frames, window_ms=2400)
    stabilizer = PredictionStabilizer(
        StabilizationConfig(
            confidence_threshold=settings.confidence_threshold,
            stability_count=settings.stability_count,
            release_duration_ms=settings.release_duration_ms,
        )
    )
    last_infer_ms = 0

    try:
        if not engine.loaded:
            await ws.send_json(
                {
                    "type": "status",
                    "state": PredictionState.MODEL_NOT_AVAILABLE.value,
                    "detail": engine.load_error or "ISL model not loaded",
                }
            )
        else:
            await ws.send_json(
                {
                    "type": "status",
                    "state": PredictionState.INITIALIZING.value,
                    "modelVersion": engine.manifest.get("model_version"),
                    "nClasses": len(engine.labels),
                }
            )

        while True:
            msg = await ws.receive()
            if msg["type"] == "websocket.disconnect":
                break

            seq = 0
            ts_ms = int(time.time() * 1000)
            has_hands = False
            features: np.ndarray | None = None

            if "bytes" in msg and msg["bytes"] is not None:
                raw = msg["bytes"]
                # Binary protocol: 12-byte header (uint32 seq, uint32 ts_low, uint32 flags) + 134 * float32 = 548 bytes
                if len(raw) == 548:
                    seq, _ts_low, flags = struct.unpack("<III", raw[:12])
                    ts_ms = int(time.time() * 1000)
                    has_hands = bool(flags & 1)
                    features = np.frombuffer(raw[12:], dtype="<f4").copy()
                elif len(raw) == 536:
                    features = np.frombuffer(raw, dtype="<f4").copy()
                    has_hands = bool(~np.isnan(features[50:]).all())
                else:
                    await ws.send_json({"type": "error", "detail": f"Invalid binary frame size {len(raw)}"})
                    continue
            elif "text" in msg and msg["text"] is not None:
                try:
                    data = json.loads(msg["text"])
                except json.JSONDecodeError:
                    await ws.send_json({"type": "error", "detail": "Invalid JSON"})
                    continue

                mtype = data.get("type")
                if mtype == "ping":
                    await ws.send_json({"type": "pong", "clientTs": data.get("clientTs")})
                    continue
                if mtype == "reset":
                    buf.clear()
                    stabilizer.reset()
                    await ws.send_json({"type": "status", "state": PredictionState.INITIALIZING.value})
                    continue
                if mtype != "landmarks":
                    continue

                seq = int(data.get("sequence", 0))
                ts_ms = int(data.get("timestampMs", ts_ms))
                has_hands = bool(data.get("hasHands", False))
                raw_feats = data.get("features", [])
                if len(raw_feats) != 134:
                    await ws.send_json({"type": "error", "detail": "Expected 134 features"})
                    continue
                features = np.array(
                    [np.nan if v is None else float(v) for v in raw_feats], dtype=np.float32
                )

            if features is None:
                continue

            now_ms = int(time.time() * 1000)
            # Edge case #11: discard stale burst frames (> 600ms old) for real epoch timestamps
            prediction_age_ms = max(0, now_ms - ts_ms) if ts_ms > 1_000_000_000_000 else 0
            if prediction_age_ms > 600:
                continue

            if not engine.loaded:
                await ws.send_json(
                    {
                        "type": "prediction",
                        "sequence": seq,
                        "state": PredictionState.MODEL_NOT_AVAILABLE.value,
                        "gloss": None,
                        "modelScore": 0.0,
                        "inferenceMs": 0.0,
                        "modelVersion": None,
                        "isNewConfirmation": False,
                        "predictionAgeMs": prediction_age_ms,
                    }
                )
                continue

            hand_count = int(not np.isnan(features[50:92]).all()) + int(
                not np.isnan(features[92:134]).all()
            )
            buf.append(
                LandmarkFrame(
                    sequence=seq,
                    timestamp_ms=ts_ms,
                    features=features,
                    has_hands=has_hands,
                    hand_count=hand_count,
                )
            )

            if now_ms - last_infer_ms < settings.recognition_interval_ms:
                continue
            last_infer_ms = now_ms

            if not buf.has_recent_hands(ts_ms, grace_ms=600):
                res = stabilizer.update_no_hands(ts_ms)
                await ws.send_json(
                    {
                        "type": "prediction",
                        "sequence": seq,
                        **res,
                        "inferenceMs": 0.0,
                        "modelVersion": engine.manifest.get("model_version"),
                        "queueSize": len(buf),
                        "predictionAgeMs": prediction_age_ms,
                    }
                )
                continue

            if len(buf) < stabilizer.config.min_observation_frames:
                res = stabilizer.update_observing(ts_ms)
                await ws.send_json(
                    {
                        "type": "prediction",
                        "sequence": seq,
                        **res,
                        "inferenceMs": 0.0,
                        "modelVersion": engine.manifest.get("model_version"),
                        "queueSize": len(buf),
                        "predictionAgeMs": prediction_age_ms,
                    }
                )
                continue

            # Edge case #2: resting hands in-frame -> enter idle/ready & unlock repetition
            if buf.recent_wrist_velocity(ts_ms, window_ms=300) < stabilizer.config.idle_velocity_threshold:
                res = stabilizer.update_idle(ts_ms)
                await ws.send_json(
                    {
                        "type": "prediction",
                        "sequence": seq,
                        **res,
                        "inferenceMs": 0.0,
                        "modelVersion": engine.manifest.get("model_version"),
                        "queueSize": len(buf),
                        "predictionAgeMs": prediction_age_ms,
                    }
                )
                continue

            pred = engine.predict(buf.to_array())
            res = stabilizer.update_prediction(
                gloss=pred["gloss"],
                score=pred["score"],
                top_candidates=pred["top_candidates"],
                timestamp_ms=ts_ms,
            )
            # Edge case #1: trim Sign-1 frames immediately on new confirmation
            if res.get("isNewConfirmation"):
                buf.trim_after_confirmation(ts_ms, keep_ms=250)

            await ws.send_json(
                {
                    "type": "prediction",
                    "sequence": seq,
                    **res,
                    "inferenceMs": pred["inference_ms"],
                    "modelVersion": pred["model_version"],
                    "queueSize": len(buf),
                    "predictionAgeMs": prediction_age_ms,
                }
            )
    except WebSocketDisconnect:
        pass


# Serve built Vite frontend when running as a single-service deployment (e.g., Render)
_WEB_DIST = settings.resolve_path("apps/web/dist")
if _WEB_DIST.is_dir():
    _ASSETS_DIR = _WEB_DIST / "assets"
    if _ASSETS_DIR.is_dir():
        app.mount("/assets", StaticFiles(directory=str(_ASSETS_DIR)), name="assets")

    @app.get("/{full_path:path}", include_in_schema=False)
    def serve_spa(full_path: str):
        candidate = _WEB_DIST / full_path
        if full_path and candidate.is_file():
            return FileResponse(str(candidate))
        return FileResponse(str(_WEB_DIST / "index.html"))


@app.websocket("/ws/practice")
async def ws_practice(ws: WebSocket) -> None:
    if not _origin_allowed(ws):
        await ws.close(code=1008)
        return
    await ws.accept()
    buf = TemporalLandmarkBuffer(max_frames=settings.max_window_frames, window_ms=3000)
    try:
        while True:
            data = await ws.receive_json()
            mtype = data.get("type")
            if mtype == "ping":
                await ws.send_json({"type": "pong", "clientTs": data.get("clientTs")})
            elif mtype == "reset":
                buf.clear()
                await ws.send_json({"type": "reset_ok"})
            elif mtype == "landmarks":
                raw_feats = data.get("features", [])
                if len(raw_feats) == 134:
                    feats = np.array(
                        [np.nan if v is None else float(v) for v in raw_feats], dtype=np.float32
                    )
                    buf.append(
                        LandmarkFrame(
                            sequence=int(data.get("sequence", 0)),
                            timestamp_ms=int(data.get("timestampMs", time.time() * 1000)),
                            features=feats,
                            has_hands=bool(data.get("hasHands", False)),
                        )
                    )
                if engine.loaded and len(buf) >= 12:
                    pred = engine.predict(buf.to_array())
                    await ws.send_json({"type": "practice_prediction", **pred})
    except WebSocketDisconnect:
        pass


# Serve built Vite frontend when running as a single-service deployment (e.g., Render)
_WEB_DIST = settings.resolve_path("apps/web/dist")
if _WEB_DIST.is_dir():
    _ASSETS_DIR = _WEB_DIST / "assets"
    if _ASSETS_DIR.is_dir():
        app.mount("/assets", StaticFiles(directory=str(_ASSETS_DIR)), name="assets")

    @app.get("/{full_path:path}", include_in_schema=False)
    def serve_spa(full_path: str):
        candidate = _WEB_DIST / full_path
        if full_path and candidate.is_file():
            return FileResponse(str(candidate))
        return FileResponse(str(_WEB_DIST / "index.html"))
