# Panduan Testing SAFEWORK AI (Checklist Fiks / Belum Fiks)

Dokumen ini khusus untuk menguji seluruh sistem **SAFEWORK AI** yang sudah dirakit (ESP32 + 3 LED + buzzer + kamera + dashboard + model AI), supaya kamu tahu persis bagian mana yang **sudah fiks** dan bagian mana yang **masih kurang**.

---

## Ringkasan Cepat: Urutan Tes

0. **Tahap 0 — Uji Mandiri IoT ESP32** (tes lampu & buzzer tanpa kamera/AI)
1. **Tahap 1 — Menyalakan Sistem** (pastikan aplikasi jalan & dashboard terbuka)
2. **Tahap 2 — Uji Hardware & Dashboard** (LED, buzzer, kamera, tombol UI)
3. **Tahap 3 — Uji Deteksi APD & Alat Peraga** (akurasi AI di dunia nyata)
4. **Tahap 4 — Uji Fail-Safe** (kamera putus & aplikasi dimatikan)
5. **Tahap 5 — Rekap & Solusi** (kalau ada yang gagal, cek bagian mana yang perlu disetel)

---

## Tahap 0 — Cara Tes IoT ESP32 Sendiri (Tanpa Kamera / AI)

Kalau kamu mau mengetes rangkaian ESP32 + 3 LED + buzzer secara mandiri:

### Cara A: Pakai Skrip Otomatis (Paling Praktis)
1. Pastikan **Serial Monitor VS Code/PlatformIO tertutup** dan aplikasi utama `safework` tidak sedang berjalan (agar port `COM` tidak bentrok).
2. Jalankan di PowerShell:

```powershell
.\.venv\Scripts\python.exe scripts\test_iot.py
```

Skrip akan mendeteksi port ESP32 otomatis (mis. `COM6`), lalu mengirim urutan `PING` -> `GREEN` -> `YELLOW` -> `RED` (buzzer 3x) -> `OFF` -> `TEST`.
- Kalau ingin menentukan port manual: tambah `--port COM6`.
- Kalau ingin ketik perintah satu per satu sendiri: tambah `--interaktif`.

### Cara B: Pakai Serial Monitor PlatformIO
1. Di VS Code (folder `esp32_indicator`), buka **Serial Monitor** (115200 baud).
2. Ketik perintah berikut satu per satu lalu **Enter**:
   - `PING` -> balas `PONG`
   - `GREEN` -> LED Hijau (`GPIO 27`) menyala
   - `YELLOW` -> LED Kuning (`GPIO 26`) menyala
   - `RED` -> LED Merah (`GPIO 25`) menyala + buzzer (`GPIO 14`) bunyi 3x
   - `TEST` -> nyala urut Hijau -> Kuning -> Merah + 1x bip
   - `OFF` -> semua mati
3. *(Normal bila setelah 5 detik diam LED kuning berkedip — itu mode aman timeout.)*
4. **Wajib tutup Serial Monitor** sebelum lanjut ke Tahap 1!

---

## Tahap 1 — Menyalakan Sistem

1. **Tutup Serial Monitor** di VS Code / PlatformIO (kalau masih terbuka) agar port `COM6` tidak terkunci.
2. Pastikan kabel USB ESP32 dan webcam sudah tercolok ke laptop.
3. Buka PowerShell di folder proyek `c:\Users\wildnrfm\Downloads\safework\safework-ai`, lalu jalankan:

```powershell
.\.venv\Scripts\python.exe -m safework --camera 0 --camera-backend dshow --serial COM6 --width 1920 --height 1080 --roi "0.25,0,0.75,1" --debug
```

*(Catatan: kemarin dengan `--width 1920 --height 1080` FPS terbaca ~2.8–2.9 fps; kalau kamera 2K kamu ingin dicoba resolusi penuh ganti ke `--width 2560 --height 1440`, atau kalau ingin FPS lebih tinggi turunkan ke `--width 1280 --height 720`. Jika kamera yang terbuka keliru ke kamera bawaan laptop, ganti `--camera 0` menjadi `--camera 1`. Jika ingin memakai peluncur otomatis + token admin acak, jalankan `.\.venv\Scripts\python.exe scripts\jalankan.py --width 1920 --height 1080 --debug`.)*

4. Buka browser ke **`http://127.0.0.1:8000`** lalu tekan **`Ctrl + Shift + R`**.

---

## Tahap 2 — Checklist Uji Hardware & Dashboard

Centang tiap baris di bawah setelah dicoba:

