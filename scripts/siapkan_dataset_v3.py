r"""Siapkan dataset YOLO v3 untuk fine-tuning SAFEWORK AI.

Sumber default (lokal, gitignored):
- Construction-PPE (train+val)  : data_local/eval/audit_addendum/raw_cppe/construction-ppe
- Cognisight PPE (train+valid)  : data_local/eval/cognisight  (test dikecualikan)

Aturan penting:
- Mapping kelas ke nama model SAFEWORK (lihat MODEL_NAMES).
- Cognisight `safety_shoe` dipetakan ke `boots` sebagai PROXY (bukan bukti rubber boots).
- clean_c (Cognisight test bersih) dikecualikan; file Cognisight yang SHA256-nya ada di manifest clean_c juga dilewati.
- Duplikat exact (SHA256) dilewati.
- Output: YOLO dataset (images/labels train/val + data.yaml + manifest.csv).

Contoh:
  .\.venv\Scripts\python.exe scripts\siapkan_dataset_v3.py --out data_local/datasets/ppe_v3
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import shutil
import zipfile
from collections import Counter
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]

MODEL_NAMES = [
    "helmet", "gloves", "vest", "boots", "goggles", "Person",
    "no_helmet", "no_goggle", "no_gloves", "no_boots", "forklift",
    "no_vest", "mask", "no_mask",
]
NAME2ID = {n: i for i, n in enumerate(MODEL_NAMES)}

# Cognisight / generic name -> model name
NAME_MAP = {
    "person": "Person", "worker": "Person",
    "helmet": "helmet", "hardhat": "helmet", "hard_hat": "helmet", "safety_helmet": "helmet",
    "vest": "vest", "safety_vest": "vest",
    "gloves": "gloves", "glove": "gloves", "safety_gloves": "gloves",
    "hand_gloves": "gloves", "chemical_gloves": "gloves",
    "boots": "boots", "safety_shoe": "boots", "safety_shoes": "boots", "shoes": "boots",
    "goggles": "goggles", "goggle": "goggles", "glasses": "goggles", "safety_glasses": "goggles",
    "mask": "mask", "face_mask": "mask", "facemask": "mask",
    "no_helmet": "no_helmet", "no_hardhat": "no_helmet",
    "no_vest": "no_vest",
    "no_gloves": "no_gloves", "no_hand_gloves": "no_gloves", "no_chemical_gloves": "no_gloves",
    "no_boots": "no_boots", "no_shoes": "no_boots",
    "no_goggle": "no_goggle", "no_goggles": "no_goggle", "no_glasses": "no_goggle",
    "no_mask": "no_mask", "no_face_mask": "no_mask", "no_facemask": "no_mask",
    "forklift": "forklift",
}
IMG_EXTS = {".jpg", ".jpeg", ".png", ".bmp", ".webp"}


def norm(name: str) -> str:
    return str(name).strip().lower().replace("-", "_").replace(" ", "_")


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def load_names(data_yaml: Path) -> dict[int, str]:
    data = yaml.safe_load(data_yaml.read_text(encoding="utf-8")) or {}
    names = data.get("names")
    if isinstance(names, list):
        return {i: str(n) for i, n in enumerate(names)}
    if isinstance(names, dict):
        return {int(k): str(v) for k, v in names.items()}
    raise SystemExit(f"Field 'names' tidak ditemukan/valid di: {data_yaml}")


def read_labels(path: Path) -> list[list[str]]:
    if not path.exists():
        return []
    rows = []
    for line in path.read_text(encoding="utf-8", errors="ignore").splitlines():
        parts = line.split()
        if len(parts) >= 5:
            rows.append(parts)
    return rows


def _coco_rows(annotations: list[dict], img_w: int, img_h: int, cat_id_to_name: dict[int, str]) -> tuple[list[str], Counter]:
    rows = []
    dropped = Counter()
    for ann in annotations:
        cat = cat_id_to_name.get(ann.get("category_id"))
        if cat is None:
            dropped["<unknown_category>"] += 1
            continue
        mapped = NAME_MAP.get(norm(cat))
        if mapped is None or mapped not in NAME2ID:
            dropped[cat] += 1
            continue
        bbox = ann.get("bbox") or [0, 0, 0, 0]
        x, y, w, h = (float(v) for v in bbox[:4])
        if img_w <= 0 or img_h <= 0 or w <= 0 or h <= 0:
            dropped["<bad_bbox>"] += 1
            continue
        cx = (x + w / 2) / img_w
        cy = (y + h / 2) / img_h
        nw = w / img_w
        nh = h / img_h
        # clamp
        cx = min(max(cx, 0.0), 1.0)
        cy = min(max(cy, 0.0), 1.0)
        nw = min(max(nw, 0.0), 1.0)
        nh = min(max(nh, 0.0), 1.0)
        rows.append(f"{NAME2ID[mapped]} {cx:.6f} {cy:.6f} {nw:.6f} {nh:.6f}")
    return rows, dropped


def remap_label_rows(rows: list[list[str]], src_names: dict[int, str]) -> tuple[list[str], Counter]:
    out = []
    dropped = Counter()
    for parts in rows:
        try:
            src_id = int(float(parts[0]))
        except ValueError:
            dropped["<bad_id>"] += 1
            continue
        src_name = src_names.get(src_id)
        if src_name is None:
            dropped[f"<unknown_id:{src_id}>"] += 1
            continue
        mapped = NAME_MAP.get(norm(src_name))
        if mapped is None or mapped not in NAME2ID:
            dropped[src_name] += 1
            continue
        out.append(" ".join([str(NAME2ID[mapped])] + parts[1:5]))
    return out, dropped


def load_clean_c_hashes(manifest_csv: Path) -> set[str]:
    if not manifest_csv.exists():
        return set()
    hashes = set()
    with manifest_csv.open(newline="", encoding="utf-8") as f:
        for row in csv.DictReader(f):
            h = (row.get("sha256") or "").strip()
            if h:
                hashes.add(h)
    return hashes


def collect_yolo_split(images_dir: Path, labels_dir: Path) -> list[tuple[Path, Path]]:
    pairs = []
    for img in sorted(images_dir.iterdir()):
        if not img.is_file() or img.suffix.lower() not in IMG_EXTS:
            continue
        pairs.append((img, labels_dir / f"{img.stem}.txt"))
    return pairs


def add_split(pairs: list[tuple[Path, Path]], src_names: dict[int, str], split: str, source: str,
              out_root: Path, seen_hashes: set[str], excluded_hashes: set[str],
              manifest_rows: list[dict], counters: Counter) -> None:
    img_out = out_root / "images" / split
    lab_out = out_root / "labels" / split
    img_out.mkdir(parents=True, exist_ok=True)
    lab_out.mkdir(parents=True, exist_ok=True)

    for img, lab in pairs:
        digest = sha256(img)
        if digest in excluded_hashes:
            counters[f"{source}/{split}/skipped_excluded_clean_c"] += 1
            continue
        if digest in seen_hashes:
            counters[f"{source}/{split}/skipped_duplicate"] += 1
            continue

        rows = read_labels(lab)
        remapped, dropped = remap_label_rows(rows, src_names)
        for k, v in dropped.items():
            counters[f"{source}/{split}/dropped_label:{k}"] += v
        if not remapped:
            counters[f"{source}/{split}/skipped_no_mapped_labels"] += 1
            continue

        # stable unique filename: source + original stem + short hash
        safe_stem = f"{source}__{img.stem}".replace(" ", "_")
        out_img = img_out / f"{safe_stem}{img.suffix.lower()}"
        out_lab = lab_out / f"{safe_stem}.txt"
        # collision guard
        if out_img.exists() or out_lab.exists():
            safe_stem = f"{safe_stem}__{digest[:10]}"
            out_img = img_out / f"{safe_stem}{img.suffix.lower()}"
            out_lab = lab_out / f"{safe_stem}.txt"

        shutil.copy2(img, out_img)
        out_lab.write_text("\n".join(remapped) + "\n", encoding="utf-8")
        seen_hashes.add(digest)
        counters[f"{source}/{split}/kept_images"] += 1
        counters[f"{source}/{split}/kept_boxes"] += len(remapped)
        manifest_rows.append({
            "source": source, "split": split, "src_image": str(img), "out_image": str(out_img),
            "sha256": digest, "boxes": len(remapped),
        })


def write_data_yaml(out_root: Path) -> None:
    data = {
        "path": str(out_root.resolve()),
        "train": "images/train",
        "val": "images/val",
        "nc": len(MODEL_NAMES),
        "names": {i: n for i, n in enumerate(MODEL_NAMES)},
    }
    (out_root / "data.yaml").write_text(yaml.safe_dump(data, sort_keys=False, allow_unicode=True), encoding="utf-8")


def add_coco_source(path: Path, source: str, split_out: str, out_root: Path,
                     seen_hashes: set[str], excluded_hashes: set[str], manifest_rows: list[dict],
                     counters: Counter) -> None:
    """Tambah sumber COCO (folder atau .zip) berisi _annotations.coco.json + gambar."""
    img_out = out_root / "images" / split_out
    lab_out = out_root / "labels" / split_out
    img_out.mkdir(parents=True, exist_ok=True)
    lab_out.mkdir(parents=True, exist_ok=True)

    def handle_one(name: str, data: bytes, ann_rows: list[dict], img_w: int, img_h: int,
                   cat_id_to_name: dict[int, str]) -> None:
        digest = hashlib.sha256(data).hexdigest()
        if digest in excluded_hashes:
            counters[f"{source}/{split_out}/skipped_excluded_clean_c"] += 1
            return
        if digest in seen_hashes:
            counters[f"{source}/{split_out}/skipped_duplicate"] += 1
            return
        remapped, dropped = _coco_rows(ann_rows, img_w, img_h, cat_id_to_name)
        for k, v in dropped.items():
            counters[f"{source}/{split_out}/dropped_label:{k}"] += v
        if not remapped:
            counters[f"{source}/{split_out}/skipped_no_mapped_labels"] += 1
            return
        src_name = Path(name).name
        safe_stem = f"{source}__{Path(src_name).stem}".replace(" ", "_")
        suffix = Path(src_name).suffix.lower() or ".jpg"
        out_img = img_out / f"{safe_stem}{suffix}"
        out_lab = lab_out / f"{safe_stem}.txt"
        if out_img.exists() or out_lab.exists():
            safe_stem = f"{safe_stem}__{digest[:10]}"
            out_img = img_out / f"{safe_stem}{suffix}"
            out_lab = lab_out / f"{safe_stem}.txt"
        out_img.write_bytes(data)
        out_lab.write_text("\n".join(remapped) + "\n", encoding="utf-8")
        seen_hashes.add(digest)
        counters[f"{source}/{split_out}/kept_images"] += 1
        counters[f"{source}/{split_out}/kept_boxes"] += len(remapped)
        manifest_rows.append({
            "source": source, "split": split_out, "src_image": name, "out_image": str(out_img),
            "sha256": digest, "boxes": len(remapped),
        })

    if path.is_file() and path.suffix.lower() == ".zip":
        with zipfile.ZipFile(path) as z:
            ann_name = next((n for n in z.namelist() if n.endswith("_annotations.coco.json")), None)
            if not ann_name:
                raise SystemExit(f"COCO annotation tidak ditemukan di zip: {path}")
            ann = json.loads(z.read(ann_name))
            cat_id_to_name = {int(c["id"]): str(c["name"]) for c in ann.get("categories", [])}
            anns_by_img: dict[int, list[dict]] = {}
            for a in ann.get("annotations", []):
                anns_by_img.setdefault(int(a["image_id"]), []).append(a)
            for img in ann.get("images", []):
                file_name = img.get("file_name")
                if not file_name:
                    continue
                # try exact, then basename
                member = file_name if file_name in z.namelist() else None
                if member is None:
                    base = Path(file_name).name
                    member = next((n for n in z.namelist() if Path(n).name == base), None)
                if member is None:
                    counters[f"{source}/{split_out}/missing_image"] += 1
                    continue
                data = z.read(member)
                handle_one(member, data, anns_by_img.get(int(img["id"]), []),
                           int(img.get("width", 0)), int(img.get("height", 0)), cat_id_to_name)
        print(f"{source} {split_out}: COCO zip {path.name}")
        return

    # directory
    ann_path = path / "_annotations.coco.json"
    if not ann_path.exists():
        raise SystemExit(f"COCO annotation tidak ditemukan: {ann_path}")
    ann = json.loads(ann_path.read_text(encoding="utf-8"))
    cat_id_to_name = {int(c["id"]): str(c["name"]) for c in ann.get("categories", [])}
    anns_by_img: dict[int, list[dict]] = {}
    for a in ann.get("annotations", []):
        anns_by_img.setdefault(int(a["image_id"]), []).append(a)
    for img in ann.get("images", []):
        file_name = img.get("file_name")
        if not file_name:
            continue
        img_path = path / file_name
        if not img_path.exists():
            img_path = path / Path(file_name).name
        if not img_path.exists():
            counters[f"{source}/{split_out}/missing_image"] += 1
            continue
        data = img_path.read_bytes()
        handle_one(str(img_path), data, anns_by_img.get(int(img["id"]), []),
                   int(img.get("width", 0)), int(img.get("height", 0)), cat_id_to_name)
    print(f"{source} {split_out}: COCO dir {path}")


def add_yolo_dataset(root: Path, source: str, split_map: list[tuple[str, str]], out_root: Path,
                     seen_hashes: set[str], excluded_hashes: set[str], manifest_rows: list[dict],
                     counters: Counter) -> None:
    data_yaml = root / "data.yaml"
    if not data_yaml.exists():
        raise SystemExit(f"data.yaml tidak ditemukan: {data_yaml}")
    names = load_names(data_yaml)
    for split_src, split_out in split_map:
        img_dir = root / "images" / split_src
        lab_dir = root / "labels" / split_src
        # also support split/images layout (e.g. cognisight style)
        if not img_dir.is_dir():
            img_dir = root / split_src / "images"
            lab_dir = root / split_src / "labels"
        if not img_dir.is_dir():
            print(f"[skip] {source} split tidak ada: {split_src}")
            continue
        pairs = collect_yolo_split(img_dir, lab_dir)
        add_split(pairs, names, split_out, source, out_root, seen_hashes, excluded_hashes, manifest_rows, counters)
        print(f"{source} {split_src}: {len(pairs)} gambar sumber")


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Siapkan dataset YOLO v3 untuk SAFEWORK AI")
    ap.add_argument("--out", default=str(ROOT / "data_local" / "datasets" / "ppe_v3"))
    ap.add_argument("--cppe", default=str(ROOT / "data_local/eval/audit_addendum/raw_cppe/construction-ppe"))
    ap.add_argument("--cognisight", default=str(ROOT / "data_local/eval/cognisight"))
    ap.add_argument("--clean-c-manifest", default=str(ROOT / "data_local/eval/clean_c/manifest.csv"),
                    help="SHA256 dari manifest ini dikecualikan (default: clean_c manifest)")
    ap.add_argument("--no-cppe", action="store_true")
    ap.add_argument("--no-cognisight", action="store_true")
    ap.add_argument("--extra-yolo", action="append", default=[],
                    help="Sumber YOLO tambahan: NAME=PATH (pakai split train/val atau train/valid). Bisa diulang.")
    ap.add_argument("--coco", action="append", default=[],
                    help="Sumber COCO tambahan: NAME:SPLIT=PATH (SPLIT train/val). PATH bisa folder atau .zip. Bisa diulang.")
    ap.add_argument("--force", action="store_true", help="hapus folder output jika sudah ada")
    a = ap.parse_args(argv)

    out_root = Path(a.out)
    if out_root.exists():
        if not a.force:
            raise SystemExit(f"Folder output sudah ada: {out_root} (pakai --force untuk menimpa)")
        shutil.rmtree(out_root)
    out_root.mkdir(parents=True, exist_ok=True)

    excluded_hashes = load_clean_c_hashes(Path(a.clean_c_manifest))
    seen_hashes: set[str] = set()
    manifest_rows: list[dict] = []
    counters: Counter = Counter()
    if excluded_hashes:
        print(f"clean_c hashes dikecualikan: {len(excluded_hashes)}")

    # 1) Construction-PPE (train+val)
    if not a.no_cppe:
        cppe = Path(a.cppe)
        cppe_yaml = cppe / "data.yaml"
        if not cppe_yaml.exists():
            raise SystemExit(f"CPPE data.yaml tidak ditemukan: {cppe_yaml}")
        cppe_names = load_names(cppe_yaml)
        for split_src, split_out in [("train", "train"), ("val", "val")]:
            img_dir = cppe / "images" / split_src
            lab_dir = cppe / "labels" / split_src
            if not img_dir.is_dir():
                print(f"[skip] CPPE split tidak ada: {img_dir}")
                continue
            pairs = collect_yolo_split(img_dir, lab_dir)
            add_split(pairs, cppe_names, split_out, "cppe", out_root, seen_hashes, excluded_hashes, manifest_rows, counters)
            print(f"CPPE {split_src}: {len(pairs)} gambar sumber")

    # 2) Cognisight train+valid (test DIKECUALIKAN)
    if not a.no_cognisight:
        add_yolo_dataset(Path(a.cognisight), "cognisight", [("train", "train"), ("valid", "val")],
                         out_root, seen_hashes, excluded_hashes, manifest_rows, counters)

    # 3) Sumber YOLO tambahan jika ada
    for spec in a.extra_yolo:
        if "=" not in spec:
            raise SystemExit(f"Format --extra-yolo harus NAME=PATH, dapat: {spec}")
        name, path = spec.split("=", 1)
        name = name.strip() or "extra"
        add_yolo_dataset(Path(path.strip()), name, [("train", "train"), ("val", "val"), ("valid", "val")],
                         out_root, seen_hashes, excluded_hashes, manifest_rows, counters)

    # 4) Sumber COCO tambahan (mis. keremberke/PPEs COCO)
    for spec in a.coco:
        # format: NAME:SPLIT=PATH
        if "=" not in spec or ":" not in spec.split("=", 1)[0]:
            raise SystemExit(f"Format --coco harus NAME:SPLIT=PATH (SPLIT train/val), dapat: {spec}")
        left, path = spec.split("=", 1)
        name, split_out = left.rsplit(":", 1)
        name = name.strip() or "coco"
        split_out = split_out.strip()
        if split_out not in ("train", "val"):
            raise SystemExit(f"SPLIT --coco harus train atau val, dapat: {split_out}")
        add_coco_source(Path(path.strip()), name, split_out, out_root, seen_hashes, excluded_hashes, manifest_rows, counters)

    write_data_yaml(out_root)
    manifest_path = out_root / "manifest.csv"
    with manifest_path.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=["source", "split", "src_image", "out_image", "sha256", "boxes"])
        w.writeheader()
        w.writerows(manifest_rows)

    print()
    print(f"Output: {out_root}")
    print(f"Manifest: {manifest_path}")
    for k in sorted(counters):
        print(f"  {k}: {counters[k]}")
    print(f"Total images: {len(manifest_rows)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
