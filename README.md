# Tugas Besar Sistem Kendali dan Mekanika — Kelompok 6

**Perancangan dan Implementasi Kendali PID pada Motor Listrik**
Rancang Bangun Sistem Stabilisasi Kecepatan Dua Motor DC pada Mobil Robotik Menggunakan Kendali PID Diskrit Berbasis Arduino Uno.

Repo ini adalah penulisan ulang lengkap dari kode lama (`1/1.ino`) agar seluruh
pengujian pada laporan dapat diulang:

- **Bab 2.4** — simulasi respons step PID kontinu (Python/SciPy).
- **Bab 3.2** — karakterisasi open-loop PWM vs RPM + step response open-loop.
- **Bab 3.3** — perbandingan step response closed-loop (P, PI osilasi, PI optimal).
- **Bab 3.5** — uji ketahanan gangguan mekanis (recovery time & deviasi maksimum).
- **Opsional (Subbab 2.2)** — identifikasi plant orde satu ($K$, $\tau$) dari data open-loop.

## Struktur Repo

```text
.
├── firmware/tubes_pid_motor/     Sketsa Arduino Uno + TB6612FNG + 2 encoder
│   ├── tubes_pid_motor.ino       Program utama, state machine, parser perintah serial
│   ├── config.h                  Pin, PPR encoder, periode sampling, batas operasi
│   ├── pid.h / pid.cpp           PID diskrit posisional + anti-windup (portable)
│   ├── motor_driver.h / .cpp     Driver TB6612FNG
│   └── encoders.h / .cpp         Encoder PCINT0 D11/D12
├── simulation/bab2_4_simulasi.py Simulasi Bab 2.4 -> results/ & figures/
├── analysis/
│   ├── load_data.py              Pembaca log CSV + metadata
│   ├── metrics.py                Definisi Td, Tr, Tp, Ts, Mp, e_ss, recovery
│   ├── analyze_openloop.py       Analisis Bab 3.2
│   ├── analyze_step.py           Analisis Bab 3.3
│   ├── analyze_disturbance.py    Analisis Bab 3.5
│   └── identify_plant.py         Identifikasi K dan tau plant (opsional)
├── tools/
│   ├── serial_utils.py           Koneksi serial + handshake PING/PONG
│   ├── run_openloop.py           Otomatis jalankan Bab 3.2 lewat serial
│   ├── run_step.py               Otomatis jalankan Bab 3.3 lewat serial
│   ├── run_disturbance.py        Uji gangguan interaktif (Bab 3.5)
│   └── serial_logger.py          Kirim satu perintah manual + simpan log
├── tests/                        Uji unit + integrasi + uji host PID C++
├── docs/WIRING.md                Tabel wiring dan catatan hardware
├── docs/PROTOCOL.md              Protokol serial dan format log
├── data/                         Tempat log hasil pengujian (lihat data/README.md)
├── results/                      Tabel hasil olahan (CSV + Markdown)
└── figures/                      Grafik PNG
```

## Yang Berubah dari Repo Lama

| Aspek | Kode lama (`1/1.ino`) | Repo baru |
|---|---|---|
| Bentuk kendali | PI dengan `BASE_PWM + Kp*e + Ki*integral` | PID diskrit posisional sesuai persamaan Subbab 2.2: $u_k = K_p e_k + K_i T_a \sum e_j + K_d (e_k-e_{k-1})/T_a$, keluaran langsung PWM 0–255 |
| Periode sampling | 1 detik (`millis`) | 100 ms (10 Hz) dengan Timer1 CTC |
| Mode pengujian | Tetap (satu set gain) | `OPEN`, `STEP`, `RUN` + `MARK` lewat serial |
| Gain | Konstanta di kode | Bisa diatur saat pengujian lewat perintah serial |
| Logging | Serial Monitor manual | CSV konsisten + metadata + skrip analisis otomatis |
| Simulasi Bab 2.4 | Belum ada kode di repo | `simulation/bab2_4_simulasi.py` |
| Analisis Bab 3.2–3.5 | Manual | `analysis/*.py` menghasilkan tabel & grafik siap tempel |

