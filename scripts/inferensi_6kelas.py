r"""Inferensi detektor APD 6 kelas (hat, vest, gloves, mask, goggles, boots).

Contoh:
  .\.venv\Scripts\python.exe scripts\inferensi_6kelas.py gambar.jpg --weights data_local\runs\ppe6class-s-cpu\weights\best.pt
  .\.venv\Scripts\python.exe scripts\inferensi_6kelas.py folder_gambar --weights ... --out hasil
  .\.venv\Scripts\python.exe scripts\inferensi_6kelas.py --camera 0 --weights runs\ppe6class-s-gpu\weights\best.pt
"""
from __future__ import annotations

import argparse
from pathlib import Path

import cv2
from ultralytics import YOLO

CLASSES = ["hat", "vest", "gloves", "mask", "goggles", "boots"]
THRESH = {"hat": 0.35, "vest": 0.35, "gloves": 0.35, "mask": 0.25, "goggles": 0.25, "boots": 0.25}
IMAGE_EXTS = {".jpg", ".jpeg", ".png", ".bmp", ".webp"}


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("input", nargs="?", default=None, help="file gambar atau folder (opsional kalau pakai --camera)")
    ap.add_argument("--weights", required=True)
    ap.add_argument("--imgsz", type=int, default=960)
    ap.add_argument("--conf", type=float, default=0.15)
    ap.add_argument("--out", default=None, help="folder/file output anotasi")
    ap.add_argument("--camera", type=int, default=None, help="indeks kamera (0 = webcam bawaan, 1 = eksternal)")
    args = ap.parse_args(argv)

    model = YOLO(args.weights)

    # Jika --camera dipakai, buka webcam; lain proses file/gallery seperti sebelum
    if args.camera is not None:
        cap = cv2.VideoCapture(args.camera)
        if not cap.isOpened():
            raise SystemExit("Kamera indeks {} tidak bisa dibuka. Coba --camera 1 atau periksa izin kamera.".format(args.camera))
        # Loop baca frame dari webcam dan tampilkan hasil deteksi
        while True:
            ok, frame = cap.read()
            if not ok:
                print("Gagal baca frame dari kamera.")
                break
            # Ultralytics YOLO accept frame numpy langsung
            res = model.predict(source=frame, conf=args.conf, imgsz=args.imgsz, verbose=False)[0]
            names = res.names
            print("\n--- Frame dari kamera ---")
            found = {c: [] for c in CLASSES}
            for b in res.boxes:
                name = names.get(int(b.cls[0]), str(int(b.cls[0])))
                score = float(b.conf[0])
                if name in found and score >= THRESH.get(name, 0.25):
                    found[name].append(score)
            for c in CLASSES:
                scores = sorted(found[c], reverse=True)
                status = "ADA" if scores else "TIDAK TERDETEKSI"
                s = ", ".join(f"{x:.2f}" for x in scores[:3]) if scores else "-"
                print(f"  {c:8s}: {status:16s} ({s})")
            # Tekan 'q' untuk keluar dari loop
            if cv2.waitKey(1) & 0xFF == ord('q'):
                break
        cap.release()
        cv2.destroyAllWindows()
        return 0

    # Proses file gambar atau folder (mode lama)
    inp = Path(args.input)
    imgs = [inp] if inp.is_file() else sorted([p for p in inp.iterdir() if p.suffix.lower() in IMAGE_EXTS])
    if not imgs:
        raise SystemExit("Tidak ada gambar.")

    for img_path in imgs:
        res = model.predict(source=str(img_path), conf=args.conf, imgsz=args.imgsz, verbose=False)[0]
        names = res.names
        print(f"\n== {img_path.name}")
        found = {c: [] for c in CLASSES}
        for b in res.boxes:
            name = names.get(int(b.cls[0]), str(int(b.cls[0])))
            score = float(b.conf[0])
            if name in found and score >= THRESH.get(name, 0.25):
                found[name].append(score)
        for c in CLASSES:
            scores = sorted(found[c], reverse=True)
            status = "ADA" if scores else "TIDAK TERDETEKSI"
            s = ", ".join(f"{x:.2f}" for x in scores[:3]) if scores else "-"
            print(f"  {c:8s}: {status:16s} ({s})")
        if args.out:
            out_dir = Path(args.out)
            out_dir.mkdir(parents=True, exist_ok=True)
            annotated = res.plot()
            cv2.imwrite(str(out_dir / img_path.name), annotated)
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
