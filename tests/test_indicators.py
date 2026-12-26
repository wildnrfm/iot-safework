import threading
import unittest

from safework.indicators import Indicator, Lamp, MultiIndicator, SerialIndicator, VirtualIndicator
from safework.schemas import Status

from .helpers import wait_for


class FakeSerial:
    """Pengganti pyserial: mencatat tulisan dan membalas PONG/OK seperti firmware."""

    def __init__(self):
        self.writes = []
        self._rx = bytearray()
        self.closed = False
        self.fail_writes = False
        self._lock = threading.Lock()

    def write(self, data):
        if self.fail_writes:
            raise OSError("kabel dicabut")
        line = data.decode("ascii").strip()
        with self._lock:
            self.writes.append(line)
            self._rx += b"PONG\n" if line == "PING" else b"OK\n"

    def flush(self):
        pass

    @property
    def in_waiting(self):
        with self._lock:
            return len(self._rx)

    def read(self, n):
        with self._lock:
            out, self._rx = bytes(self._rx[:n]), self._rx[n:]
            return out

    def close(self):
        self.closed = True


class MappingTests(unittest.TestCase):
    def test_status_ke_lampu(self):
        v = VirtualIndicator()
        for status, lamp in [(Status.COMPLETE, "GREEN"), (Status.UNCERTAIN, "YELLOW"),
                             (Status.INCOMPLETE, "RED"), (None, "OFF")]:
            v.show_status(status)
            self.assertEqual(v.info()["lamp"], lamp)

    def test_bunyi_saat_pindah_ke_hijau_atau_merah_saja(self):
        v = VirtualIndicator()
        v.set_lamp(Lamp.GREEN)
        v.set_lamp(Lamp.GREEN)
        self.assertEqual((v.info()["beep_seq"], v.info()["beep_lamp"]), (1, "GREEN"))
        v.set_lamp(Lamp.YELLOW)
        v.set_lamp(Lamp.OFF)
        self.assertEqual(v.info()["beep_seq"], 1)
        v.set_lamp(Lamp.RED)
        v.set_lamp(Lamp.RED)
        self.assertEqual((v.info()["beep_seq"], v.info()["beep_lamp"]), (2, "RED"))
        v.set_lamp(Lamp.OFF)
        v.set_lamp(Lamp.RED)
        self.assertEqual(v.info()["beep_seq"], 3)
        v.set_lamp(Lamp.GREEN)
        self.assertEqual((v.info()["beep_seq"], v.info()["beep_lamp"]), (4, "GREEN"))

    def test_uji_menaikkan_penghitung_uji(self):
        v = VirtualIndicator()
        v.test()
        self.assertEqual(v.info()["test_seq"], 1)

    def test_mute_mematikan_bunyi_status_tapi_tetap_mencatat_lampu(self):
        v = VirtualIndicator()
        v.set_sound(False)
        self.assertFalse(v.info()["sound"])
        v.set_lamp(Lamp.GREEN)
        v.set_lamp(Lamp.OFF)
        v.set_lamp(Lamp.RED)
        self.assertEqual((v.info()["beep_seq"], v.info()["lamp"]), (0, "RED"))  # LED tetap, bunyi tidak
        v.set_sound(True)
        v.set_lamp(Lamp.GREEN)
        self.assertEqual((v.info()["beep_seq"], v.info()["beep_lamp"]), (1, "GREEN"))
        v.set_sound(False)
        v.test()                                            # Uji selalu berbunyi meski mute
        self.assertEqual(v.info()["test_seq"], 1)

    def test_manual_set_lampu_tanpa_menaikkan_penghitung_bunyi(self):
        v = VirtualIndicator()
        v.manual(Lamp.GREEN)
        self.assertEqual(v.info()["lamp"], "GREEN")
        self.assertEqual(v.info()["beep_seq"], 0)   # browser memainkan bunyi sendiri saat klik
        v.manual(Lamp.RED)
        self.assertEqual(v.info()["lamp"], "RED")

    def test_kegagalan_satu_indikator_tidak_mengganggu_yang_lain(self):
        class Rusak(Indicator):
            def set_lamp(self, lamp):
                raise RuntimeError("rusak")

        v = VirtualIndicator()
        multi = MultiIndicator([Rusak(), v])
        multi.show_status(Status.COMPLETE)
        self.assertEqual(v.info()["lamp"], "GREEN")


