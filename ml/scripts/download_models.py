"""Download verified AI4Bharat/INCLUDE pretrained weights and label maps."""

import argparse
import hashlib
import json
import os
import urllib.request
from pathlib import Path

MODELS = {
    "include50_transformer_small": {
        "url": "https://api.wandb.ai/files/abdur-ai4bharat/include50-no-cnn/11d20bb9/augs_transformer.pth",
        "filename": "include50_no_cnn_transformer_small.pth",
        "label_map_url": "https://raw.githubusercontent.com/AI4Bharat/INCLUDE/master/label_maps/label_map_include50.json",
        "label_map_file": "label_map_include50.json",
        "size": "small",
        "n_classes": 50,
    },
    "include_transformer_small": {
        "url": "https://api.wandb.ai/files/abdur-ai4bharat/include-no-cnn/2kuznb3t/augs_transformer.pth",
        "filename": "include_no_cnn_transformer_small.pth",
        "label_map_url": "https://raw.githubusercontent.com/AI4Bharat/INCLUDE/master/label_maps/label_map_include.json",
        "label_map_file": "label_map_include.json",
        "size": "small",
        "n_classes": 263,
    },
}


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def download_file(url: str, dest: Path) -> None:
    dest.parent.mkdir(parents=True, exist_ok=True)
    if dest.exists() and dest.stat().st_size > 0:
        print(f"Already exists: {dest} ({dest.stat().st_size} bytes)")
        return
    print(f"Downloading {url} -> {dest} ...")
    req = urllib.request.Request(url, headers={"User-Agent": "LOOP-2.0"})
    with urllib.request.urlopen(req, timeout=120) as resp, dest.open("wb") as out:
        while True:
            chunk = resp.read(1024 * 256)
            if not chunk:
                break
            out.write(chunk)
    print(f"Downloaded: {dest} ({dest.stat().st_size} bytes)")


def main() -> None:
    parser = argparse.ArgumentParser(description="Download verified INCLUDE ISL models")
    parser.add_argument(
        "--model",
        choices=list(MODELS.keys()),
        default="include50_transformer_small",
        help="Model key to download",
    )
    parser.add_argument(
        "--root",
        type=Path,
        default=Path(__file__).resolve().parents[1],
        help="ml directory root",
    )
    args = parser.parse_args()

    spec = MODELS[args.model]
    ckpt_path = args.root / "checkpoints" / spec["filename"]
    label_path = args.root / "manifests" / spec["label_map_file"]
    manifest_path = args.root / "manifests" / f"{args.model}_manifest.json"

    download_file(spec["url"], ckpt_path)
    download_file(spec["label_map_url"], label_path)

    with label_path.open("r", encoding="utf-8") as f:
        labels = json.load(f)

    manifest = {
        "model_name": args.model,
        "source_repository": "https://github.com/AI4Bharat/INCLUDE",
        "license": "MIT",
        "checkpoint_path": str(ckpt_path.relative_to(args.root.parent)).replace("\\", "/"),
        "label_map_path": str(label_path.relative_to(args.root.parent)).replace("\\", "/"),
        "sha256": sha256_file(ckpt_path),
        "file_size_bytes": ckpt_path.stat().st_size,
        "architecture": "INCLUDE-Transformer",
        "size": spec["size"],
        "n_classes": len(labels),
        "input_feature_dim": 134,
        "expected_sequence_length": 169,
        "max_position_embeddings": 256,
        "coordinate_scale": {"width": 1920, "height": 1080},
        "class_labels": sorted(labels.keys(), key=lambda k: labels[k]),
        "model_version": f"include-{args.model}-v1",
        "known_limitations": [
            "Trained on isolated ISL clips; continuous signing requires sliding-window segmentation.",
            "Expects 25 upper-body pose + 21 hand1 + 21 hand2 (x, y) keypoints scaled to 1920x1080.",
            "Softmax outputs are uncalibrated model scores, not calibrated real-world probabilities.",
        ],
    }
    manifest_path.parent.mkdir(parents=True, exist_ok=True)
    with manifest_path.open("w", encoding="utf-8") as f:
        json.dump(manifest, f, indent=2)
    print(f"Wrote manifest: {manifest_path}")


if __name__ == "__main__":
    main()
