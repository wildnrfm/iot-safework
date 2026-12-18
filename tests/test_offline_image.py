import contextlib
import io
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from safework.bootstrap import build_service
from safework.config import Settings
from safework.fakes import ScriptedDetector, scene
from safework.sources import ImageSource

from .helpers import wait_for


def simpan_gambar(path, width=80, height=120):
    import cv2
    import numpy as np

    frame = np.full((height, width, 3), (40, 80, 120), dtype=np.uint8)
    ok, buf = cv2.imencode(Path(path).suffix, frame)
    assert ok
    Path(path).write_bytes(buf.tobytes())


class ImageSourceTests(unittest.TestCase):
    def test_membaca_gambar_termasuk_path_unicode_dan_mengembalikan_salinan(self):
        with tempfile.TemporaryDirectory() as td:
            path = Path(td) / "foto uji é.png"
            simpan_gambar(path)
            src = ImageSource(path)
            first = src.read()
            self.assertEqual(first.shape, (120, 80, 3))
            first[:] = 0
            second = src.read()
            self.assertTrue(second.any())
            self.assertEqual(tuple(int(v) for v in second[0, 0]), (40, 80, 120))
            src.close()

    def test_berkas_hilang_atau_rusak_memberi_pesan_jelas(self):
        with tempfile.TemporaryDirectory() as td:
            with self.assertRaises(FileNotFoundError):
                ImageSource(Path(td) / "tidak-ada.jpg")
            rusak = Path(td) / "rusak.jpg"
            rusak.write_text("bukan gambar", encoding="utf-8")
            with self.assertRaises(ValueError):
                ImageSource(rusak)


class ModeGambarTests(unittest.TestCase):
    def test_argumen_image_dan_larangan_gabung_fake(self):
        s = Settings.from_args(["--image", "contoh.png"])
        self.assertEqual(s.image, "contoh.png")
        self.assertFalse(s.fake)
        with contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit):
            Settings.from_args(["--fake", "--image", "contoh.png"])

    def test_service_mode_gambar_memakai_image_source_sampai_riwayat(self):
        with tempfile.TemporaryDirectory() as td:
            path = Path(td) / "adegan.png"
            simpan_gambar(path)
            from safework.profiles import ProfileStore

            # Store sementara yang sama dengan data_dir agar detektor palsu membaca profil aktif yang sama.
            profiles = ProfileStore(Path(td) / "profiles.json")

            class Detector(ScriptedDetector):
                def __init__(self, weights, conf=0.25):
                    super().__init__(profiles.active, present_seconds=100, gap_seconds=1)

            with mock.patch("safework.detectors.YoloDetector", Detector):
                svc = build_service(Settings(
                    image=str(path), data_dir=td, confirm_frames=2, violation_votes=3, window_frames=10,
                    check_seconds=0.5, min_check_seconds=0.2, hold_seconds=0.3, target_fps=40))
            self.assertEqual(svc.mode, "gambar")
            self.assertIsInstance(svc.runner.source, ImageSource)
            self.assertEqual(svc.runner.checkpoint.cfg.confirm_frames, 1)   # gambar statis tidak perlu 4 frame
            svc.start()
            try:
                self.assertTrue(wait_for(lambda: len(svc.history.recent()) >= 1, timeout=5))
                state = svc.state()
                self.assertEqual(state["mode"], "gambar")
                row = svc.history.recent()[0]
                self.assertEqual(row["status"], "lengkap")
                self.assertEqual(row["profile_id"], "penyemprot-pestisida")
            finally:
                svc.stop()


class UjiGambarCliTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.dir = Path(self.tmp.name)
        self.gambar = self.dir / "foto.png"
        simpan_gambar(self.gambar)
        self.bobot = self.dir / "palsu.pt"
        self.bobot.write_bytes(b"bukan model; hanya untuk mock")

    def _jalankan(self, detections, keluaran=None):
        from scripts import uji_gambar

        class FakeDetector:
            supported_labels = None

            def __init__(self, weights, conf=0.25):
                pass

            def detect(self, frame):
                return list(detections)

        argv = [str(self.gambar), "--data-dir", str(self.dir), "--weights", str(self.bobot)]
        if keluaran:
            argv += ["--keluaran", str(keluaran)]
        buf = io.StringIO()
        with mock.patch.object(uji_gambar, "YoloDetector", FakeDetector), contextlib.redirect_stdout(buf):
            kode = uji_gambar.main(argv)
        self.assertEqual(kode, 0)
        return buf.getvalue()

    def test_semua_apd_lengkap_menghasilkan_hijau(self):
        out = self.dir / "anotasi.png"
        teks = self._jalankan(scene(present=["mask", "gloves", "goggles", "boots"]), keluaran=out)
        self.assertIn("LENGKAP (Hijau)", teks)
        self.assertNotIn("BELUM LENGKAP", teks)
        self.assertTrue(out.exists() and out.stat().st_size > 0)

    def test_sebagian_apd_tidak_boleh_hijau(self):
        teks = self._jalankan(scene(present=["mask", "goggles", "gloves"], absent=["boots"]))
        self.assertIn("BELUM LENGKAP (Merah)", teks)
        self.assertNotIn("Status : LENGKAP", teks)

    def test_apd_tidak_terlihat_tidak_menjadi_hijau(self):
        teks = self._jalankan(scene(present=["mask"]))
        self.assertIn("TIDAK DAPAT DIPASTIKAN (Kuning)", teks)
        self.assertIn("tidak terlihat", teks)

    def test_tanpa_apd_dan_tanpa_orang(self):
        teks = self._jalankan(scene(present=[]))
        self.assertIn("TIDAK DAPAT DIPASTIKAN (Kuning)", teks)
        teks = self._jalankan([])
        self.assertIn("TIDAK ADA ORANG TERDETEKSI", teks)


