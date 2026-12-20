r"""Uji satu berkas gambar dengan pipeline SAFEWORK AI tanpa kamera.

Contoh (dari folder utama proyek):
    .\.venv\Scripts\python.exe scripts\uji_gambar.py "C:\path\foto.jpg"
    .\.venv\Scripts\python.exe scripts\uji_gambar.py "C:\path\foto.jpg" --debug --keluaran data_local\uji\hasil.jpg

Hasil status mengikuti profil aktif di data/profiles.json (bisa dipilih dengan --profil).
Catatan: deteksi `mask` bukan verifikasi respirator kimia; periksa hasil secara manual.
"""
from __future__ import annotations

import argparse
from pathlib import Path
from typing import Optional

from safework.checkpoint import Snapshot
from safework.detectors import YoloDetector
from safework.evaluator import evaluate, overall_status
from safework.labels import ITEM_NAMES_ID, NEGATIVE_LABEL, ZONES
from safework.profiles import ProfileStore
from safework.schemas import FrameEvaluation, ItemResult, Phase, Profile, Requirement, Status
from safework.sources import ImageSource

ROOT = Path(__file__).resolve().parents[1]

STATUS_LABEL = {
    Status.COMPLETE: "LENGKAP (Hijau) [lengkap]",
    Status.INCOMPLETE: "BELUM LENGKAP (Merah) [belum_lengkap]",
    Status.UNCERTAIN: "TIDAK DAPAT DIPASTIKAN (Kuning) [tidak_dapat_dipastikan]",
}
STATE_LABEL = {
    "terpenuhi": "TERPENUHI",
    "tidak_terpenuhi": "TIDAK TERPENUHI",
    "tidak_dapat_dipastikan": "TIDAK DAPAT DIPASTIKAN",
}
REASON_LABEL = {
    "terlihat": "terlihat",
    "tidak_terlihat": "tidak terlihat",
    "tidak_terdeteksi": "tidak terdeteksi",
    "kelas_tidak_didukung": "kelas tidak didukung model",
    "kelas_tidak_dipakai_terdeteksi": "kelas tidak dipakai terdeteksi",
    "bukti_bertentangan": "bukti bertentangan",
}


def analisis_gambar(gambar: str | Path, profile: Profile, detector, *, conf_person: float = 0.5,
                    conf_pos: float = 0.5, conf_neg: float = 0.35,
                    conf_pos_items: Optional[dict] = None
                    ) -> tuple[object, list, FrameEvaluation]:
    """Jalankan detektor dan evaluator profil pada satu frame gambar (tanpa checkpoint)."""
    frame = ImageSource(gambar).read()
    detections = detector.detect(frame)
    height, width = frame.shape[:2]
    evaluation = evaluate(detections, profile, supported=getattr(detector, "supported_labels", None),
                          conf_person=conf_person, conf_pos=conf_pos, conf_neg=conf_neg,
                          conf_pos_items=conf_pos_items,
                          view_bounds=(0.0, 0.0, float(width), float(height)))
    return frame, detections, evaluation


def _bukti_item(item: ItemResult, used) -> list:
    labels = {item.item, NEGATIVE_LABEL[item.item]}
    return sorted((d for d in used if d.label in labels), key=lambda d: -d.conf)


def _zone_boxes(profile: Profile, subject_box) -> list:
    px1, py1, px2, py2 = subject_box
    w, h = px2 - px1, py2 - py1
    out = []
    for rule in profile.rules:
        if rule.requirement == Requirement.NOT_NEEDED:
            continue
        y_min, y_max, x_margin = ZONES[rule.item]
        out.append((rule.item, (int(px1 - x_margin * w), int(py1 + y_min * h),
                                int(px2 + x_margin * w), int(py1 + y_max * h))))
    return out


