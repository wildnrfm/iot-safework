"""Deteksi port dan uji koneksi indikator ESP32 lewat USB Serial."""
from __future__ import annotations

import re
import time
from typing import Iterable, Optional

# Jembatan USB-serial yang umum dipakai board ESP32 (CP210x, CH340/CH9102, FTDI).
VID_USB_SERIAL = {0x10C4: "CP210x", 0x1A86: "CH340/CH9102", 0x0403: "FTDI"}
BAUD = 115200


def nomor_port(device) -> int:
    m = re.search(r"(\d+)$", str(device))
    return int(m.group(1)) if m else -1


def pilih_port(ports: Iterable):
    """Pilih device ESP32 (jembatan USB-serial dikenal), atau None.

    Bila ada beberapa, dipilih nomor COM tertinggi (perangkat yang baru dicolok biasanya
    mendapat nomor lebih tinggi)."""
    cocok = [p for p in ports if getattr(p, "vid", None) in VID_USB_SERIAL]
    if not cocok:
        return None
    return max(cocok, key=lambda p: nomor_port(p.device)).device


def daftar_port() -> list:
    try:
        from serial.tools import list_ports
    except ImportError:
        return []
    return list(list_ports.comports())


def keterangan_port(port) -> str:
    bagian = [str(getattr(port, "device", "?"))]
    for attr in ("description", "manufacturer"):
        nilai = getattr(port, attr, "") or ""
        if nilai and nilai != "n/a":
            bagian.append(nilai)
    return "  ".join(bagian)


def cetak_port(ports: Iterable) -> None:
    daftar = list(ports)
    if not daftar:
        print("  (tidak ada port serial yang terdeteksi)")
        return
    for p in daftar:
        print(f"  - {keterangan_port(p)}")


def uji_koneksi(port: Optional[str] = None, timeout: float = 5.0) -> int:
    """Buka port ESP32 dan tunggu balasan READY/PONG/OK. 0 = terhubung, 1 = gagal."""
    try:
        import serial
    except ImportError:
        print("pyserial belum terpasang. Jalankan: pip install -r requirements.txt")
        return 1

    ports = daftar_port()
    if port is None:
        port = pilih_port(ports)
        if port is None:
            print("ESP32 tidak terdeteksi otomatis.")
            print("Port serial yang ada:")
            cetak_port(ports)
            print("Colok ESP32 (driver CP210x/CH340), atau tentukan port: safework testiot --serial COM5")
            return 1

    print(f"Menguji {port} pada {BAUD} baud (tunggu sampai {timeout:g} detik)...")
    try:
        ser = serial.Serial()
        ser.port = port
        ser.baudrate = BAUD
        ser.timeout = 0.2
        ser.write_timeout = 1.0
        ser.dtr = False
        ser.rts = False
        ser.open()
    except Exception as exc:  # noqa: BLE001
        print(f"Gagal membuka {port}: {exc}")
        print("Pastikan port benar dan aplikasi SAFEWORK lain tidak sedang memakainya.")
        return 1

    try:
        batas = time.monotonic() + max(0.5, timeout)
        ping_berikut = 0.0
        balasan = ""
        while time.monotonic() < batas:
            if time.monotonic() >= ping_berikut:
                try:
                    ser.write(b"PING\n")
                    ser.flush()
                except Exception as exc:  # noqa: BLE001
                    print(f"Koneksi serial {port} terputus: {exc}")
                    return 1
                ping_berikut = time.monotonic() + 1.0
            data = ser.read(256)
            if data:
                balasan += data.decode("ascii", errors="ignore")
                if any(tok in balasan for tok in ("READY", "PONG", "OK")):
                    print(f"OK: ESP32 merespons di {port}.")
                    print("Indikator siap dipakai. Jalankan: safework")
                    return 0
        print(f"Tidak ada balasan READY/PONG/OK dari {port} dalam {timeout:g} detik.")
        if balasan.strip():
            print("Teks yang diterima:", balasan.strip()[:200])
        print("Cek kabel USB data, driver CP210x/CH340, port yang benar, dan firmware ESP32.")
        return 1
    finally:
        try:
            ser.close()
        except Exception:  # noqa: BLE001
            pass
