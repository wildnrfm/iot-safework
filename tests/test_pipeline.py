import tempfile
import time
import unittest
from pathlib import Path

from safework.checkpoint import Checkpoint, CheckpointConfig
from safework.config import Settings
from safework.fakes import ScriptedDetector, SyntheticSource
from safework.indicators import MultiIndicator, VirtualIndicator
from safework.profiles import ProfileStore
from safework.runner import Runner, RunnerConfig
from safework.schemas import Status
from safework.service import Service
from safework.storage import HistoryStore
from safework.app import create_app

from .helpers import wait_for


class CropDetector:
    """Detektor palsu yang mencatat ukuran gambar yang diterimanya."""
    supports_crop = True
    supported_labels = None

    def __init__(self):
        self.shapes = []

    def detect(self, frame):
        from safework.schemas import Detection
        self.shapes.append(tuple(frame.shape[:2]))
        return [Detection("person", 0.9, (10.0, 20.0, 50.0, 60.0))]


class ToggleSource:
    """Kamera palsu yang bisa 'dicabut'."""

    def __init__(self):
        self.ok = True
        self._inner = SyntheticSource(320, 180)

    def read(self):
        return self._inner.read() if self.ok else None

    def close(self):
        pass


def build(source, detector_factory, runner_cfg=None):
    tmp = tempfile.TemporaryDirectory()
    profiles = ProfileStore(Path(tmp.name) / "profiles.json")
    history = HistoryStore(":memory:")
    virtual = VirtualIndicator()
    indicator = MultiIndicator([virtual])
    cfg = CheckpointConfig(confirm_frames=2, violation_seconds=0.2, check_seconds=0.6,
                           min_check_seconds=0.2, hold_seconds=0.4, absent_seconds=0.3)
    cp = Checkpoint(profiles.active(), cfg)
    runner = Runner(source, detector_factory(profiles), profiles, cp, indicator, history,
                    runner_cfg or RunnerConfig(target_fps=40, fault_after_seconds=0.3))
    service = Service(runner, profiles, history, indicator, mode="simulasi", admin_token="rahasia")
    return tmp, service, virtual


