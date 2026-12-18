"""Sumber gambar: kamera USB lewat OpenCV dan berkas gambar statis untuk uji tanpa kamera."""
from __future__ import annotations

import logging
import os
import time
from pathlib import Path

log = logging.getLogger(__name__)


class Camera:
    """Webcam USB. `read()` mengembalikan None bila gagal; kamera dibuka ulang otomatis setelah beberapa kegagalan."""

    def __init__(self, index: int = 0, width: int = 1280, height: int = 720, backend: str = "auto",
                 reopen_every: float = 2.0):
        self.index = index
        self.width = width
        self.height = height
        self.backend = backend
        self.reopen_every = reopen_every
        self._cap = None
        self._next_open = 0.0
        self._fails = 0

    def _open_once(self, cv2, api):
        cap = cv2.VideoCapture(self.index, api)
        if not cap.isOpened():
            cap.release()
            return None, False
        # MJPG menghemat bandwidth USB (penting bila lewat hub) dan beban CPU.
        cap.set(cv2.CAP_PROP_FOURCC, cv2.VideoWriter_fourcc(*"MJPG"))
        cap.set(cv2.CAP_PROP_FRAME_WIDTH, self.width)
        cap.set(cv2.CAP_PROP_FRAME_HEIGHT, self.height)
        has_signal = False
        for _ in range(3):
            ok, frame = cap.read()
            if ok and frame is not None and int(frame.max()) > 0:
                has_signal = True
                break
        return cap, has_signal

    def _open(self):
        import cv2

        apis = {
            "auto": cv2.CAP_ANY,
            "dshow": getattr(cv2, "CAP_DSHOW", cv2.CAP_ANY),   # Windows: biasanya paling cepat terbuka
            "msmf": getattr(cv2, "CAP_MSMF", cv2.CAP_ANY),
            "v4l2": getattr(cv2, "CAP_V4L2", cv2.CAP_ANY),     # Linux
        }
        api = apis.get(self.backend, cv2.CAP_ANY)
        cap, has_signal = self._open_once(cv2, api)
        if cap is None:
            return None
        if not has_signal:
            # Sebagian webcam USB pada DirectShow mengirim frame nol penuh tepat setelah buka-tutup cepat.
            cap.release()
            time.sleep(0.4)
            cap, _ = self._open_once(cv2, api)
        return cap

    def read(self):
        now = time.monotonic()
        if self._cap is None:
            if now < self._next_open:
                return None
            self._cap = self._open()
            if self._cap is None:
                self._next_open = now + self.reopen_every
                log.warning("Kamera %s belum bisa dibuka", self.index)
                return None
        ok, frame = self._cap.read()
        if not ok or frame is None:
            self._fails += 1
            if self._fails >= 3:
                self._cap.release()
                self._cap = None
                self._fails = 0
                self._next_open = now + self.reopen_every
            return None
        self._fails = 0
        return frame

    def close(self) -> None:
        if self._cap is not None:
            self._cap.release()
            self._cap = None


def baca_gambar(path: str | os.PathLike):
    """Baca berkas gambar menjadi array BGR. Memakai imdecode agar path Unicode di Windows tetap aman."""
    import cv2
    import numpy as np

    p = Path(path)
    if not p.is_file():
        raise FileNotFoundError(f"Berkas gambar tidak ditemukan: {p}")
    raw = np.fromfile(str(p), dtype=np.uint8)
    frame = cv2.imdecode(raw, cv2.IMREAD_COLOR) if raw.size else None
    if frame is None:
        raise ValueError(f"Berkas gambar tidak dapat dibaca sebagai gambar: {p}")
    return frame


class ImageSource:
    """Sumber gambar statis untuk menguji pipeline tanpa kamera.

    Setiap `read()` mengembalikan salinan frame baru supaya overlay kotak deteksi tidak menumpuk
    pada gambar aslinya saat mode uji gambar dijalankan berulang.
    """

    def __init__(self, path: str | os.PathLike):
        self.path = Path(path)
        self._frame = baca_gambar(self.path)

    def read(self):
        return self._frame.copy()

    def close(self) -> None:
        pass
