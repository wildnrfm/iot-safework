r"""Uji terima 5 gambar x 6 kelas (hat/vest/gloves/mask/goggles/boots).

Aturan:
- "Tidak pakai" = item tidak terdeteksi (threshold per kelas) di dalam kotak person.
- Jangan pakai kelas no_*.
- Gambar uji JANGAN dipakai training.

Contoh:
  .\.venv\Scripts\python.exe scripts\uji_5gambar_6kelas.py --weights runs\ppe-v2-ft1\weights\best.pt
  .\.venv\Scripts\python.exe scripts\uji_5gambar_6kelas.py --weights data_local\runs\ppe6class-s-cpu\weights\best.pt --mode model6
"""
from __future__ import annotations

import argparse
from pathlib import Path

from ultralytics import YOLO

ROOT = Path(__file__).resolve().parents[1]
IMAGES = [
    ("APD Lengkap.png", {"hat": True, "vest": True, "gloves": True, "mask": True, "goggles": True, "boots": True}),
    ("Tanpa Gloves.png", {"hat": True, "vest": True, "gloves": False, "mask": True, "goggles": True, "boots": True}),
    ("Tanpa Hat.png", {"hat": False, "vest": True, "gloves": True, "mask": True, "goggles": True, "boots": True}),
    ("Tanpa Kacamata.png", {"hat": True, "vest": True, "gloves": True, "mask": True, "goggles": False, "boots": True}),
    ("Tanpa Mask dan Kacamata.png", {"hat": True, "vest": True, "gloves": True, "mask": False, "goggles": False, "boots": True}),
]
CLASSES = ["hat", "vest", "gloves", "mask", "goggles", "boots"]

# mapping for old repo detector (14-class model)
OLD_MAP = {
    "helmet": "hat", "hardhat": "hat", "safety_helmet": "hat",
    "vest": "vest", "safety_vest": "vest",
    "gloves": "gloves", "glove": "gloves",
    "boots": "boots", "safety_shoe": "boots", "shoes": "boots",
    "goggles": "goggles", "goggle": "goggles", "glasses": "goggles",
    "mask": "mask", "facemask": "mask",
    "person": "person",
}
PERSON_NAMES = {"person"}

# per-class thresholds (can be tuned)
DEFAULT_THRESH = {"hat": 0.35, "vest": 0.35, "gloves": 0.35, "mask": 0.25, "goggles": 0.25, "boots": 0.25}


def norm(s: str) -> str:
    return str(s).strip().lower().replace("-", "_").replace(" ", "_")


def inside_person(box, person_box, margin=0.05):
    # box center must be inside person box expanded by margin
    x1,y1,x2,y2 = box
    px1,py1,px2,py2 = person_box
    pw, ph = px2-px1, py2-py1
    px1 -= pw*margin
    px2 += pw*margin
    py1 -= ph*margin
    py2 += ph*margin
    cx, cy = (x1+x2)/2, (y1+y2)/2
    return px1 <= cx <= px2 and py1 <= cy <= py2


def detect_image(model, img_path: Path, mode: str, conf: float, imgsz: int = 960):
    res = model.predict(source=str(img_path), conf=conf, imgsz=imgsz, verbose=False)[0]
    names = res.names
    person_boxes = []
    dets = []  # (target_class, conf, box)
    for b in res.boxes:
        cls = int(b.cls[0])
        name = names.get(cls, str(cls))
        n = norm(name)
        score = float(b.conf[0])
        box = tuple(float(v) for v in b.xyxy[0].tolist())
        if mode == "model6":
            if n in {"person"}:
                person_boxes.append((score, box))
                continue
            if n in CLASSES:
                dets.append((n, score, box))
        else:
            # old model
            if n in PERSON_NAMES:
                person_boxes.append((score, box))
                continue
            mapped = OLD_MAP.get(n)
            if mapped in CLASSES:
                dets.append((mapped, score, box))
            # ignore no_* and others
    person_box = max(person_boxes, key=lambda x: x[0])[1] if person_boxes else None
    return person_box, dets


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--weights", required=True)
    ap.add_argument("--mode", choices=["model6", "old"], default="old", help="model6 untuk model 6-kelas; old untuk model lama repo")
    ap.add_argument("--img-dir", default=str(ROOT / "img_test/penyemprot_pestisida"))
    ap.add_argument("--conf", type=float, default=0.15, help="confidence minimum model (rendah; threshold per kelas dipakai di keputusan)")
    ap.add_argument("--imgsz", type=int, default=960)
    args = ap.parse_args(argv)

    model = YOLO(args.weights)
    img_dir = Path(args.img_dir)
    # print header
    print(f"WEIGHTS: {args.weights}")
    print(f"MODE: {args.mode}  imgsz={args.imgsz}  conf_model={args.conf}")
    print()
    header = ["gambar"] + CLASSES + ["skor"]
    print("\t".join(header))

    total_ok = 0
    total = 0
    for fname, expected in IMAGES:
        img_path = img_dir / fname
        person_box, dets = detect_image(model, img_path, args.mode, args.conf, args.imgsz)
        row = [fname]
        ok = 0
        for c in CLASSES:
            thr = DEFAULT_THRESH[c]
            # detected inside person box? if no person box, use whole image
            found = False
            best = 0.0
            for lab, score, box in dets:
                if lab != c:
                    continue
                if score < thr:
                    continue
                if person_box is None or inside_person(box, person_box):
                    found = True
                    if score > best:
                        best = score
            pred = found
            exp = expected[c]
            good = pred == exp
            if good:
                ok += 1
            mark = "OK" if good else "SALAH"
            cell = f"{'ADA' if pred else 'TIDAK'}({best:.2f})/{'ADA' if exp else 'TIDAK'}:{mark}"
            row.append(cell)
        row.append(f"{ok}/{len(CLASSES)}")
        total_ok += ok
        total += len(CLASSES)
        print("\t".join(row))
    print()
    print(f"TOTAL: {total_ok}/{total}")
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
