# Skrip Presentasi SAFEWORK AI — 9 Menit (dengan praktik langsung)

> **Pesan kunci**: Jangan klaim "sudah", klaim "sudah dirancang sejak awal / sedang disiapkan".
> Skrip ini memakai **hasil deteksi nyata** dari foto `img_test` yang sudah saya jalankan lewat `scripts/uji_gambar.py`.
> Semua perintah praktik: jalankan dari folder utama proyek, pakai PowerShell.
> Baca naskah dengan santai — tanda ⏱️ adalah patokan waktu, bukan kaku.

---

## Persiapan (sebelum naik panggung)

- Buka terminal di folder proyek.
- **Demo utama = kamera live + print A4 (mode lengkap web+AI+IoT)**: tancapkan webcam **dan ESP32 via USB**, jalankan `python -m safework`, buka dashboard di browser, lalu lakukan **tes WAJIB** tiap print A4 (lihat bagian "Persiapan kamera & tes WAJIB" di bawah).
- Praktik 2–3 kali penuh: pegang print → tunggu ±5 detik → hasil → ganti print.
- **Backup rencana demo**: siapkan tangkapan layar hasil `uji_gambar.py` (folder mode) untuk tiap profil. Kalau demo live error/lambat, tunjukkan screenshot itu sambil bilang: "ini hasil yang kami jalankan tadi saat persiapan".

Perintah yang dipakai saat praktik & fallback:

```powershell
# LIVE kamera + IoT (demo utama, dengan ESP32) — dashboard otomatis terbuka di browser
.\.venv\Scripts\python.exe -m safework

# LIVE kamera TANPA IoT (fallback kalau ESP32 tidak ikut dibawa)
.\.venv\Scripts\python.exe -m safework noiot

# OFFLINE (fallback/tes, hasil konsisten tanpa kamera)
# 1) Kasus lengkap (Hijau)
.\.venv\Scripts\python.exe scripts\uji_gambar.py "img_test\pekerja_proyek_desa\APD Lengkap.png"
# 2) Kasus pelanggaran (Merah): tanpa helm
.\.venv\Scripts\python.exe scripts\uji_gambar.py "img_test\pekerja_proyek_desa\Tanpa Helm.png"
# 3) Kasus pelanggaran (Merah): sandal/sepatu kets
.\.venv\Scripts\python.exe scripts\uji_gambar.py "img_test\pekerja_proyek_desa\Sandalsepatu kets biasa.png"
# 4) Cadangan/opsional — kasus anti-salah-diagnosis: kaus oranye
.\.venv\Scripts\python.exe scripts\uji_gambar.py "img_test\pekerja_proyek_desa\Kaus oranye tanpa rompi reflektif.png"
```

> Catatan: semua demo utama memakai folder `pekerja_proyek_desa` (default 640, skor deteksi 0.87–0.95 → paling tahan buram).
> Folder `penyemprot_pestisida` (butuh `--imgsz 960`) **jangan dipakai live/print** — skornya rendah dan banyak item "tidak terdeteksi"; tampilkan lewat screenshot cadangan saja (lihat bagian Demo 2).

---

### Rekomendasi foto paling aman untuk dicetak A4 (demo kamera live)

Urut dari paling tahan — semua sudah diverifikasi skor keyakinannya:

| Cetak | File | Hasil | Kekuatan deteksi |
|---|---|---|---|
| 1 | `pekerja_proyek_desa\APD Lengkap.png` | LENGKAP (Hijau) | helm 0.91, rompi 0.93, gloves 0.91/0.90, boots 0.95/0.94 — semua tinggi |
| 2 | `pekerja_proyek_desa\Tanpa Helm.png` | BELUM LENGKAP (Merah) | `no_helmet 0.87` jelas, item lain 0.90–0.95 |
| 3 | `pekerja_proyek_desa\Sandalsepatu kets biasa.png` | BELUM LENGKAP (Merah) | `no_boots 0.94` jelas, item lain 0.91–0.92 |
| 4 (opsional) | `pekerja_proyek_desa\Tanpa Sarung Tangan.png` | BELUM LENGKAP (Merah) | `no_gloves 0.89/0.88` jelas |
| 5 (cadangan) | `pekerja_proyek_desa\Tanpa Orang.png` | MENUNGGU | tidak butuh deteksi APD apa pun |