**Yang dipertahankan dari wiring lama:** mapping pin (`PWMA=D5`, `PWMB=D6`,
`AIN1=D7`, `AIN2=D8`, `BIN1=D9`, `BIN2=D10`, `STBY=D4`, encoder kiri `D11`,
encoder kanan `D12`) dan kalibrasi PPR (`25.30` kiri, `26.20` kanan).

> **Catatan penting:** laporan menulis encoder memakai external interrupt `D2`/`D3`,
> sedangkan wiring repo lama dan firmware ini memakai `D11`/`D12` (PCINT0).
> Pilih salah satu: perbarui laporan sesuai wiring nyata, atau pindahkan kabel
> encoder ke `D2`/`D3` lalu sesuaikan `encoders.cpp`. Detail di `docs/WIRING.md`.

## Instalasi

1. **Arduino IDE 2.x** (sudah terpasang di komputer ini).
2. **Python 3.10+** dan dependensi:

```bash
pip install -r requirements.txt
```

## 1. Menjalankan Simulasi Bab 2.4

```bash
python simulation/bab2_4_simulasi.py
```

Output:
- `results/bab2_4_simulasi.md` — tabel siap tempel ke laporan
- `results/bab2_4_simulasi.csv`
- `figures/bab2_4_step_response.png` — pengganti Gambar 2.2

Model default: $G(s)=1/(0.2s+1)$, $C(s)=K_p+K_i/s+K_d s$, setpoint 100 RPM,
tiga variasi yang sama dengan laporan. Opsi lain: `--K`, `--tau`, `--setpoint`,
`--t-end`, `--dt`.

**Catatan angka:** script baru menghitung fungsi transfer closed-loop eksak
$T(s)=C(s)G(s)/(1+C(s)G(s))$, sehingga nol dari suku PI/PID ikut diperhitungkan.
Hasilnya sedikit berbeda dari tabel lama di draf laporan:

| Variasi | Hasil script baru (Td, Tr, Tp, Ts ±2% SP, Mp, e_ss) |
|---|---|
| P ($K_p=2$) | 0,046 s; 0,146 s; —; —; 0,00%; 33,33% |
| PI ($K_p=1; K_i=25$) | 0,075 s; 0,119 s; 0,268 s; 0,709 s; 23,44%; 0,00% |
| PID ($K_p=1,8; K_i=18; K_d=0,05$) | 0,062 s; 0,178 s; 0,365 s; 0,600 s; 7,82%; 0,00% |

Gunakan angka baru ini untuk memperbarui Tabel 2.4 laporan.

Definisi metrik (berlaku juga untuk data hardware):
- $y_{ss}$ = rata-rata 20 sampel terakhir (hardware) atau nilai akhir teoretis (simulasi).
- $T_d$ = waktu mencapai 50% $y_{ss}$; $T_r$ = waktu 10%→90% $y_{ss}$.
- $M_p$ dihitung terhadap $y_{ss}$ (tabel utama juga menampilkan terhadap SP).
- $T_s$ = kriteria ±2% atau ±5% SP / $y_{ss}$, dihitung dari sampel terakhir di luar pita.

## 2. Upload Firmware

1. Buka `firmware/tubes_pid_motor/tubes_pid_motor.ino` di Arduino IDE.
2. Pilih board **Arduino Uno** dan port yang benar.
3. Upload. Pastikan semua file `.h`/`.cpp` di folder yang sama ikut terpakai
   (Arduino IDE otomatis mengompilasi seluruh file dalam folder sketsa).
4. Tutup **Serial Monitor** sebelum menjalankan skrip Python (port COM hanya bisa
   dipakai satu aplikasi).

Konfigurasi hardware ada di `firmware/tubes_pid_motor/config.h`:
- `ENCODER_PPR_LEFT`, `ENCODER_PPR_RIGHT` — kalibrasi encoder.
- `INVERT_LEFT`, `INVERT_RIGHT` — ubah ke `true` bila arah putar motor terbalik.
- `SAMPLE_TIME_MS` — default 100 ms.
- `DEFAULT_STEP_DURATION_MS` — default 8000 ms.

