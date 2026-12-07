# SAFEWORK AI

Prototipe pos cek APD berbasis webcam, YOLO, dashboard lokal, penyimpanan SQLite, dan indikator lampu/buzzer ESP32.
Hasil aplikasi adalah pengingat bagi pekerja, bukan pengganti penilaian risiko, pengawas K3, atau keputusan sanksi.

## Status

- 65 unit test lulus.
- Mode simulasi `--fake` lulus untuk dashboard, stream MJPEG, profil, dan riwayat SQLite.
- Model aktif bawaan: `runs/ppe-v2-ft1/weights/best.pt` (YOLO11n fine-tune dari baseline `ppe-v1`, 14 kelas termasuk `mask` dan `no_mask`).
- IoT ESP32 (`scripts/test_iot.py`) dan webcam eksternal sudah berjalan bersama aplikasi; uji alat peraga di lokasi sedang berlanjut (lihat [docs/PANDUAN_TESTING.md](docs/PANDUAN_TESTING.md)).

## Persyaratan

- Windows 10/11 atau Linux
- Python 3.10 atau lebih baru
- Webcam untuk mode nyata
- ESP32 untuk indikator lampu/buzzer

## Instalasi

Gunakan `.venv` sebagai environment tunggal untuk semua perintah:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements.txt
pip install -r requirements-ai.txt
pip install -e ".[dev]"
```

Mode simulasi tidak memerlukan webcam atau Ultralytics:

```powershell
pip install -r requirements.txt
python -m safework --fake
```

Buka `http://127.0.0.1:8000`, lalu hentikan aplikasi dengan `Ctrl+C`.

## Jalankan Mode Nyata

```powershell
python -m safework --camera 0 --serial COM6 --width 1920 --height 1080 --debug
```

Atau pakai peluncur otomatis (mendeteksi kamera dan ESP32, sekaligus membuat token admin sesi):

```powershell
python scripts\jalankan.py --debug
```

Opsi yang berguna:

```text
--weights PATH             bobot model (bawaan: runs/ppe-v2-ft1/weights/best.pt)
--camera 1                 pilih kamera lain
--camera-backend dshow     paksa DirectShow di Windows
--width 1920 --height 1080 atur resolusi kamera (default 1280x720)
--serial COM5              hubungkan ESP32
--roi "0.25,0,0.75,1"      batasi area pemeriksaan
--no-roi-crop              gunakan ROI sebagai filter, bukan pemotongan model
--fps 10                   tetapkan target pemrosesan
```

## Cara Kerja

```text
Kamera -> YOLO -> Evaluasi profil -> State checkpoint -> Lampu/buzzer -> Dashboard
                                      |
                                      -> Riwayat SQLite
```

- Orang terbesar dalam ROI dipilih sebagai subjek pemeriksaan.
- APD wajib harus memiliki bukti positif atau dinilai tidak dapat dipastikan.
- Bukti `no_*` memerlukan voting dalam beberapa frame sebelum menghasilkan "Belum lengkap".
- Kamera terputus lebih dari 3 detik menghasilkan kondisi aman `FAULT`.
- ESP32 berhenti menerima heartbeat lebih dari 5 detik lalu masuk kondisi aman sendiri.

Konfigurasi threshold, zona tubuh, dan alias kelas berada di `safework/config.py`, `safework/labels.py`,
dan `safework/checkpoint.py`.

## Struktur

```text
safework/
  app.py                 endpoint FastAPI dan lifecycle server
  bootstrap.py           pembentukan layanan dari konfigurasi
  checkpoint.py          state machine pemeriksaan
  evaluator.py           evaluasi satu frame
  runner.py              thread pipeline webcam/deteksi
  storage.py             riwayat SQLite
  indicators/            virtual dan ESP32 serial
  profiles.py            profil APD

static/                  dashboard web
esp32_indicator/         firmware utama ESP32 (PlatformIO, src/main.cpp)
firmware/                skrip uji rakitan (hardware_test/hardware_test.ino)
scripts/                 peluncur, uji IoT (test_iot.py), benchmark, ambil foto
tests/                   unit test
docs/
  PANDUAN_SAFEWORK.md    panduan rakit, operasional, dan pengemasan
  PANDUAN_TESTING.md     checklist pengujian IoT, kamera, dan alat peraga
  TRAIN.md               prosedur pelatihan baseline
  notebooks/             train_ppe_v1_colab.ipynb, train_ppe_v2_colab.ipynb
  local-dataset.example.yaml
data/                    profil dan riwayat lokal (tidak masuk Git)
runs/                    baseline v1 dan arsip eksperimen v2 terpilih
```

