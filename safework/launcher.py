"""Perintah singkat SAFEWORK AI.

    safework            kamera + web + ESP32 (port dicari otomatis)
    safework noiot      kamera + web saja
    safework testiot    cek koneksi ESP32 saja (tanpa kamera dan model)

Semua opsi lanjutan dari `Settings` tetap bisa ditambahkan setelah subcommand dan akan
menimpa nilai bawaan (mis. `safework noiot --camera 1`, `safework --imgsz 960`).
"""
from __future__ import annotations

import json
import logging
import sys
from pathlib import Path
from typing import Optional

from .config import Settings
from .iot import daftar_port, pilih_port, uji_koneksi
from .profiles import default_profiles

ROOT = Path(__file__).resolve().parents[1]
DATA_DIR = ROOT / "data"
MODEL_6_KELAS = ROOT / "runs" / "ppe6class-s-gpu" / "weights" / "best.pt"
MODEL_PERSON = ROOT / "runs" / "ppe-v2-ft1" / "weights" / "best.pt"

NOIOT = {"noiot", "tanpa-iot", "!iot"}
TESTIOT = {"testiot", "test-iot"}
BANTUAN_CMDS = {"-h", "--help", "help", "bantuan"}

BANTUAN = """SAFEWORK AI - perintah singkat

  safework              kamera + web + IoT (ESP32 dicari otomatis)
  safework noiot        kamera + web saja (alias: !iot, tanpa-iot)
  safework testiot      cek koneksi ESP32 saja, tanpa kamera & model
                        (alias: safework test iot)

Contoh:
  safework                      jalankan lengkap dengan setelan 6 kelas
  safework noiot                tanpa lampu/buzzer ESP32
  safework testiot --serial COM5
  safework --debug              tambah gambar zona APD di video
  safework --help-lengkap       tampilkan semua opsi lanjutan

Dashboard: http://127.0.0.1:8000   (hentikan dengan Ctrl+C)"""


def _data_dir_dari_args(args: list[str]) -> Path:
    for i, arg in enumerate(args):
        if arg == "--data-dir" and i + 1 < len(args):
            return Path(args[i + 1])
        if arg.startswith("--data-dir="):
            return Path(arg.split("=", 1)[1])
    return DATA_DIR


def _profil_mewajibkan_mask(args: list[str]) -> bool:
    """Profil aktif yang mewajibkan mask perlu imgsz 960 agar mask terdeteksi model 6 kelas."""
    path = _data_dir_dari_args(args) / "profiles.json"
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        raw_profiles = data.get("profiles") or []
        active = data.get("active")
        raw = next((p for p in raw_profiles if p.get("id") == active),
                   raw_profiles[0] if raw_profiles else None)
        if raw is not None:
            return any(str(r.get("item", "")).lower() == "mask"
                       and str(r.get("requirement", "wajib")).lower() == "wajib"
                       for r in raw.get("rules", []))
    except (OSError, ValueError, AttributeError, TypeError):
        pass
    # Berkas belum ada/rusak: ProfileStore akan memakai profil bawaan (profil pertama aktif).
    default = default_profiles()[0]
    return any(r.item == "mask" and r.requirement.value == "wajib" for r in default.rules)


def _arg_default(args: list[str]) -> list[str]:
    """Setelan yang sudah diuji di laptop CPU: model 6 kelas + model orang, kamera 0, mirror."""
    imgsz = "960" if _profil_mewajibkan_mask(args) else "640"
    defaults = [
        "--camera", "0", "--mirror",
        "--imgsz", imgsz, "--person-imgsz", "480",
        "--confirm-frames", "2", "--violation-votes", "2",
        "--window-seconds", "5", "--violation-seconds", "3",
        "--check-seconds", "8", "--min-check-seconds", "0.2",
        "--hold-seconds", "4", "--absent-seconds", "2",
    ]
    if MODEL_6_KELAS.is_file() and MODEL_PERSON.is_file():
        defaults += ["--weights", str(MODEL_6_KELAS), "--person-weights", str(MODEL_PERSON)]
    return defaults