## 3. Alur Pengujian Ulang Hardware (Bab 3.2–3.5)

Semua skrip memakai argumen `--port` (contoh `COM3`; di Linux `/dev/ttyUSB0`).
Skrip melakukan handshake `PING`/`PONG` otomatis.

### Bab 3.2 — Karakterisasi Open-Loop

```bash
python tools/run_openloop.py --port COM3
```

Default menjalankan `OPEN <pwm> 5000` untuk PWM `26, 64, 128, 191, 255`
dan menyimpan `data/bab3_2_openloop/pwm_XXX.csv`. Ubah bila perlu:

```bash
python tools/run_openloop.py --port COM3 --pwms 26,64,128,191,255 --duration-ms 5000
```

Analisis:

```bash
python analysis/analyze_openloop.py
```

Output:
- `results/bab3_2_openloop_metrics.md` / `.csv` — tabel PWM vs RPM (rata-rata ± σ,
  selisih kiri–kanan). Tegangan terminal tetap diukur manual dengan multimeter
  lalu tempel ke Tabel 3.2 laporan.
- `figures/bab3_2_openloop_karakteristik.png` — Gambar 3.4.
- `figures/bab3_2_openloop_step_pwm128.png` — Gambar 3.5 (butuh log PWM 128).

Opsional identifikasi plant orde satu ($K$, $\tau$, $R^2$) untuk Subbab 2.2:

```bash
python analysis/identify_plant.py
```

### Bab 3.3 — Perbandingan Step Response

```bash
python tools/run_step.py --port COM3
```

Default (setpoint 55 RPM, durasi 8 s = 80 sampel `t = 0,0–7,9 s`):

| File | Perintah |
|---|---|
| `00_openloop_pwm110.csv` | `OPEN 110 8000` |
| `01_variasi1_p.csv` | `STEP 55 2.0 0 0 8000` |
| `02_variasi2_pi_osilasi.csv` | `STEP 55 2.0 0.8 0 8000` |
| `03_variasi3_pi_optimal.csv` | `STEP 55 2.0 0.2 0 8000` |

Menambah variasi lain (misalnya dengan $K_d$):

```bash
python tools/run_step.py --port COM3 --variant "PID_Kd:55:2.0:0.2:0.05"
```

Analisis:

```bash
python analysis/analyze_step.py
```

Output:
- `results/bab3_3_step_metrics.md` / `.csv` — Tabel 3.3.2a (kiri) dan 3.3.2b
  (kanan): $y_{ss} \pm \sigma$, $T_d$, $T_r$, $T_p$/puncak, $T_s$ ±5% terhadap
  $y_{ss}$ dan SP, $M_p$ terhadap $y_{ss}$ dan SP, $e_{ss}$ terhadap SP.
- `figures/bab3_3_step_response.png` — grafik RPM dan PWM kiri/kanan.

### Bab 3.5 — Uji Ketahanan Gangguan

```bash
python tools/run_disturbance.py --port COM3 --setpoint 55 --kp 2 --ki 0.2 --kd 0 --warmup 20 --post 10
```

Alur interaktif (default):
1. Sistem berjalan closed-loop; tunggu warm-up hingga kecepatan steady-state.
2. Tekan **ENTER** tepat saat gangguan mulai diberikan (tahan poros / beri beban)
   → firmware mencatat `MARK start`.
3. Tekan **ENTER** setelah gangguan dilepas → `MARK end`.
4. Sistem merekam `--post` detik, lalu `STOP` dan log disimpan ke
   `data/bab3_5_disturbance/disturbance.csv`.

Mode otomatis dengan isyarat suara (tanpa tekan ENTER):

```bash
python tools/run_disturbance.py --port COM3 --setpoint 55 --kp 2 --ki 0.8 --kd 0 --warmup 20 --auto-hold 3 --post 10
```

Setelah warm-up: 3 beep pendek (hitungan 3-2-1), lalu sirene dua nada selama
`--auto-hold` detik (tanda **TAHAN**), kemudian 2 beep rendah panjang (tanda
**LEPAS**). Bunyi memakai file WAV lewat output audio utama Windows
(`winsound.PlaySound`). Bila pelepasan fisik terlambat dari `MARK end`, koreksi
waktu lepas saat analisis dengan `--end-ms <milidetik>`.