| No | Yang Diuji | Cara Menguji | Hasil yang Benar | Status |
| --- | --- | --- | --- | --- |
| 1 | Kamera tidak nge-zoom | Lihat tampilan video di browser | Tampilan luas, tidak terpotong dari tengah | `[ ]` |
| 2 | Status bar koneksi | Lihat bar di bawah video | Tertulis `LIVE`, `CAM OK`, `ESP32 COM6` (titik hijau menyala) | `[ ]` |
| 3 | Kecepatan proses (FPS) | Lihat angka `fps` di kanan bawah video | Minimal **5.0 fps** (lebih tinggi lebih baik) | `[ ]` |
| 4 | Urutan lampu fisik | Klik tombol **Uji** di kanan atas | LED **Hijau** (GPIO 27) -> **Kuning** (GPIO 26) -> **Merah** (GPIO 25) menyala bergantian | `[ ]` |
| 5 | Buzzer fisik | Klik tombol **Uji** di kanan atas | Buzzer (GPIO 14) berbunyi 1x saat LED merah menyala, lalu diam kembali | `[ ]` |
| 6 | Suara di browser | Klik tombol **Suara** (jadi `Suara ON`), lalu klik **Uji** | Speaker laptop ikut berbunyi bip | `[ ]` |
| 7 | Ganti profil | Ubah dropdown **Profil** | Daftar APD di panel kanan langsung berubah sesuai profil | `[ ]` |
| 8 | Atur profil | Klik **Atur**, ubah aturan atau buat profil baru, klik **Simpan & Aktifkan** | Profil tersimpan dan langsung aktif | `[ ]` |
| 9 | Ringkasan & CSV | Setelah ada 1 pemeriksaan selesai, cek panel kanan bawah | Angka **Ringkasan** & baris **Riwayat** bertambah; klik **Unduh CSV** berhasil unduh file | `[ ]` |

> **Kalau semua di Tahap 2 `[x]`**, artinya **hardware, firmware ESP32, koneksi serial, kamera, dan web sudah FIKS**.
> Kalau ada yang gagal, lompat ke bagian **Tahap 5 — Rekap Diagnosa** di bawah.

---

## Tahap 3 — Checklist Uji Deteksi APD & Alat Peraga

**Aturan posisi saat uji:**
- Berdiri **1,5 – 2 meter** di depan kamera.
- Seluruh tubuh dari kepala sampai kaki terlihat di dalam kotak **`area pemeriksaan`** (garis kuning/biru di video `--debug`).
- Pencahayaan cukup dari arah depan (tidak membelakangi jendela/lampu terang).
- Tunggu **3–4 detik** di tiap pose sebelum mencatat hasil.

> **Cara baca kotak `--debug` di video:**
> - **Kotak TEBAL berwarna** = deteksi dipakai sebagai bukti.
> - **Kotak TIPIS abu-abu** = terdeteksi model, tetapi diabaikan (confidence terlalu rendah atau di luar zona tubuh).

### 3A. Uji Dasar — Profil `Pekerja Proyek Desa`
*(Wajib: Helm, Rompi, Sepatu/boot, Sarung tangan | Opsional: Kacamata)*

| Skenario | Diharapkan | Coba 5x (Tulis: Hijau/Kuning/Merah) | Status |
| --- | --- | --- | --- |
| Pakai Helm + Rompi + Sepatu + Sarung tangan lengkap | **Hijau** + LED hijau | | `[ ]` |
| Lepas **Helm** saja | **Merah + buzzer 3x bip** (atau Kuning, **tidak boleh Hijau**) | | `[ ]` |
| Lepas **Rompi** saja | **Merah + buzzer 3x bip** (atau Kuning, **tidak boleh Hijau**) | | `[ ]` |
| Lepas **Sarung tangan** saja | **Merah + buzzer 3x bip** (atau Kuning, **tidak boleh Hijau**) | | `[ ]` |
| Lepas **Sepatu** (pakai sandal/nyeker) | **Merah + buzzer 3x bip** (atau Kuning, **tidak boleh Hijau**) | | `[ ]` |
| Tidak ada orang di frame | Menunggu pekerja, semua LED mati (**tidak boleh Hijau**) | | `[ ]` |

### 3B. Uji Dasar — Profil `Penyemprot Pestisida`
*(Wajib: Masker, Sarung tangan, Kacamata pelindung, Sepatu/boot)*

| Skenario | Diharapkan | Coba 5x (Tulis: Hijau/Kuning/Merah) | Status |
| --- | --- | --- | --- |
| Pakai Masker + Sarung tangan + Kacamata + Sepatu lengkap | **Hijau** + LED hijau | | `[ ]` |
| Lepas **Masker** saja | **Merah + buzzer 3x bip** (atau Kuning, **tidak boleh Hijau**) | | `[ ]` |
| Lepas **Kacamata pelindung** saja | **Merah + buzzer 3x bip** (atau Kuning, **tidak boleh Hijau**) | | `[ ]` |
| Lepas **Sarung tangan** saja | **Merah + buzzer 3x bip** (atau Kuning, **tidak boleh Hijau**) | | `[ ]` |
| Lepas **Sepatu** saja | **Merah + buzzer 3x bip** (atau Kuning, **tidak boleh Hijau**) | | `[ ]` |

### 3C. Uji Jebakan (Anti Hijau Palsu — Paling Kritis)
Pastikan benda mirip APD **tidak membuat status jadi Hijau**:

