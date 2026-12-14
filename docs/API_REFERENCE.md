# LOOP 2.0 — API Reference

## REST Endpoints
- `GET /api/health` — Backend health, model load status, and cloud AI status.
- `GET /api/model/status` — Loaded model metadata, manifest, and stabilization config.
- `GET /api/model/vocabulary` — List of supported recognition glosses.
- `GET /api/dictionary?category=&q=` — Searchable ISL vocabulary registry.
- `GET /api/dictionary/{id}` — Single sign details.
- `POST /api/translate/gloss-to-english` — Converts confirmed glosses to English (local deterministic fallback or optional Gemini).
- `POST /api/translate/english-to-isl` — Converts English text to constrained supported ISL glosses.
- `GET /api/avatars` — Available avatar configurations and supported motions.
- `GET /api/motions/{gloss}` — Verified VRM bone-rotation keyframes for a gloss.
- `POST /api/practice/start` — Starts practice session metadata for a sign.
- `POST /api/practice/evaluate` — Evaluates recorded `(T, 134)` landmark sequence using recognition + DTW/motion features.
- `GET /api/practice/progress` — Practice summary from SQLite.
- `GET /api/history`, `POST /api/history`, `DELETE /api/history/{id}`, `DELETE /api/history` — Local conversation history CRUD.

## WebSocket Endpoints
- `WS /ws/recognition` — Accepts binary 548-byte frames (`<III` header + 134 `float32`) or JSON `landmarks`/`ping`/`reset` messages. Streams typed `prediction` / `status` / `pong` JSON responses.
- `WS /ws/practice` — Live practice landmark stream.
