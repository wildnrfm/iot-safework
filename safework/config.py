"""Pengaturan aplikasi (argumen baris perintah)."""
from __future__ import annotations

import argparse
import os
from dataclasses import dataclass, field
from typing import Optional


@dataclass
class Settings:
    fake: bool = False
    image: Optional[str] = None              # uji tanpa kamera memakai satu berkas gambar statis
    weights: str = "runs/ppe-v2-ft1/weights/best.pt"   # model APD bawaan; bisa diganti lewat --weights
    imgsz: int = 640                         # ukuran inferensi model utama; model 6 kelas dilatih pada 960
    person_weights: Optional[str] = None     # model tambahan untuk deteksi orang bila model utama tanpa kelas person
    person_imgsz: int = 640                  # ukuran inferensi model tambahan (orang); lebih kecil = lebih cepat
    camera_index: int = 0
    camera_width: int = 1280
    camera_height: int = 720
    camera_backend: str = "auto"           # auto | dshow | msmf | v4l2
    serial_port: Optional[str] = None      # mis. COM5 atau /dev/ttyUSB0; kosong = tanpa ESP32
    data_dir: str = "data"
    host: str = "127.0.0.1"                # jangan ubah ke 0.0.0.0 tanpa autentikasi dan enkripsi
    port: int = 8000
    access_log: bool = False               # log tiap permintaan HTTP; dashboard polling 2x/detik, jadi mati bawaan
    conf: float = 0.25                     # ambang minimum keluaran model
    conf_person: float = 0.35   # lebih rendah: deteksi orang pada foto dicetak/kamera murah masih lolos
    conf_pos: float = 0.5                  # APD terpasang: ketat, karena salah hijau berbahaya
    conf_pos_items: dict = field(default_factory=dict)  # override conf_pos per item, mis. {"vest": 0.94}
    conf_neg: float = 0.35                 # "tidak dipakai": lebih longgar (recall model rendah), dijaga pemungutan suara
    roi: Optional[tuple[float, float, float, float]] = None   # area pemeriksaan: x1,y1,x2,y2 (pecahan 0-1)
    debug: bool = False
    roi_crop: bool = True                  # potong frame ke ROI sebelum deteksi
    mirror: bool = False                   # balik gambar kamera kiri-kanan (mode cermin/selfie)
    target_fps: float = 10.0
    admin_token: Optional[str] = None
    retention_days: int = 30               # masa simpan riwayat; 0 = tidak dihapus otomatis
    confirm_frames: int = 4
    violation_votes: int = 3
    window_seconds: float = 4.0
    violation_seconds: float = 1.0
    check_seconds: float = 3.0
    min_check_seconds: float = 1.0
    hold_seconds: float = 4.0
    absent_seconds: float = 1.0

    @classmethod
    def from_args(cls, argv: Optional[list[str]] = None) -> "Settings":
        d = cls()
        p = argparse.ArgumentParser(prog="python -m safework", description="SAFEWORK AI - Pos Cek APD Cerdas")
        p.add_argument("--fake", action="store_true", help="mode simulasi: tanpa kamera dan tanpa model")
        p.add_argument("--image", metavar="PATH",
                       help="mode uji gambar statis: pakai berkas gambar, bukan kamera, tetap memakai model YOLO")
        p.add_argument("--weights", default=d.weights, help="berkas bobot YOLO (.pt)")
        p.add_argument("--imgsz", type=int, default=d.imgsz,
                       help="ukuran inferensi model utama (default 640; model 6 kelas dilatih pada 960)")
        p.add_argument("--person-weights", default=d.person_weights,
                       help="bobot model tambahan untuk deteksi orang (bila model utama tidak punya kelas person)")
        p.add_argument("--person-imgsz", type=int, default=d.person_imgsz,
                       help="ukuran inferensi model tambahan (orang), default 640; lebih kecil = lebih cepat")
        p.add_argument("--camera", type=int, default=d.camera_index, help="indeks kamera")
        p.add_argument("--camera-backend", default=d.camera_backend, choices=["auto", "dshow", "msmf", "v4l2"])
        p.add_argument("--width", type=int, default=d.camera_width, help="lebar frame kamera (default 1280)")
        p.add_argument("--height", type=int, default=d.camera_height, help="tinggi frame kamera (default 720)")
        p.add_argument("--serial", default=d.serial_port, help="port ESP32, mis. COM5 atau /dev/ttyUSB0")
        p.add_argument("--data-dir", default=d.data_dir)
        p.add_argument("--host", default=d.host)
        p.add_argument("--port", type=int, default=d.port)
        p.add_argument("--fps", type=float, default=d.target_fps, help="target FPS pemrosesan")
        p.add_argument("--confirm-frames", type=int, default=d.confirm_frames,
                       help="jumlah evaluasi berturut-turut APD terlihat sebelum dikonfirmasi (default 4)")
        p.add_argument("--violation-votes", type=int, default=d.violation_votes,
                       help="jumlah bukti pelanggaran minimum sebelum Belum lengkap (default 3)")
        p.add_argument("--window-seconds", type=float, default=d.window_seconds,
                       help="umur maksimum bukti APD terlihat sebelum kedaluwarsa, detik (default 4.0)")
        p.add_argument("--violation-seconds", type=float, default=d.violation_seconds,
                       help="lama bukti pelanggaran berkelanjutan sebelum Belum lengkap, detik (default 1.0)")
        p.add_argument("--check-seconds", type=float, default=d.check_seconds,
                       help="batas waktu satu pemeriksaan sebelum hasil diputuskan (default 3.0)")
        p.add_argument("--min-check-seconds", type=float, default=d.min_check_seconds,
                       help="waktu minimum memeriksa sebelum hasil pasti boleh keluar (default 1.0)")
        p.add_argument("--hold-seconds", type=float, default=d.hold_seconds,
                       help="lama hasil ditahan di layar dan lampu (default 4.0)")
        p.add_argument("--absent-seconds", type=float, default=d.absent_seconds,
                       help="lama pekerja tidak terlihat sebelum dianggap pergi (default 1.0)")
        p.add_argument("--access-log", action="store_true", help="tampilkan log tiap permintaan HTTP")
        p.add_argument("--conf-person", type=float, default=d.conf_person, help="ambang keyakinan orang")
        p.add_argument("--conf-pos", type=float, default=d.conf_pos, help="ambang keyakinan APD terpasang")
        p.add_argument("--conf-neg", type=float, default=d.conf_neg, help='ambang keyakinan kelas "tidak dipakai"')
        p.add_argument("--conf-pos-item", action="append", default=[], metavar="ITEM=ANGKA",
                       help='ambang keyakinan APD terpasang khusus per item, mis. vest=0.94 (boleh diulang/koma)')
        p.add_argument("--roi", nargs="+", default=None, metavar="ANGKA",
                       help='area pemeriksaan: empat angka 0-1 (x1,y1,x2,y2), mis. --roi "0.25,0,0.75,1" '
                            'atau --roi 0.25 0 0.75 1 (PowerShell memecah koma tanpa tanda kutip, keduanya diterima)')
        p.add_argument("--no-roi-crop", action="store_true",
                       help="jangan memotong frame ke ROI sebelum deteksi (ROI hanya menyaring hasil)")
        p.add_argument("--mirror", action="store_true",
                       help="balik gambar kamera kiri-kanan (mode cermin/selfie)")
        p.add_argument("--no-mirror", action="store_true",
                       help="matikan mode cermin (menimpa --mirror)")
        p.add_argument("--debug", action="store_true",
                       help="gambar zona APD dan keterangan bukti pada video (untuk kalibrasi)")
        a = p.parse_args(argv)
        if a.fake and a.image:
            p.error("--image tidak bisa digabung dengan --fake (mode gambar tetap memakai model YOLO)")
        roi = None
        if a.roi:
            try:
                roi = tuple(float(v) for v in ",".join(a.roi).split(",") if v.strip())
            except ValueError:
                p.error("--roi harus berisi empat angka dipisah koma, mis. 0.25,0,0.75,1")
            if len(roi) != 4 or not (0 <= roi[0] < roi[2] <= 1 and 0 <= roi[1] < roi[3] <= 1):
                p.error("--roi harus x1,y1,x2,y2 dengan 0 <= x1 < x2 <= 1 dan 0 <= y1 < y2 <= 1")
        data_dir = a.data_dir
        if a.fake and data_dir == d.data_dir:
            data_dir = "data_sim"   # simulasi punya riwayat sendiri, supaya data nyata tidak tercampur
        conf_pos_items: dict[str, float] = {}
        for raw in a.conf_pos_item:
            for part in raw.split(","):
                part = part.strip()
                if not part:
                    continue
                item, sep, val = part.partition("=")
                if not sep or not item.strip():
                    p.error("--conf-pos-item harus berformat item=angka, mis. vest=0.94")
                try:
                    conf_pos_items[item.strip().lower()] = float(val)
                except ValueError:
                    p.error(f"--conf-pos-item: angka tidak valid untuk '{item.strip()}': {val}")
        return cls(
            fake=a.fake, image=a.image, weights=a.weights, imgsz=a.imgsz, person_weights=a.person_weights,
            person_imgsz=a.person_imgsz, camera_index=a.camera, camera_backend=a.camera_backend,
            camera_width=a.width, camera_height=a.height,
            serial_port=a.serial, data_dir=data_dir, host=a.host, port=a.port, target_fps=a.fps,
            access_log=a.access_log, conf_person=a.conf_person, conf_pos=a.conf_pos,
            conf_pos_items=conf_pos_items, conf_neg=a.conf_neg,
            roi=roi, debug=a.debug, roi_crop=not a.no_roi_crop, mirror=a.mirror and not a.no_mirror,
            confirm_frames=a.confirm_frames, violation_votes=a.violation_votes,
            window_seconds=a.window_seconds, violation_seconds=a.violation_seconds,
            check_seconds=a.check_seconds,
            min_check_seconds=a.min_check_seconds, hold_seconds=a.hold_seconds,
            absent_seconds=a.absent_seconds,
            admin_token=os.environ.get("SAFEWORK_ADMIN_TOKEN") or None,
        )
