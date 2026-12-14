# LOOP 2.0 — Research & Feasibility Report

**Date:** 2026-12-13  
**Phase:** Phase 0 — Research and Feasibility

## 1. Summary & Selected Primary Recognition Engine

After inspecting all candidate Indian Sign Language (ISL) repositories, **AI4Bharat/INCLUDE** (`include50_no_cnn_transformer_small.pth` / `include_no_cnn_transformer_small.pth`) is selected as the **primary recognition engine** for the LOOP MVP.

### Why AI4Bharat/INCLUDE was selected
1. **Verified, downloadable pretrained weights:** Unlike `islkit` (which has no downloadable `.pt` checkpoint in its GitHub repo or releases and requires Python 3.12), `AI4Bharat/INCLUDE` provides 6 verified, directly downloadable `.pth` checkpoints on Weights & Biases (`api.wandb.ai`).
2. **MIT License:** Permissive open-source license (`MIT`) compatible with LOOP.
3. **Genuine ISL dataset:** Trained on the **INCLUDE** dataset (Indian Sign Language, recorded with deaf signers in India — NOT ASL).
4. **Lightweight CPU inference:** The `TransformerConfig(size="small")` architecture (2 BertLayers, hidden_size=256, 4 attention heads, ~45.5 MB checkpoint) runs comfortably on local CPU without GPU.
5. **Clean landmark-based input:** Takes 67 2D keypoints per frame (`25 upper-body pose + 21 hand1 + 21 hand2 = 134` floats), compatible with MediaPipe landmark extraction in the browser or backend.

---

## 2. Repository Inspection Matrix

| Repository | Exists | License | Pretrained Weights Available? | Runtime / Python | Notes & Blockers |
| :--- | :---: | :--- | :--- | :--- | :--- |
| [AI4Bharat/INCLUDE](https://github.com/AI4Bharat/INCLUDE) | Yes | MIT | **Yes** (6 `.pth` files via `pretrained_links.json` on WandB) | Python 3.10+, PyTorch, Transformers | **Selected.** `include50_no_cnn_transformer_small.pth` (45.5 MB, 50 signs) and `include_no_cnn_transformer_small.pth` (46.2 MB, 263 signs). |
| [jbrathwa/islkit](https://github.com/jbrathwa/islkit) | Yes | MIT | **No** (0 GitHub releases; `backbone.pt` not in repo) | Python `>=3.12,<3.13`, `mediapipe==0.10.18` | Incompatible with local Python 3.10.2 and no downloadable weights. Design principles (confidence decline, frozen label map, geometric hand assignment) adopted. |
| [Exploration-Lab/iSign](https://huggingface.co/datasets/Exploration-Lab/iSign) | Yes | Research / HF | Dataset only (large sentence-level corpus) | Python | Too large for automatic download in MVP; reserved for future sentence-level research. |
| [djdhairya/Real-Time-ISL](https://github.com/djdhairya/Real-Time-Indian-Sign-Language-ISL-to-English-Translator) | Yes | MIT | Needs repo-level verification | Python, TensorFlow/PyTorch | Student/major project; secondary reference. |
| [Subiksha-Anand/Echosign](https://github.com/Subiksha-Anand/Echosign) | Yes | None specified | Not verified | Python | No license specified; architectural reference only. |
| [IIITH-Research/SignPlug](https://github.com/IIITH-Research/SignPlug) | Yes | None specified | Research pipeline (SMPL-X / BVH) | Python / JS | No explicit license; studied for SLERP quaternion interpolation and keyframe blending concepts. |
| [mitarthpathak/yap-render](https://github.com/mitarthpathak/yap-render) | Yes | None specified | Reference only | Web | No explicit license; reference only. |
| [spectre900/Sign-Kit](https://github.com/spectre900/Sign-Kit-An-Avatar-based-ISL-Toolkit) | Yes | None specified | JS bone rotations (no license) | MERN / Three.js | No explicit license; cannot copy animation files directly without license clarity. |
| [google-ai-edge/mediapipe](https://github.com/google-ai-edge/mediapipe) | Yes | Apache-2.0 | Yes (`@mediapipe/tasks-vision`) | JS / Python | Used for browser-side Pose + Hand landmark extraction. |

---

## 3. Selected Model Technical Specification (`AI4Bharat/INCLUDE`)

### Downloadable Pretrained Checkpoints (Verified HTTP 206 Range GET)
- `include50_no_cnn_transformer_small.pth` (50 signs): `https://api.wandb.ai/files/abdur-ai4bharat/include50-no-cnn/11d20bb9/augs_transformer.pth` (45,573,973 bytes)
- `include50_no_cnn_transformer_large.pth` (50 signs): `https://api.wandb.ai/files/abdur-ai4bharat/include50-no-cnn/u7wvdsi2/augs_transformer.pth` (204,493,621 bytes)
- `include_no_cnn_transformer_small.pth` (263 signs): `https://api.wandb.ai/files/abdur-ai4bharat/include-no-cnn/2kuznb3t/augs_transformer.pth` (46,230,805 bytes)

### Exact Input Feature Schema
- **Feature vector per frame:** `134` float32 values:
  - `pose`: 25 upper-body BlazePose landmarks × `(x, y)` = `50` floats (indices `0..24` of MediaPipe 33-landmark pose).
  - `hand1`: 21 hand landmarks × `(x, y)` = `42` floats.
  - `hand2`: 21 hand landmarks × `(x, y)` = `42` floats.
- **Hand slot assignment (`generate_keypoints.py`):** If only 1 hand is detected, it is assigned to `hand1` (left wrist, pose index 15) or `hand2` (right wrist, pose index 16) based on Euclidean distance to the pose wrists.
- **Missing landmark handling (`dataset.py` / `evaluate.py`):** Missing landmarks are represented as `NaN`, then linearly interpolated across the temporal window (`limit_direction="both"`), and all-NaN columns fall back to `0.0`.
- **Coordinate scaling:** Normalized MediaPipe `[0, 1]` coordinates are multiplied by `frame_width = 1920.0` (for `x`) and `frame_length = 1080.0` (for `y`).
- **Temporal length:** Sequences are zero-padded (or resampled/windowed) up to `max_frame_len` (`169` in `evaluate.py`, `200` in `dataset.py`, max position embeddings `256`).

### Known Limitations & Risks
1. **Isolated sign model:** `INCLUDE` is trained on isolated sign clips (1–4 seconds), not continuous unsegmented sentences. Continuous live recognition requires a sliding-window buffer, confidence gating, and duplicate suppression.
2. **Coordinate convention:** `INCLUDE` scales normalized coordinates by `1920x1080` without centering at the shoulder midpoint; camera framing and distance can affect scores.
3. **Model score vs. probability:** Softmax outputs are uncalibrated model scores, not calibrated real-world accuracy probabilities.
4. **3D Avatar ISL Motion Clips:** Neither `SignPlug` nor `Sign-Kit` carries an explicit open-source license on GitHub. Therefore, LOOP will implement a genuine `@pixiv/three-vrm` 3D avatar viewer with procedural/keyframed VRM bone-rotation clips for verified basic signs and clearly label any signs that only have reference descriptions or require licensed motion capture import.
