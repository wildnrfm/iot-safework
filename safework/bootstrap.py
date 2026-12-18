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
        detector = YoloDetector(s.weights, conf=s.conf)

    # Mode gambar statis tidak punya variasi antar-frame; konfirmasi 4 frame berturut-turut tidak perlu
    # dan bisa membuat semua APD tampak "belum stabil" saat inferensi pertama di CPU masih lambat.
    image_mode = mode == "gambar"
    checkpoint = Checkpoint(profiles.active(), CheckpointConfig(
        confirm_frames=1 if image_mode else s.confirm_frames,
        violation_votes=s.violation_votes, window_frames=s.window_frames,
        check_seconds=min(s.check_seconds, 1.0) if image_mode else s.check_seconds,
        min_check_seconds=0.0 if image_mode else s.min_check_seconds,
        hold_seconds=s.hold_seconds, absent_seconds=s.absent_seconds))
    runner = Runner(source, detector, profiles, checkpoint, indicator, history, RunnerConfig(
        target_fps=s.target_fps, conf_person=s.conf_person, conf_pos=s.conf_pos, conf_neg=s.conf_neg,
        roi=s.roi, debug=s.debug, crop_to_roi=s.roi_crop))
    return Service(runner, profiles, history, indicator, mode=mode,
                   admin_token=s.admin_token, retention_days=s.retention_days)
