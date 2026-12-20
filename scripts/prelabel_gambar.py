r"""Buat pre-label YOLO otomatis dari model SAFEWORK untuk mempercepat labeling manual.

Ini BUKAN label final. Tetap review/koreksi di Roboflow/Label Studio.

Contoh:
  .\.venv\Scripts\python.exe scripts\prelabel_gambar.py "C:\foto\baru" --out data_local\datasets\target_pestisida
"""
from __future__ import annotations

import argparse
import shutil
from pathlib import Path

from safework.detectors import YoloDetector

ROOT = Path(__file__).resolve().parents[1]
IMAGE_EXTS = {".jpg", ".jpeg", ".png", ".bmp", ".webp"}

MODEL_NAMES = [
    "helmet", "gloves", "vest", "boots", "goggles", "Person",
    "no_helmet", "no_goggle", "no_gloves", "no_boots", "forklift",
    "no_vest", "mask", "no_mask",
]
NAME2ID = {n.lower(): i for i, n in enumerate(MODEL_NAMES)}
# normalize detector label to our model class id
ALIASES = {
    "person": 5, "helmet": 0, "gloves": 1, "vest": 2, "boots": 3, "goggles": 4,
    "no_helmet": 6, "no_goggle": 7, "no_gloves": 8, "no_boots": 9, "forklift": 10,
    "no_vest": 11, "mask": 12, "no_mask": 13,
}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="Pre-label gambar dengan model YOLO (untuk dikoreksi manual)")
    ap.add_argument("input", help="folder gambar input")
    ap.add_argument("--out", default="data_local/datasets/target_pestisida_prelabel")
    ap.add_argument("--weights", default=str(ROOT / "runs/ppe-v2-ft1/weights/best.pt"))
    ap.add_argument("--conf", type=float, default=0.25)
    ap.add_argument("--split", default="train", choices=["train", "val"])
    ap.add_argument("--copy-images", action="store_true", help="salin gambar ke folder output")
    a = ap.parse_args(argv)

    inp = Path(a.input)
    if not inp.is_dir():
        raise SystemExit(f"Folder input tidak ditemukan: {inp}")
    out = Path(a.out)
    img_out = out / "images" / a.split
    lab_out = out / "labels" / a.split
    img_out.mkdir(parents=True, exist_ok=True)
    lab_out.mkdir(parents=True, exist_ok=True)

    det = YoloDetector(str(a.weights), conf=a.conf, verify_vest=False)
    images = sorted([p for p in inp.iterdir() if p.is_file() and p.suffix.lower() in IMAGE_EXTS], key=lambda p: p.name.lower())
    if not images:
        raise SystemExit(f"Tidak ada gambar di: {inp}")

    n = 0
    n_boxes = 0
    for img_path in images:
        # detect
        import cv2
        frame = cv2.imread(str(img_path))
        if frame is None:
            print(f"[skip] gagal baca: {img_path.name}")
            continue
        h, w = frame.shape[:2]
        detections = det.detect(frame)
        lines = []
        for d in detections:
            cid = ALIASES.get(d.label.lower())
            if cid is None:
                continue
            x1, y1, x2, y2 = d.box
            bw = max(0.0, x2 - x1)
            bh = max(0.0, y2 - y1)
            cx = (x1 + bw / 2) / w
            cy = (y1 + bh / 2) / h
            lines.append(f"{cid} {cx:.6f} {cy:.6f} {bw/w:.6f} {bh/h:.6f}")
        (lab_out / f"{img_path.stem}.txt").write_text("\n".join(lines) + ("\n" if lines else ""), encoding="utf-8")
        if a.copy_images:
            shutil.copy2(img_path, img_out / img_path.name)
        n += 1
        n_boxes += len(lines)
        print(f"{img_path.name}: {len(lines)} box")

    # write data.yaml
    yaml = out / "data.yaml"
    if not yaml.exists():
        names = {i: n for i, n in enumerate(MODEL_NAMES)}
        import yaml as pyyaml
        yaml.write_text(pyyaml.safe_dump({"path": str(out.resolve()), "train": "images/train", "val": "images/val", "nc": len(MODEL_NAMES), "names": names}, sort_keys=False, allow_unicode=True), encoding="utf-8")
    print(f"Selesai: {n} gambar, {n_boxes} box. Output: {out}")
    print("PENTING: ini pre-label, wajib review/koreksi manual sebelum training.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
