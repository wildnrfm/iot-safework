"""Evaluator profil: ubah hasil deteksi satu frame menjadi status per APD.

Prinsip:
  * APD wajib yang tidak terdeteksi pada zona tubuh yang TERLIHAT (tidak terpotong tepi frame)
    dianggap TIDAK TERPENUHI (pelanggaran).
  * Bila zona tubuhnya tidak terlihat (mis. kepala terpotong di tepi atas frame), hasilnya
    "tidak dapat dipastikan", bukan pelanggaran.
  * Kelas "tidak dipakai" (no_helmet, no_gloves, ...) tetap dihitung sebagai bukti pelanggaran
    bila model memilikinya.
  * Fungsi ini murni (tanpa kamera/model/jam) sehingga mudah diuji dengan data buatan.
"""
from __future__ import annotations

from typing import Iterable, Optional

from .labels import NEGATIVE_LABEL, PERSON, ZONES
from .schemas import (Detection, FrameEvaluation, ItemResult, ItemState, PpeRule, Profile, Requirement, Status)


def in_zone(det: Detection, person: Detection, item: str) -> bool:
    """Apakah pusat kotak deteksi berada di zona tubuh yang sesuai untuk APD `item`?"""
    y_min, y_max, x_margin = ZONES[item]
    px1, py1, px2, py2 = person.box
    w, h = px2 - px1, py2 - py1
    if w <= 0 or h <= 0:
        return False
    cx, cy = det.center
    return (px1 - x_margin * w <= cx <= px2 + x_margin * w) and (py1 + y_min * h <= cy <= py1 + y_max * h)


def zone_visible(person: Detection, item: str,
                 view_bounds: Optional[tuple[float, float, float, float]]) -> bool:
    """Apakah bagian tubuh untuk APD `item` terlihat utuh di dalam area pandang (tidak terpotong tepi frame)?

    `view_bounds` = (x1, y1, x2, y2) area yang terlihat model dalam piksel (frame penuh atau ROI).
    None = anggap semua zona tubuh terlihat.
    """
    if view_bounds is None:
        return True
    bx1, by1, bx2, by2 = view_bounds
    px1, py1, px2, py2 = person.box
    eps_x = max(2.0, 0.002 * max(0.0, bx2 - bx1))
    eps_y = max(2.0, 0.002 * max(0.0, by2 - by1))
    if item in ("helmet", "goggles", "mask") and py1 <= by1 + eps_y:   # kepala terpotong tepi atas
        return False
    if item == "boots" and py2 >= by2 - eps_y:                        # kaki terpotong tepi bawah
        return False
    if item in ("gloves", "vest") and (px1 <= bx1 + eps_x or px2 >= bx2 - eps_x):
        return False                            # sisi tubuh terpotong tepi kiri/kanan
    return True


def filter_roi(detections: list[Detection], roi: Optional[tuple[float, float, float, float]],
               width: float, height: float) -> list[Detection]:
    """Buang deteksi yang pusatnya di luar area pemeriksaan (ROI = pecahan 0-1 dari lebar/tinggi frame).
    Berguna untuk mengabaikan latar belakang yang berantakan atau orang lain di luar penanda."""
    if roi is None:
        return detections
    x1, y1, x2, y2 = roi[0] * width, roi[1] * height, roi[2] * width, roi[3] * height
    return [d for d in detections if x1 <= d.center[0] <= x2 and y1 <= d.center[1] <= y2]


def _evaluate_item(rule: PpeRule, person: Detection, detections: list[Detection],
                   supported: Optional[set[str]], conf_pos: float,
                   conf_neg: float,
                   view_bounds: Optional[tuple[float, float, float, float]] = None
                   ) -> tuple[ItemResult, list[Detection]]:
    """Mengembalikan status APD dan daftar deteksi yang dipakai sebagai bukti."""
    pos_label = rule.item
    neg_label = NEGATIVE_LABEL[rule.item]
    if supported is not None and pos_label not in supported and neg_label not in supported:
        return ItemResult(rule.item, rule.requirement, ItemState.UNCERTAIN, "kelas_tidak_didukung"), []

    pos = [d for d in detections if d.label == pos_label and d.conf >= conf_pos and in_zone(d, person, rule.item)]
    neg = [d for d in detections if d.label == neg_label and d.conf >= conf_neg and in_zone(d, person, rule.item)]
    used = pos + neg

    if pos and neg:
        return ItemResult(rule.item, rule.requirement, ItemState.UNCERTAIN, "bukti_bertentangan"), used
    if pos:
        return ItemResult(rule.item, rule.requirement, ItemState.MET, "terlihat"), used
    if neg:
        return ItemResult(rule.item, rule.requirement, ItemState.NOT_MET, "kelas_tidak_dipakai_terdeteksi"), used
    if not zone_visible(person, rule.item, view_bounds):
        return ItemResult(rule.item, rule.requirement, ItemState.UNCERTAIN, "tidak_terlihat"), []
    return ItemResult(rule.item, rule.requirement, ItemState.NOT_MET, "tidak_terdeteksi"), []


def evaluate(detections: list[Detection], profile: Profile, *, supported: Optional[set[str]] = None,
             conf_person: float = 0.5, conf_pos: float = 0.5, conf_neg: float = 0.35,
             conf_pos_items: Optional[dict[str, float]] = None,
             view_bounds: Optional[tuple[float, float, float, float]] = None) -> FrameEvaluation:
    """Evaluasi satu frame. `supported` = himpunan label kanonis yang bisa dihasilkan model (None = semua).
    `conf_pos_items` = ambang `conf_pos` khusus per item, mis. {"vest": 0.94}.
    `view_bounds` = area yang terlihat model (x1, y1, x2, y2) dalam piksel; dipakai untuk tahu apakah
    zona tubuh terpotong tepi frame (None = anggap semua zona terlihat)."""
    persons = [d for d in detections if d.label == PERSON and d.conf >= conf_person]
    if not persons:
        return FrameEvaluation(person_found=False)
    person = max(persons, key=lambda d: d.area)  # pos cek: satu pekerja, ambil yang terbesar di frame
    items: list[ItemResult] = []
    used: list[Detection] = []
    for rule in profile.rules:
        if rule.requirement == Requirement.NOT_NEEDED:
            continue
        threshold = (conf_pos_items or {}).get(rule.item, conf_pos)
        item, evidence = _evaluate_item(rule, person, detections, supported, threshold, conf_neg, view_bounds)
        items.append(item)
        used.extend(evidence)
    return FrameEvaluation(person_found=True, items=tuple(items), person_box=person.box, used=tuple(used))


def overall_status(items: Iterable[ItemResult]) -> Status:
    """Status akhir dari status per APD. APD opsional tidak memengaruhi hasil."""
    required = [i for i in items if i.requirement == Requirement.REQUIRED]
    if any(i.state == ItemState.NOT_MET for i in required):
        return Status.INCOMPLETE
    if any(i.state == ItemState.UNCERTAIN for i in required):
        return Status.UNCERTAIN
    return Status.COMPLETE
