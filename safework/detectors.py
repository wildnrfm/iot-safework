"""Detektor objek: pembungkus YOLO (Ultralytics) dengan pemetaan nama kelas ke label kanonis."""
from __future__ import annotations

from typing import Optional

from .labels import PERSON, canonical_label
from .schemas import Detection


def plain_orange_shirt(frame, box) -> bool:
    """True bila kotak didominasi oranye polos tanpa cukup pita reflektif (mis. kaus oranye).

    Model 6 kelas kadang memberi confidence tinggi (0,93-0,95) pada kaus oranye polos sebagai
    `vest`. Rompi reflektif asli punya pita abu-abu terang / kuning-hijau yang jelas, bahkan saat
    difoto dari layar ponsel; kaus oranye polos hampir tidak punya piksel seperti itu. Rompi
    merah (mis. profil penyemprot) tidak terpengaruh karena warnanya bukan oranye.
    """
    try:
        import cv2
        import numpy as np

        height, width = frame.shape[:2]
        x1, y1, x2, y2 = (int(round(float(v))) for v in box)
        x1, y1 = max(0, x1), max(0, y1)
        x2, y2 = min(width, x2), min(height, y2)
        if x2 - x1 < 8 or y2 - y1 < 8:
            return False
        inset_x, inset_y = int(0.1 * (x2 - x1)), int(0.1 * (y2 - y1))
        crop = frame[y1 + inset_y:y2 - inset_y, x1 + inset_x:x2 - inset_x]
        if crop.size == 0:
            return False
        hsv = cv2.cvtColor(crop, cv2.COLOR_BGR2HSV)
        h = hsv[:, :, 0].astype(np.int16)
        s = hsv[:, :, 1].astype(np.int16)
        v = hsv[:, :, 2].astype(np.int16)
        orange = (h >= 5) & (h <= 22) & (s > 110) & (v > 90)
        if float(orange.mean()) < 0.80:
            return False
        neutral = (s < 95) & (v > 85)                          # pita reflektif abu-abu/putih
        lime = (h >= 25) & (h <= 50) & (s >= 80) & (v > 110)  # pita kuning-hijau
        return float((neutral | lime).mean()) < 0.10
    except Exception:  # noqa: BLE001 - pemeriksaan opsional, jangan gagalkan deteksi
        return False


class YoloDetector:
    """Memuat bobot YOLO dan mengubah hasilnya menjadi daftar `Detection` berlabel kanonis.

    Kelas yang tidak dikenal (mis. "none") diabaikan. `supported_labels` dipakai evaluator untuk
    membedakan "APD tidak terlihat" dari "model memang tidak punya kelas ini".

    Bila model utama tidak punya kelas `person` (mis. model 6 kelas APD), `person_weights` dapat
    diisi bobot model lain yang punya kelas `person`; deteksi `person` diambil dari model tersebut.
    """

    supports_crop = True   # hasilnya hanya bergantung pada gambar, jadi boleh diberi potongan frame (ROI)

    def __init__(self, weights: str, conf: float = 0.25, imgsz: int = 640, device=None,
                 person_weights: Optional[str] = None, person_imgsz: int = 640,
                 verify_vest: bool = True):
        from ultralytics import YOLO  # diimpor di sini agar mode simulasi tidak membutuhkannya

        self.model = YOLO(weights)
        self.conf = conf
        self.imgsz = imgsz
        self.device = device
        self.verify_vest = verify_vest
        self._class_map = {int(cid): canonical_label(name) for cid, name in self.model.names.items()}
        self.supported_labels = {label for label in self._class_map.values() if label}

        self._person_model = None
        self._person_class_ids: set[int] = set()
        self._person_imgsz = person_imgsz
        if person_weights and PERSON not in self.supported_labels:
            self._person_model = YOLO(person_weights)
            self._person_class_ids = {
                int(cid) for cid, name in self._person_model.names.items()
                if canonical_label(name) == PERSON
            }
            if self._person_class_ids:
                self.supported_labels.add(PERSON)

    def warmup(self) -> None:
        """Prediksi pertama YOLO di CPU bisa memakan beberapa detik (inisialisasi internal model);
        jalankan sekali pada gambar kosong di awal agar frame kamera nyata tidak tertunda."""
        import numpy as np

        self.detect(np.zeros((480, 640, 3), dtype=np.uint8))

    def detect(self, frame) -> list[Detection]:
        result = self.model.predict(frame, conf=self.conf, imgsz=self.imgsz, device=self.device, verbose=False)[0]
        detections: list[Detection] = []
        for box in result.boxes:
            label = self._class_map.get(int(box.cls[0]))
            if label is None:
                continue
            x1, y1, x2, y2 = (float(v) for v in box.xyxy[0].tolist())
            if self.verify_vest and label == "vest" and plain_orange_shirt(frame, (x1, y1, x2, y2)):
                continue
            detections.append(Detection(label, float(box.conf[0]), (x1, y1, x2, y2)))
        if self._person_model is not None:
            pres = self._person_model.predict(frame, conf=self.conf, imgsz=self._person_imgsz,
                                              device=self.device, verbose=False)[0]
            for box in pres.boxes:
                if int(box.cls[0]) not in self._person_class_ids:
                    continue
                x1, y1, x2, y2 = (float(v) for v in box.xyxy[0].tolist())
                detections.append(Detection(PERSON, float(box.conf[0]), (x1, y1, x2, y2)))
        return detections
