import unittest

import numpy as np

from safework.detectors import plain_orange_shirt


def _frame_with(box_color, size=160, box=(40, 40, 120, 120)):
    frame = np.zeros((size, size, 3), dtype=np.uint8)
    x1, y1, x2, y2 = box
    frame[y1:y2, x1:x2] = box_color
    return frame, box


class PlainOrangeShirtTests(unittest.TestCase):
    def test_kaus_oranye_polos_dianggap_kaus_bukan_rompi(self):
        frame, box = _frame_with((0, 140, 255))          # oranye BGR
        self.assertTrue(plain_orange_shirt(frame, box))

    def test_rompi_oranye_dengan_pita_reflektif_diterima(self):
        frame, box = _frame_with((0, 140, 255))
        x1, y1, x2, y2 = box
        frame[y1 + 10:y2 - 10:6, x1 + 10:x2 - 10] = (180, 180, 180)   # pita abu-abu terang
        self.assertFalse(plain_orange_shirt(frame, box))

    def test_rompi_merah_penyemprot_tidak_terpengaruh(self):
        frame, box = _frame_with((0, 0, 200))            # merah BGR
        self.assertFalse(plain_orange_shirt(frame, box))

    def test_kotak_terlalu_kecil_diabaikan(self):
        frame, box = _frame_with((0, 140, 255), box=(10, 10, 14, 14))
        self.assertFalse(plain_orange_shirt(frame, box))


if __name__ == "__main__":
    unittest.main()