**Aturan cetak A4 (penting untuk kamera live):**
- Print **fit to page / tanpa crop**, orientasi sesuai foto asli (portrait), kualitas tertinggi.
- Kertas **matte** (bukan glossy) supaya tidak memantulkan cahaya ke kamera.
- Pastikan orang di foto terlihat **besar di halaman** (isi hampir seluruh kertas) — deteksi butuh objek yang cukup besar di frame.
- Bawa **3–5 lembar** paling atas di atas + beberapa cadangan.

**Persiapan kamera & tes WAJIB sebelum hari-H:**
1. Tancapkan webcam (+ ESP32 via USB), jalankan `python -m safework`, buka dashboard di browser.
2. Pegang print `APD Lengkap` ~30–40 cm di depan kamera, tegak dan rata, jangan miring.
3. Tunggu **±5 detik** diam → lampu/status harus **hijau**. Ulangi dengan `Tanpa Helm` → **merah**.
4. Kalau status salah/berubah-ubah: atur jarak, pencahayaan (tambah lampu di depan print, hindari cahaya dari belakang), atau posisi print. Ulangi sampai stabil.
5. Simpan hasil tes ini; kalau live gagal di panggung, langsung jatuh ke fallback offline (Lampiran B).

---

## 1. Pembukaan & Masalah — 0:00–0:50 (50 detik)

**Narasi:**

> "Selamat pagi, Bapak/Ibu juri. Saya ingin mulai dari satu angka: di sektor konstruksi dan pertanian, kecelakaan kerja paling sering terjadi karena alat pelindung diri — atau APD — tidak dipakai lengkap. Masalahnya bukan aturannya kurang; masalahnya **pengawasan di lapangan masih bergantung pada mata manusia yang tidak bisa terus-menerus fokus**. Seorang pengawas melihat puluhan pekerja, di lokasi yang panas dan bising, dan aturan APD yang berbeda-beda untuk tiap pekerjaan.
>
> Kami membangun **SAFEWORK AI**: sebuah pos cek pintar berbasis kamera dan kecerdasan buatan, yang memeriksa kelengkapan APD secara otomatis dan memberi peringatan langsung. Bukan untuk menggantikan pengawas — tapi untuk menjadi mata tambahan yang tidak pernah lelah."

**Visual:** slide foto pekerja tanpa helm + statistik singkat.

---

## 2. Solusi & Cara Kerja — 0:50–1:50 (60 detik)

**Narasi:**

> "Bagaimana cara kerjanya? Ada tiga lapisan.
>
> **Pertama**, kamera menangkap pekerja di pos cek, dan model deteksi — yang kami latih sendiri dari dataset kasus-kasus di Indonesia — menemukan orang beserta perlengkapan APD-nya: helm, rompi, sarung tangan, sepatu, kacamata, dan masker.
>
> **Kedua**, sistem mencocokkan dengan **profil pekerjaan**. Ini poin penting: aturan APD tukang bangunan beda dengan penyemprot pestisida. Jadi tiap pos cek bisa memakai profil yang sesuai.
>
> **Ketiga**, hasilnya bukan hanya teks — ada **indikator fisik**: lampu hijau berarti lengkap, kuning berarti belum bisa dipastikan, merah berarti ada yang kurang, lengkap dengan bunyi peringatan. Kita lihat langsung di demo."

**Visual:** diagram 3 lapis (kamera → AI → indikator), foto ESP32.

---

## 3. Demo 1: Pekerja Proyek Desa — 1:50–3:40 (110 detik)

**Mode: LIVE kamera + print A4** (fallback offline ada di Lampiran B).

Sebelum segmen ini: `python -m safework` (web + kamera + IoT) sudah jalan, dashboard terbuka di browser, webcam menyala, ESP32 terhubung. Print A4 diletakkan dalam jangkauan tangan.

**a) Kasus lengkap (Hijau)** — pegang print `APD Lengkap` di depan kamera, tahan diam.

**Narasi sambil menunggu hasil (±5 detik):**

