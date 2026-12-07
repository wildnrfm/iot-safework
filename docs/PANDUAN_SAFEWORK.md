# Panduan Lengkap SAFEWORK AI

Satu dokumen utama untuk seluruh alur SAFEWORK AI: **perakitan ESP32 -> menyalakan aplikasi -> uji hardware & alat peraga -> pengemasan satu kabel -> diagnosa masalah -> pelatihan ulang model**.

---

## Daftar Isi

1. [Gambaran Sistem & Status](#1-gambaran-sistem--status)
2. [Perakitan ESP32 & Firmware](#2-perakitan-esp32--firmware)
3. [Menyalakan Aplikasi](#3-menyalakan-aplikasi)
4. [Checklist Pengujian Lengkap (Tahap 0 – 4)](#4-checklist-pengujian-lengkap-tahap-0--4)
5. [Pengemasan Paket Satu Kabel](#5-pengemasan-paket-satu-kabel)
6. [Diagnosa Masalah & Penyetelan](#6-diagnosa-masalah--penyetelan)
7. [Pelatihan Ulang Model (Opsional)](#7-pelatihan-ulang-model-opsional)

---

## 1. Gambaran Sistem & Status

```text
Pekerja (berdiri 1,5 - 2 m dari kamera)
   |
   v
[ KOTAK PAKET DI POS ]                                 [ LAPTOP: aplikasi SAFEWORK AI ]
 Webcam 1080p/2K ---+
                    +--- USB Hub ==== 1 Kabel USB ===> 1. Ambil frame kamera
 ESP32 -------------+     (dua arah)                   2. Deteksi APD (YOLO11n v2, 14 kelas)
   |                                                   3. Aturan profil + voting beberapa frame
   +--> 3 LED + Buzzer                                 4. Status: hijau / kuning / merah / FAULT
                                                       5. Dashboard web, riwayat SQLite, & serial ESP32
```

**Dua pengaman bawaan:**
- **Kamera putus > 3 detik** -> status `FAULT` (`CAM ERR`), ESP32 menyalakan kedip kuning.
- **ESP32 tidak menerima heartbeat/perintah > 5 detik** -> ESP32 masuk mode aman sendiri (kedip kuning) agar lampu hijau lama tidak menyesatkan.

**Progress saat ini:**
- `[x]` Perakitan ESP32 (3 LED + buzzer active-LOW) dan upload firmware `esp32_indicator/`.
- `[x]` Uji mandiri IoT (`scripts/test_iot.py` di `COM6`) & webcam eksternal `1920x1080` berjalan normal.
- `[ ]` **Aktif sekarang:** Uji Dashboard (**Tahap 2**), Uji Alat Peraga (**Tahap 3**), dan Uji Fail-Safe (**Tahap 4**).
- `[ ]` Kemas semua komponen ke dalam satu kotak paket dengan satu kabel USB ke laptop ([Bagian 5](#5-pengemasan-paket-satu-kabel)).
- `[ ]` Latih ulang model hanya bila hasil **Tahap 3** menunjukkan ada kelas yang masih sering meleset ([Bagian 7](#7-pelatihan-ulang-model-opsional)).

---

## 2. Perakitan ESP32 & Firmware

### Pinout Rakitan Aktual (ESP32 DevKit)

| Fungsi | Pin ESP32 | Sambungan |
| --- | --- | --- |
| LED merah | `GPIO 25` | `GPIO 25` -> resistor `220 Ω` -> anoda LED merah (kaki panjang) -> katoda ke `GND` |
| LED kuning | `GPIO 26` | `GPIO 26` -> resistor `220 Ω` -> anoda LED kuning (kaki panjang) -> katoda ke `GND` |
| LED hijau | `GPIO 27` | `GPIO 27` -> resistor `220 Ω` -> anoda LED hijau (kaki panjang) -> katoda ke `GND` |
| Buzzer (modul 3-kaki active-LOW) | `GPIO 14` | `S` -> `GPIO 14`, `+` -> `3V3`, `-` -> `GND` (`LOW` = bunyi, `HIGH` = diam) |

```text
GPIO 25 --[220 ohm]--(LED merah)--+
GPIO 26 --[220 ohm]--(LED kuning)-+--> GND
GPIO 27 --[220 ohm]--(LED hijau)--+

Modul Buzzer 3-kaki (active-LOW):
  S <-- GPIO 14  |  + <-- 3V3  |  - <-- GND
```

*(Catatan keamanan pin: hindari `GPIO 0, 2, 5, 12, 15` (pin boot), `GPIO 1, 3` (USB serial), `GPIO 6–11` (flash), dan `GPIO 34–39` (input saja). Bila memakai buzzer aktif 2-kaki tanpa modul, gunakan transistor NPN BC547/S8050 + resistor 1 kΩ pada basis ke `5V (VIN)` dengan logika `HIGH = bunyi`.)*

### Firmware
- **Firmware utama aplikasi**: [esp32_indicator/src/main.cpp](../esp32_indicator/src/main.cpp) (buka folder `esp32_indicator/` via PlatformIO lalu **Upload**).
- **Sketch uji rakitan polos** (tanpa aplikasi Python): [firmware/hardware_test/hardware_test.ino](../firmware/hardware_test/hardware_test.ino).
- **Wajib**: tutup **Serial Monitor** di VS Code / PlatformIO / Arduino IDE sebelum menjalankan Python agar port `COM6` tidak terkunci.

---

## 3. Menyalakan Aplikasi

Selalu jalankan dari environment `.venv` pada folder root proyek (`c:\Users\wildnrfm\Downloads\safework\safework-ai`).

### Cara A: Perintah Langsung (Saat Pengujian / Kalibrasi)

```powershell
.\.venv\Scripts\python.exe -m safework --camera 0 --camera-backend dshow --serial COM6 --width 1920 --height 1080 --roi "0.25,0,0.75,1" --debug
```

- *(Opsional)* Kunci perubahan profil/uji tombol dengan token admin sebelum menjalankan perintah:
  `$env:SAFEWORK_ADMIN_TOKEN = "token-rahasia"`
- *(Opsional)* Hapus `--serial COM6` bila sedang menguji kamera/AI saja tanpa ESP32.
- Jika kamera yang terbuka keliru ke kamera bawaan laptop, ganti `--camera 0` ke `--camera 1`. Untuk FPS lebih ringan, turunkan resolusi ke `--width 1280 --height 720` (atau coba `--width 2560 --height 1440` bila ingin menguji kamera 2K penuh).

### Cara B: Peluncur Otomatis (Disarankan Saat Paket Siap)

Peluncur [scripts/jalankan.py](../scripts/jalankan.py) otomatis mendeteksi webcam beresolusi terbesar, mendeteksi port COM ESP32, dan membuat token admin acak untuk sesi berjalan:

```powershell
.\.venv\Scripts\python.exe scripts\jalankan.py --width 1920 --height 1080 --debug
```

Opsi berguna: `--dry-run`, `--camera N`, `--serial COMx`, `--width`, `--height`, `--tanpa-indikator`, `--weights path\best.pt`.

### Mode Simulasi & Mematikan Aplikasi
- **Demo tanpa kamera/ESP32/Ultralytics**: `.\.venv\Scripts\python.exe -m safework --fake`
- **Mematikan**: tekan `Ctrl + C` di PowerShell. Setelah `> 5` detik tanpa heartbeat, ESP32 masuk kedip kuning aman.

---

## 4. Checklist Pengujian Lengkap (Tahap 0 – 4)

### Tahap 0 — Uji Mandiri IoT ESP32 (Tanpa Kamera / AI) `[x] Selesai`
1. Pastikan Serial Monitor dan aplikasi `safework` tidak sedang berjalan.
2. Jalankan:
   ```powershell
   .\.venv\Scripts\python.exe scripts\test_iot.py
   ```
   *(Opsi: `--port COM6` untuk paksa port, atau `--interaktif` untuk mengetik `PING`, `GREEN`, `YELLOW`, `RED`, `FAULT`, `TEST`, `OFF` satu per satu.)*
3. Hasil benar: `PING -> PONG`, `GREEN` (GPIO 27), `YELLOW` (GPIO 26), `RED` (GPIO 25 + buzzer 3x), `OFF`, `TEST` (hijau -> kuning -> merah + 1x bip) semua `[OK]`.

### Tahap 1 — Membuka Dashboard
Jalankan aplikasi ([Bagian 3](#3-menyalakan-aplikasi)), lalu buka **`http://127.0.0.1:8000`** di browser dan tekan **`Ctrl + Shift + R`**.

### Tahap 2 — Checklist Hardware & Dashboard

| No | Yang Diuji | Cara Menguji | Hasil yang Benar | Status |
| --- | --- | --- | --- | --- |
| 1 | Kamera tidak nge-zoom | Lihat tampilan video di browser | Bidang pandang luas, tidak terpotong dari tengah | `[ ]` |
| 2 | Status bar koneksi | Lihat bar di bawah video | Tertulis `LIVE`, `CAM OK`, `ESP32 COM6` (titik hijau menyala) | `[ ]` |
| 3 | Kecepatan proses (FPS) | Lihat angka `fps` di kanan bawah video | Minimal **5.0 fps** (turunkan resolusi jika terlalu rendah) | `[ ]` |
| 4 | Urutan lampu fisik | Klik tombol **Uji** di kanan atas | LED **Hijau** -> **Kuning** -> **Merah** menyala bergantian | `[ ]` |
| 5 | Buzzer fisik | Klik tombol **Uji** di kanan atas | Buzzer berbunyi 1x saat LED merah menyala, lalu diam | `[ ]` |
| 6 | Suara di browser | Aktifkan **Suara ON**, lalu klik **Uji** | Speaker laptop ikut berbunyi bip | `[ ]` |
| 7 | Ganti profil | Ubah dropdown **Profil** | Daftar syarat APD di panel kanan langsung berubah | `[ ]` |
| 8 | Atur profil | Klik **Atur**, ubah/buat profil, klik **Simpan & Aktifkan** | Profil tersimpan ke `data/profiles.json` dan langsung aktif | `[ ]` |
| 9 | Ringkasan & CSV | Selesaikan 1 pemeriksaan, cek panel kanan bawah | Angka **Ringkasan** & **Riwayat** bertambah; **Unduh CSV** berhasil | `[ ]` |

### Tahap 3 — Checklist Uji Deteksi APD & Alat Peraga

**Aturan posisi & cara membaca `--debug`:**
- Berdiri **1,5 – 2 meter** di depan kamera, seluruh badan dari kepala sampai kaki berada di dalam kotak **`area pemeriksaan`**.
- Pencahayaan cukup dari depan (jangan membelakangi jendela/lampu terang), latar diusahakan polos.
- Tunggu **3–4 detik** di tiap pose sebelum mencatat hasil (`Hijau` = lengkap, `Kuning` = tidak pasti, `Merah` = belum lengkap).
- **Kotak TEBAL berwarna** = deteksi dipakai sebagai bukti. **Kotak TIPIS abu-abu** = terdeteksi model tetapi diabaikan (confidence di bawah ambang atau di luar zona tubuh).
- Ulangi tiap baris **5–10 kali** (berdiri, keluar frame, masuk lagi) dan catat hasilnya, mis. `9H 1K 0M`.

#### 3A. Uji Dasar — Profil `Pekerja Proyek Desa`
*(Wajib: Helm, Rompi, Sepatu/boot, Sarung tangan | Opsional: Kacamata pelindung)*

| Skenario | Diharapkan | Hasil (H/K/M) | Catatan (`--debug`) | Status |
| --- | --- | --- | --- | --- |
| Pakai Helm + Rompi + Sepatu + Sarung tangan lengkap | **Hijau** + LED hijau | | | `[ ]` |
| Lepas **Helm** saja | **Merah + buzzer 3x** (atau Kuning, **bukan Hijau**) | | | `[ ]` |
| Lepas **Rompi** saja | **Merah + buzzer 3x** (atau Kuning, **bukan Hijau**) | | | `[ ]` |
| Lepas **Sarung tangan** saja | **Merah + buzzer 3x** (atau Kuning, **bukan Hijau**) | | | `[ ]` |
| Lepas **Sepatu** (pakai sandal/nyeker) | **Merah + buzzer 3x** (atau Kuning, **bukan Hijau**) | | | `[ ]` |
| Semua APD terpakai, badan miring 45° | Hijau atau Kuning | | | `[ ]` |
| Tidak ada orang di frame | Menunggu pekerja, LED mati (**bukan Hijau**) | | | `[ ]` |

#### 3B. Uji Dasar — Profil `Penyemprot Pestisida`
*(Wajib: Masker, Sarung tangan, Kacamata pelindung, Sepatu/boot. **Catatan:** deteksi `mask` model ini bukan respirator kimia.)*

| Skenario | Diharapkan | Hasil (H/K/M) | Catatan (`--debug`) | Status |
| --- | --- | --- | --- | --- |
| Pakai Masker + Sarung tangan + Kacamata + Sepatu lengkap | **Hijau** + LED hijau | | | `[ ]` |
| Lepas **Masker** saja | **Merah + buzzer 3x** (atau Kuning, **bukan Hijau**) | | | `[ ]` |
| Lepas **Kacamata pelindung** saja | **Merah + buzzer 3x** (atau Kuning, **bukan Hijau**) | | | `[ ]` |
| Lepas **Sarung tangan** saja | **Merah + buzzer 3x** (atau Kuning, **bukan Hijau**) | | | `[ ]` |
| Lepas **Sepatu** saja | **Merah + buzzer 3x** (atau Kuning, **bukan Hijau**) | | | `[ ]` |

#### 3C. Uji Jebakan (Anti Hijau Palsu — Paling Kritis)
Pastikan benda mirip APD **tidak membuat status menjadi Hijau** *(perhatian khusus pada `boots` dan `goggles`/`mask`)*:

| Benda Pengganti | Menguji Item | Diharapkan | Hasil (H/K/M) | Status |
| --- | --- | --- | --- | --- |
| Topi biasa / kupluk | `helmet` | Tidak boleh Hijau | | `[ ]` |
| Kaus oranye/terang tanpa pita reflektif | `vest` | Tidak boleh Hijau | | `[ ]` |
| Kacamata baca biasa | `goggles` | Tidak boleh Hijau | | `[ ]` |
| Sandal atau sepatu kets biasa | `boots` | Tidak boleh Hijau | | `[ ]` |
| Tangan atau syal menutup mulut | `mask` | Tidak boleh Hijau | | `[ ]` |
| Masker ditaruh di dagu | `mask` | Tidak boleh Hijau | | `[ ]` |
| Tangan kosong | `gloves` | Tidak boleh Hijau | | `[ ]` |

#### 3D. Uji Positif Jenis Masker

| Jenis Masker | Diharapkan | Hasil (H/K/M) | Catatan | Status |
| --- | --- | --- | --- | --- |
| Masker bedah | **Hijau** | | | `[ ]` |
| Masker kain | **Hijau** | | | `[ ]` |
| Respirator | **Hijau** | | | `[ ]` |

**Kriteria lolos Tahap 3:**
- **Hijau palsu** (lengkap padahal APD kurang atau palsu): **0 dari 10**.
- **Merah palsu** (merah padahal APD lengkap): maksimal **1 dari 10**.
- **Lengkap -> Hijau**: minimal **9 dari 10**.

### Tahap 4 — Checklist Uji Fail-Safe

| No | Skenario | Cara Menguji | Hasil yang Benar | Status |
| --- | --- | --- | --- | --- |
| 1 | Kamera terputus | Saat aplikasi jalan, cabut kabel USB webcam > 3 detik | Dashboard muncul **`Kamera terputus`**, status `CAM ERR`, **LED kuning berkedip (`FAULT`)** | `[ ]` |
| 2 | Kamera pulih | Colok kembali kabel USB webcam | Status kembali normal (`CAM OK`, `Menunggu pekerja`) | `[ ]` |
| 3 | Aplikasi mati / kabel putus | Tekan `Ctrl + C` di PowerShell, tunggu > 5 detik | ESP32 otomatis menyalakan **LED kuning berkedip** | `[ ]` |

---

## 5. Pengemasan Paket Satu Kabel

Kerjakan setelah **Tahap 2 – 4** berjalan baik.

```text
Laptop <=== 1 Kabel USB === [ KOTAK PROYEK (~20 x 15 x 8 cm) ]
                              USB Hub 4 port (di dalam kotak)
                               +-- Webcam eksternal (di atas kotak, kabel masuk ke dalam)
                               +-- ESP32 (kabel USB data pendek) --> 3 LED panel depan + buzzer
```

**Perlengkapan kemasan yang dibutuhkan** *(lewatkan yang sudah dimiliki)*:
- USB hub 4 port (pilih yang ramping; lebih baik powered bila kabel panjang),
- Kotak proyek sekitar `20 x 15 x 8 cm` (cukup untuk hub, ESP32, dan gulungan kabel webcam),
- Kabel USB-A ke USB-C pendek (`20–30 cm`, kabel data) untuk ESP32 -> hub (+ kabel ekstensi USB ke laptop bila perlu),
- Opsional agar rapi & tahan guncangan: 3 dudukan LED panel 5 mm, papan terminal sekrup (*screw terminal*) / perfboard solder.

**Langkah pengemasan:**
1. Buat lubang di kotak: 3 lubang LED di panel depan, celah suara buzzer, lubang keluar kabel USB utama ke laptop, dan lubang masuk kabel webcam.
2. Tempel USB hub dan ESP32 di dalam kotak (double tape / velcro). Kencangkan jumper atau pindahkan ke perfboard/terminal sekrup supaya kabel tidak lepas saat dipindah.
3. Colok ESP32 dan webcam ke hub (tandai port hub yang sama), gulung sisa kabel webcam, dan pasang *cable tie* penahan tarikan di dalam kotak pada kabel keluar ke laptop.
4. Letakkan kotak setinggi dada menghadap area berdiri pekerja (`1,5–2 m`), lampu mengarah ke pekerja.
5. **Uji satu kabel**: cabut semua perangkat, colok **satu kabel** dari kotak paket ke laptop, lalu jalankan `.\.venv\Scripts\python.exe scripts\jalankan.py --width 1920 --height 1080 --debug` dan pastikan kamera + indikator langsung bekerja.

---

## 6. Diagnosa Masalah & Penyetelan

| Gejala | Penyebab / Bagian Terkait | Solusi |
| --- | --- | --- |
| Port COM tidak muncul | Kabel hanya charger, driver CP210x belum siap, atau port USB goyang | Pakai kabel USB data yang terbukti baik dan coba port USB lain |
| `PermissionError` / `Access is denied` di `COM6` | Serial Monitor PlatformIO / Arduino IDE masih membuka port | Tutup Serial Monitor sebelum menjalankan `safework` atau `test_iot.py` |
| Upload firmware macet di `Connecting...` | Mode bootloader ESP32 belum aktif | Tahan tombol **BOOT** di board ESP32 saat upload dimulai |
| LED tidak menyala atau warna tertukar | Polaritas LED terbalik atau pin salah | Cek kaki panjang (anoda) ke resistor 220 Ω -> `GPIO 25` (M), `26` (K), `27` (H) |
| Buzzer bunyi terus saat diam | Logika active-LOW belum dipakai | Pastikan `esp32_indicator/src/main.cpp` memakai `on ? LOW : HIGH` pada `setBuzzer` dan sudah di-upload |
| Kamera terlihat nge-zoom / terpotong | Driver memaksa resolusi 720p | Tambahkan `--width 1920 --height 1080` (atau `--width 2560 --height 1440`) |
| Kamera hitam atau salah pilih kamera | Indeks kamera tertukar ke kamera laptop atau dipakai aplikasi lain | Ganti `--camera 0` ke `--camera 1`, pakai `--camera-backend dshow`, tutup Zoom/Camera |
| FPS rendah (`< 5.0`) | Resolusi 2K/1080p berat di CPU | Turunkan ke `--width 1280 --height 720` atau `--fps 10`, dan tutup aplikasi berat |
| APD terpasang lengkap tapi terus **Kuning** | Confidence model `< 0.50` | Cek angka pada kotak `--debug`; jika stabil di `0.35–0.49`, jalankan dengan `--conf-pos 0.35` |
| APD dilepas tapi **Kuning** terus (tidak **Merah**) | Recall `no_*` rendah atau ambang terlalu tinggi | Cek kotak tipis `no_*` abu-abu di `--debug`; jika muncul di `0.25–0.34`, tambah `--conf-neg 0.25` |
| Kotak tipis abu-abu padahal confidence tinggi | Deteksi jatuh di luar zona tubuh | Sesuaikan koordinat `ZONES` di [safework/labels.py](../safework/labels.py#L29-L36) |
| Benda palsu memicu **Hijau Palsu** | Bias/keterbatasan dataset latih | Naikkan `--conf-pos 0.6`, atau tambah foto alat peraga lokal & latih ulang ([Bagian 7](#7-pelatihan-ulang-model-opsional)) |
| Tidak bisa simpan/hapus profil di web | Token admin belum dimasukkan | Isi `SAFEWORK_ADMIN_TOKEN` yang tercetak saat startup saat browser meminta token |

---

## 7. Pelatihan Ulang Model (Opsional)

Model bawaan saat ini adalah `runs/ppe-v2-ft1/weights/best.pt` (**YOLO11n**, 14 kelas termasuk `mask` dan `no_mask`, hasil fine-tune dari baseline `ppe-v1` lewat [docs/notebooks/train_ppe_v2_colab.ipynb](notebooks/train_ppe_v2_colab.ipynb)).

### Kapan Perlu Melatih Ulang?
Hanya jika setelah menyetel `--conf-pos` / `--conf-neg` / `ZONES`, hasil **Tahap 3** di kamera asli masih gagal (misalnya sering hijau palsu pada sepatu kets/kacamata baca, atau salah satu kelas seperti `no_goggle` tidak pernah terdeteksi di pencahayaan lokasi).

*Catatan baseline (`ppe-v1` pada 200 gambar validasi Construction-PPE):* recall kelas positif tinggi (`0,67–0,95`), sedangkan recall `no_*` berkisar `0,56–0,65` dan `no_goggle` hanya `0,27`. Karena itulah [safework/checkpoint.py](../safework/checkpoint.py) memakai sistem voting untuk pelanggaran, bukan menuntut deteksi `no_*` berturut-turut.

### Prosedur Tambah Foto Lokal & Fine-Tune

1. **Siapkan environment AI (jika ingin tes/ukur lokal):**
   ```powershell
   .\.venv\Scripts\python.exe -m pip install -r requirements-ai.txt
   .\.venv\Scripts\python.exe scripts\benchmark_fps.py --weights runs\ppe-v2-ft1\weights\best.pt
   ```
   *(Pelatihan disarankan dijalankan di Google Colab / Kaggle GPU agar cepat.)*

2. **Ambil foto alat peraga di lokasi asli:**
   ```powershell
   .\.venv\Scripts\python.exe scripts\capture_photos.py --scene lengkap --out data_local/raw --width 1920 --height 1080
   .\.venv\Scripts\python.exe scripts\capture_photos.py --scene tanpa-kacamata --out data_local/raw
   ```
   Variasikan jarak (`1,5–2 m`), sudut, orang, dan pencahayaan. Pisahkan split validasi/uji berdasarkan orang atau sesi (jangan acak antar frame berurutan) supaya evaluasi tidak terlalu optimistis.

3. **Anotasi dataset:**
   Gunakan CVAT atau Label Studio mengikuti daftar kelas pada [docs/local-dataset.example.yaml](local-dataset.example.yaml) (`person`, `helmet`, `vest`, `gloves`, `boots`, `goggles`, `mask`, `no_helmet`, `no_vest`, `no_gloves`, `no_boots`, `no_goggle`, `no_mask`).

   > **Peringatan pencampuran dataset:** jangan langsung mencampur dataset tanpa label `no_*` ke dataset yang memiliki `no_*`, karena APD yang tidak dipakai di gambar tanpa label akan terbaca sebagai latar belakang dan menekan deteksi `no_*`. Relabel terlebih dulu atau pisahkan per kelas.

4. **Latih ulang dari bobot v2 (`ppe-v2-ft1`):**
   - **Lewat Colab (disarankan):** buka [docs/notebooks/train_ppe_v2_colab.ipynb](notebooks/train_ppe_v2_colab.ipynb), naikkan `RUN_TAG` untuk eksperimen baru, lalu unduh `best.pt`.
   - **Atau lewat CLI Ultralytics lokal/GPU:**
     ```powershell
     Copy-Item docs\local-dataset.example.yaml docs\local-dataset.yaml
     yolo detect train data=docs/local-dataset.yaml model=runs/ppe-v2-ft1/weights/best.pt epochs=60 imgsz=640 project=runs name=ppe-v2-local
     ```

5. **Evaluasi & pasang ke aplikasi:**
   ```powershell
   yolo detect val model=runs/ppe-v2-local/weights/best.pt data=docs/local-dataset.yaml
   .\.venv\Scripts\python.exe -m safework --weights runs/ppe-v2-local/weights/best.pt --serial COM6 --width 1920 --height 1080 --debug
   ```
   Bila ada nama kelas berbeda pada dataset baru, tambahkan pemetaannya di `ALIASES` pada [safework/labels.py](../safework/labels.py#L40-L54). Kelas yang tidak dikenal otomatis diabaikan.

### Lisensi Data & Pustaka Model
- **Ultralytics YOLO**: AGPL-3.0 (tinjau kewajiban lisensi sebelum penggunaan komersial).
- **Dataset Construction-PPE & PPEs**: CC BY 4.0 (wajib memberi atribusi sesuai tautan di [README.md](../README.md)).