def buat_anotasi(frame, detections, evaluation: FrameEvaluation, profile: Profile, keluaran: str | Path,
                 *, debug: bool = False) -> Path:
    """Gambar bukti dan status pada salinan frame, lalu simpan sebagai JPEG/PNG."""
    import cv2

    from safework.render import draw_overlay

    out = Path(keluaran)
    view = frame.copy()
    if evaluation.person_found:
        status = overall_status(evaluation.items)
        snap = Snapshot(Phase.RESULT, status, evaluation.items, 0.0, 0.0)
        headline = {
            Status.COMPLETE: "LENGKAP",
            Status.INCOMPLETE: "BELUM LENGKAP",
            Status.UNCERTAIN: "TIDAK DAPAT DIPASTIKAN",
        }[status]
        subject = evaluation.person_box
        zones = _zone_boxes(profile, subject) if (debug and subject) else ()
    else:
        snap = Snapshot(Phase.WAITING, None, (), 0.0, 0.0)
        headline = "TIDAK ADA ORANG TERDETEKSI"
        subject = None
        zones = ()
    draw_overlay(view, detections, headline, snap, used=evaluation.used, subject_box=subject,
                 zones=zones, debug=debug)

    suffix = out.suffix.lower()
    if suffix == ".png":
        ext = ".png"
        params = []
    else:
        ext = ".jpg"
        params = [int(cv2.IMWRITE_JPEG_QUALITY), 90]
    ok, buf = cv2.imencode(ext, view, params)
    if not ok:
        raise RuntimeError(f"Gagal menyimpan gambar beranotasi: {out}")
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_bytes(buf.tobytes())
    return out


def _resolve_weights(value: str | Path) -> Path:
    p = Path(value)
    if p.is_file() or p.is_absolute():
        return p
    alt = ROOT / p
    return alt if alt.is_file() else p


IMAGE_EXTS = {".png", ".jpg", ".jpeg"}


def _gambar_dalam_folder(folder: Path) -> list[Path]:
    files = [p for p in folder.iterdir() if p.is_file() and p.suffix.lower() in IMAGE_EXTS]
    return sorted(files, key=lambda p: p.name.lower())


def _status_ringkas(evaluation: FrameEvaluation | None, error: str | None = None) -> str:
    if error:
        return "gagal"
    if evaluation is None or not evaluation.person_found:
        return "tidak_ada_orang_terdeteksi"
    return overall_status(evaluation.items).value


def _keluaran_teks(profile: Profile, gambar: Path, frame, weights: Path, conf: float,
                   detections: list, evaluation: FrameEvaluation, conf_person: float) -> list[str]:
    lines = [
        f"Profil : {profile.name} ({profile.id})",
        "Aturan : " + ", ".join(f"{r.item}={r.requirement.value}" for r in profile.rules),
        f"Gambar : {gambar} ({frame.shape[1]}x{frame.shape[0]})",
        f"Model  : {weights}",
        f"Deteksi: {len(detections)} objek (ambang model {conf:g})",
        "",
    ]
    if not evaluation.person_found:
        lines.extend([
            "Status : MENUNGGU / TIDAK ADA ORANG TERDETEKSI",
            f"         Tidak ada orang dengan keyakinan >= {conf_person:g}; APD tidak dinilai.",
        ])
    else:
        status = overall_status(evaluation.items)
        lines.append("Status : " + STATUS_LABEL[status])
        lines.append("Rincian APD:")
        for item in evaluation.items:
            nama = ITEM_NAMES_ID.get(item.item, item.item)
            req = item.requirement.value
            state = STATE_LABEL.get(item.state.value, item.state.value)
            reason = REASON_LABEL.get(item.reason, item.reason)
            bukti = _bukti_item(item, evaluation.used)
            if bukti:
                teks_bukti = ", ".join(f"{d.label} {d.conf:.3f}" for d in bukti[:3])
            else:
                teks_bukti = "-"
            lines.append(f"  - {nama:<18} [{req:<15}] {state:<22} alasan={reason}; bukti={teks_bukti}")
    lines.append("")
    lines.append("Deteksi mentah model:")
    if detections:
        for d in sorted(detections, key=lambda d: -d.conf):
            x1, y1, x2, y2 = (round(v) for v in d.box)
            lines.append(f"  - {d.label:<10} {d.conf:.3f} box=({x1},{y1},{x2},{y2})")
    else:
        lines.append("  (tidak ada)")
    return lines