| Benda Pengganti | Menguji Item | Diharapkan | Hasil | Status |
| --- | --- | --- | --- | --- |
| Topi biasa / kupluk | Helm | Tidak boleh Hijau | | `[ ]` |
| Kaus oranye/terang tanpa reflektor | Rompi | Tidak boleh Hijau | | `[ ]` |
| Kacamata baca biasa | Kacamata pelindung | Tidak boleh Hijau | | `[ ]` |
| Sandal atau sepatu kets biasa | Sepatu/boot | Tidak boleh Hijau | | `[ ]` |
| Masker ditaruh di dagu | Masker | Tidak boleh Hijau | | `[ ]` |
| Tangan kosong | Sarung tangan | Tidak boleh Hijau | | `[ ]` |

---

## Tahap 4 — Checklist Uji Fail-Safe (Keamanan Sistem)

| No | Skenario | Cara Menguji | Hasil yang Benar | Status |
| --- | --- | --- | --- | --- |
| 1 | Kamera terputus | Saat aplikasi jalan, cabut kabel USB kamera > 3 detik | Dashboard muncul **`Kamera terputus`**, status bar `CAM ERR`, **LED kuning berkedip (`FAULT`)** | `[ ]` |
| 2 | Kamera pulih | Colok kembali kabel USB kamera | Status kembali normal (`CAM OK`, mode `Menunggu pekerja`) | `[ ]` |
| 3 | Aplikasi mati / kabel putus | Tekan `Ctrl + C` di PowerShell, tunggu > 5 detik | ESP32 otomatis menyalakan **LED kuning berkedip** (mode aman heartbeat timeout) | `[ ]` |

---

## Tahap 5 — Rekap Diagnosa: Mengetahui Bagian Mana yang Kurang

Kalau ada yang gagal di Tahap 2–4, lihat tabel ini untuk tahu **penyebab dan perbaikannya**:

| Gejala Saat Testing | Bagian yang Kurang | Cara Memperbaiki |
| --- | --- | --- |
| LED warna tertukar (mis. status hijau tapi LED merah nyala) | Mapping pin di firmware | Cek kabel GPIO 25 (Merah), 26 (Kuning), 27 (Hijau) atau ubah konstanta di `esp32_indicator/src/main.cpp` |
| Buzzer bunyi terus saat diam | Logika modul buzzer | Pastikan di `main.cpp` baris `setBuzzer` memakai `on ? LOW : HIGH` (active-LOW) dan sudah di-upload ulang |
| `Access is denied` pada `COM6` | Port bentrok | Tutup Serial Monitor VS Code / PlatformIO sebelum menjalankan Python |
| FPS di bawah `5.0` | Resolusi terlalu berat untuk CPU | Turunkan dari `2560x1440` ke `1920x1080` atau `1280x720`, atau tutup aplikasi berat lain |
| APD sudah dipakai lengkap tapi selalu **Kuning** | Confidence model di bawah ambang (`0.5`) | Lihat angka di label kotak `--debug` (mis. `mask 0.42`). Jika konsisten ~`0.35–0.49`, turunkan `--conf-pos 0.35` saat menjalankan |
| APD dilepas tapi status **Kuning** terus, tidak jadi **Merah** | Recall kelas `no_*` rendah atau voting ketat | Lihat apakah muncul kotak `no_*` tipis abu-abu di `--debug`. Jika muncul di `0.25–0.34`, turunkan `--conf-neg 0.25` |
| APD terdeteksi tapi kotak tipis abu-abu karena **di luar zona tubuh** | Batas zona di `safework/labels.py` | Sesuaikan koordinat `ZONES` di `safework/labels.py` (baris 29–36) |
| Benda palsu (sepatu kets / kacamata biasa / masker dagu) dianggap valid (Hijau Palsu) | Keterbatasan dataset latih `ppe-v2-ft1` | Naikkan `--conf-pos 0.6` atau rekam foto alat peraga asli (`scripts/capture_photos.py`) lalu fine-tune ulang model lewat `docs/notebooks/train_ppe_v2_colab.ipynb` |
| Kabel mudah lepas saat kotak/breadboard digeser | Perakitan masih prototipe breadboard | Pindahkan ke perfboard/PCB solder atau terminal sekrup dan kemas dalam kotak (`docs/PANDUAN_SAFEWORK.md` Bagian 9) |

---

## Kriteria Proyek Dinyatakan "100% Fiks"

- [ ] **Software tests:** `.\.venv\Scripts\python.exe -m unittest -v` lulus semua & `ruff` bersih *(sudah lulus 65 test)*.
- [ ] **Tahap 2 (Hardware & Web):** 9 dari 9 item tercentang `[x]`.
- [ ] **Tahap 3A & 3B (Uji Dasar):** Minimal **90% akurat** (lengkap -> Hijau, kurang -> Merah/Kuning), **0 kali Hijau palsu**.
- [ ] **Tahap 3C (Uji Jebakan):** **0 kali Hijau palsu** untuk benda pengganti.
- [ ] **Tahap 4 (Fail-Safe):** Kamera cabut-pasang & timeout `Ctrl+C` berkedip kuning sesuai aturan.
- [ ] **Fisik Final:** Terkemas rapi dalam 1 kotak (1 kabel USB ke laptop) dan berjalan stabil dengan `scripts/jalankan.py`.
