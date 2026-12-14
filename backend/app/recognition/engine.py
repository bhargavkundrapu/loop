"""AI4Bharat/INCLUDE Transformer inference adapter (CPU)."""

from __future__ import annotations

import json
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import numpy as np
import torch
import torch.nn as nn
import torch.nn.functional as F

from app.recognition.preprocessing import (
    FEATURE_DIM,
    TARGET_SEQ_LEN,
    normalize_raw_134_to_216,
)


class PositionEmbedding(nn.Module):
    def __init__(self, config: _TransformerConfig) -> None:
        super().__init__()
        self.position_embeddings = nn.Embedding(
            config.max_position_embeddings, config.hidden_size
        )
        self.LayerNorm = nn.LayerNorm(config.hidden_size, eps=config.layer_norm_eps)
        self.dropout = nn.Dropout(config.hidden_dropout_prob)
        self.register_buffer(
            "position_ids", torch.arange(config.max_position_embeddings).expand((1, -1))
        )

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        seq_length = x.size(1)
        position_ids = self.position_ids[:, :seq_length]
        embeddings = x + self.position_embeddings(position_ids)
        embeddings = self.LayerNorm(embeddings)
        return self.dropout(embeddings)


@dataclass
class _TransformerConfig:
    size: str = "small"
    input_size: int = 134
    max_position_embeddings: int = 256
    layer_norm_eps: float = 1e-12
    hidden_dropout_prob: float = 0.1
    hidden_size: int = 256
    num_attention_heads: int = 4
    num_hidden_layers: int = 2
    model_config: Any = None

    def __post_init__(self) -> None:
        import transformers

        if self.size == "large":
            self.hidden_size = 512
            self.num_attention_heads = 8
            self.num_hidden_layers = 4
        else:
            self.hidden_size = 256
            self.num_attention_heads = 4
            self.num_hidden_layers = 2
        self.model_config = transformers.BertConfig(
            hidden_size=self.hidden_size,
            num_attention_heads=self.num_attention_heads,
            num_hidden_layers=self.num_hidden_layers,
            max_position_embeddings=self.max_position_embeddings,
            attn_implementation="eager",
        )


class IncludeTransformer(nn.Module):
    """Exact architecture matching AI4Bharat/INCLUDE models/transformer.py."""

    def __init__(self, config: _TransformerConfig, n_classes: int) -> None:
        super().__init__()
        import transformers

        self.l1 = nn.Linear(config.input_size, config.hidden_size)
        self.embedding = PositionEmbedding(config)
        self.layers = nn.ModuleList(
            [transformers.BertLayer(config.model_config) for _ in range(config.num_hidden_layers)]
        )
        self.l2 = nn.Linear(config.hidden_size, n_classes)

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        x = self.l1(x)
        x = self.embedding(x)
        for layer in self.layers:
            out = layer(x)
            x = out[0] if isinstance(out, tuple) else out
        x = torch.max(x, dim=1).values
        x = F.dropout(x, p=0.2, training=self.training)
        return self.l2(x)


class NormalizedBiGRU(nn.Module):
    """Lightweight distance- & position-invariant ISL sequence classifier (< 3 ms CPU)."""

    def __init__(
        self,
        input_dim: int = FEATURE_DIM,
        hidden_dim: int = 128,
        n_classes: int = 50,
        dropout: float = 0.25,
    ) -> None:
        super().__init__()
        self.proj = nn.Sequential(
            nn.Linear(input_dim, hidden_dim),
            nn.LayerNorm(hidden_dim),
            nn.GELU(),
            nn.Dropout(dropout),
        )
        self.gru = nn.GRU(
            hidden_dim,
            hidden_dim,
            num_layers=2,
            batch_first=True,
            bidirectional=True,
            dropout=dropout,
        )
        self.head = nn.Sequential(
            nn.Linear(hidden_dim * 4, hidden_dim),
            nn.ReLU(),
            nn.Dropout(dropout),
            nn.Linear(hidden_dim, n_classes),
        )

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        x = self.proj(x)
        out, _ = self.gru(x)
        mean_pool = out.mean(dim=1)
        max_pool = out.max(dim=1).values
        return self.head(torch.cat([mean_pool, max_pool], dim=-1))