Data runtime, dataset lokal, environment virtual, dan output latihan baru diabaikan Git melalui `.gitignore`.
Arsip eksperimen yang sudah dipilih untuk dibagikan ada di `runs/ppe-v2-ft1/` dan
`runs/ppe-v2-yolo11n/`; termasuk checkpoint per-epoch, konfigurasi, metrik, dan plot.

## Testing

```powershell
python -m unittest discover -s tests -t . -v
ruff check --select E4,E7,E9,F safework scripts tests
```

## Pelatihan Model

Model yang dipakai aplikasi secara bawaan: `runs/ppe-v2-ft1/weights/best.pt` (YOLO11n, fine-tune dari baseline `ppe-v1`, 14 kelas termasuk `mask` dan `no_mask`). Notebook: [docs/notebooks/train_ppe_v2_colab.ipynb](docs/notebooks/train_ppe_v2_colab.ipynb).

| | Baseline v1 | v2 ft1 |
| --- | --- | --- |
| mAP50 Construction-PPE (200 gambar validasi) | 0,770 | 0,767 |
| AP50 `mask` dan `no_mask` (holdout PPEs) | tidak ada | 0,92 dan 0,93 |
| Kecepatan di laptop (CPU) | 107 ms (~9,3 FPS) | ~2,8–2,9 FPS saat uji live 1080p (ukur inferensi murni via `benchmark_fps.py`) |

Catatan: holdout PPEs kecil (33 contoh `mask`, 87 `no_mask` gabungan `val_ppes` + `test_ppes`) dan berasal dari kumpulan yang sama dengan data latih, jadi angka `mask` kemungkinan optimistis. Hasil di kamera dan jarak pos ditentukan oleh uji alat peraga ([docs/PANDUAN_TESTING.md](docs/PANDUAN_TESTING.md)). Eksperimen `ppe-v2-yolo11n` (data latih tanpa label masker) diarsipkan dan tidak dipakai.

Validasi dan ukur kecepatan di perangkat target:

```powershell
python scripts\benchmark_fps.py --weights runs\ppe-v2-ft1\weights\best.pt
python -m safework --debug --roi "0.25,0,0.75,1"
```

Nama model baru `mask` dan `no_mask` cocok dengan `ALIASES` di `safework/labels.py`.

## Sumber Data dan Lisensi

- Construction-PPE, Ultralytics, CC BY 4.0:
  <https://docs.ultralytics.com/datasets/detect/construction-ppe>
- PPEs Dataset, Roboflow Universe, CC BY 4.0:
  <https://universe.roboflow.com/personal-protective-equipment/ppes-kaxsi>
- Salinan dataset PPEs di Hugging Face:
  <https://huggingface.co/datasets/keremberke/protective-equipment-detection>
- Teks lisensi CC BY 4.0:
  <https://creativecommons.org/licenses/by/4.0/>

Pustaka Ultralytics berlisensi AGPL-3.0. Lisensi distribusi SAFEWORK AI dan atribusi model/dataset harus
ditinjau pemilik proyek sebelum deployment komersial.

## Keamanan dan Privasi

- Server default hanya mendengarkan `127.0.0.1`.
- Tetapkan `SAFEWORK_ADMIN_TOKEN` sebelum mengizinkan perubahan profil atau uji indikator.
- Di PowerShell, atur token untuk sesi saat ini dengan `$env:SAFEWORK_ADMIN_TOKEN = "token-rahasia"`.
- Jangan expose dashboard ke jaringan tanpa autentikasi dan enkripsi.
- Video tidak disimpan. Hanya waktu, profil, hasil, dan APD yang kurang disimpan di SQLite.
- Kamera harus diberi pemberitahuan kepada pekerja dan persetujuan harus diperoleh sesuai kebutuhan lokal.

## Kontributor

Ikuti [CONTRIBUTING.md](CONTRIBUTING.md). Laporkan masalah keamanan melalui [SECURITY.md](SECURITY.md).
