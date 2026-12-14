"""Train a fast, distance- & position-invariant NormalizedBiGRU on INCLUDE-50 holistic parquets."""

from __future__ import annotations

import glob
import json
import sys
import time
from pathlib import Path

import numpy as np
import pyarrow.parquet as pq
import torch
import torch.nn as nn
from torch.utils.data import DataLoader, TensorDataset

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "backend"))

from app.recognition.engine import NormalizedBiGRU  # noqa: E402
from app.recognition.preprocessing import (  # noqa: E402
    FEATURE_DIM,
    TARGET_SEQ_LEN,
    normalize_raw_134_to_216,
)


def _normalize_gloss(name: str) -> str:
    return "".join(c for c in name if c.isalpha()).lower()


def _parquet_to_raw_134(path: str) -> np.ndarray:
    """Convert Kaggle INCLUDE holistic parquet to (T, 134) matching MediaPipeLandmarkExtractor."""
    df = pq.read_table(path, columns=["frame", "type", "landmark_index", "x", "y"]).to_pandas()
    frames = sorted(df["frame"].unique())
    t_len = len(frames)
    arr = np.full((t_len, 134), np.nan, dtype=np.float32)

    frame_to_idx = {f: i for i, f in enumerate(frames)}
    for t_name, grp in df.groupby("type"):
        if t_name == "pose":
            sub = grp[grp["landmark_index"] < 25]
            for row in sub.itertuples(index=False):
                fi = frame_to_idx[row.frame]
                idx = int(row.landmark_index)
                arr[fi, idx * 2] = row.x
                arr[fi, idx * 2 + 1] = row.y
        elif t_name == "left_hand":
            sub = grp[grp["landmark_index"] < 21]
            for row in sub.itertuples(index=False):
                fi = frame_to_idx[row.frame]
                idx = int(row.landmark_index)
                arr[fi, 50 + idx * 2] = row.x
                arr[fi, 50 + idx * 2 + 1] = row.y
        elif t_name == "right_hand":
            sub = grp[grp["landmark_index"] < 21]
            for row in sub.itertuples(index=False):
                fi = frame_to_idx[row.frame]
                idx = int(row.landmark_index)
                arr[fi, 92 + idx * 2] = row.x
                arr[fi, 92 + idx * 2 + 1] = row.y
    return arr


def _augment_raw_134(seq: np.ndarray, rng: np.random.Generator) -> np.ndarray:
    """Webcam-like spatial & temporal augmentation (no horizontal flip)."""
    out = seq.copy()
    t_len = len(out)
    # Temporal crop/speed jitter
    if t_len >= 12:
        start = int(rng.integers(0, max(1, int(t_len * 0.12))))
        end = t_len - int(rng.integers(0, max(1, int(t_len * 0.12))))
        if end - start >= 8:
            out = out[start:end]

    # Spatial scale + shift + mild rotation around (0.5, 0.5)
    scale = float(rng.uniform(0.82, 1.18))
    dx = float(rng.uniform(-0.08, 0.08))
    dy = float(rng.uniform(-0.08, 0.08))
    angle = float(rng.uniform(-0.14, 0.14))  # ~ +/- 8 deg
    c, s = np.cos(angle), np.sin(angle)

    xs = out[:, 0::2] - 0.5
    ys = out[:, 1::2] - 0.5
    rx = (xs * c - ys * s) * scale + 0.5 + dx
    ry = (xs * s + ys * c) * scale + 0.5 + dy
    out[:, 0::2] = rx
    out[:, 1::2] = ry
    return out