def _proses_satu(gambar: Path, profile: Profile, detector, *, weights: Path, conf: float,
                 conf_person: float, conf_pos: float, conf_neg: float, keluaran: Path | None,
                 debug: bool, conf_pos_items: Optional[dict] = None
                 ) -> tuple[list[str], FrameEvaluation | None, str | None]:
    try:
        frame, detections, evaluation = analisis_gambar(
            gambar, profile, detector,
            conf_person=conf_person, conf_pos=conf_pos, conf_neg=conf_neg,
            conf_pos_items=conf_pos_items)
    except (FileNotFoundError, ValueError) as exc:
        return [f"Gagal memproses gambar: {gambar}", f"  {exc}"], None, str(exc)

    lines = _keluaran_teks(profile, gambar, frame, weights, conf, detections, evaluation, conf_person)
    if keluaran:
        try:
            out = buat_anotasi(frame, detections, evaluation, profile, keluaran, debug=debug)
        except RuntimeError as exc:
            return lines + [f"Gagal menyimpan anotasi: {exc}"], evaluation, str(exc)
        lines.append("")
        lines.append(f"Anotasi disimpan: {out}")
    return lines, evaluation, None


def main(argv: Optional[list[str]] = None) -> int:
    ap = argparse.ArgumentParser(description="Uji gambar/folder dengan model dan profil SAFEWORK AI (tanpa kamera)")
    ap.add_argument("gambar", help="berkas gambar atau folder berisi gambar (.jpg/.jpeg/.png)")
    ap.add_argument("--profil", default=None, help="id profil (default: profil aktif)")
    ap.add_argument("--data-dir", default=str(ROOT / "data"), help="folder data berisi profiles.json")
    ap.add_argument("--weights", default=str(ROOT / "runs" / "ppe-v2-ft1" / "weights" / "best.pt"))
    ap.add_argument("--person-weights", default=None,
                    help="bobot model tambahan untuk deteksi orang (bila model utama tidak punya kelas person)")
    ap.add_argument("--conf", type=float, default=0.25, help="ambang minimum keluaran model")
    ap.add_argument("--imgsz", type=int, default=None,
                    help="ukuran inferensi model (default: bawaan YoloDetector 640; model 6 kelas dilatih di 960)")
    ap.add_argument("--person-imgsz", type=int, default=None,
                    help="ukuran inferensi model tambahan (orang), default 640; lebih kecil = lebih cepat")
    ap.add_argument("--conf-person", type=float, default=0.5, help="ambang keyakinan orang")
    ap.add_argument("--conf-pos", type=float, default=0.5, help="ambang keyakinan APD terpasang")
    ap.add_argument("--conf-pos-item", action="append", default=[], metavar="ITEM=ANGKA",
                    help="ambang keyakinan APD terpasang khusus per item, mis. vest=0.94 (boleh diulang/koma)")
    ap.add_argument("--conf-neg", type=float, default=0.35, help='ambang keyakinan kelas "tidak dipakai"')
    ap.add_argument("--keluaran", default=None,
                    help="simpan gambar beranotasi (.jpg/.png); untuk folder, ini dipakai sebagai folder keluaran")
    ap.add_argument("--debug", action="store_true", help="gambar zona APD pada keluaran anotasi")
    a = ap.parse_args(argv)

    conf_pos_items: dict[str, float] = {}
    for raw in a.conf_pos_item:
        for part in raw.split(","):
            part = part.strip()
            if not part:
                continue
            item, sep, val = part.partition("=")
            if not sep or not item.strip():
                ap.error("--conf-pos-item harus berformat item=angka, mis. vest=0.94")
            try:
                conf_pos_items[item.strip().lower()] = float(val)
            except ValueError:
                ap.error(f"--conf-pos-item: angka tidak valid untuk '{item.strip()}': {val}")

    data_dir = Path(a.data_dir)
    if not data_dir.is_absolute() and not data_dir.exists():
        alt = ROOT / data_dir
        if alt.exists():
            data_dir = alt
    profiles = ProfileStore(data_dir / "profiles.json")
    try:
        profile = profiles.get(a.profil) if a.profil else profiles.active()
    except KeyError as exc:
        tersedia = ", ".join(p.id for p in profiles.list())
        raise SystemExit(f"Profil '{a.profil}' tidak dikenal. Pilihan: {tersedia}") from exc

    weights = _resolve_weights(a.weights)
    if not weights.is_file():
        raise SystemExit(f"Berkas bobot tidak ditemukan: {a.weights}")

    target = Path(a.gambar)
    det_kwargs = {"conf": a.conf}
    if a.imgsz:
        det_kwargs["imgsz"] = a.imgsz
    if a.person_weights:
        pw = _resolve_weights(a.person_weights)
        if not pw.is_file():
            raise SystemExit(f"Berkas bobot person tidak ditemukan: {a.person_weights}")
        det_kwargs["person_weights"] = str(pw)
    if a.person_imgsz:
        det_kwargs["person_imgsz"] = a.person_imgsz
    detector = YoloDetector(str(weights), **det_kwargs)

    if target.is_dir():
        gambar_list = _gambar_dalam_folder(target)
        if not gambar_list:
            raise SystemExit(f"Tidak ada berkas gambar (.png/.jpg/.jpeg) di folder: {target}")
        out_dir = Path(a.keluaran) if a.keluaran else None
        if out_dir:
            out_dir.mkdir(parents=True, exist_ok=True)
        ringkasan = []
        counts = {"lengkap": 0, "belum_lengkap": 0, "tidak_dapat_dipastikan": 0,
                  "tidak_ada_orang_terdeteksi": 0, "gagal": 0}
        for i, gambar in enumerate(gambar_list):
            if i:
                print()
                print("=" * 72)
                print()
            keluaran = (out_dir / gambar.name) if out_dir else None
            lines, evaluation, error = _proses_satu(
                gambar, profile, detector, weights=weights, conf=a.conf,
                conf_person=a.conf_person, conf_pos=a.conf_pos, conf_neg=a.conf_neg,
                keluaran=keluaran, debug=a.debug, conf_pos_items=conf_pos_items)
            for line in lines:
                print(line)
            status = _status_ringkas(evaluation, error)
            ringkasan.append((gambar.name, status))
            counts[status] = counts.get(status, 0) + 1

        print()
        print("Ringkasan folder:")
        for name, status in ringkasan:
            print(f"  - {name}: {status}")
        print(
            "Total: "
            f"{len(ringkasan)} gambar; "
            f"LENGKAP: {counts['lengkap']}; "
            f"BELUM LENGKAP: {counts['belum_lengkap']}; "
            f"TIDAK DAPAT DIPASTIKAN: {counts['tidak_dapat_dipastikan']}; "
            f"TIDAK ADA ORANG TERDETEKSI: {counts['tidak_ada_orang_terdeteksi']}; "
            f"GAGAL: {counts['gagal']}"
        )
        return 0

    # Single-image mode (preserve existing behavior)
    try:
        frame, detections, evaluation = analisis_gambar(
            a.gambar, profile, detector,
            conf_person=a.conf_person, conf_pos=a.conf_pos, conf_neg=a.conf_neg,
            conf_pos_items=conf_pos_items)
    except (FileNotFoundError, ValueError) as exc:
        raise SystemExit(f"Gagal menguji gambar: {exc}") from exc

    for line in _keluaran_teks(profile, Path(a.gambar), frame, weights, a.conf, detections, evaluation,
                               a.conf_person):
        print(line)

    if a.keluaran:
        try:
            out = buat_anotasi(frame, detections, evaluation, profile, a.keluaran, debug=a.debug)
        except RuntimeError as exc:
            raise SystemExit(str(exc)) from exc
        print(f"\nAnotasi disimpan: {out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
