# LOOP 2.0 — Model Card

## Primary Recognition Model
- **Model:** `include50_no_cnn_transformer_small.pth`
- **Source:** [AI4Bharat/INCLUDE](https://github.com/AI4Bharat/INCLUDE)
- **License:** MIT
- **Language:** Indian Sign Language (ISL) — 50 isolated sign classes
- **Architecture:** Linear(134 -> 256) + PositionEmbedding(max_len=256) + 2x BertLayer(hidden=256, heads=4) + MaxPool + Linear(256 -> 50)
- **Input Schema:** `(T, 134)` float32 per frame: 25 upper-body pose `(x, y)` + 21 hand1 `(x, y)` + 21 hand2 `(x, y)`, linearly interpolated for missing (`NaN`) frames, scaled by `x * 1920`, `y * 1080`, and padded/sampled to `T = 169`.

## Known Limitations
- Trained on isolated sign clips from the INCLUDE-50 dataset; continuous signing is segmented via a sliding-window buffer and stabilization state machine.
- Softmax outputs are uncalibrated model scores, not calibrated real-world accuracy probabilities.
- Performance depends on camera framing (upper body and both hands visible) and lighting.
