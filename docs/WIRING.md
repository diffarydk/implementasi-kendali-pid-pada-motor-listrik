# Wiring dan Catatan Hardware

Mapping pin di bawah ini **sama dengan wiring repo lama** (`1/1.ino`) dan
menjadi default firmware di `firmware/tubes_pid_motor/config.h`.

## 1. Arduino Uno ↔ Driver TB6612FNG

| Arduino Uno | TB6612FNG | Keterangan |
|---|---|---|
| D5 (`PWMA`) | `PWMA` | PWM motor kiri (Timer0) |
| D7 (`AIN1`) | `AIN1` | Arah motor kiri |
| D8 (`AIN2`) | `AIN2` | Arah motor kiri |
| D6 (`PWMB`) | `PWMB` | PWM motor kanan (Timer0) |
| D9 (`BIN1`) | `BIN1` | Arah motor kanan |
| D10 (`BIN2`) | `BIN2` | Arah motor kanan |
| D4 (`STBY`) | `STBY` | `HIGH` = driver aktif, `LOW` = standby |
| 5V | `VCC` | Catu logika driver |
| GND | `GND` | **Common ground** dengan Arduino, baterai, encoder, boost |

- `AO1`/`AO2` → motor kiri; `BO1`/`BO2` → motor kanan.
- `VM` → catu daya motor (sesuai wiring alat; ukur tegangan terminal motor
  dengan multimeter untuk kolom "Tegangan Kiri/Kanan" pada Tabel 3.2).
- Arah maju firmware: `IN1 = LOW`, `IN2 = HIGH` untuk kedua kanal.
  Jika putaran terbalik, ubah `INVERT_LEFT` / `INVERT_RIGHT` di `config.h`
  menjadi `true` (atau tukar kabel motor).

## 2. Rotary Encoder

| Encoder | Pin Arduino | Keterangan |
|---|---|---|
| Kiri channel A | D11 (PB3) | Dihitung pada tepi turun via `PCINT0` |
| Kiri channel B | — | Tidak dipakai (arah tidak dibaca) |
| Kanan channel A | D12 (PB4) | Dihitung pada tepi turun via `PCINT0` |
| Kanan channel B | — | Tidak dipakai |
| VCC | 5V | Sesuai tegangan encoder |
| GND | GND | Common ground |

Pin encoder memakai `INPUT_PULLUP` di firmware, sehingga encoder dengan output
open-collector/open-drain dapat langsung terhubung.

### Kalibrasi PPR

Firmware menghitung:

```text
RPM = jumlah_pulsa_channel_A * 60 / (PPR * 0,1)
```

Default dari repo lama:

```cpp
ENCODER_PPR_LEFT  = 25.30f;
ENCODER_PPR_RIGHT = 26.20f;
```

- Ubah nilai tersebut di `config.h` bila hasil RPM tidak sesuai tachometer.
- Dengan PPR lama dan jendela 100 ms, satu pulsa setara ±24 RPM, sehingga
  pembacaan sangat kasar. Ini adalah karakteristik sistem lama yang
  dipertahankan agar hasil pengujian dapat dibandingkan dengan laporan.
  Bila ingin resolusi lebih halus, gunakan encoder dengan PPR lebih besar
  atau ubah firmware untuk menghitung periode antar-pulsa/kuadratur.

### Perbedaan dengan laporan (D11/D12 vs D2/D3)

Laporan menyebut encoder terhubung ke pin external interrupt `D2`/`D3`.
Wiring repo lama dan firmware ini memakai `D11`/`D12` dengan Pin Change
Interrupt. Pilih salah satu:

1. **Pertahankan wiring lama** → perbarui kalimat di laporan (Subbab 2.3 & 3.1)
   menjadi D11/D12 (PCINT), lalu gunakan repo ini apa adanya.
2. **Pindahkan kabel ke D2/D3** → ubah `encoders.cpp` agar memakai
   `attachInterrupt(digitalPinToInterrupt(...), ..., FALLING)` dan sesuaikan
   `config.h` (`PIN_ENC_LEFT=2`, `PIN_ENC_RIGHT=3`).

## 3. Catu Daya

Sesuai laporan:

- Baterai Li-Ion 2S 7,2 V (2 sel 18650 seri) sebagai sumber utama.
- Boost converter MT3608 diatur ke 9 V → pin `VIN` Arduino Uno.
- **Semua GND disatukan** (Arduino, TB6612FNG, encoder, baterai, boost).
- Pisahkan jalur daya motor (`VM`) dari jalur logika 5 V untuk mengurangi
  noise saat motor berakselerasi.

## 4. Catatan Keselamatan Pengujian

- Motor akan langsung berputar saat perintah `OPEN`, `STEP`, atau `RUN`
  diterima. Pastikan roda tidak menghalangi benda lain.
- Dalam mode `RUN` (kontinu), motor terus berputar sampai perintah `STOP`
  dikirim, kabel serial terputus dan firmware di-reset, atau daya dimatikan.
  Tekan tombol reset Arduino / putuskan daya bila terjadi kondisi darurat.
- Saat menguji gangguan mekanis (Bab 3.5), tahan poros/roda dengan aman;
  jangan sampai jari masuk ke gearbox.