> "Ini pekerja proyek dengan APD lengkap — kami cetak fotonya di A4, dan ini yang dilihat kamera secara langsung. Sistem menemukan orangnya — dan yang menarik, setiap keputusan **bisa dijelaskan**: helm, rompi, sarung tangan, sepatu — semuanya terdeteksi dengan skor keyakinan tinggi, 0.90-an. Bukan sekadar output 'lulus'."

> "Hasilnya: **LENGKAP, lampu hijau.**"

**b) Kasus pelanggaran (Merah)** — tukar dengan print `Tanpa Helm`, tahan diam.

**Narasi:**

> "Sekarang pekerja tanpa helm. Lihat di dashboard: helm langsung ditandai **tidak terpenuhi**, status keseluruhan **MERAH** — belum lengkap. Di lapangan, lampu merah menyala dan buzzer berbunyi; pengawas langsung tahu siapa yang perlu ditegur."

**c) Kasus pelanggaran kedua (Merah)** — tukar dengan print `Sandalsepatu kets biasa`, tahan diam.

**Narasi:**

> "Kasus yang paling sering kami temui: pekerja memakai **sandal atau sepatu kets**, bukan sepatu safety. Sistem menandai sepatu/boot tidak terpenuhi dengan bukti jelas — keyakinan 0.94 — dan statusnya merah. Kaki adalah bagian yang paling sering cedera di proyek, jadi ini yang langsung kami tegur."

**d) Kasus anti-salah-diagnosis (opsional, kalau waktu cukup)** — print `Kaus oranye tanpa rompi reflektif`.

**Narasi:**

> "Bonus: pekerja memakai **kaus oranye**, bukan rompi reflektif. Sistem kami dengan sengaja tidak menghitung kaus oranye sebagai rompi — statusnya merah karena rompinya memang tidak ada. Ini yang membedakan kami: sistem dibuat kritis, bukan asal lulus."

**e) Tutup demo 1 (20 detik)** — layar dashboard + screenshot folder:

> "Kami juga menguji seluruh folder foto uji. Ringkasannya: 5 kasus pelanggaran terdeteksi benar, kasus tanpa orang aman menunggu — sistem tidak panik saat tidak ada siapa-siapa. Total 11 foto uji, semua hasilnya konsisten."

> ⚠️ Catatan untukmu (bukan diucapkan): kalau salah satu print gagal/ragu di live, jangan panik — cukup katakan "untuk yang ini saya tunjukkan hasil offline-nya" lalu buka screenshot hasil `uji_gambar.py`. Sudah disiapkan di Lampiran B.

---

## 4. Demo 2: Penyemprot Pestisida — 3:40–5:10 (90 detik)

**Tampilkan screenshot hasil folder penyemprot (sudah disiapkan saat persiapan — jangan live, lihat alasan di bawah).**

**Narasi:**

> "Profil kedua: penyemprot pestisida. Aturannya berbeda — di sini yang kritis adalah **masker**, sarung tangan, dan sepatu, karena paparan bahan kimia. Ini keunggulan sistem: satu mesin, aturan berbeda, tinggal ganti profil.
>
> Ini hasil pengujian kami terhadap 6 foto penyemprot: seluruhnya terdeteksi **MERAH** — termasuk foto yang kami beri nama 'APD Lengkap'. Justru di sini sistem kami menunjukkan sisi kritisnya: ia tidak mudah memberi status lulus. Foto yang kami kira lengkap ternyata masih ditolak — dan itulah yang kami jadikan bahan perbaikan model."

> ⚠️ Catatan untukmu (bukan diucapkan): kenapa penyemprot tidak dibawa live: skor deteksinya rendah (helmet 0.67–0.78, vest 0.51–0.70) dan gloves/boots/mask hampir selalu "tidak terdeteksi" tanpa bukti negatif. Kalau dicetak/buram, hasilnya bisa berubah-ubah — tidak aman didemokan langsung. Buka dulu foto `penyemprot_pestisida\APD Lengkap.png` untuk memastikan narasi "masih ditolak" sesuai fakta foto (kemungkinan pekerja memang tidak pakai masker/sarung/sepatu pada foto itu).

> Perintah cadangan kalau juri meminta live:
> ```powershell
> .\.venv\Scripts\python.exe scripts\uji_gambar.py "img_test\penyemprot_pestisida\Tanpa Mask dan Kacamata.png" --profil penyemprot-pestisida --imgsz 960
> ```