class SerialIndicatorTests(unittest.TestCase):
    def make(self, fail_first=0):
        self.ports = []
        attempts = {"n": 0}

        def factory(port, baud):
            attempts["n"] += 1
            if attempts["n"] <= fail_first:
                raise OSError("port belum ada")
            fake = FakeSerial()
            self.ports.append(fake)
            return fake

        ind = SerialIndicator("COM_UJI", heartbeat_interval=0.02, reconnect_interval=0.05, boot_delay=0,
                              serial_factory=factory)
        self.addCleanup(ind.close)
        return ind

    def test_perintah_lampu_terkirim_dan_heartbeat_berjalan(self):
        ind = self.make()
        self.assertTrue(wait_for(lambda: ind.connected))
        ind.set_lamp(Lamp.RED)
        self.assertTrue(wait_for(lambda: "RED" in self.ports[0].writes))
        self.assertTrue(wait_for(lambda: self.ports[0].writes.count("PING") >= 3))

    def test_status_terakhir_dikirim_ulang_setelah_tersambung_kembali(self):
        ind = self.make()
        self.assertTrue(wait_for(lambda: ind.connected))
        ind.set_lamp(Lamp.RED)
        self.assertTrue(wait_for(lambda: "RED" in self.ports[0].writes))
        self.ports[0].fail_writes = True                    # kabel dicabut
        self.assertTrue(wait_for(lambda: len(self.ports) >= 2))
        self.assertTrue(wait_for(lambda: self.ports[1].writes[:1] == ["RED"]))
        self.assertTrue(self.ports[0].closed)

    def test_port_belum_ada_dicoba_lagi_sampai_tersambung(self):
        ind = self.make(fail_first=2)
        self.assertTrue(wait_for(lambda: ind.connected, timeout=3.0))
        self.assertEqual(ind.info()["serial"]["error"], "")

    def test_perintah_disimpan_selama_belum_tersambung(self):
        ind = self.make(fail_first=1)
        ind.set_lamp(Lamp.YELLOW)                           # dikirim begitu port terbuka
        self.assertTrue(wait_for(lambda: self.ports and self.ports[0].writes[:1] == ["YELLOW"]))

    def test_tutup_mengirim_off(self):
        ind = self.make()
        self.assertTrue(wait_for(lambda: ind.connected))
        ind.close()
        self.assertEqual(self.ports[0].writes[-1], "OFF")
        self.assertTrue(self.ports[0].closed)

    def test_mute_unmute_terkirim_ke_esp32_dan_bertahan_setelah_reconnect(self):
        ind = self.make()
        self.assertTrue(wait_for(lambda: ind.connected))
        ind.set_sound(False)
        self.assertTrue(wait_for(lambda: "MUTE" in self.ports[0].writes))
        ind.set_sound(True)
        self.assertTrue(wait_for(lambda: "UNMUTE" in self.ports[0].writes))
        ind.set_sound(False)                                # mute lagi, lalu kabel dicabut
        self.assertTrue(wait_for(lambda: "MUTE" in self.ports[0].writes))
        self.ports[0].fail_writes = True
        self.assertTrue(wait_for(lambda: len(self.ports) >= 2))
        self.assertTrue(wait_for(lambda: "MUTE" in self.ports[1].writes))

    def test_manual_mengirim_perintah_paksa_ke_esp32(self):
        ind = self.make()
        self.assertTrue(wait_for(lambda: ind.connected))
        ind.manual(Lamp.GREEN)
        self.assertTrue(wait_for(lambda: "GREEN!" in self.ports[0].writes))
        ind.manual(Lamp.YELLOW)
        self.assertTrue(wait_for(lambda: "YELLOW!" in self.ports[0].writes))
        ind.manual(Lamp.RED)
        self.assertTrue(wait_for(lambda: "RED!" in self.ports[0].writes))


if __name__ == "__main__":
    unittest.main()
