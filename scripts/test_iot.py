#!/usr/bin/env python
"""Uji mandiri modul IoT ESP32 (LED hijau/kuning/merah dan buzzer) tanpa menjalankan kamera/AI.

Pakai:
    python scripts\\test_iot.py
    python scripts\\test_iot.py --port COM6
    python scripts\\test_iot.py --interaktif
"""
from __future__ import annotations

import argparse
import sys
import time

try:
    from .jalankan import deteksi_port, pilih_port
except ImportError:
    from jalankan import deteksi_port, pilih_port


def kirim_perintah(ser, cmd: str, tunggu: float = 0.35) -> str:
    """Kirim satu baris perintah ASCII ke ESP32 dan baca balasannya."""
    ser.write((cmd + "\n").encode("ascii"))
    ser.flush()
    time.sleep(tunggu)
    return ser.read_all().decode("ascii", errors="ignore").strip()


def buka_serial(port: str, baudrate: int = 115200):
    import serial

    ser = serial.Serial()
    ser.port = port
    ser.baudrate = baudrate
    ser.timeout = 0.25
    ser.write_timeout = 1.0
    ser.dtr = False
    ser.rts = False
    ser.open()
    # Tunggu hingga ESP32 selesai boot dan merespons PING (bila sempat ter-reset saat port dibuka).
    deadline = time.monotonic() + 3.5
    buf = b""
    time.sleep(0.15)
    while time.monotonic() < deadline:
        if ser.in_waiting:
            buf += ser.read(ser.in_waiting)
            if b"READY" in buf:
                buf = b""
        ser.write(b"\nPING\n")
        ser.flush()
        time.sleep(0.25)
        if ser.in_waiting:
            buf += ser.read(ser.in_waiting)
            if b"PONG" in buf:
                break
    time.sleep(0.05)
    ser.reset_input_buffer()
    return ser


def uji_otomatis(ser) -> int:
    """Jalankan urutan tes lengkap: PING -> GREEN -> YELLOW -> RED -> OFF -> MUTE -> TEST -> UNMUTE."""
    urutan = [
        ("PING", 0.3, "Cek koneksi serial (balasan PONG)"),
        ("GREEN", 1.2, "LED Hijau (GPIO 27) menyala + buzzer beep 1x"),
        ("YELLOW", 1.2, "LED Kuning (GPIO 26) menyala, buzzer diam"),
        ("RED", 3.4, "LED Merah (GPIO 25) menyala + buzzer panjang 3 detik"),
        ("OFF", 0.6, "Semua LED & buzzer mati"),
        ("MUTE", 0.6, "MUTE: bunyi status dimatikan (LED tetap menyala)"),
        ("GREEN", 1.0, "GREEN saat MUTE: LED hijau menyala, buzzer TIDAK berbunyi"),
        ("TEST", 1.8, "TEST saat MUTE: urutan uji tetap berbunyi (1x bip)"),
        ("GREEN!", 1.0, "GREEN! saat MUTE: tombol manual tetap berbunyi (bunyi paksa)"),
        ("UNMUTE", 0.6, "UNMUTE: bunyi status aktif kembali"),
        ("RED", 3.4, "RED setelah UNMUTE: LED merah + buzzer panjang 3 detik"),
    ]
    gagal = 0
    for cmd, jeda, ket in urutan:
        balas = kirim_perintah(ser, cmd, tunggu=jeda)
        ok = ("PONG" in balas) if cmd == "PING" else ("OK" in balas)
        status = "OK" if ok else "TIDAK ADA BALASAN"
        if not ok:
            gagal += 1
        print(f"  {cmd:<7} -> {balas or '-':<6} [{status}]  ({ket})")
    return 1 if gagal else 0


def uji_interaktif(ser) -> int:
    """Mode interaktif untuk mengirim perintah manual satu per satu."""
    print("Ketik perintah: GREEN | YELLOW | RED | FAULT | TEST | PING | MUTE | UNMUTE | OFF")
    print("  Tombol manual (bunyi paksa, tak peduli MUTE): GREEN! | YELLOW! | RED!  (atau q untuk keluar)")
    print("Catatan: bila diam > 5 detik tanpa perintah, ESP32 masuk kedip kuning (mode aman).")
    while True:
        try:
            cmd = input("iot> ").strip().upper()
        except (EOFError, KeyboardInterrupt):
            print()
            break
        if cmd in {"Q", "QUIT", "EXIT"}:
            break
        if not cmd:
            continue
        jeda = 1.7 if cmd == "TEST" else (3.4 if cmd in {"RED", "RED!"} else 0.35)
        print("Balasan:", kirim_perintah(ser, cmd, tunggu=jeda) or "(kosong)")
    kirim_perintah(ser, "OFF", tunggu=0.2)
    return 0


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Uji mandiri ESP32 SAFEWORK AI lewat USB Serial")
    ap.add_argument("--port", help="port COM ESP32 (mis. COM6); kosong = deteksi otomatis")
    ap.add_argument("--baud", type=int, default=115200, help="baudrate serial (default 115200)")
    ap.add_argument("--interaktif", action="store_true", help="kirim perintah manual satu per satu")
    args = ap.parse_args(argv)

    port = args.port or pilih_port(deteksi_port())
    if not port:
        print("ESP32 tidak terdeteksi. Cek kabel USB (harus kabel data) atau tentukan --port COMx.")
        return 2

    print(f"Menghubungkan ke ESP32 di {port} ({args.baud} baud)...")
    try:
        ser = buka_serial(port, args.baud)
    except PermissionError:
        print(f"Gagal membuka {port}: port sedang dipakai program lain.")
        print("Tutup Serial Monitor PlatformIO atau hentikan aplikasi safework terlebih dahulu.")
        return 2
    except Exception as exc:
        print(f"Gagal membuka {port}: {exc}")
        return 2

    try:
        return uji_interaktif(ser) if args.interaktif else uji_otomatis(ser)
    finally:
        ser.close()
        print("Koneksi serial ditutup.")


if __name__ == "__main__":
    sys.exit(main())