def _punya(args: list[str], flag: str) -> bool:
    return any(a == flag or a.startswith(flag + "=") for a in args)


def _bantuan_lengkap() -> int:
    try:
        Settings.from_args(["--help"])
    except SystemExit as exc:
        return int(exc.code or 0)
    return 0


def _jalankan(args: list[str], iot: bool) -> int:
    if any(a in ("-h", "--help") for a in args):
        return _bantuan_lengkap()
    argv = _arg_default(args) + list(args)
    pesan: list[str] = []
    if iot and not _punya(args, "--serial"):
        port = pilih_port(daftar_port())
        if port:
            argv += ["--serial", port]
            pesan.append(f"ESP32 terdeteksi: {port}")
        else:
            pesan.append("ESP32 tidak terdeteksi - berjalan tanpa IoT.")
            pesan.append("Cek koneksi dengan: safework testiot")
    elif not iot and not _punya(args, "--serial"):
        pesan.append("Mode tanpa IoT: lampu/buzzer ESP32 tidak dipakai.")
    settings = Settings.from_args(argv)
    for line in pesan:
        print(line, flush=True)
    return jalankan_app(settings)


def _testiot(args: list[str]) -> int:
    import argparse

    ap = argparse.ArgumentParser(
        prog="safework testiot",
        description="Cek koneksi ESP32 lewat USB Serial (tanpa kamera dan model).",
    )
    ap.add_argument("--serial", help="port ESP32, mis. COM5 (kosong = cari otomatis)")
    ap.add_argument("--timeout", type=float, default=5.0, help="batas tunggu balasan dalam detik (bawaan 5)")
    a = ap.parse_args(args)
    return uji_koneksi(a.serial, a.timeout)


def jalankan_app(settings: Settings) -> int:
    import uvicorn

    from .app import create_app
    from .bootstrap import build_service

    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
    try:
        service = build_service(settings)
    except (FileNotFoundError, ValueError) as exc:
        print(f"Gagal memulai: {exc}", file=sys.stderr)
        return 2
    app = create_app(service)

    class GracefulServer(uvicorn.Server):
        """Saat Ctrl+C, akhiri stream video lebih dulu. Tanpa ini uvicorn menunggu koneksi MJPEG yang
        masih terbuka sampai batas waktu, lalu mencetak galat CancelledError."""

        def handle_exit(self, sig, frame):
            try:
                service.request_stop()
            except Exception:  # noqa: BLE001 - jangan menghalangi shutdown
                logging.getLogger(__name__).exception("request_stop gagal")
            super().handle_exit(sig, frame)

    config = uvicorn.Config(app, host=settings.host, port=settings.port, log_level="info",
                            access_log=settings.access_log, timeout_graceful_shutdown=3)
    mode = "uji gambar" if settings.image else ("simulasi" if settings.fake else "nyata")
    print(f"SAFEWORK AI ({mode}) -> http://{settings.host}:{settings.port}   (Ctrl+C untuk berhenti)", flush=True)
    try:
        GracefulServer(config).run()
    except KeyboardInterrupt:
        pass
    return 0


def main(argv: Optional[list[str]] = None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)

    if not argv:
        return _jalankan([], iot=True)
    if argv[0] in BANTUAN_CMDS:
        print(BANTUAN)
        return 0
    if argv[0] == "--help-lengkap":
        return _bantuan_lengkap()
    cmd = argv[0].lower()
    if cmd in NOIOT:
        return _jalankan(argv[1:], iot=False)
    if cmd in TESTIOT:
        return _testiot(argv[1:])
    if cmd == "test" and len(argv) >= 2 and argv[1].lower() == "iot":
        return _testiot(argv[2:])
    if not cmd.startswith("-"):
        print(f"Perintah tidak dikenal: {argv[0]}")
        print()
        print(BANTUAN)
        return 2
    return _jalankan(argv, iot=True)
