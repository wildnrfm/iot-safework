import io
import json
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest import mock

from safework import launcher


class LauncherTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        root = Path(self.tmp.name)
        self.weights = root / "best6.pt"
        self.person = root / "bestperson.pt"
        self.weights.write_bytes(b"pt")
        self.person.write_bytes(b"pt")
        self.data_dir = root / "data"
        self.data_dir.mkdir()
        self._tulis_profil("pekerja-proyek-desa")
        for nama, nilai in (("MODEL_6_KELAS", self.weights), ("MODEL_PERSON", self.person),
                            ("DATA_DIR", self.data_dir)):
            patcher = mock.patch.object(launcher, nama, nilai)
            patcher.start()
            self.addCleanup(patcher.stop)

    def _tulis_profil(self, active):
        (self.data_dir / "profiles.json").write_text(json.dumps({
            "active": active,
            "profiles": [
                {"id": "penyemprot-pestisida", "name": "Penyemprot",
                 "rules": [{"item": "mask", "requirement": "wajib"}]},
                {"id": "pekerja-proyek-desa", "name": "Pekerja",
                 "rules": [{"item": "helmet", "requirement": "wajib"},
                           {"item": "mask", "requirement": "opsional"}]},
            ],
        }), encoding="utf-8")

    def _tangkap(self, argv):
        diterima = {}

        def fake(settings):
            diterima["settings"] = settings
            return 0

        with mock.patch.object(launcher, "jalankan_app", side_effect=fake), redirect_stdout(io.StringIO()):
            kode = launcher.main(argv)
        return kode, diterima.get("settings")

    def test_default_lengkap_memakai_setelan_6_kelas_dan_iot(self):
        with mock.patch.object(launcher, "pilih_port", return_value="COM5") as pilih, \
                mock.patch.object(launcher, "daftar_port", return_value=[]):
            kode, s = self._tangkap([])
        self.assertEqual(kode, 0)
        self.assertEqual(Path(s.weights), self.weights)
        self.assertEqual(Path(s.person_weights), self.person)
        self.assertEqual((s.camera_index, s.mirror, s.imgsz, s.person_imgsz), (0, True, 640, 640))
        self.assertEqual(s.conf_person, 0.35)
        self.assertEqual((s.confirm_frames, s.violation_votes, s.window_seconds, s.violation_seconds),
                         (2, 2, 5.0, 3.0))
        self.assertEqual((s.check_seconds, s.min_check_seconds, s.hold_seconds, s.absent_seconds),
                         (8.0, 0.2, 4.0, 2.0))
        self.assertEqual(s.serial_port, "COM5")
        pilih.assert_called_once()

    def test_default_imgsz_960_bila_profil_aktif_mewajibkan_mask(self):
        self._tulis_profil("penyemprot-pestisida")
        with mock.patch.object(launcher, "pilih_port", return_value=None), \
                mock.patch.object(launcher, "daftar_port", return_value=[]):
            kode, s = self._tangkap([])
        self.assertEqual(kode, 0)
        self.assertEqual(s.imgsz, 960)

    def test_argumen_imgsz_eksplisit_menimpa_pilihan_profil(self):
        self._tulis_profil("penyemprot-pestisida")
        with mock.patch.object(launcher, "pilih_port", return_value=None), \
                mock.patch.object(launcher, "daftar_port", return_value=[]):
            kode, s = self._tangkap(["--imgsz", "640"])
        self.assertEqual(kode, 0)
        self.assertEqual(s.imgsz, 640)

    def test_default_tanpa_esp32_tetap_jalan(self):
        with mock.patch.object(launcher, "pilih_port", return_value=None), \
                mock.patch.object(launcher, "daftar_port", return_value=[]):
            kode, s = self._tangkap([])
        self.assertEqual(kode, 0)
        self.assertIsNone(s.serial_port)

    def test_default_jatuh_ke_model_bawaan_bila_model_orang_hilang(self):
        with mock.patch.object(launcher, "MODEL_PERSON", Path(self.tmp.name) / "tidak-ada.pt"), \
                mock.patch.object(launcher, "pilih_port", return_value=None), \
                mock.patch.object(launcher, "daftar_port", return_value=[]):
            kode, s = self._tangkap([])
        self.assertEqual(kode, 0)
        self.assertEqual(s.weights, "runs/ppe-v2-ft1/weights/best.pt")
        self.assertIsNone(s.person_weights)

    def test_noiot_tidak_mencari_esp32(self):
        with mock.patch.object(launcher, "pilih_port") as pilih, \
                mock.patch.object(launcher, "daftar_port") as daftar:
            kode, s = self._tangkap(["noiot"])
        self.assertEqual(kode, 0)
        self.assertIsNone(s.serial_port)
        pilih.assert_not_called()
        daftar.assert_not_called()

    def test_noiot_tetap_menghormati_serial_eksplisit(self):
        with mock.patch.object(launcher, "pilih_port") as pilih:
            kode, s = self._tangkap(["noiot", "--serial", "COM9"])
        self.assertEqual(kode, 0)
        self.assertEqual(s.serial_port, "COM9")
        pilih.assert_not_called()

    def test_alias_noiot_dan_test_iot(self):
        for alias in ("!iot", "tanpa-iot"):
            with mock.patch.object(launcher, "pilih_port") as pilih:
                kode, s = self._tangkap([alias])
            self.assertEqual(kode, 0)
            self.assertIsNone(s.serial_port)
            pilih.assert_not_called()
        with mock.patch.object(launcher, "uji_koneksi", return_value=0) as uji:
            self.assertEqual(launcher.main(["test", "iot", "--serial", "COM3"]), 0)
        uji.assert_called_once_with("COM3", 5.0)

    def test_testiot_memakai_port_dan_timeout(self):
        with mock.patch.object(launcher, "uji_koneksi", return_value=1) as uji:
            kode = launcher.main(["testiot", "--serial", "COM7", "--timeout", "2.5"])
        self.assertEqual(kode, 1)
        uji.assert_called_once_with("COM7", 2.5)

    def test_opsi_lanjutan_menimpa_bawaan(self):
        with mock.patch.object(launcher, "pilih_port", return_value=None), \
                mock.patch.object(launcher, "daftar_port", return_value=[]):
            kode, s = self._tangkap(["--camera", "1", "--no-mirror", "--imgsz", "960",
                                     "--weights", "lain.pt", "--serial", "COM8"])
        self.assertEqual(kode, 0)
        self.assertEqual((s.camera_index, s.mirror, s.imgsz), (1, False, 960))
        self.assertEqual(s.weights, "lain.pt")
        self.assertEqual(s.serial_port, "COM8")

    def test_bantuan_singkat_dan_perintah_tidak_dikenal(self):
        buf = io.StringIO()
        with redirect_stdout(buf):
            self.assertEqual(launcher.main(["--help"]), 0)
        self.assertIn("safework noiot", buf.getvalue())
        with redirect_stdout(io.StringIO()):
            self.assertEqual(launcher.main(["kamera"]), 2)

    def test_bantuan_lengkap_menampilkan_opsi_argparse(self):
        buf = io.StringIO()
        with redirect_stdout(buf):
            self.assertEqual(launcher.main(["--help-lengkap"]), 0)
        teks = buf.getvalue()
        self.assertIn("--person-weights", teks)
        self.assertIn("--serial", teks)


if __name__ == "__main__":
    unittest.main()
