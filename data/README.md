# Data Pengujian

Folder ini menyimpan log CSV mentah hasil firmware (format di `docs/PROTOCOL.md`).

```text
data/
├── bab3_2_openloop/      pwm_026.csv, pwm_064.csv, pwm_128.csv, pwm_191.csv, pwm_255.csv
├── bab3_3_step/          00_openloop_pwm110.csv, 01_variasi1_p.csv,
│                         02_variasi2_pi_osilasi.csv, 03_variasi3_pi_optimal.csv
└── bab3_5_disturbance/   disturbance.csv (atau nama lain)
```

- File dibuat otomatis oleh `tools/run_openloop.py`, `tools/run_step.py`, dan
  `tools/run_disturbance.py`.
- Menjalankan ulang skrip akan **menimpa** file dengan nama yang sama.
  Arsipkan folder/hasil run sebelumnya bila ingin menyimpan beberapa repetisi
  (misalnya `data/bab3_3_step/run1/`, `run2/`) lalu arahkan skrip analisis ke
  folder tersebut.
- Jangan mengedit baris metadata `# ...` atau header `t_ms,...`; skrip analisis
  membutuhkannya.
- Log boleh berisi baris banner di awal dan `RUN_DONE`/`READY` di akhir;
  `analysis/load_data.py` tetap bisa membacanya.

## Catatan Run Aktual (COM5)

- `bab3_5_disturbance/disturbance.csv`: gain Kp=2, Ki=0.8, Kd=0, SP=55 RPM,
  warm-up 20 s, `--auto-hold 3`. Penanda `MARK end` tercatat di t=26,8 s,
  tetapi pelepasan fisik gangguan terlambat ±2,4 s; dari respons (RPM kanan
  melonjak 44→79 RPM dan PWM turun) pelepasan aktual pada t≈29,2 s. Analisis
  dijalankan dengan `--end-ms 29200` agar waktu lepas dan recovery akurat.
- Noise pengukuran ±8–10 RPM (kuantisasi 1 pulsa ≈ 22–24 RPM per 100 ms setelah
  filter EMA) lebih besar daripada pita ±5% SP (±2,75 RPM), sehingga recovery
  berbasis sampel mentah sangat dipengaruhi noise.