if __name__ == "__main__":
    unittest.main()


class FolderModeCliTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.dir = Path(self.tmp.name)
        self.folder = self.dir / "img"
        self.folder.mkdir()
        # intentionally mixed case/extensions and a non-image file
        simpan_gambar(self.folder / "b.JPG")
        simpan_gambar(self.folder / "a.png")
        simpan_gambar(self.folder / "c.jpeg")
        (self.folder / "catatan.txt").write_text("abaikan", encoding="utf-8")
        self.bobot = self.dir / "palsu.pt"
        self.bobot.write_bytes(b"bukan model; hanya untuk mock")

    def _jalankan(self, detections, *, keluaran=None, extra=None):
        from scripts import uji_gambar

        class FakeDetector:
            supported_labels = None

            def __init__(self, weights, conf=0.25):
                self.weights = weights

            def detect(self, frame):
                return list(detections)

        argv = [str(self.folder), "--data-dir", str(self.dir), "--weights", str(self.bobot)]
        if keluaran:
            argv += ["--keluaran", str(keluaran)]
        if extra:
            argv += list(extra)
        buf = io.StringIO()
        with mock.patch.object(uji_gambar, "YoloDetector", FakeDetector), contextlib.redirect_stdout(buf):
            kode = uji_gambar.main(argv)
        self.assertEqual(kode, 0)
        return buf.getvalue()

    def test_folder_memproses_gambar_terurut_dan_ringkasan(self):
        teks = self._jalankan(scene(present=["mask", "gloves", "goggles", "boots"]))
        # only image files, sorted by name case-insensitively
        self.assertIn("a.png", teks)
        self.assertIn("b.JPG", teks)
        self.assertIn("c.jpeg", teks)
        self.assertNotIn("catatan.txt", teks)
        self.assertLess(teks.lower().find("a.png"), teks.lower().find("b.jpg"))
        self.assertLess(teks.lower().find("b.jpg"), teks.lower().find("c.jpeg"))
        # per-image status still present
        self.assertEqual(teks.count("Status : LENGKAP (Hijau)"), 3)
        # summary
        self.assertIn("Ringkasan folder:", teks)
        self.assertIn("a.png: lengkap", teks)
        self.assertIn("b.JPG: lengkap", teks)
        self.assertIn("c.jpeg: lengkap", teks)
        self.assertIn("Total: 3 gambar;", teks)
        self.assertIn("LENGKAP: 3;", teks)
        self.assertIn("BELUM LENGKAP: 0;", teks)

    def test_folder_keluaran_disimpan_per_gambar(self):
        out_dir = self.dir / "hasil"
        teks = self._jalankan(scene(present=["mask", "gloves", "goggles", "boots"]), keluaran=out_dir)
        self.assertTrue(out_dir.is_dir())
        self.assertTrue((out_dir / "a.png").exists())
        self.assertTrue((out_dir / "b.JPG").exists())
        self.assertTrue((out_dir / "c.jpeg").exists())
        self.assertEqual(teks.count("Anotasi disimpan:"), 3)

    def test_folder_lanjut_saat_satu_gambar_gagal(self):
        from scripts import uji_gambar

        class FakeDetector:
            supported_labels = None

            def __init__(self, weights, conf=0.25):
                pass

            def detect(self, frame):
                return list(scene(present=["mask", "gloves", "goggles", "boots"]))

        # make one image unreadable
        (self.folder / "b.JPG").write_text("rusak", encoding="utf-8")

        argv = [str(self.folder), "--data-dir", str(self.dir), "--weights", str(self.bobot)]
        buf = io.StringIO()
        with mock.patch.object(uji_gambar, "YoloDetector", FakeDetector), contextlib.redirect_stdout(buf):
            kode = uji_gambar.main(argv)
        self.assertEqual(kode, 0)
        teks = buf.getvalue()
        self.assertIn("Gagal memproses gambar:", teks)
        self.assertIn("a.png: lengkap", teks)
        self.assertIn("b.JPG: gagal", teks)
        self.assertIn("c.jpeg: lengkap", teks)
        self.assertIn("GAGAL: 1", teks)

    def test_folder_kosong_memberi_pesan_jelas(self):
        from scripts import uji_gambar

        kosong = self.dir / "kosong"
        kosong.mkdir()
        (kosong / "readme.txt").write_text("x", encoding="utf-8")

        class FakeDetector:
            supported_labels = None

            def __init__(self, weights, conf=0.25):
                pass

            def detect(self, frame):
                return []

        argv = [str(kosong), "--data-dir", str(self.dir), "--weights", str(self.bobot)]
        with mock.patch.object(uji_gambar, "YoloDetector", FakeDetector):
            with self.assertRaises(SystemExit) as ctx:
                uji_gambar.main(argv)
        self.assertIn("Tidak ada berkas gambar", str(ctx.exception))
