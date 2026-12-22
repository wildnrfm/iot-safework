import unittest

from safework.iot import nomor_port, pilih_port


class _Port:
    def __init__(self, device, vid):
        self.device = device
        self.vid = vid


class PemilihanPortTests(unittest.TestCase):
    def test_memilih_jembatan_usb_serial_dengan_com_tertinggi(self):
        ports = [_Port("COM3", 0x1A86), _Port("COM7", 0x10C4), _Port("COM9", None)]
        self.assertEqual(pilih_port(ports), "COM7")

    def test_none_bila_tidak_ada_jembatan_dikenal(self):
        self.assertIsNone(pilih_port([_Port("COM4", 0x1234)]))
        self.assertIsNone(pilih_port([]))

    def test_nomor_port_dari_nama_device(self):
        self.assertEqual(nomor_port("COM12"), 12)
        self.assertEqual(nomor_port("/dev/ttyUSB0"), 0)
        self.assertEqual(nomor_port("tanpa-angka"), -1)


if __name__ == "__main__":
    unittest.main()
