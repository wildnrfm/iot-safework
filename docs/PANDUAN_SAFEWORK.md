# Panduan Lengkap SAFEWORK AI

Satu dokumen utama untuk seluruh alur SAFEWORK AI, disusun urut dari langkah awal sampai akhir: **perakitan ESP32 & uji IoT -> menyalakan aplikasi -> uji dashboard, alat peraga, & fail-safe -> pengemasan satu kabel -> diagnosa -> pelatihan ulang model**.

---

## Daftar Isi

1. [Gambaran Sistem & Status](#1-gambaran-sistem--status)
2. [Perakitan ESP32, Firmware & Uji Mandiri IoT (Tahap 0)](#2-perakitan-esp32-firmware--uji-mandiri-iot-tahap-0)
3. [Menyalakan Aplikasi (Tahap 1)](#3-menyalakan-aplikasi-tahap-1)
4. [Checklist Pengujian Sistem (Tahap 2 sampai 4)](#4-checklist-pengujian-sistem-tahap-2-sampai-4)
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
   |                                                   3. Aturan profil + bukti berbasis waktu
   +--> 3 LED + Buzzer                                 4. Status: hijau / kuning / merah / FAULT
                                                       5. Dashboard web, riwayat SQLite, & serial ESP32
```

**Pola indikator (lampu + buzzer):**

| Status | Lampu | Buzzer |
| --- | --- | --- |
| Hijau / Lengkap | LED hijau | 1× beep pendek (200 ms) |
| Kuning / Tidak dapat dipastikan | LED kuning | Diam |
| Merah / Belum lengkap | LED merah | Beep panjang 3 detik setelah hasil dikonfirmasi |
| FAULT / mode aman | LED kuning berkedip | Diam |

**Dua pengaman bawaan:**
- **Kamera terputus > 3 detik** -> status `FAULT` (`CAM ERR`), ESP32 menyalakan kedip kuning.
- **ESP32 tidak menerima heartbeat/perintah > 5 detik** -> ESP32 masuk mode aman sendiri (kedip kuning) agar lampu hijau lama tidak menyesatkan.

**Progress saat ini:**
- `[x]` **Tahap 0:** Perakitan ESP32 (`GPIO 25/26/27` LED + `GPIO 14` modul buzzer active-LOW), upload firmware `esp32_indicator/`, dan uji `scripts/test_iot.py` di `COM6` lulus.
- `[ ]` **Aktif sekarang:** Jalankan aplikasi ([Bagian 3](#3-menyalakan-aplikasi-tahap-1)), lalu kerjakan **Tahap 2 – 4** ([Bagian 4](#4-checklist-pengujian-sistem-tahap-2-sampai-4)).
- `[ ]` Kemas semua komponen menjadi satu paket berkabel tunggal ([Bagian 5](#5-pengemasan-paket-satu-kabel)).
- `[ ]` Latih ulang model hanya bila hasil **Tahap 3** menunjukkan ada kelas yang masih sering meleset ([Bagian 7](#7-pelatihan-ulang-model-opsional)).

---

## 2. Perakitan ESP32, Firmware & Uji Mandiri IoT (Tahap 0)

*(Bagian ini sudah `[x]` selesai di rangkaian saat ini; cukup diulang jika mengubah kabel atau firmware.)*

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

*(Keamanan pin: hindari `GPIO 0, 2, 5, 12, 15` (pin boot), `GPIO 1, 3` (USB serial), `GPIO 6–11` (flash), dan `GPIO 34–39` (input saja). Bila memakai buzzer aktif 2-kaki tanpa modul, gunakan transistor NPN BC547/S8050 + resistor 1 kΩ pada basis ke `5V (VIN)` dengan logika `HIGH = bunyi`.)*

### Firmware
- **Firmware utama aplikasi**: [esp32_indicator/src/main.cpp](../esp32_indicator/src/main.cpp) — buka folder `esp32_indicator/` di PlatformIO lalu **Upload** (tahan tombol `BOOT` bila macet di `Connecting...`).
- **Sketch uji rakitan polos** (Arduino IDE tanpa aplikasi Python): [firmware/hardware_test/hardware_test.ino](../firmware/hardware_test/hardware_test.ino).
- **Wajib**: tutup **Serial Monitor** di VS Code / PlatformIO / Arduino IDE sebelum menjalankan skrip Python agar port `COM6` tidak terkunci.

### Tahap 0 — Uji Mandiri IoT ESP32 `[x] Selesai`
1. Pastikan Serial Monitor dan aplikasi `safework` **tidak** sedang berjalan.
2. Jalankan di PowerShell:
   ```powershell
   .\.venv\Scripts\python.exe scripts\test_iot.py
   ```
   *(Opsi: `--port COM6` untuk menentukan port manual, atau `--interaktif` untuk mengetik perintah `PING`, `GREEN`, `YELLOW`, `RED`, `FAULT`, `TEST`, `OFF` satu per satu.)*
3. Hasil benar: `PING -> PONG`, `GREEN` (`GPIO 27` + beep 1x), `YELLOW` (`GPIO 26`, diam), `RED` (`GPIO 25` + buzzer panjang 3 detik), `OFF`, dan `TEST` (hijau -> kuning -> merah + 1x bip singkat) semua `[OK]`.

---

## 3. Menyalakan Aplikasi (Tahap 1)

Selalu jalankan dari root proyek (folder yang memuat `pyproject.toml`) menggunakan `.venv`. Pastikan Serial Monitor VS Code tetap tertutup.

**Cara tercepat (venv aktif):**

```powershell
safework            # kamera + web + IoT (ESP32 dicari otomatis)
safework noiot      # kamera + web saja
safework testiot    # cek koneksi ESP32 saja, tanpa kamera & model
```

### Cara A: Perintah Langsung (Untuk Kalibrasi & Testing)

```powershell
.\.venv\Scripts\python.exe -m safework --camera 0 --serial COM6 --width 1280 --height 720 --roi "0.25,0,0.75,1" --debug
```

- *(Opsional)* Untuk mengunci perubahan profil dan tombol `Uji` di web, set token admin dulu:
  `$env:SAFEWORK_ADMIN_TOKEN = "token-rahasia"`
- *(Opsional)* Hapus `--serial COM6` jika ingin menguji kamera/AI saja tanpa ESP32.
- Jika kamera yang terbuka keliru ke kamera bawaan laptop, ubah `--camera 0` ke `--camera 1`.
- `--width 1280 --height 720` memberi gambar paling tajam per piksel sekaligus FPS lebih tinggi pada kamera `HD video`; bila ingin mencoba `1080p` atau `2K` penuh ganti ke `--width 1920 --height 1080` atau `--width 2560 --height 1440` (gunakan backend bawaan `auto`/`msmf`, jangan `--camera-backend dshow` jika layar `720p` menjadi hitam).

### Cara B: Peluncur Otomatis (Untuk Paket Siap Pakai)

Peluncur [scripts/jalankan.py](../scripts/jalankan.py) otomatis memilih webcam beresolusi terbesar, mencari port COM ESP32, dan membuat token admin acak untuk sesi berjalan (dicetak di terminal sebagai `Token admin untuk sesi ini`). Peluncur ini berbeda dari perintah singkat `safework`: memakai model 14 kelas `runs/ppe-v2-ft1/weights/best.pt`, ROI bawaan `0.25,0,0.75,1`, tanpa mirror, dan mewajibkan ESP32 kecuali diberi `--tanpa-indikator`:

```powershell
.\.venv\Scripts\python.exe scripts\jalankan.py --width 1280 --height 720 --debug
```

- Untuk testing/demo lokal **langsung tanpa diminta token admin** saat ubah profil atau klik **Uji**, tambahkan `--tanpa-token`:
  ```powershell
  .\.venv\Scripts\python.exe scripts\jalankan.py --width 1280 --height 720 --tanpa-token --debug
  ```
- Opsi lain: `--dry-run`, `--camera N`, `--camera-backend auto|msmf|dshow`, `--serial COMx`, `--width`, `--height`, `--tanpa-indikator`, `--weights path\best.pt` *(hapus `--debug` saat dipakai demo/operasi normal)*.

### Buka Dashboard, Mode Simulasi & Mematikan
- **Buka dashboard**: akses **`http://127.0.0.1:8000`** di browser lalu tekan **`Ctrl + Shift + R`**.
- **Cadangan demo tanpa kamera/ESP32/Ultralytics**: `.\.venv\Scripts\python.exe -m safework --fake`
- **Uji gambar tanpa kamera** (model bawaan 14 kelas; opsi model 6 kelas + model orang ada di README):
  - satu berkas: `.\.venv\Scripts\python.exe scripts\uji_gambar.py "C:\path\foto.jpg" --debug --keluaran data_local\uji\hasil.jpg`
  - satu folder: `.\.venv\Scripts\python.exe scripts\uji_gambar.py "C:\path\folder-gambar" --keluaran data_local\uji\folder-hasil` (ringkasan per gambar; `--keluaran` = folder anotasi)
  - dashboard: `.\.venv\Scripts\python.exe -m safework --image "C:\path\foto.jpg"`
- **Mematikan aplikasi**: tekan `Ctrl + C` di PowerShell. Setelah `> 5` detik tanpa heartbeat, ESP32 menyalakan kedip kuning aman.

---

## 4. Checklist Pengujian Sistem (Tahap 2 sampai 4)

### Tahap 2 — Checklist Hardware & Dashboard

| No | Yang Diuji | Cara Menguji | Hasil yang Benar | Status |
| --- | --- | --- | --- | --- |
| 1 | Kamera tidak nge-zoom | Lihat tampilan video di browser | Bidang pandang luas, tidak terpotong dari tengah | `[ ]` |
| 2 | Status bar koneksi | Lihat bar di bawah video | Tertulis `LIVE`, `CAM OK`, `ESP32 COM6` (titik hijau menyala) | `[ ]` |
| 3 | Kecepatan proses (FPS) | Lihat angka `fps` di kanan bawah video | Target ideal **>= 5.0 fps** *(di `1920x1080` CPU terukur ~2,8–2,9 fps; turunkan ke `1280x720` bila ingin lebih cepat)* | `[ ]` |
| 4 | Urutan lampu fisik | Klik tombol **Uji** di kanan atas *(masukkan token jika diminta)* | LED **Hijau** (`GPIO 27`) -> **Kuning** (`GPIO 26`) -> **Merah** (`GPIO 25`) bergantian | `[ ]` |
| 5 | Buzzer fisik | Klik tombol **Uji** di kanan atas | Buzzer (`GPIO 14`) berbunyi 1x singkat (250 ms) saat LED merah menyala, lalu diam *(uji singkat; status merah normal berbunyi panjang 3 detik)* | `[ ]` |
| 6 | Suara di browser | Klik tombol **Suara** (berubah menjadi **Suara ON**), lalu klik **Uji** | Speaker laptop ikut berbunyi bip singkat *(Uji selalu berbunyi, meski Suara OFF)* | `[ ]` |
| 6b | Tombol **Suara OFF** mematikan buzzer fisik | Klik tombol **Suara** hingga berubah jadi **Suara**, lalu minta sistem memeriksa (atau pindahkan lampu ke merah/kuning/hijau) | Buzzer **tidak berbunyi** untuk hasil apa pun; LED tetap menyala. Klik **Uji** → buzzer tetap berbunyi | `[ ]` |
| 6c | Tombol cadangan **Merah/Kuning/Hijau** | Pastikan **Suara OFF**, klik **Hijau** lalu **Merah** lalu **Kuning** di kanan atas *(masukkan token jika diminta)* | LED & buzzer **tetap berbunyi** sesuai warna (hijau beep pendek, kuning beep singkat, merah beep panjang 3 dtk) meski Suara OFF. Status panel ikut berubah: **Hijau**→"Lengkap" (item wajib tercentang ✓, opsional tidak), **Merah**→"Belum lengkap", **Kuning**→"Tidak dapat dipastikan" — cadangan bila deteksi kamera sulit saat demo | `[ ]` |
| 7 | Ganti profil | Ubah dropdown **Profil** | Daftar APD di panel kanan langsung berubah | `[ ]` |
| 8 | Atur profil | Klik **Atur**, ubah/tambah profil, klik **Simpan & Aktifkan** | Profil tersimpan ke `data/profiles.json` dan langsung aktif | `[ ]` |
| 9 | Ringkasan & CSV | Selesaikan minimal 1 pemeriksaan, cek panel kanan bawah | Angka **Ringkasan** & **Riwayat** bertambah; **Unduh CSV** mengunduh file | `[ ]` |

### Tahap 3 — Checklist Uji Deteksi APD & Alat Peraga

> Checklist 3A/3B mengikuti profil bawaan aplikasi. Jika item wajib/opsional profil aktif di `data/profiles.json` sudah diubah lewat dashboard, sesuaikan skenario dengan aturan profil tersebut.

**Aturan posisi & cara membaca overlay `--debug`:**
- Berdiri **1,5 – 2 meter** di depan kamera dengan seluruh tubuh (kepala sampai kaki) terlihat. Jika memakai `--roi "0.25,0,0.75,1"` (Cara A atau peluncur otomatis), tubuh harus masuk kotak garis kuning **`area pemeriksaan`** yang tampil saat `--debug`; perintah singkat `safework` tanpa `--roi` memeriksa seluruh frame sehingga kotak kuning tersebut tidak muncul.
- Pencahayaan cukup dari depan (hindari membelakangi jendela/lampu terang), latar diusahakan polos.
- Tunggu **3–4 detik** di tiap pose sebelum mencatat hasil (`Hijau` = Lengkap, `Kuning` = Tidak dapat dipastikan, `Merah` = Belum lengkap).
- **Kotak TEBAL berwarna** = deteksi dipakai sebagai bukti. **Kotak TIPIS abu-abu** = terdeteksi model tetapi diabaikan (confidence di bawah ambang atau di luar zona tubuh).
- Ulangi tiap skenario **10 kali** (berdiri, keluar frame, masuk lagi; atau minimal **5 kali** untuk uji cepat awal) dan catat hasilnya, mis. `9H 1K 0M`.

#### 3A. Uji Dasar — Profil `Pekerja Proyek Desa`
*(Wajib: Helm, Rompi, Sepatu/boot, Sarung tangan | Opsional: Kacamata pelindung)*

| Skenario | Diharapkan | Hasil (H/K/M) | Catatan (`--debug`) | Status |
| --- | --- | --- | --- | --- |
| Pakai Helm + Rompi + Sepatu + Sarung tangan lengkap | **Hijau** + LED hijau + **1x beep pendek** | | | `[ ]` |
| Lepas **Helm** saja | **Merah + buzzer panjang 3 detik** (atau Kuning, **bukan Hijau**) | | | `[ ]` |
| Lepas **Rompi** saja | **Merah + buzzer panjang 3 detik** (atau Kuning, **bukan Hijau**) | | | `[ ]` |
| Lepas **Sarung tangan** saja | **Merah + buzzer panjang 3 detik** (atau Kuning, **bukan Hijau**) | | | `[ ]` |
| Lepas **Sepatu** (pakai sandal/nyeker) | **Merah + buzzer panjang 3 detik** (atau Kuning, **bukan Hijau**) | | | `[ ]` |
| Semua APD terpakai, badan miring 45° | Hijau atau Kuning | | | `[ ]` |
| Tidak ada orang di frame | `Menunggu pekerja`, semua LED mati (**bukan Hijau**) | | | `[ ]` |

#### 3B. Uji Dasar — Profil `Penyemprot Pestisida`
*(Wajib: Masker, Sarung tangan, Kacamata pelindung, Sepatu/boot. **Catatan:** deteksi `mask` model ini bukan respirator kimia.)*

| Skenario | Diharapkan | Hasil (H/K/M) | Catatan (`--debug`) | Status |
| --- | --- | --- | --- | --- |
| Pakai Masker + Sarung tangan + Kacamata + Sepatu lengkap | **Hijau** + LED hijau + **1x beep pendek** | | | `[ ]` |
| Lepas **Masker** saja | **Merah + buzzer panjang 3 detik** (atau Kuning, **bukan Hijau**) | | | `[ ]` |
| Lepas **Kacamata pelindung** saja | **Merah + buzzer panjang 3 detik** (atau Kuning, **bukan Hijau**) | | | `[ ]` |
| Lepas **Sarung tangan** saja | **Merah + buzzer panjang 3 detik** (atau Kuning, **bukan Hijau**) | | | `[ ]` |
| Lepas **Sepatu** saja | **Merah + buzzer panjang 3 detik** (atau Kuning, **bukan Hijau**) | | | `[ ]` |

#### 3C. Uji Jebakan (Anti Hijau Palsu — Paling Kritis)
Pastikan benda mirip APD **tidak membuat status menjadi Hijau** *(perhatian khusus pada `boots` karena kelas sepatu di dataset publik tercampur dengan sepatu umum)*:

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

**Kriteria lolos Tahap 3 (patokan per 10 percobaan):**
- **Hijau palsu** (Hijau padahal APD kurang atau palsu): **0 dari 10**.
- **Merah palsu** (Merah padahal APD lengkap): maksimal **1 dari 10**.
- **Lengkap -> Hijau**: minimal **9 dari 10**.

### Tahap 4 — Checklist Uji Fail-Safe

| No | Skenario | Cara Menguji | Hasil yang Benar | Status |
| --- | --- | --- | --- | --- |
| 1 | Kamera terputus | Saat aplikasi jalan, cabut kabel USB webcam > 3 detik | Dashboard muncul **`Kamera terputus`**, status `CAM ERR`, **LED kuning berkedip (`FAULT`)** | `[ ]` |
| 2 | Kamera pulih | Colok kembali kabel USB webcam | Status kembali normal (`CAM OK`, `Menunggu pekerja`) | `[ ]` |
| 3 | Aplikasi mati / kabel putus | Tekan `Ctrl + C` di PowerShell, tunggu > 5 detik | ESP32 otomatis menyalakan **LED kuning berkedip** | `[ ]` |

---

## 5. Pengemasan Paket Satu Kabel

Kerjakan setelah **Tahap 2 sampai 4** berjalan baik.

```text
Laptop <=== 1 Kabel USB === [ KOTAK PROYEK (~20 x 15 x 8 cm) ]
                              USB Hub 4 port (di dalam kotak)
                               +-- Webcam eksternal (di atas kotak, kabel masuk ke dalam)
                               +-- ESP32 (kabel USB data pendek) --> 3 LED panel depan + buzzer
```

**Perlengkapan kemasan** *(lewati komponen yang sudah dimiliki)*:
- USB hub 4 port (ramping; pilih yang powered bila kabel ekstensi panjang),
- Kotak proyek sekitar `20 x 15 x 8 cm` (cukup untuk hub, ESP32, dan gulungan kabel webcam),
- Kabel USB-A ke USB-C pendek (`20–30 cm`, kabel data) untuk ESP32 -> hub (+ kabel ekstensi USB ke laptop bila perlu),
- Opsional agar rapi & tahan guncangan: 3 dudukan LED panel 5 mm, papan terminal sekrup (*screw terminal*) / perfboard solder.

**Langkah pengemasan:**
1. Buat lubang di kotak: 3 lubang LED di panel depan, celah suara buzzer, lubang keluar kabel USB utama ke laptop, dan lubang masuk kabel webcam.
2. Tempel USB hub dan ESP32 di dalam kotak (double tape / velcro). Kencangkan jumper atau pindahkan ke perfboard/terminal sekrup agar kabel tidak lepas saat dipindah.
3. Colok ESP32 dan webcam ke hub (tandai port hub yang sama), gulung sisa kabel webcam, dan pasang *cable tie* penahan tarikan di dalam kotak pada kabel keluar ke laptop.
4. Letakkan kotak setinggi dada menghadap area berdiri pekerja (`1,5–2 m`), lampu mengarah ke pekerja.
5. **Uji satu kabel**: cabut semua kabel dari laptop, colok **satu kabel** dari kotak paket ke laptop, lalu jalankan `.\.venv\Scripts\python.exe scripts\jalankan.py --width 1280 --height 720` *(tambah `--debug` bila masih ingin melihat kotak)* dan pastikan kamera serta indikator langsung aktif.

---

## 6. Diagnosa Masalah & Penyetelan

| Gejala | Penyebab / Bagian Terkait | Solusi |
| --- | --- | --- |
| Port COM tidak muncul | Kabel hanya charger, driver CP210x belum siap, atau port USB longgar | Pakai kabel USB data yang terbukti baik dan coba port USB lain |
| `PermissionError` / `Access is denied` di `COM6` | Serial Monitor PlatformIO / Arduino IDE masih membuka port | Tutup Serial Monitor sebelum menjalankan `safework` atau `test_iot.py` |
| Upload firmware macet di `Connecting...` | Mode bootloader ESP32 belum aktif | Tahan tombol **BOOT** di board ESP32 saat upload dimulai |
| LED tidak menyala atau warna tertukar | Polaritas LED terbalik atau pin salah | Cek kaki panjang (anoda) ke resistor 220 Ω -> `GPIO 25` (M), `26` (K), `27` (H) |
| Buzzer bunyi terus saat diam | Logika active-LOW belum dipakai | Pastikan [esp32_indicator/src/main.cpp](../esp32_indicator/src/main.cpp) memakai `on ? LOW : HIGH` pada `setBuzzer` |
| Status `FAULT` atau LED kuning terus berkedip | Kamera terputus > 3 detik, atau heartbeat serial terhenti > 5 detik | Cek kabel kamera/hub di Device Manager; jika aplikasi mati, jalankan ulang `safework` |
| Kamera terlihat nge-zoom / terpotong | Resolusi memicu crop di driver | Gunakan `--width 1280 --height 720` atau `--width 1920 --height 1080` |
| Kamera kabur / buram | Lensa tertutup plastik pelindung, kotor, cincin fokus manual belum diputar, atau 2K mengalami *upscale* digital | Lepas plastik bening lensa, lap kaca, putar cincin fokus di sekitar lensa bila ada sambil lihat dashboard, tambah lampu depan, dan pakai `--width 1280 --height 720` |
| Kamera hitam atau salah pilih kamera | Konflik backend `dshow`, indeks tertukar, atau dipakai aplikasi lain | Gunakan backend bawaan `auto`/`msmf` (hindari `--camera-backend dshow`), ubah `--camera 0` ke `--camera 1`, tutup Zoom/Camera |
| FPS rendah (`< 5.0`) | Resolusi 2K/1080p berat di CPU | Turunkan ke `--width 1280 --height 720` atau `--fps 10`, dan tutup aplikasi lain |
| APD terpasang lengkap tapi terus **Kuning** | Confidence model `< 0.50` | Cek angka pada kotak `--debug`; jika stabil di `0.35–0.49`, jalankan dengan `--conf-pos 0.35` |
| APD lengkap tapi status sempat berganti-ganti | Deteksi model meleset sesaat karena gerakan/pencahayaan; konfirmasi ditahan sebentar (`--window-seconds`) dan pelanggaran butuh bukti berkelanjutan (`--violation-seconds`) | Pastikan seluruh tubuh masuk frame dan berdiri diam 3–4 detik; cek `--debug`; bila sering, perbaiki ambang/resolusi atau latih ulang model |
| APD dilepas tapi **Kuning** terus (tidak **Merah**) | Bagian tubuh untuk APD itu terpotong tepi frame (mis. kepala/kaki di luar gambar) atau model tidak mendukung kelasnya | Pastikan seluruh tubuh dari kepala sampai kaki masuk frame; cek `alasan=tidak terlihat` pada keluaran `uji_gambar.py` |
| Kotak tipis abu-abu padahal confidence tinggi | Deteksi jatuh di luar zona tubuh | Sesuaikan koordinat `ZONES` di [safework/labels.py](../safework/labels.py#L29-L36) |
| Benda palsu memicu **Hijau Palsu** | Bias/keterbatasan dataset latih | Naikkan `--conf-pos 0.6`, atau tambah foto alat peraga lokal & latih ulang ([Bagian 7](#7-pelatihan-ulang-model-opsional)) |
| Tidak bisa ganti/simpan profil atau klik **Uji** | Token admin belum dimasukkan | Isi token yang ditetapkan lewat `SAFEWORK_ADMIN_TOKEN` (atau token acak yang dicetak `scripts/jalankan.py`) saat browser meminta token |

---

## 7. Pelatihan Ulang Model (Opsional)

Model bawaan CLI (`python -m safework`) adalah `runs/ppe-v2-ft1/weights/best.pt` (**YOLO11n**, 14 kelas termasuk `mask` dan `no_mask`, hasil fine-tune dari baseline `ppe-v1` lewat [docs/notebooks/train_ppe_v2_colab.ipynb](notebooks/train_ppe_v2_colab.ipynb)).

Perintah singkat `safework` memakai model 6 kelas `runs/ppe6class-s-gpu/weights/best.pt` (**YOLO11s**, kelas `hat`, `vest`, `gloves`, `mask`, `goggles`, `boots`) ditambah model orang `runs/ppe-v2-ft1/weights/best.pt`. Notebook pelatihan model 6 kelas: [docs/notebooks/train_ppe6class_colab.ipynb](notebooks/train_ppe6class_colab.ipynb). Bobot ini disimpan lokal di `runs/` dan tidak masuk Git.

### Kapan Perlu Melatih Ulang?
Hanya jika setelah menyetel `--conf-pos` / `--conf-neg` / `ZONES`, hasil **Tahap 3** di kamera asli masih belum memenuhi patokan (misalnya sering hijau palsu pada sepatu kets/kacamata baca, atau kelas seperti `no_goggle` jarang terdeteksi di pencahayaan pos).

*Catatan baseline (`ppe-v1` pada 200 gambar validasi Construction-PPE):* recall kelas positif tinggi (`0,67–0,95`), sedangkan recall `no_*` berkisar `0,56–0,65` dan `no_goggle` hanya `0,27`. Karena itulah [safework/checkpoint.py](../safework/checkpoint.py) memakai bukti pelanggaran berkelanjutan berbasis waktu, bukan menuntut deteksi `no_*` berturut-turut.

### Prosedur Tambah Foto Lokal & Fine-Tune

1. **Siapkan environment AI (bila ingin benchmark/evaluasi lokal):**
   ```powershell
   .\.venv\Scripts\python.exe -m pip install -r requirements-ai.txt
   .\.venv\Scripts\python.exe scripts\benchmark_fps.py --weights runs\ppe-v2-ft1\weights\best.pt
   ```
   *(Pelatihan disarankan dijalankan di Google Colab atau Kaggle dengan GPU.)*

2. **Ambil foto alat peraga di lokasi asli:**
   ```powershell
   .\.venv\Scripts\python.exe scripts\capture_photos.py --scene lengkap --out data_local/raw --width 1920 --height 1080
   .\.venv\Scripts\python.exe scripts\capture_photos.py --scene tanpa-kacamata --out data_local/raw
   ```
   *(Tekan `SPASI` untuk simpan foto, `Q` untuk keluar.)* Minta persetujuan orang yang difoto dan hindari merekam wajah/identitas jika tidak diperlukan. Variasikan jarak (`1,5–2 m`), sudut, orang, dan pencahayaan. Pisahkan split validasi/uji berdasarkan orang atau sesi (bukan acak antar frame berurutan) supaya evaluasi tidak optimistis semu.

3. **Anotasi dataset:**
   Gunakan CVAT atau Label Studio mengikuti daftar 14 kelas dan urutan pada [docs/local-dataset.example.yaml](local-dataset.example.yaml) (`helmet`, `gloves`, `vest`, `boots`, `goggles`, `Person`, `no_helmet`, `no_goggle`, `no_gloves`, `no_boots`, `forklift`, `no_vest`, `mask`, `no_mask`). Urutan ID ini sama dengan model v2 dan `scripts/prelabel_gambar.py`.

   - **Pre-label otomatis (opsional):** `scripts\prelabel_gambar.py FOLDER_GAMBAR --out data_local\datasets\NAMA` membuat label YOLO awal dari model bawaan; wajib dikoreksi manual.
   - **Siapkan dataset dari sumber lokal/COCO:** `scripts\siapkan_dataset_v3.py --help` (sumber default Construction-PPE dan Cognisight ada di `data_local/eval`).

   > **Peringatan pencampuran dataset:** jangan langsung mencampur dataset tanpa label `no_*` ke dataset yang memiliki `no_*`, karena APD yang tidak dipakai pada gambar tanpa label akan dianggap latar belakang dan menekan deteksi `no_*`. Relabel terlebih dahulu atau lengkapi labelnya seperti pada notebook v2.

4. **Latih ulang dari bobot v2 (`ppe-v2-ft1`):**
   - **Lewat Colab/Kaggle (disarankan):** buka [docs/notebooks/train_ppe_v2_colab.ipynb](notebooks/train_ppe_v2_colab.ipynb), ubah `RUN_TAG` untuk eksperimen baru, tambahkan sumber data lokal, lalu unduh `best.pt`.
   - **Atau lewat CLI Ultralytics (fine-tune langsung ke 14 kelas lokal):**
     ```powershell
     Copy-Item docs\local-dataset.example.yaml docs\local-dataset.yaml
     yolo detect train data=docs/local-dataset.yaml model=runs/ppe-v2-ft1/weights/best.pt epochs=60 imgsz=640 project=runs name=ppe-v2-local
     ```

5. **Evaluasi & pasang ke aplikasi:**
   ```powershell
   yolo detect val model=runs/ppe-v2-local/weights/best.pt data=docs/local-dataset.yaml
   .\.venv\Scripts\python.exe -m safework --weights runs/ppe-v2-local/weights/best.pt --serial COM6 --width 1920 --height 1080 --debug
   ```
   Jika nama kelas dataset baru berbeda, tambahkan pemetaannya di `ALIASES` pada [safework/labels.py](../safework/labels.py#L40-L54). Kelas yang tidak dikenal otomatis diabaikan.

### Lisensi Data & Pustaka Model
- **Ultralytics YOLO**: AGPL-3.0 (tinjau kewajiban lisensi sebelum distribusi/penggunaan komersial).
- **Dataset Construction-PPE & PPEs**: CC BY 4.0 (wajib memberi atribusi sesuai tautan pada [README.md](../README.md)).
