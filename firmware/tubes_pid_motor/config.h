#pragma once

#include <Arduino.h>

// ============================================================
// KONFIGURASI HARDWARE
// Mapping pin mengikuti wiring repo lama (1/1.ino).
// ============================================================

// Motor kiri  - channel A TB6612FNG
constexpr uint8_t PIN_PWMA = 5;
constexpr uint8_t PIN_AIN1 = 7;
constexpr uint8_t PIN_AIN2 = 8;

// Motor kanan - channel B TB6612FNG
constexpr uint8_t PIN_PWMB = 6;
constexpr uint8_t PIN_BIN1 = 9;
constexpr uint8_t PIN_BIN2 = 10;

// Standby driver
constexpr uint8_t PIN_STBY = 4;

// Balik polaritas motor bila arah putaran terbalik saat pengujian
constexpr bool INVERT_LEFT = false;
constexpr bool INVERT_RIGHT = false;

// ============================================================
// ENCODER
// Default: pin D11 (PB3) dan D12 (PB4) dengan Pin Change Interrupt 0.
// Kalibrasi PPR mengikuti repo lama (jumlah pulsa falling-edge
// channel A per satu putaran poros output).
// ============================================================

constexpr uint8_t PIN_ENC_LEFT = 11;
constexpr uint8_t PIN_ENC_RIGHT = 12;

constexpr float ENCODER_PPR_LEFT = 25.30f;
constexpr float ENCODER_PPR_RIGHT = 26.20f;

// Penyaring pulsa palsu (EMI motor / pantulan kontak). Pulsa dengan jarak
// < ENCODER_GLITCH_US dari pulsa sah terakhir diabaikan. 3 ms masih
// memungkinkan laju 333 pulsa/s (jauh di atas laju pulsa motor saat uji).
constexpr uint32_t ENCODER_GLITCH_US = 3000;

// ============================================================
// PERIODE PENCUPLIKAN
// 100 ms = 10 Hz, sesuai catatan dt = 100 ms pada tabel laporan.
// Timer1 CTC dipakai untuk tick kontrol (tidak bentrok dengan PWM D5/D6).
// ============================================================

constexpr uint16_t SAMPLE_TIME_MS = 100;
constexpr float SAMPLE_TIME_S = 0.1f;

// Timer1: 16 MHz / 1024 = 15625 Hz -> 1563 tick = 100,032 ms
constexpr uint16_t TIMER1_OCR1A = 1562;

// ============================================================
// BATAS OPERASI / DEFAULT
// ============================================================

constexpr uint32_t SERIAL_BAUD = 115200;
constexpr uint32_t DEFAULT_OPEN_DURATION_MS = 5000;
constexpr uint32_t DEFAULT_STEP_DURATION_MS = 8000;
constexpr uint32_t MIN_DURATION_MS = 500;
constexpr uint32_t MAX_DURATION_MS = 120000;

constexpr float PWM_MIN_F = 0.0f;
constexpr float PWM_MAX_F = 255.0f;
constexpr float MAX_SETPOINT_RPM = 1000.0f;

// ============================================================
// PENYARING PENGUKURAN KECEPATAN
// Tujuan: meredam kuantisasi 1 pulsa = ~24 RPM per 100 ms dan
// menolak lonjakan RPM yang tidak mungkin secara fisik (noise).
// ============================================================

// Filter lolos-rendah EMA: rpm_f = rpm_f + alpha * (rpm_ukur - rpm_f)
constexpr float RPM_FILTER_ALPHA = 0.5f;

// Batas plausibilitas: kecepatan poros output motor uji tidak mungkin
// melebihi nilai ini (RPM) atau melonjak melebihi selisih ini per 100 ms.
constexpr float RPM_MAX_PLAUSIBLE = 350.0f;
constexpr float RPM_MAX_STEP = 200.0f;
