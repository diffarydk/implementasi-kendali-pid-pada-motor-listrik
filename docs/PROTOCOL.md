# Protokol Serial dan Format Log

- Baud rate: **115200**, 8N1.
- Perintah diakhiri `\n` (`\r\n` juga diterima); nama perintah tidak
  case-sensitive.
- Balasan firmware berupa baris teks; log CSV diawali baris metadata `#` dan
  diakhiri `RUN_DONE ...` lalu `READY`.

## Daftar Perintah

| Perintah | Fungsi | Contoh |
|---|---|---|
| `PING` | Cek koneksi | `PING` → `PONG` |
| `STATUS` | Status mode/gain saat ini | `STATUS` |
| `HELP` | Daftar perintah | `HELP` |
| `OPEN <pwm> <durasi_ms>` | Open-loop, PWM sama untuk kiri & kanan | `OPEN 128 5000` |
| `OPEN <pwm_l> <pwm_r> <durasi_ms>` | Open-loop, PWM terpisah | `OPEN 110 128 5000` |
| `STEP <sp> <kp> <ki> <kd> [durasi_ms]` | Step closed-loop berdurasi (default 8000 ms) | `STEP 55 2 0.2 0 8000` |
| `RUN <sp> <kp> <ki> <kd>` | Closed-loop kontinu sampai `STOP` | `RUN 55 2 0.2 0` |
| `MARK <label>` | Menandai sampel berikutnya (kolom `event`) | `MARK start` |
| `STOP` | Menghentikan run yang aktif | `STOP` |

Batas argumen: PWM `0..255`, setpoint `>0` s.d. `1000` RPM, gain `>=0` dan
tidak semuanya nol, durasi `500..120000` ms.

Perintah selain `STOP`, `MARK`, `PING`, `STATUS` saat run aktif akan dijawab
`ERR busy`. Label `MARK` maksimal 15 karakter tanpa spasi (gunakan `_` atau `-`).

## Format Log

Contoh output `STEP 55 2 0.2 0 8000`:

```text
# TUBES_PID_MOTOR v2.0 MODE=STEP SETPOINT=55.00 KP=2.000 KI=0.200 KD=0.000 PWM_L=0 PWM_R=0 DURATION_MS=8000 DT_MS=100
t_ms,setpoint,rpm_l,rpm_r,pwm_l,pwm_r,err_l,err_r,event
0,55.00,0.00,0.00,110,110,55.00,55.00,
100,55.00,23.72,22.90,110,110,31.28,32.10,
...
7900,55.00,...,...
RUN_DONE reason=duration samples=80
READY
```

Kolom data:

| Kolom | Arti |
|---|---|
| `t_ms` | Waktu nominal sejak run mulai (kelipatan 100 ms) |
| `setpoint` | Setpoint RPM (`0.00` untuk mode `OPEN`) |
| `rpm_l`, `rpm_r` | Kecepatan motor kiri/kanan hasil encoder |
| `pwm_l`, `pwm_r` | PWM yang diberikan ke driver (integer 0–255) |
| `err_l`, `err_r` | `setpoint - rpm` (`0.00` untuk mode `OPEN`) |
| `event` | Kosong, atau label dari `MARK` pada sampel tersebut |

Metadata `# ...` berisi pasangan `KEY=value`:

- `MODE`: `OPEN`, `STEP`, atau `PID`
- `SETPOINT`, `KP`, `KI`, `KD`
- `PWM_L`, `PWM_R`: PWM target (mode `OPEN`; `0` untuk closed-loop)
- `DURATION_MS`: durasi (0 = kontinu)
- `DT_MS`: periode sampling (100)

## Waktu dan Jumlah Sampel

- Sampel `t = 0` dicetak saat motor mulai (sebelum 100 ms pertama).
- Tick Timer1 tiap ±100,032 ms memicu pencuplikan berikutnya.
- Untuk run berdurasi `D` ms, sampel yang dicetak adalah
  `t = 0, 100, ..., D-100` ms → `D/100` sampel.
  Contoh: 8000 ms → 80 sampel `0,0..7,9 s`.
- Mode `OPEN`: PWM target langsung diberikan pada `t = 0`.
- Mode `STEP`/`RUN`: pada `t = 0`, PID dihitung dengan `rpm = 0`
  (error = setpoint) tanpa lonjakan derivatif. Setelah itu PID memakai RPM
  terukur tiap 100 ms.
- `RUN_DONE reason=duration` (habis durasi) atau `reason=stop` (perintah STOP);
  `samples=` adalah jumlah baris data yang dicetak.

## Kesalahan

| Balasan | Arti |
|---|---|
| `ERR unknown_command` | Perintah tidak dikenal |
| `ERR busy` | Ada run aktif; kirim `STOP` dulu |
| `ERR invalid_argument` | Argumen di luar batas / bukan angka |
| `ERR usage: ...` | Jumlah argumen salah |
| `ERR not_running` | `MARK` dikirim saat tidak ada run aktif |
| `ERR line_too_long` | Baris perintah > 95 karakter |
| `OK idle` | `STOP` dikirim saat tidak ada run aktif |

## Contoh Sesi Uji Gangguan (Bab 3.5)

```text
RUN 55 2 0.2 0
# ... warm-up sampai kecepatan steady-state ...
MARK start          (tepat saat beban/poros ditahan)
MARK end            (setelah gangguan dilepas)
STOP
RUN_DONE reason=stop samples=...
READY
```

Baris yang memuat `start` dan `end` di kolom `event` dibaca oleh
`analysis/analyze_disturbance.py`. Jika penanda tidak ada, gunakan opsi
`--start-ms` / `--end-ms` pada skrip analisis.