class RecognitionEngine:
    """Adapter exposing load_model, get_supported_signs, preprocess, predict, health_check, get_model_metadata."""

    def __init__(self) -> None:
        self.model: nn.Module | None = None
        self.architecture: str = "INCLUDE-Transformer"
        self.labels: list[str] = []
        self.manifest: dict[str, Any] = {}
        self.loaded: bool = False
        self.load_error: str | None = None
        self.load_time_ms: float = 0.0
        self.max_frame_len: int = 169
        self.frame_width: float = 1920.0
        self.frame_height: float = 1080.0

    def load_model(self, model_path: Path, manifest_path: Path) -> bool:
        t0 = time.perf_counter()
        self.loaded = False
        self.load_error = None
        try:
            if not manifest_path.is_file():
                raise FileNotFoundError(f"Manifest not found: {manifest_path}")
            if not model_path.is_file():
                raise FileNotFoundError(f"Model checkpoint not found: {model_path}")

            with manifest_path.open("r", encoding="utf-8") as f:
                self.manifest = json.load(f)

            self.labels = list(self.manifest.get("class_labels", []))
            if not self.labels:
                raise ValueError("Manifest contains no class_labels")

            self.architecture = str(self.manifest.get("architecture", "INCLUDE-Transformer"))
            self.max_frame_len = int(self.manifest.get("expected_sequence_length", 169))
            scale = self.manifest.get("coordinate_scale", {})
            self.frame_width = float(scale.get("width", 1920))
            self.frame_height = float(scale.get("height", 1080))

            if self.architecture == "NormalizedBiGRU":
                model: nn.Module = NormalizedBiGRU(
                    input_dim=int(self.manifest.get("input_feature_dim", FEATURE_DIM)),
                    hidden_dim=int(self.manifest.get("hidden_dim", 128)),
                    n_classes=len(self.labels),
                )
            else:
                cfg = _TransformerConfig(
                    size=self.manifest.get("size", "small"),
                    input_size=int(self.manifest.get("input_feature_dim", 134)),
                    max_position_embeddings=int(self.manifest.get("max_position_embeddings", 256)),
                )
                model = IncludeTransformer(cfg, n_classes=len(self.labels))

            ckpt = torch.load(model_path, map_location="cpu", weights_only=False)
            state_dict = ckpt["model"] if isinstance(ckpt, dict) and "model" in ckpt else ckpt
            model.load_state_dict(state_dict, strict=True)
            model.eval()

            self.model = model
            self.loaded = True
            self.load_time_ms = round((time.perf_counter() - t0) * 1000.0, 2)
            return True
        except Exception as exc:
            self.model = None
            self.loaded = False
            self.load_error = str(exc)
            return False

    def get_supported_signs(self) -> list[str]:
        return list(self.labels)

    def preprocess(self, sequence: np.ndarray) -> torch.Tensor:
        if self.architecture == "NormalizedBiGRU":
            feats = normalize_raw_134_to_216(sequence, target_len=self.max_frame_len or TARGET_SEQ_LEN)
            return torch.from_numpy(feats).unsqueeze(0)

        """
        Preprocess (T, 134) normalized MediaPipe [0,1] or NaN keypoints into (1, max_frame_len, 134).
        Matches AI4Bharat/INCLUDE evaluate.py KeypointsDataset:
        - Linear interpolation along time for missing (NaN) coordinates, all-NaN -> 0.0
        - Scale x by 1920.0 and y by 1080.0
        - Zero-pad or downsample to max_frame_len
        """
        arr = np.asarray(sequence, dtype=np.float32)
        if arr.ndim != 2 or arr.shape[1] != 134:
            raise ValueError(f"Expected (T, 134) array, got {arr.shape}")

        t_len = arr.shape[0]
        if t_len == 0:
            return torch.zeros((1, self.max_frame_len, 134), dtype=torch.float32)

        # If sequence is longer than max_frame_len, uniformly sample max_frame_len frames
        if t_len > self.max_frame_len:
            idx = np.linspace(0, t_len - 1, self.max_frame_len, dtype=int)
            arr = arr[idx]
            t_len = self.max_frame_len

        # Interpolate NaNs per column
        out = arr.copy()
        t_idx = np.arange(t_len)
        for col in range(134):
            col_vals = out[:, col]
            valid = ~np.isnan(col_vals)
            if not np.any(valid):
                out[:, col] = 0.0
            elif not np.all(valid):
                out[:, col] = np.interp(t_idx, t_idx[valid], col_vals[valid])

        # Scale x (even indices) by frame_width and y (odd indices) by frame_height
        out[:, 0::2] *= self.frame_width
        out[:, 1::2] *= self.frame_height

        # Pad to max_frame_len
        if t_len < self.max_frame_len:
            pad = np.zeros((self.max_frame_len - t_len, 134), dtype=np.float32)
            out = np.concatenate([out, pad], axis=0)

        return torch.from_numpy(out).unsqueeze(0)

    @torch.no_grad()
    def predict(self, sequence: np.ndarray, top_k: int = 3) -> dict[str, Any]:
        if not self.loaded or self.model is None:
            raise RuntimeError(f"Recognition model not loaded: {self.load_error}")

        t0 = time.perf_counter()
        tensor = self.preprocess(sequence)
        logits = self.model(tensor)
        probs = torch.softmax(logits, dim=-1).squeeze(0).cpu().numpy()
        inference_ms = round((time.perf_counter() - t0) * 1000.0, 2)

        top_indices = np.argsort(probs)[::-1][:top_k]
        top_candidates = [
            {"gloss": self.labels[int(i)], "score": float(probs[int(i)])}
            for i in top_indices
        ]
        return {
            "gloss": top_candidates[0]["gloss"],
            "score": top_candidates[0]["score"],
            "top_candidates": top_candidates,
            "inference_ms": inference_ms,
            "model_version": self.manifest.get("model_version", "unknown"),
        }

    def health_check(self) -> dict[str, Any]:
        return {
            "loaded": self.loaded,
            "error": self.load_error,
            "n_classes": len(self.labels),
            "load_time_ms": self.load_time_ms,
            "model_version": self.manifest.get("model_version") if self.loaded else None,
        }

    def get_model_metadata(self) -> dict[str, Any]:
        return {
            "loaded": self.loaded,
            "error": self.load_error,
            "load_time_ms": self.load_time_ms,
            "manifest": self.manifest,
        }
