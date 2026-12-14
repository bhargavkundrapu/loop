# LOOP 2.0 — Architecture

## Pipeline Overview
```
Webcam (Browser, mirrored preview)
  -> MediaPipe Tasks Vision (PoseLandmarker + HandLandmarker, non-mirrored coords)
  -> Compact Binary WebSocket Frame (548 bytes: 12B header + 134 float32 landmarks)
  -> FastAPI /ws/recognition (Connection-scoped TemporalLandmarkBuffer, 2.4s / <=169 frames)
  -> AI4Bharat/INCLUDE Transformer Small (PyTorch CPU, 134 -> 256 -> 2 BertLayers -> 50 ISL classes)
  -> PredictionStabilizer (Confidence >= 0.80, Top-2 Margin >= 0.12, Stability >= 3, Release >= 350ms)
  -> Live Sign Output (Provisional vs Confirmed) + Local/Gemini English Sentence
  -> English-to-ISL Reply -> Verified Keyframed 3D Avatar (@pixiv/three-vrm / Three.js)
```

## Security & Privacy Boundaries
- Raw camera video is **never** uploaded to the backend or external cloud AI services.
- Only 134-float landmark vectors are transmitted over `ws://127.0.0.1:8000/ws/recognition`.
- Optional Gemini API calls send **only** confirmed text glosses or typed English replies when `ENABLE_CLOUD_AI=true` and the user enables Cloud AI in Settings.
- Local SQLite conversation history requires explicit user action (`Save`) and consent.
