# LOOP 2.0 — Test & Benchmark Report

**Date:** 2026-12-13  
**Verification Script:** `.\scripts\check.ps1`

## 1. Automated Test Results

### Backend (`pytest -v`)
- **Result:** **14 passed**, 0 failed (4.76s)
- **Covered cases:**
  - `GET /api/health`
  - `RecognitionEngine.load_model` invalid path error reporting (`MODEL_NOT_AVAILABLE` behavior)
  - `GET /api/dictionary` (50+ INCLUDE-50 entries)
  - `POST /api/translate/gloss-to-english` local deterministic fallback
  - Gemini failure / quota exhaustion fallback to local deterministic builder
  - `POST /api/translate/english-to-isl` constrained vocabulary & unsupported word reporting
  - `GET/POST/DELETE /api/history` privacy consent enforcement (403 without consent) and CRUD
  - `POST /api/practice/evaluate` real motion feature evaluation
  - Stabilization: 5-second sign hold confirms once (`isNewConfirmation` once)
  - Stabilization: rapid switching between signs
  - Stabilization: intentional repetition via release-and-reentry (`release_duration_ms=350`)
  - Stabilization: low confidence and narrow top-2 margin rejection (`UNCERTAIN`)
  - WebSocket `/ws/recognition` ping/pong & invalid payload error handling
  - WebSocket concurrent client buffer isolation

### Frontend (`tsc -b && vite build` & `vitest run`)
- **TypeScript & Vite build:** Passed (0 errors, built in 5.07s)
- **Vitest (`vitest run`):** **3 passed**, 0 failed (1.74s)
  - Duplicate confirmation prevention in Zustand store
  - Undo and individual gloss removal
  - `HistoryPage` empty state rendering

## 2. Model Load & CPU Inference Benchmark
- **Model:** `ml/checkpoints/include50_no_cnn_transformer_small.pth` (45,573,973 bytes, 50 ISL classes)
- **Load time:** `3113.04 ms` on CPU
- **10-run CPU inference latency (45 frames × 134 features):**
  - Min: `7.04 ms`
  - Mean: `7.82 ms`
  - Max: `9.10 ms`

## 3. Known Testing Gaps
- Live webcam + human signer accuracy evaluation across multiple signers, lighting conditions, and backgrounds has not yet been executed in this automated environment (requires physical camera & signer).
- Playwright E2E browser tests were not run in this environment.
