"""Indikator virtual: lampu dan buzzer ditampilkan di dashboard (tanpa hardware)."""
from __future__ import annotations

import threading

from .base import Indicator, Lamp


class VirtualIndicator(Indicator):
    """Menyimpan keadaan lampu. Dashboard membacanya lewat /api/state dan memainkan bunyi
    setiap kali `beep_seq` bertambah: `beep_lamp` GREEN = 1x beep pendek, RED = beep panjang 3 detik.
    Kuning, OFF, dan FAULT tidak menaikkan `beep_seq` (diam)."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._lamp = Lamp.OFF
        self._beep_seq = 0
        self._beep_lamp = ""
        self._test_seq = 0
        self._sound = True   # bunyi status aktif; tombol Suara OFF mematikan beep_seq

    def set_lamp(self, lamp: Lamp) -> None:
        with self._lock:
            if self._sound and lamp != self._lamp and lamp in (Lamp.GREEN, Lamp.RED):
                self._beep_seq += 1
                self._beep_lamp = lamp.value
            self._lamp = lamp

    def set_sound(self, enabled: bool) -> None:
        with self._lock:
            self._sound = bool(enabled)

    def test(self) -> None:
        with self._lock:
            self._test_seq += 1

    def manual(self, lamp: Lamp) -> None:
        # Tombol cadangan demo: set lampu tanpa menaikkan beep_seq (browser memainkan bunyi
        # sendiri saat klik, agar tetap berbunyi meski tombol Suara OFF - seperti tombol Uji).
        with self._lock:
            self._lamp = lamp

    def info(self) -> dict:
        with self._lock:
            return {"lamp": self._lamp.value, "beep_seq": self._beep_seq,
                    "beep_lamp": self._beep_lamp, "test_seq": self._test_seq,
                    "sound": self._sound}
