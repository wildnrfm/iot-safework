"""Rangkai komponen menjadi satu Service sesuai pengaturan."""
from __future__ import annotations

import logging
from pathlib import Path

from .checkpoint import Checkpoint, CheckpointConfig
from .config import Settings
from .indicators import Indicator, MultiIndicator, SerialIndicator, VirtualIndicator
from .profiles import ProfileStore
from .runner import Runner, RunnerConfig
from .service import Service
from .storage import HistoryStore

log = logging.getLogger(__name__)


def build_service(s: Settings) -> Service:
    data = Path(s.data_dir)
    data.mkdir(parents=True, exist_ok=True)
    profiles = ProfileStore(data / "profiles.json")
    history = HistoryStore(data / "history.db")

    # Indikator virtual selalu aktif (dashboard); ESP32 ditambahkan bila port serial diberikan.
    indicators: list[Indicator] = [VirtualIndicator()]
    if s.serial_port:
        indicators.append(SerialIndicator(s.serial_port))
        log.info("Indikator ESP32 di %s", s.serial_port)
    indicator = MultiIndicator(indicators)

    if s.fake:
        from .fakes import ScriptedDetector, SyntheticSource

        source = SyntheticSource()
        detector = ScriptedDetector(profiles.active)
        mode = "simulasi"
    else:
        from .detectors import YoloDetector
        from .sources import Camera, ImageSource

        if s.image:
            source = ImageSource(s.image)
            mode = "gambar"
            log.info("Mode uji gambar statis: %s", s.image)
        else:
            source = Camera(s.camera_index, s.camera_width, s.camera_height, s.camera_backend)
            mode = "nyata"
        det_kwargs = {"conf": s.conf}
        if s.imgsz != 640:   # hanya kirim bila bukan bawaan agar mock detektor lama tetap kompatibel
            det_kwargs["imgsz"] = s.imgsz
        if s.person_weights:
            det_kwargs["person_weights"] = s.person_weights
        if s.person_imgsz != 640:
            det_kwargs["person_imgsz"] = s.person_imgsz
        detector = YoloDetector(s.weights, **det_kwargs)

    # Mode gambar statis tidak punya variasi antar-frame; satu evaluasi sudah mewakili seluruh bukti.
    # confirm_frames=1, violation_votes=1, dan violation_seconds=0 mencegah hasil "belum stabil"
    # saat inferensi CPU lambat (batas waktu check_seconds bisa habis sebelum bukti terkumpul).
    image_mode = mode == "gambar"
    checkpoint = Checkpoint(profiles.active(), CheckpointConfig(
        confirm_frames=1 if image_mode else s.confirm_frames,
        violation_votes=1 if image_mode else s.violation_votes,
        window_seconds=s.window_seconds,
        violation_seconds=0.0 if image_mode else s.violation_seconds,
        check_seconds=min(s.check_seconds, 1.0) if image_mode else s.check_seconds,
        min_check_seconds=0.0 if image_mode else s.min_check_seconds,
        hold_seconds=s.hold_seconds, absent_seconds=s.absent_seconds))
    runner = Runner(source, detector, profiles, checkpoint, indicator, history, RunnerConfig(
        target_fps=s.target_fps, conf_person=s.conf_person, conf_pos=s.conf_pos, conf_neg=s.conf_neg,
        conf_pos_items=s.conf_pos_items, roi=s.roi, debug=s.debug, crop_to_roi=s.roi_crop, mirror=s.mirror))
    return Service(runner, profiles, history, indicator, mode=mode,
                   admin_token=s.admin_token, retention_days=s.retention_days)