> Pastikan sistem sudah mencapai steady-state sebelum gangguan. Jika dengan gain
> tertentu belum mencapai setpoint, perpanjang `--warmup`, atau gunakan gain hasil
> tuning yang lebih baik. Skrip akan memberi peringatan bila baseline belum masuk
> pita toleransi.

Analisis:

```bash
python analysis/analyze_disturbance.py
```

Output:
- `results/bab3_5_disturbance_metrics.md` / `.csv` — baseline, deviasi maksimum
  (% dan RPM terhadap setpoint), recovery time dari saat gangguan mulai dan dari
  saat gangguan dilepas.
- `figures/bab3_5_disturbance.png` — grafik dengan area gangguan dan garis pita.

### Perintah Manual / Satu Run

```bash
# Cek koneksi
python tools/serial_logger.py --port COM3 --cmd "STATUS" --duration 1

# Open-loop manual
python tools/serial_logger.py --port COM3 --cmd "OPEN 128 5000" --out data/coba_open.csv

# Closed-loop manual
python tools/serial_logger.py --port COM3 --cmd "STEP 55 2 0.2 0 8000" --out data/coba_step.csv
```

Daftar perintah lengkap ada di `docs/PROTOCOL.md`.

## Pengujian Kode (tanpa hardware)

```bash
python -m pytest -q
```

- `tests/test_metrics.py` — definisi metrik.
- `tests/test_pid_host.py` — kompilasi & jalankan `PidController` C++ di host
  dengan `g++` (otomatis di-skip bila `g++` tidak tersedia).
- `tests/test_pipeline.py` — uji ujung-ke-ujung skrip analisis dengan data sintetis.

## Troubleshooting

| Gejala | Penanganan |
|---|---|
| `tidak merespons PING/PONG` | Periksa port, kabel USB, pastikan firmware ter-upload, tutup Serial Monitor, tekan reset. |
| `could not open port` / `Access is denied` | Port sedang dipakai Serial Monitor / aplikasi lain. Tutup lalu jalankan ulang. |
| Motor berputar terbalik | Set `INVERT_LEFT`/`INVERT_RIGHT = true` di `config.h`, upload ulang. |
| RPM tidak masuk akal / terlalu kasar | Kalibrasi `ENCODER_PPR_*`; dengan PPR lama dan window 100 ms, 1 pulsa = ±24 RPM (resolusi kasar). |
| Hasil open-loop berbeda jauh dari laporan lama | Periksa level baterai, beban/gesekan, koneksi encoder, dan tegangan motor; karakteristik motor bisa berubah setelah pemakaian. |
| Data gangguan tidak terdeteksi | Pastikan `MARK start`/`MARK end` terkirim saat mode `RUN`; atau pakai `--start-ms`/`--end-ms` pada skrip analisis. |
| Output terminal Windows error encoding | Skrip sudah mengatur UTF-8; jika memakai terminal lama, jalankan lewat Windows Terminal / PowerShell terbaru. |

## Catatan Desain Kontroler

- Persamaan PID mengikuti laporan; tidak ada `BASE_PWM` feedforward seperti kode lama.
- Error dihitung `SP - RPM`; RPM dihitung dari jumlah pulsa tiap 100 ms:
  `RPM = counts * 60 / (PPR * 0,1)`.
- Derivatif memakai backward difference dan tidak memberi lonjakan pada sampel pertama.
- Anti-windup: saat keluaran jenuh di batas atas dan error positif, akumulasi integral
  dijepit agar keluaran tepat 255; integral tidak pernah negatif (aktuator satu arah).
- Sampel `t = 0` dicetak sebelum motor berputar; output PID awal dihitung dari
  error = setpoint (untuk P-only $K_p=2$, SP 55 → PWM awal 110).
- Untuk run berdurasi `D` ms, log berisi sampel `t = 0, 100, ..., D-100` ms
  (mis. 8000 ms → 80 sampel `0,0–7,9 s`, sesuai catatan laporan).