def main() -> None:
    rng = np.random.default_rng(42)
    torch.manual_seed(42)

    lm_path = ROOT / "ml" / "manifests" / "label_map_include50.json"
    with lm_path.open("r", encoding="utf-8") as f:
        label_map: dict[str, int] = json.load(f)
    labels = sorted(label_map.keys(), key=lambda k: label_map[k])

    parquets = glob.glob(str(ROOT / "ml" / "datasets" / "include_holistic" / "**" / "*.parquet"), recursive=True)
    by_class: dict[int, list[str]] = {i: [] for i in range(len(labels))}
    for p in parquets:
        g = _normalize_gloss(Path(p).parent.name)
        if g in label_map:
            by_class[label_map[g]].append(p)

    train_items: list[tuple[str, int]] = []
    val_items: list[tuple[str, int]] = []
    test_items: list[tuple[str, int]] = []

    for cls_id, paths in by_class.items():
        paths = sorted(paths)
        rng.shuffle(paths)
        n = len(paths)
        n_test = max(1, int(round(n * 0.12)))
        n_val = max(1, int(round(n * 0.12)))
        test_items.extend((p, cls_id) for p in paths[:n_test])
        val_items.extend((p, cls_id) for p in paths[n_test : n_test + n_val])
        train_items.extend((p, cls_id) for p in paths[n_test + n_val :])

    print(f"Split sizes -> Train: {len(train_items)}, Val: {len(val_items)}, Test: {len(test_items)}")
    print("Extracting normalized features (with 3x webcam augmentation on train)...")

    x_train, y_train = [], []
    for p, cid in train_items:
        raw = _parquet_to_raw_134(p)
        x_train.append(normalize_raw_134_to_216(raw, TARGET_SEQ_LEN))
        y_train.append(cid)
        for _ in range(3):
            aug = _augment_raw_134(raw, rng)
            x_train.append(normalize_raw_134_to_216(aug, TARGET_SEQ_LEN))
            y_train.append(cid)

    x_val = [normalize_raw_134_to_216(_parquet_to_raw_134(p), TARGET_SEQ_LEN) for p, _ in val_items]
    y_val = [cid for _, cid in val_items]
    x_test = [normalize_raw_134_to_216(_parquet_to_raw_134(p), TARGET_SEQ_LEN) for p, _ in test_items]
    y_test = [cid for _, cid in test_items]

    train_ds = TensorDataset(torch.from_numpy(np.stack(x_train)), torch.tensor(y_train, dtype=torch.long))
    val_x_t = torch.from_numpy(np.stack(x_val))
    val_y_t = torch.tensor(y_val, dtype=torch.long)
    test_x_t = torch.from_numpy(np.stack(x_test))
    test_y_t = torch.tensor(y_test, dtype=torch.long)

    train_loader = DataLoader(train_ds, batch_size=64, shuffle=True)
    model = NormalizedBiGRU(input_dim=FEATURE_DIM, hidden_dim=128, n_classes=len(labels), dropout=0.25)
    opt = torch.optim.AdamW(model.parameters(), lr=2e-3, weight_decay=1e-4)
    sched = torch.optim.lr_scheduler.CosineAnnealingLR(opt, T_max=35)
    criterion = nn.CrossEntropyLoss(label_smoothing=0.05)

    best_val_acc = 0.0
    best_state = None
    t0 = time.perf_counter()

    for epoch in range(1, 36):
        model.train()
        for bx, by in train_loader:
            opt.zero_grad()
            logits = model(bx)
            loss = criterion(logits, by)
            loss.backward()
            opt.step()
        sched.step()

        model.eval()
        with torch.no_grad():
            val_logits = model(val_x_t)
            val_acc = float((val_logits.argmax(dim=-1) == val_y_t).float().mean().item())
        if val_acc >= best_val_acc:
            best_val_acc = val_acc
            best_state = {k: v.cpu().clone() for k, v in model.state_dict().items()}
        if epoch % 5 == 0 or epoch == 1:
            print(f"Epoch {epoch:2d}/35 | Val Top-1: {val_acc*100:.1f}% (Best: {best_val_acc*100:.1f}%)")

    train_sec = round(time.perf_counter() - t0, 2)
    assert best_state is not None
    model.load_state_dict(best_state)
    model.eval()

    with torch.no_grad():
        test_logits = model(test_x_t)
        probs = torch.softmax(test_logits, dim=-1)
        preds = probs.argmax(dim=-1)
        top1 = float((preds == test_y_t).float().mean().item())
        top3_idx = probs.topk(3, dim=-1).indices
        top3 = float((top3_idx == test_y_t.unsqueeze(1)).any(dim=1).float().mean().item())

        # Macro F1
        f1s = []
        for c in range(len(labels)):
            tp = int(((preds == c) & (test_y_t == c)).sum().item())
            fp = int(((preds == c) & (test_y_t != c)).sum().item())
            fn = int(((preds != c) & (test_y_t == c)).sum().item())
            denom = 2 * tp + fp + fn
            f1s.append((2 * tp / denom) if denom > 0 else 0.0)
        macro_f1 = float(np.mean(f1s))

    # CPU single-sample latency benchmark
    sample = test_x_t[0:1]
    with torch.no_grad():
        _ = model(sample)
        times = []
        for _ in range(30):
            ts = time.perf_counter()
            _ = model(sample)
            times.append((time.perf_counter() - ts) * 1000.0)
    mean_ms = round(float(np.mean(times)), 2)

    print(f"\n=== Held-Out Test Results (Train time: {train_sec}s) ===")
    print(f"Test Top-1 Accuracy: {top1*100:.2f}%")
    print(f"Test Top-3 Accuracy: {top3*100:.2f}%")
    print(f"Test Macro F1:       {macro_f1:.4f}")
    print(f"CPU Inference (1x):  {mean_ms} ms")

    ckpt_path = ROOT / "ml" / "checkpoints" / "include50_normalized_bigru.pt"
    ckpt_path.parent.mkdir(parents=True, exist_ok=True)
    torch.save({"model": best_state}, ckpt_path)

    manifest = {
        "model_name": "include50_normalized_bigru",
        "source_repository": "https://github.com/AI4Bharat/INCLUDE (via MIT holistic landmarks)",
        "license": "MIT",
        "checkpoint_path": "ml/checkpoints/include50_normalized_bigru.pt",
        "architecture": "NormalizedBiGRU",
        "hidden_dim": 128,
        "n_classes": len(labels),
        "input_feature_dim": FEATURE_DIM,
        "expected_sequence_length": TARGET_SEQ_LEN,
        "class_labels": labels,
        "model_version": "include50-normalized-bigru-v1",
        "validation_results": {
            "train_clips": len(train_items),
            "val_clips": len(val_items),
            "test_clips": len(test_items),
            "val_top1": round(best_val_acc, 4),
            "test_top1": round(top1, 4),
            "test_top3": round(top3, 4),
            "test_macro_f1": round(macro_f1, 4),
            "cpu_inference_ms": mean_ms,
        },
        "known_limitations": [
            "Trained on 50 verified INCLUDE-50 ISL classes with body-centered & hand-local normalization.",
            "Clip-stratified split from INCLUDE holistic landmarks; live webcam accuracy depends on lighting and clear hand visibility.",
        ],
    }
    man_path = ROOT / "ml" / "manifests" / "include50_normalized_bigru_manifest.json"
    with man_path.open("w", encoding="utf-8") as f:
        json.dump(manifest, f, indent=2)
    print(f"Saved checkpoint: {ckpt_path} ({ckpt_path.stat().st_size} bytes)")
    print(f"Saved manifest:   {man_path}")


if __name__ == "__main__":
    main()