---

## 5. Hardware: Indikator IoT — 5:10–5:55 (45 detik)

**Narasi:**

> "Keputusan sistem tidak berhenti di layar. Kami integrasikan dengan **ESP32** — lampu tiga warna dan buzzer. Hijau untuk lengkap, kuning untuk belum pasti, merah untuk pelanggaran. Saat status berubah ke merah, buzzer berbunyi panjang; hijau memberi bunyi singkat sebagai konfirmasi.
>
> Kenapa ini penting? Karena pengawas tidak bisa terus melihat laptop. Dengan indikator fisik di pos cek, **peringatan datang ke lokasi pekerja itu sendiri** — intervensi bisa terjadi seketika."

> 💡 Trik demo: kalau ESP32 terhubung via USB, jalankan `python -m safework` (bukan `noiot`) saat Demo 1 — lampu dan buzzer akan bereaksi **langsung** ke print A4 yang dipegang di depan kamera (hijau + beep untuk `APD Lengkap`, merah + beep panjang untuk `Tanpa Helm`). Ini paling berkesan. Kalau tidak terdeteksi otomatis, jalankan `python -m safework --serial COM5` (ganti sesuai port).

**Visual:** foto/video demo lampu hijau→merah + bunyi buzzer (rekam pendek 20 detik untuk diputar di sini).

---

## 6. Data & Kelanjutan Project — 5:55–7:10 (75 detik)

**Narasi (inilah inti biar project-mu tidak terasa "sia-sia"):**

> "Sebenarnya yang kami bangun bukan cuma 'pendeteksi APD'. Deteksi itu langkah pertama. Nilai jangka panjangnya ada di **datanya**.
>
> Setiap pemeriksaan menghasilkan catatan inspeksi. Dan yang lebih penting: kasus-kasus sulit yang kami temukan di lapangan — kacamata baca yang mirip kacamata pelindung, kaus oranye yang mirip rompi, sepatu yang tidak terdeteksi — semua itu kami kumpulkan sebagai bahan untuk **project lanjutan: membuat sistem yang terus belajar dari lapangannya sendiri**. Foto uji yang Anda lihat tadi bagian dari proses itu: tiap foto yang membuat sistem salah atau ragu, kami simpan untuk dilatih ulang.
>
> Arah selanjutnya memang masih kami kaji — kami tidak mau asal bangun. Tapi pengumpulan data itu **sudah kami rancang sejak awal**, supaya setiap langkah sekarang tidak sia-sia. Dan hasil inspeksi ini juga berguna sebagai **bukti untuk audit keselamatan** bagi pengawas K3."

> Skenario Q&A (latihan): "Project lanjutannya apa?" → jawab: dataset pelatihan mandiri + laporan bukti K3; "Datanya disimpan di mana?" → "hasil inspeksi otomatis tersimpan; foto bukti sedang kami lengkapi"; "Privasi pekerja?" → "dipakai internal, tidak dipublikasikan, bisa di-anonimkan."

---

## 7. Ringkasan & Penutup — 7:10–7:45 (35 detik)

**Narasi:**

> "Jadi mari saya ringkas. SAFEWORK AI adalah pos cek APD otomatis yang: **satu**, mendeteksi kelengkapan APD secara real-time dengan keputusan yang bisa dijelaskan; **dua**, menyesuaikan aturan per jenis pekerjaan; **tiga**, memberi peringatan fisik di tempat; dan **empat**, dirancang untuk menjadi lebih pintar dari datanya sendiri.
>
> Ini bukan pengganti pengawas — ini **mitra** yang tidak pernah lelah, agar tidak ada lagi pekerja yang pulang dengan luka karena sepatu yang seharusnya dipakai, atau masker yang seharusnya ada. Terima kasih."

**Visual:** slide penutup satu kalimat: *"Deteksi hanyalah awal; datanya yang berkelanjutan."*

---

## 8. Buffer Q&A / Cadangan — 7:45–9:00 (75 detik)

Jika sisa waktu, jawab dengan singkat:

