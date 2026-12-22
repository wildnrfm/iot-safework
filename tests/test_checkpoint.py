import unittest

from safework.checkpoint import Checkpoint, CheckpointConfig
from safework.fakes import scene
from safework.schemas import ItemState, Phase, Status

from .helpers import Driver, make_profile

PROFIL = make_profile(("helmet", "wajib"), ("gloves", "wajib"))
LENGKAP = scene(present=["helmet", "gloves"])
TANPA_SARUNG = scene(present=["helmet"], absent=["gloves"])
# Tangan terpotong tepi kiri frame -> sarung tangan tidak terlihat jelas (bukan pelanggaran).
SARUNG_TAK_TERLIHAT = scene(present=["helmet"], person=(0.0, 40.0, 280.0, 700.0))
BOUNDS = (0.0, 0.0, 1280.0, 720.0)


def driver(**cfg):
    config = CheckpointConfig(confirm_frames=3, check_seconds=3.0, min_check_seconds=1.0,
                              hold_seconds=6.0, absent_seconds=1.5)
    for k, v in cfg.items():
        setattr(config, k, v)
    return Driver(Checkpoint(PROFIL, config), view_bounds=BOUNDS)


class CheckpointTests(unittest.TestCase):
    def test_hasil_pasti_menunggu_waktu_pemeriksaan_minimum(self):
        d = driver()
        snap = d.feed(LENGKAP, 0.6)
        self.assertEqual(snap.phase, Phase.CHECKING)
        self.assertEqual(d.results, [])
        snap = d.feed(LENGKAP, 0.8)
        self.assertEqual(snap.phase, Phase.RESULT)
        self.assertEqual([r.status for r in d.results], [Status.COMPLETE])

    def test_pelanggaran_terbukti_keluar_merah_dengan_daftar_apd(self):
        d = driver()
        d.feed(TANPA_SARUNG, 1.5)
        self.assertEqual(len(d.results), 1)
        self.assertEqual(d.results[0].status, Status.INCOMPLETE)
        self.assertEqual(d.results[0].missing, ("gloves",))

    def test_apd_tidak_terlihat_menunggu_batas_waktu_lalu_kuning(self):
        d = driver()
        snap = d.feed(SARUNG_TAK_TERLIHAT, 2.0)
        self.assertEqual(snap.phase, Phase.CHECKING)       # masih mencari bukti
        snap = d.feed(SARUNG_TAK_TERLIHAT, 1.4)
        self.assertEqual(snap.phase, Phase.RESULT)
        self.assertEqual(d.results[0].status, Status.UNCERTAIN)
        self.assertEqual(d.results[0].uncertain, ("gloves",))

    def test_deteksi_berkedip_tidak_pernah_menjadi_hijau(self):
        d = driver()
        for _ in range(20):                                 # sarung tangan muncul-hilang tiap frame
            d.feed(LENGKAP, 0.1)
            d.feed(SARUNG_TAK_TERLIHAT, 0.1)
        self.assertEqual(d.results[0].status, Status.UNCERTAIN)

    def test_pelanggaran_yang_terdeteksi_putus_putus_tetap_merah(self):
        # recall kelas no_* hanya ±60% per frame: bukti muncul tidak berturut-turut (tak pernah 3 berturut-turut)
        d = driver()
        pola = [TANPA_SARUNG, SARUNG_TAK_TERLIHAT, TANPA_SARUNG, TANPA_SARUNG, SARUNG_TAK_TERLIHAT,
                TANPA_SARUNG, SARUNG_TAK_TERLIHAT, TANPA_SARUNG, TANPA_SARUNG, SARUNG_TAK_TERLIHAT]
        d.feed_frames(pola * 3)
        self.assertEqual(d.results[0].status, Status.INCOMPLETE)
        self.assertEqual(d.results[0].missing, ("gloves",))

    def test_satu_dua_deteksi_palsu_tidak_membuat_merah(self):
        d = driver()
        palsu = TANPA_SARUNG                                     # sarung tangan salah dibaca "tidak dipakai"
        d.feed_frames([LENGKAP] * 3 + [palsu] + [LENGKAP] * 4 + [palsu] + [LENGKAP] * 8)
        self.assertEqual(d.results[0].status, Status.COMPLETE)

    def test_bukti_terpenuhi_yang_dominan_mengalahkan_deteksi_palsu_berulang(self):
        d = driver()
        palsu = TANPA_SARUNG
        d.feed_frames([LENGKAP, LENGKAP, palsu, LENGKAP, LENGKAP, palsu, LENGKAP, LENGKAP, palsu,
                       LENGKAP, LENGKAP, LENGKAP, LENGKAP, LENGKAP])   # 3 suara palsu, tetapi 11 bukti terpenuhi
        self.assertEqual(d.results[0].status, Status.COMPLETE)

    def test_pelanggaran_yang_tidak_cukup_suara_menjadi_kuning_bukan_merah(self):
        d = driver()
        d.feed_frames([TANPA_SARUNG, TANPA_SARUNG] + [SARUNG_TAK_TERLIHAT] * 40)   # hanya 2 suara pelanggaran
        self.assertEqual(d.results[0].status, Status.UNCERTAIN)

    def test_alasan_kuning_saat_bukti_belum_cukup_adalah_belum_stabil(self):
        d = driver()
        snap = d.feed_frames([LENGKAP, TANPA_SARUNG, TANPA_SARUNG])   # 2 bukti < violation_votes (3)
        sarung = next(i for i in snap.items if i.item == "gloves")
        self.assertEqual((sarung.state.value, sarung.reason), ("tidak_dapat_dipastikan", "belum_stabil"))

    def test_pekerja_pergi_saat_diperiksa_tidak_menghasilkan_hasil(self):
        d = driver()
        d.feed(LENGKAP, 0.5)
        snap = d.feed([], 2.0)
        self.assertEqual(snap.phase, Phase.WAITING)
        self.assertEqual(d.results, [])

    def test_hasil_belum_lengkap_diperiksa_ulang_otomatis_selama_pekerja_masih_ada(self):
        d = driver()
        d.feed(TANPA_SARUNG, 1.5)                           # hasil merah
        snap = d.feed(TANPA_SARUNG, 5.0)                    # masih ditahan (hold 6 dtk)
        self.assertEqual(snap.phase, Phase.RESULT)
        snap = d.feed(LENGKAP, 1.0)                         # hold habis -> periksa ulang; APD sudah dilengkapi
        self.assertEqual(snap.phase, Phase.CHECKING)
        d.feed(LENGKAP, 1.5)
        self.assertEqual([r.status for r in d.results], [Status.INCOMPLETE, Status.COMPLETE])

    def test_hasil_belum_lengkap_langsung_diperiksa_lagi_walau_sempat_tak_terdeteksi(self):
        d = driver()
        d.feed(TANPA_SARUNG, 1.5)                           # hasil merah (t=1.0), hold s/d t=7.0
        d.feed(TANPA_SARUNG, 5.5)                           # t=1.5..6.9 masih ditahan
        d.feed([], 0.4)                                     # hold habis, orang tidak terdeteksi beberapa frame
        self.assertEqual(d.cp.phase, Phase.WAITING)
        snap = d.feed(TANPA_SARUNG, 1.5)                    # terlihat lagi -> harus langsung diperiksa ulang
        self.assertEqual(snap.phase, Phase.RESULT)
        self.assertEqual(len(d.results), 2)

    def test_setelah_lengkap_pekerja_harus_pergi_sebelum_pemeriksaan_berikutnya(self):
        d = driver()
        d.feed(LENGKAP, 1.5)
        d.feed(LENGKAP, 20.0)                               # berdiri terus di depan kamera
        self.assertEqual(len(d.results), 1)
        d.feed([], 2.0)                                     # pergi
        d.feed(LENGKAP, 2.0)                                # pekerja berikutnya
        self.assertEqual(len(d.results), 2)

    def test_ganti_profil_mengatur_ulang(self):
        d = driver()
        d.feed(LENGKAP, 0.5)
        d.cp.set_profile(make_profile(("boots", "wajib"), pid="lain"))
        self.assertEqual(d.cp.phase, Phase.WAITING)

    def test_gangguan_menghentikan_pemeriksaan_dan_pulih(self):
        d = driver()
        d.feed(LENGKAP, 0.5)
        d.cp.set_fault("kamera_terputus", d.t)
        snap = d.feed(LENGKAP, 2.0)
        self.assertEqual((snap.phase, snap.fault), (Phase.FAULT, "kamera_terputus"))
        self.assertEqual(d.results, [])
        d.cp.set_fault(None, d.t)
        self.assertEqual(d.cp.phase, Phase.WAITING)

    def test_sisa_waktu_tahan_berkurang(self):
        d = driver()
        d.feed(TANPA_SARUNG, 1.5)
        sisa_awal = d.cp.snapshot(d.t).hold_remaining
        sisa_akhir = d.feed(TANPA_SARUNG, 2.0).hold_remaining
        self.assertLess(sisa_akhir, sisa_awal)

    def test_profil_tanpa_apd_wajib_langsung_lengkap(self):
        cp = Checkpoint(make_profile(("goggles", "opsional")), CheckpointConfig(min_check_seconds=0.5))
        d = Driver(cp)
        d.feed(scene(present=[]), 1.0)
        self.assertEqual(d.results[0].status, Status.COMPLETE)

    # ------------------------------------------------------------------ bukti berbasis waktu
    def _driver_realistis(self, profile, **overrides):
        values = dict(confirm_frames=2, violation_votes=2, window_seconds=5.0, violation_seconds=3.0,
                      check_seconds=8.0, min_check_seconds=0.2, hold_seconds=6.0, absent_seconds=5.0)
        values.update(overrides)
        return Driver(Checkpoint(profile, CheckpointConfig(**values)), step=0.5, view_bounds=BOUNDS)

    def test_apd_bergantian_tetap_lengkap_tanpa_merah_awal(self):
        profil = make_profile(("helmet", "wajib"), ("boots", "wajib"))
        d = self._driver_realistis(profil)
        # Sepatu sudah terkonfirmasi, helm belum terlihat: dua bukti negatif helm belum cukup untuk Merah.
        d.feed_frames([scene(present=["boots"]), scene(present=["boots"])])
        self.assertEqual(d.results, [])
        self.assertEqual(d.cp.phase, Phase.CHECKING)
        helm = next(i for i in d.cp.snapshot(d.t).items if i.item == "helmet")
        self.assertEqual(helm.state, ItemState.UNCERTAIN)

        # Helm muncul dua kali sementara sepatu sesaat tidak terdeteksi.
        snap = d.feed_frames([scene(present=["helmet"]), scene(present=["helmet"])])
        self.assertEqual([r.status for r in d.results], [Status.COMPLETE])
        self.assertEqual(snap.phase, Phase.RESULT)
        self.assertTrue(all(i.state == ItemState.MET for i in snap.items))

    def test_apd_dilepas_setelah_terkonfirmasi_dicabut_sebelum_hijau(self):
        profil = make_profile(("helmet", "wajib"), ("boots", "wajib"))
        d = self._driver_realistis(profil, violation_seconds=1.0, min_check_seconds=2.0)
        snap = d.feed_frames([
            scene(present=["helmet", "boots"]),
            scene(present=["helmet", "boots"]),   # helm & sepatu terkonfirmasi
            scene(present=["boots"]),              # helm lepas 0,5 dtk: bukti belum dicabut
            scene(present=["boots"]),
        ])
        self.assertEqual(d.results, [])
        helm = next(i for i in snap.items if i.item == "helmet")
        self.assertEqual(helm.state, ItemState.MET)   # satu-dua miss singkat belum menghapus bukti

        d.feed_frames([scene(present=["boots"])])     # bukti negatif helm mencapai 1 detik
        self.assertEqual([r.status for r in d.results], [Status.INCOMPLETE])
        self.assertIn("helmet", d.results[0].missing)

    def test_bukti_lama_kedaluwarsa_tidak_menjadi_hijau(self):
        profil = make_profile(("helmet", "wajib"), ("boots", "wajib"))
        d = self._driver_realistis(profil, violation_votes=10, window_seconds=1.5,
                                   violation_seconds=1.0, check_seconds=4.0)
        d.feed_frames([
            scene(present=["helmet"]), scene(present=["helmet"]),
            scene(present=[]), scene(present=[]), scene(present=[]), scene(present=[]),
            scene(present=["boots"]), scene(present=["boots"]), scene(present=["boots"]),
        ])
        self.assertEqual(len(d.results), 1)
        self.assertEqual(d.results[0].status, Status.UNCERTAIN)
        helm = next(i for i in d.results[0].items if i.item == "helmet")
        self.assertNotEqual(helm.state, ItemState.MET)

    def test_zona_terpotong_setelah_konfirmasi_tidak_menjadi_hijau(self):
        profil = make_profile(("helmet", "wajib"), ("boots", "wajib"))
        d = self._driver_realistis(profil, violation_seconds=1.0, check_seconds=2.5,
                                   min_check_seconds=1.0)
        kepala_terpotong = (500.0, 0.0, 780.0, 660.0)   # menempel tepi atas frame
        d.feed_frames([
            scene(present=["helmet", "boots"]),
            scene(present=["helmet", "boots"]),
            scene(present=["boots"], person=kepala_terpotong),
            scene(present=["boots"], person=kepala_terpotong),
            scene(present=["boots"], person=kepala_terpotong),
            scene(present=["boots"], person=kepala_terpotong),
        ])
        self.assertEqual([r.status for r in d.results], [Status.UNCERTAIN])
        helm = next(i for i in d.results[0].items if i.item == "helmet")
        self.assertEqual(helm.state, ItemState.UNCERTAIN)
        self.assertIn("helmet", d.results[0].uncertain)

    def test_bukti_negatif_berkelanjutan_tertutup_zona_terpotong_menjadi_kuning(self):
        # Regresi: helm sempat terbukti tidak dipakai (zona terlihat) cukup lama untuk jadi
        # pelanggaran berkelanjutan, lalu frame berikutnya memotong zona kepala. Bukti negatif
        # lama tidak boleh "mengunci" Merah; frame terbaru yang tidak dapat dipastikan harus
        # meng-override menjadi Kuning/tidak_dapat_dipastikan (bukan Merah).
        profil = make_profile(("helmet", "wajib"), ("boots", "wajib"))
        kepala_terpotong = (500.0, 0.0, 780.0, 660.0)   # kepala di tepi atas, sepatu masih terlihat
        d = Driver(
            Checkpoint(profil, CheckpointConfig(confirm_frames=2, violation_votes=2, window_seconds=5.0,
                                                violation_seconds=1.0, check_seconds=4.0,
                                                min_check_seconds=2.0, hold_seconds=6.0, absent_seconds=5.0)),
            step=0.5, view_bounds=BOUNDS)
        # Dua+ frame bukti negatif helm pada zona yang terlihat: pelanggaran berkelanjutan.
        d.feed(scene(present=["boots"], absent=["helmet"]), 1.5)   # t=0.0,0.5,1.0 (span 1.0 dtk)
        self.assertEqual(d.results, [])  # belum difinalisasi (min_check_seconds=2.0)
        helm = next(i for i in d.cp.snapshot(d.t).items if i.item == "helmet")
        self.assertEqual((helm.state, helm.reason), (ItemState.NOT_MET, "kelas_tidak_dipakai_terdeteksi"))

        # Zona kepala kemudian terpotong: status terbaru harus Kuning, bukan Merah.
        snap = d.feed(scene(present=["boots"], person=kepala_terpotong), 3.0)
        self.assertEqual([r.status for r in d.results], [Status.UNCERTAIN])
        self.assertEqual(snap.phase, Phase.RESULT)
        helm = next(i for i in d.results[0].items if i.item == "helmet")
        self.assertEqual(helm.state, ItemState.UNCERTAIN)
        self.assertEqual(helm.reason, "tidak_terlihat")
        self.assertNotIn("helmet", d.results[0].missing)
        self.assertIn("helmet", d.results[0].uncertain)


if __name__ == "__main__":
    unittest.main()