class PipelineTests(unittest.TestCase):
    def test_smoke_endpoint_fastapi(self):
        from fastapi.testclient import TestClient

        tmp, svc, _ = build(SyntheticSource(64, 64), lambda p: ScriptedDetector(p.active))
        self.addCleanup(tmp.cleanup)
        app = create_app(svc)

        with TestClient(app) as client:
            home = client.get("/")
            self.assertEqual(home.status_code, 200)
            for marker in ('id="nav-icons"', 'id="apd-profile-name"', "APD_ICONS", "seg-btn"):
                self.assertIn(marker, home.text)
            self.assertEqual(client.get("/api/state").status_code, 200)
            self.assertEqual(client.get("/api/summary").status_code, 200)
            self.assertEqual(client.get("/api/history.csv").status_code, 200)
            self.assertEqual(client.post("/api/profiles/active", json={"id": "pekerja-proyek-desa"}).status_code, 401)
            self.assertEqual(client.post("/api/indicator/test").status_code, 401)
            allowed = client.post(
                "/api/profiles/active",
                json={"id": "pekerja-proyek-desa"},
                headers={"X-Admin-Token": "rahasia"},
            )
            self.assertEqual(allowed.status_code, 200)
            before_test = client.get("/api/state").json()["indicator"]["test_seq"]
            test_ok = client.post("/api/indicator/test", headers={"X-Admin-Token": "rahasia"})
            self.assertEqual(test_ok.status_code, 200)
            self.assertEqual(client.get("/api/state").json()["indicator"]["test_seq"], before_test + 1)

    def test_toggle_suara_lewat_api_mematikan_bunyi_status(self):
        from fastapi.testclient import TestClient

        tmp, svc, virtual = build(SyntheticSource(64, 64), lambda p: ScriptedDetector(p.active))
        self.addCleanup(tmp.cleanup)
        app = create_app(svc)

        with TestClient(app) as client:
            self.assertTrue(client.get("/api/state").json()["sound"])
            muted = client.post("/api/indicator/sound", json={"enabled": False},
                                headers={"X-Admin-Token": "rahasia"})
            self.assertEqual(muted.status_code, 200)
            virtual.show_status(Status.INCOMPLETE)
            self.assertEqual(virtual.info()["beep_seq"], 0)          # mute: LED merah, tanpa bunyi
            self.assertFalse(client.get("/api/state").json()["sound"])
            virtual.test()
            self.assertEqual(virtual.info()["test_seq"], 1)          # Uji tetap berbunyi

    def test_tombol_manual_mengirim_lampu_dan_tidak_bisa_sembarang_warna(self):
        from fastapi.testclient import TestClient

        tmp, svc, virtual = build(SyntheticSource(64, 64), lambda p: ScriptedDetector(p.active))
        self.addCleanup(tmp.cleanup)
        app = create_app(svc)

        with TestClient(app) as client:
            self.assertEqual(client.post("/api/indicator/manual", json={"lamp": "GREEN"}).status_code, 401)
            ok = client.post("/api/indicator/manual", json={"lamp": "GREEN"},
                             headers={"X-Admin-Token": "rahasia"})
            self.assertEqual(ok.status_code, 200)
            self.assertEqual(virtual.info()["lamp"], "GREEN")
            bad = client.post("/api/indicator/manual", json={"lamp": "FAULT"},
                              headers={"X-Admin-Token": "rahasia"})
            self.assertEqual(bad.status_code, 422)

    def test_tombol_manual_mengubah_status_dan_daftar_apd(self):
        from fastapi.testclient import TestClient

        # present_seconds=0 -> kamera tidak pernah mendeteksi orang, status palsu bertahan.
        tmp, svc, _ = build(SyntheticSource(64, 64),
                            lambda p: ScriptedDetector(p.active, present_seconds=0))
        self.addCleanup(tmp.cleanup)
        svc.profiles.set_active("pekerja-proyek-desa")   # helm/vest/sepatu/sarung wajib, kacamata opsional
        app = create_app(svc)

        with TestClient(app) as client:
            green = client.post("/api/indicator/manual", json={"lamp": "GREEN"},
                                headers={"X-Admin-Token": "rahasia"})
            self.assertEqual(green.status_code, 200)
            st = client.get("/api/state").json()
            self.assertEqual((st["phase"], st["status"], st["headline"]), ("hasil", "lengkap", "Lengkap"))
            by_item = {i["item"]: (i["state"], i["requirement"]) for i in st["items"]}
            self.assertEqual(by_item["helmet"], ("terpenuhi", "wajib"))
            self.assertEqual(by_item["goggles"], ("menunggu", "opsional"))  # opsional tak dicentang
            self.assertNotIn("mask", by_item)

            red = client.post("/api/indicator/manual", json={"lamp": "RED"},
                              headers={"X-Admin-Token": "rahasia"})
            self.assertEqual(red.status_code, 200)
            st2 = client.get("/api/state").json()
            self.assertEqual((st2["phase"], st2["status"], st2["headline"]),
                             ("hasil", "belum_lengkap", "Belum lengkap"))

    def test_status_palsu_bersih_saat_hasil_sungguhan_keluar(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        profiles = ProfileStore(Path(tmp.name) / "profiles.json")
        history = HistoryStore(":memory:")
        ind = VirtualIndicator()

        class StubRunner:
            def __init__(self):
                self.indicator = ind
                self.phase = "menunggu"

            def state(self):
                return {"phase": self.phase, "status": None, "headline": "Menunggu pekerja",
                        "detail": "-", "items": [], "profile": {"id": "p", "name": "P"},
                        "indicator": self.indicator.info()}

            @property
            def stopped(self):
                return True

            def start(self):
                pass

            def stop(self):
                pass

            def request_stop(self):
                pass

            def wait_for_frame(self, after_id, timeout=1.0):
                return after_id, None

        svc = Service(StubRunner(), profiles, history, MultiIndicator([ind]), mode="simulasi")
        svc.manual_lamp("GREEN")
        self.assertEqual(svc.state()["status"], "lengkap")
        svc.runner.phase = "memeriksa"                 # deteksi nyata mulai
        svc.state()
        svc.runner.phase = "hasil"                     # hasil sungguhan final
        st = svc.state()
        self.assertIsNone(svc.manual_result)           # status palsu dibersihkan
        self.assertNotEqual(st["status"], "lengkap")   # hasil nyata (None) mengambil alih

    def test_simulasi_menghasilkan_riwayat_lampu_dan_video(self):
        tmp, svc, virtual = build(SyntheticSource(320, 180),
                                  lambda p: ScriptedDetector(p.active, present_seconds=1.5, gap_seconds=0.6))
        self.addCleanup(tmp.cleanup)
        svc.start()
        try:
            self.assertTrue(wait_for(lambda: len(svc.history.recent()) >= 2, timeout=10))
            rows = svc.history_list()
            state = svc.state()
            frame = next(svc.mjpeg())
            summary = svc.summary()
        finally:
            svc.stop()
        statuses = {r["status"] for r in rows}
        self.assertTrue({"lengkap", "belum_lengkap"} <= statuses, statuses)
        self.assertIn("headline", state)
        self.assertEqual(state["mode"], "simulasi")
        self.assertIn(state["indicator"]["lamp"], {"OFF", "GREEN", "YELLOW", "RED"})
        self.assertTrue(frame.startswith(b"--frame") and b"\xff\xd8" in frame)   # JPEG di dalam frame MJPEG
        self.assertGreaterEqual(summary["total"], 2)

    def test_stream_video_tetap_mengalir_saat_inferensi_lambat(self):
        class SlowDetector:
            supported_labels = None

            def detect(self, frame):
                time.sleep(0.5)
                return []

        tmp, svc, _ = build(SyntheticSource(320, 180), lambda p: SlowDetector(),
                            runner_cfg=RunnerConfig(target_fps=20, fault_after_seconds=1.0))
        self.addCleanup(tmp.cleanup)
        svc.start()
        try:
            stream = svc.mjpeg()
            started = time.monotonic()
            frame = next(stream)
            self.assertTrue(frame.startswith(b"--frame"))
            self.assertLess(time.monotonic() - started, 0.4)       # frame pertama tidak menunggu inferensi
            id1, _ = svc.runner.wait_for_frame(0, timeout=0.5)
            id2, _ = svc.runner.wait_for_frame(id1, timeout=0.5)
            self.assertGreater(id2, id1)                           # pratinjau tetap jalan saat model sibuk
        finally:
            svc.stop()

    def test_lampu_tetap_menyala_saat_periksa_ulang_otomatis(self):
        class MissingVestDetector:
            supported_labels = None

            def detect(self, frame):
                from safework.fakes import scene
                return scene(present=["helmet"], absent=["vest", "gloves", "boots"])

        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        profiles = ProfileStore(Path(tmp.name) / "profiles.json")
        profiles.set_active("pekerja-proyek-desa")
        history = HistoryStore(":memory:")
        indicator = MultiIndicator([VirtualIndicator()])
        cp = Checkpoint(profiles.active(), CheckpointConfig(
            confirm_frames=2, violation_votes=3, check_seconds=3.0, min_check_seconds=0.6,
            hold_seconds=0.4, absent_seconds=1.0))
        runner = Runner(SyntheticSource(320, 180), MissingVestDetector(), profiles, cp, indicator, history,
                        RunnerConfig(target_fps=40, fault_after_seconds=1.0))
        svc = Service(runner, profiles, history, indicator, mode="simulasi")
        svc.start()
        try:
            self.assertTrue(wait_for(lambda: len(svc.history.recent()) >= 1, timeout=5))
            self.assertEqual(svc.state()["indicator"]["lamp"], "RED")
            # Hold habis -> CHECKING otomatis; lampu harus tetap merah sampai hasil baru keluar.
            self.assertTrue(wait_for(lambda: svc.state()["phase"] == "memeriksa", timeout=3))
            self.assertEqual(svc.state()["indicator"]["lamp"], "RED")
            self.assertTrue(wait_for(lambda: len(svc.history.recent()) >= 2, timeout=5))
        finally:
            svc.stop()

    def test_pemanasan_model_dijalankan_sebelum_deteksi_pertama(self):
        class WarmDetector:
            supported_labels = None

            def __init__(self):
                self.calls = []

            def warmup(self):
                self.calls.append("warmup")

            def detect(self, frame):
                self.calls.append("detect")
                return []

        det = WarmDetector()
        tmp, svc, _ = build(SyntheticSource(64, 64), lambda p: det)
        self.addCleanup(tmp.cleanup)
        svc.start()
        try:
            self.assertTrue(wait_for(lambda: "detect" in det.calls, timeout=3))
        finally:
            svc.stop()
        self.assertEqual(det.calls[0], "warmup")

    def test_mode_mirror_membalik_frame_kamera(self):
        import numpy as np

        seen = {}

        class PixelDetector:
            supported_labels = None

            def detect(self, frame):
                seen["left"] = tuple(int(v) for v in frame[0, 0])
                seen["right"] = tuple(int(v) for v in frame[0, -1])
                return []

        class SplitSource:
            def read(self):
                f = np.zeros((64, 64, 3), dtype=np.uint8)
                f[:, :32] = (0, 0, 255)     # kiri merah (BGR)
                f[:, 32:] = (255, 0, 0)     # kanan biru
                return f

            def close(self):
                pass

        tmp, svc, _ = build(SplitSource(), lambda p: PixelDetector(),
                            runner_cfg=RunnerConfig(target_fps=20, mirror=True))
        self.addCleanup(tmp.cleanup)
        svc.start()
        try:
            self.assertTrue(wait_for(lambda: "left" in seen, timeout=3))
        finally:
            svc.stop()
        self.assertEqual(seen["left"], (255, 0, 0))     # setelah dibalik, kiri jadi biru
        self.assertEqual(seen["right"], (0, 0, 255))    # kanan jadi merah

    def test_kamera_dicabut_menjadi_gangguan_lalu_pulih(self):
        source = ToggleSource()
        tmp, svc, virtual = build(source, lambda p: ScriptedDetector(p.active, present_seconds=100, gap_seconds=1))
        self.addCleanup(tmp.cleanup)
        svc.start()
        try:
            source.ok = False
            self.assertTrue(wait_for(lambda: svc.state()["fault"] == "kamera_terputus", timeout=5))
            state = svc.state()
            self.assertFalse(state["camera_ok"])
            self.assertEqual(state["indicator"]["lamp"], "FAULT")
            self.assertEqual(state["headline"], "Kamera terputus")
            source.ok = True
            self.assertTrue(wait_for(lambda: svc.state()["fault"] == "", timeout=5))
            self.assertNotEqual(svc.state()["indicator"]["lamp"], "FAULT")
        finally:
            svc.stop()

    def test_ganti_profil_saat_berjalan(self):
        tmp, svc, virtual = build(SyntheticSource(320, 180),
                                  lambda p: ScriptedDetector(p.active, present_seconds=100, gap_seconds=1))
        self.addCleanup(tmp.cleanup)
        svc.start()
        try:
            svc.set_active("pekerja-proyek-desa")
            self.assertTrue(wait_for(lambda: svc.state()["profile"]["id"] == "pekerja-proyek-desa", timeout=5))
        finally:
            svc.stop()

    def test_edit_profil_aktif_dengan_id_sama_langsung_berlaku(self):
        class MissingMaskDetector:
            supported_labels = None
            supports_crop = False

            def detect(self, frame):
                from safework.fakes import scene
                return scene(present=["gloves", "goggles", "boots"], absent=["mask"])

        tmp, svc, _ = build(SyntheticSource(320, 180), lambda p: MissingMaskDetector())
        self.addCleanup(tmp.cleanup)
        svc.start()
        try:
            self.assertTrue(wait_for(lambda: len(svc.history.recent()) >= 1, timeout=5))
            self.assertEqual(svc.history.recent()[0]["status"], "belum_lengkap")

            svc.save_profile({
                "id": "penyemprot-pestisida",
                "name": "Penyemprot Pestisida",
                "rules": [
                    {"item": "gloves", "requirement": "wajib"},
                    {"item": "goggles", "requirement": "wajib"},
                    {"item": "boots", "requirement": "wajib"},
                    {"item": "mask", "requirement": "opsional"},
                ],
            })
            self.assertTrue(wait_for(
                lambda: any(r["status"] == "lengkap" for r in svc.history.recent()), timeout=5))
        finally:
            svc.stop()

    def test_request_stop_mengakhiri_stream_video_dengan_cepat(self):
        tmp, svc, virtual = build(SyntheticSource(320, 180),
                                  lambda p: ScriptedDetector(p.active, present_seconds=100, gap_seconds=1))
        self.addCleanup(tmp.cleanup)
        svc.start()
        try:
            stream = svc.mjpeg()
            self.assertTrue(next(stream).startswith(b"--frame"))
            started = time.monotonic()
            svc.request_stop()                                   # seperti Ctrl+C: koneksi stream harus selesai
            self.assertEqual(list(stream), [])                   # generator berakhir, tidak menggantung
            self.assertLess(time.monotonic() - started, 1.5)
        finally:
            svc.stop()

    def test_token_admin(self):
        tmp, svc, _ = build(SyntheticSource(64, 64), lambda p: ScriptedDetector(p.active))
        self.addCleanup(tmp.cleanup)
        self.assertFalse(svc.is_admin(None))
        self.assertFalse(svc.is_admin("salah"))
        self.assertTrue(svc.is_admin("rahasia"))
        svc.admin_token = None
        self.assertTrue(svc.is_admin(None))        # tanpa token: demo lokal diizinkan
        svc.history.close()

    def test_pengaturan_dari_argumen(self):
        s = Settings.from_args(["--fake", "--port", "9000", "--serial", "COM5", "--width", "2560", "--height", "1440"])
        self.assertTrue(s.fake)
        self.assertEqual((s.port, s.serial_port, s.host), (9000, "COM5", "127.0.0.1"))
        self.assertEqual((s.camera_width, s.camera_height), (2560, 1440))
        self.assertEqual(Settings.from_args([]).weights, "runs/ppe-v2-ft1/weights/best.pt")
        self.assertEqual(Settings.from_args([]).person_imgsz, 640)
        self.assertEqual(Settings.from_args(["--person-imgsz", "480"]).person_imgsz, 480)
        self.assertFalse(Settings.from_args([]).mirror)
        self.assertTrue(Settings.from_args(["--mirror"]).mirror)
        self.assertFalse(Settings.from_args(["--mirror", "--no-mirror"]).mirror)

    def test_peluncur_susun_perintah_menyertakan_resolusi(self):
        import contextlib
        import io
        import os
        from unittest import mock
        from scripts.jalankan import main as jalankan_main, susun_perintah

        cmd = susun_perintah("best.pt", "0.25,0,0.75,1", 0, "COM6", False, width=1920, height=1080, backend="msmf")
        self.assertIn("--width", cmd)
        self.assertIn("1920", cmd)
        self.assertIn("--height", cmd)
        self.assertIn("1080", cmd)
        self.assertIn("COM6", cmd)
        self.assertIn("msmf", cmd)

        with tempfile.TemporaryDirectory() as td:
            w = Path(td) / "best.pt"
            w.write_bytes(b"pt")
            argv = ["--weights", str(w), "--camera", "0", "--tanpa-indikator", "--dry-run"]
            env = {k: v for k, v in os.environ.items() if k != "SAFEWORK_ADMIN_TOKEN"}
            with mock.patch.dict(os.environ, env, clear=True):
                buf1 = io.StringIO()
                with contextlib.redirect_stdout(buf1):
                    self.assertEqual(jalankan_main(argv), 0)
                self.assertIn("Token admin", buf1.getvalue())

                buf2 = io.StringIO()
                with contextlib.redirect_stdout(buf2):
                    self.assertEqual(jalankan_main(argv + ["--tanpa-token"]), 0)
                self.assertNotIn("Token admin", buf2.getvalue())

    def test_simulasi_memakai_folder_data_sendiri_kecuali_ditentukan(self):
        self.assertEqual(Settings.from_args(["--fake"]).data_dir, "data_sim")
        self.assertEqual(Settings.from_args([]).data_dir, "data")
        self.assertEqual(Settings.from_args(["--fake", "--data-dir", "lain"]).data_dir, "lain")

    def test_camera_membuka_ulang_bila_frame_awal_nol(self):
        import sys
        from unittest import mock
        import numpy as np
        from safework.sources import Camera

        cam = Camera(index=0, backend="dshow")
        caps = []

        class FakeCap:
            def __init__(self, frame):
                self.frame = frame
                self.released = False
            def isOpened(self): return True
            def set(self, *args): return True
            def read(self): return True, self.frame
            def release(self): self.released = True

        frames = [np.zeros((4, 4, 3), dtype=np.uint8), np.full((4, 4, 3), 42, dtype=np.uint8)]
        fake_cv2 = type("FakeCv2", (), {
            "CAP_ANY": 0, "CAP_DSHOW": 700, "CAP_PROP_FOURCC": 6, "CAP_PROP_FRAME_WIDTH": 3, "CAP_PROP_FRAME_HEIGHT": 4,
            "VideoWriter_fourcc": staticmethod(lambda *a: 1196444237),
            "VideoCapture": staticmethod(lambda idx, api: caps.append(FakeCap(frames[len(caps)])) or caps[-1]),
        })()
        with mock.patch.dict(sys.modules, {"cv2": fake_cv2}), mock.patch("safework.sources.time.sleep"):
            chosen = cam._open()
        self.assertEqual(len(caps), 2)
        self.assertTrue(caps[0].released)
        self.assertIs(chosen, caps[1])

    def test_overlay_bukti_tebal_dan_berwarna_deteksi_diabaikan_tipis_dan_abu(self):
        import numpy as np
        from safework.checkpoint import Snapshot
        from safework.render import GREEN, draw_overlay, encode_jpeg
        from safework.schemas import Detection, Phase
        snap = Snapshot(Phase.WAITING, None, (), 0.0, 0.0)
        det = Detection("helmet", 0.91, (200.0, 150.0, 300.0, 250.0))
        px = lambda f, x, y: tuple(int(v) for v in f[y, x])  # noqa: E731
        dipakai = np.zeros((360, 640, 3), dtype=np.uint8)
        draw_overlay(dipakai, [det], "Menunggu pekerja", snap, used=[det])
        self.assertEqual(px(dipakai, 500, 10), (0, 0, 0))    # pita status tidak lagi menutupi video
        self.assertEqual(px(dipakai, 205, 148), GREEN)          # latar label berwarna kelas
        self.assertEqual(px(dipakai, 201, 200), GREEN)          # garis tebal (3 piksel)
        diabaikan = np.zeros((360, 640, 3), dtype=np.uint8)
        draw_overlay(diabaikan, [det], "Menunggu pekerja", snap)
        self.assertEqual(px(diabaikan, 205, 148), (90, 90, 90))  # latar label abu-abu
        self.assertEqual(px(diabaikan, 201, 200), (0, 0, 0))     # garis tipis (1 piksel)
        self.assertTrue(encode_jpeg(dipakai).startswith(b"\xff\xd8"))

    def test_ambang_roi_dan_debug_dari_argumen(self):
        import contextlib
        import io
        s = Settings.from_args(["--conf-neg", "0.3", "--roi", "0.25,0,0.75,1", "--debug"])
        self.assertEqual((s.conf_neg, s.conf_pos, s.roi, s.debug), (0.3, 0.5, (0.25, 0.0, 0.75, 1.0), True))
        # PowerShell memecah "0.25,0,0.75,1" tanpa tanda kutip menjadi beberapa argumen: keduanya harus diterima
        tersebar = Settings.from_args(["--roi", "0.25", "0", "0.75", "1", "--debug"])
        self.assertEqual((tersebar.roi, tersebar.debug), ((0.25, 0.0, 0.75, 1.0), True))
        self.assertEqual(Settings.from_args([]).conf_neg, 0.35)
        self.assertIsNone(Settings.from_args([]).roi)
        self.assertTrue(Settings.from_args([]).roi_crop)
        self.assertFalse(Settings.from_args(["--no-roi-crop"]).roi_crop)
        for salah in ("0.8,0,0.2,1", "a,b,c,d", "0.1,0.1,0.9"):
            with contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit):
                Settings.from_args(["--roi", salah])

    def test_roi_memotong_frame_dan_mengembalikan_koordinat_ke_frame_penuh(self):
        import numpy as np
        det = CropDetector()
        tmp, svc, _ = build(SyntheticSource(64, 64), lambda p: det, runner_cfg=RunnerConfig(roi=(0.25, 0.0, 0.75, 1.0)))
        self.addCleanup(tmp.cleanup)
        found = svc.runner._detect(np.zeros((720, 1280, 3), dtype=np.uint8))
        self.assertEqual(det.shapes[-1], (720, 640))                      # hanya x 320..960 yang dikirim ke model
        self.assertEqual(found[0].box, (330.0, 20.0, 370.0, 60.0))        # digeser kembali ke ruang frame penuh
        svc.history.close()

    def test_tanpa_potong_bila_dimatikan_atau_detektor_tidak_mendukung(self):
        import numpy as np
        frame = np.zeros((720, 1280, 3), dtype=np.uint8)
        det = CropDetector()
        tmp, svc, _ = build(SyntheticSource(64, 64), lambda p: det,
                            runner_cfg=RunnerConfig(roi=(0.25, 0.0, 0.75, 1.0), crop_to_roi=False))
        self.addCleanup(tmp.cleanup)
        svc.runner._detect(frame)
        self.assertEqual(det.shapes[-1], (720, 1280))                     # frame utuh
        svc.history.close()
        tmp2, svc2, _ = build(SyntheticSource(64, 64), lambda p: ScriptedDetector(p.active, present_seconds=100),
                              runner_cfg=RunnerConfig(roi=(0.25, 0.0, 0.75, 1.0)))
        self.addCleanup(tmp2.cleanup)
        orang = svc2.runner._detect(frame)[0]
        self.assertEqual(orang.box, (500.0, 40.0, 780.0, 700.0))          # koordinat mutlak tidak digeser
        svc2.history.close()

    def test_kotak_zona_debug_mengikuti_profil_aktif(self):
        tmp, svc, _ = build(SyntheticSource(64, 64), lambda p: ScriptedDetector(p.active))
        self.addCleanup(tmp.cleanup)
        zones = dict(svc.runner._zone_boxes((500.0, 40.0, 780.0, 700.0)))
        self.assertEqual(set(zones), {"mask", "gloves", "goggles", "boots"})   # profil bawaan Penyemprot
        x1, y1, x2, y2 = zones["goggles"]
        self.assertTrue(x1 < x2 and y1 < y2)
        svc.history.close()

    def test_mode_debug_dan_roi_tetap_menghasilkan_video(self):
        cfg = RunnerConfig(target_fps=40, roi=(0.0, 0.0, 1.0, 1.0), debug=True)
        tmp, svc, _ = build(SyntheticSource(1280, 720),
                            lambda p: ScriptedDetector(p.active, present_seconds=100, gap_seconds=1), runner_cfg=cfg)
        self.addCleanup(tmp.cleanup)
        svc.start()
        try:
            frame = next(svc.mjpeg())
        finally:
            svc.stop()
        self.assertTrue(frame.startswith(b"--frame") and b"\xff\xd8" in frame)


if __name__ == "__main__":
    unittest.main()