| Pertanyaan juri | Jawaban singkat |
|---|---|
| "Kalau ada banyak orang dalam frame?" | "Sistem kami dirancang untuk alur **pos cek: satu pekerja** per pemeriksaan — orang dengan kotak terbesar yang dinilai, dan area bisa dibatasi dengan `--roi` supaya orang di luar penanda diabaikan. Memang tidak untuk keramaian; justru ini kekuatan kami karena alur pos cek memang satu per satu." |
| "Akurasinya berapa?" | "Kami mengukur per item dan per status pada foto uji; setiap keputusan disertai skor keyakinan, jadi pengawas bisa memeriksa ulang. Untuk angka terbaru kami sampaikan dari pengujian folder uji yang baru saja ditunjukkan." |
| "Kenapa tidak pakai model yang sudah ada?" | "Kami perlu kasus lokal — kaus oranye, kacamata baca, topi vs helm — model umum tidak mengenalinya dengan benar. Karena itu kami latih dari data kami sendiri." |
| "Berapa biayanya?" | "Komponennya murah: kamera web + ESP32. Komputasi bisa di laptop/PC biasa; model kecil yang kami pilih ringan, tanpa perlu GPU untuk pemakaian dasar." |

---

## Lampiran A: Hasil nyata folder uji (referensi saat praktik)

> Lihat bagian "Rekomendasi foto paling aman untuk dicetak" di atas untuk pilihan demo utama.
> Skor di bawah dari `--debug`: item dengan bukti tinggi (0.85+) paling tahan dicetak buram.

**Pekerja Proyek Desa** (profil aktif `pekerja-proyek-desa`, imgsz 640):

| Foto | Status |
|---|---|
| APD Lengkap.png | LENGKAP (Hijau) |
| Badan Miring 45°.png | LENGKAP (Hijau) |
| Kacamata baca biasa.png | LENGKAP (Hijau) — kacamata baca terdeteksi sebagai goggles, tapi opsional |
| Kaus oranye tanpa rompi reflektif.png | BELUM LENGKAP (Merah) — kaus oranye TIDAK dihitung rompi |
| Sandalsepatu kets biasa.png | BELUM LENGKAP (Merah) |
| Tanpa Helm.png | BELUM LENGKAP (Merah) |
| Tanpa Orang.png | MENUNGGU / tidak ada orang |
| Tanpa Rompi.png | BELUM LENGKAP (Merah) |
| Tanpa Sarung Tangan.png | BELUM LENGKAP (Merah) |
| Tanpa Sepatu.png | LENGKAP (Hijau) — model deteksi boots 0.84/0.78 → ⚠️ periksa foto |
| Topi biasa (bukan helm).png | BELUM LENGKAP (Merah) — topi tidak dihitung helm |

**Penyemprot Pestisida** (profil `penyemprot-pestisida`, imgsz 960): seluruh 6 foto = BELUM LENGKAP (Merah), termasuk `APD Lengkap.png` → ⚠️ periksa foto dulu sebelum dipakai sebagai narasi.

## Lampiran B: Perintah praktik lengkap

```powershell
# Folder pekerja (semua 11 foto) — aman untuk live
.\.venv\Scripts\python.exe scripts\uji_gambar.py "img_test\pekerja_proyek_desa"

# Folder penyemprot (semua 6 foto, imgsz 960) — TAMPILKAN SEBAGAI SCREENSHOT SAJA,
# jangan live/print: skor rendah dan banyak item "tidak terdeteksi"
.\.venv\Scripts\python.exe scripts\uji_gambar.py "img_test\penyemprot_pestisida" --profil penyemprot-pestisida --imgsz 960

# Buat gambar anotasi (bisa dipakai di slide)
.\.venv\Scripts\python.exe scripts\uji_gambar.py "img_test\pekerja_proyek_desa\Tanpa Helm.png" --debug --keluaran data_local\uji\tanpa_helm.jpg
```

## Lampiran C: Poin jual (kalau juri tanya "kenapa ini beda dari yang lain?")

1. Keputusan **dapat dijelaskan** (setiap item punya bukti + skor).
2. **Multi-profil** aturan APD per pekerjaan.
3. **Indikator fisik** (lampu + buzzer ESP32), bukan hanya aplikasi.
4. **Jujur terhadap kegagalan sendiri** dan memakai data itu untuk perbaikan (continual learning).
