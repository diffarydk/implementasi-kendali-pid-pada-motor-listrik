# Bab 3.3 — Perbandingan Step Response

y_ss = rata-rata 20 sampel terakhir (± simpangan baku). Td = 50% y_ss; Tr = 10–90% y_ss; Mp dihitung terhadap y_ss dan terhadap SP; e_ss dihitung terhadap SP. Nilai — berarti tidak tercapai.

## Motor Kiri

| File | Mode | $K_p$ | $K_i$ | $K_d$ | $y_{ss} \pm \sigma$ (RPM) | $T_d$ (s) | $T_r$ (s) | $T_p$ (s) / Puncak (RPM) | $T_s$ ±5% $y_{ss}$ (s) | $T_s$ ±5% SP (s) | $M_p$ thd $y_{ss}$ / SP (%) | $e_{ss}$ thd SP (%) |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 00_openloop_pwm110 | OPEN | 0,00 | 0,00 | 0,000 | 55,80 ± 7,81 | 0,118 | 0,400 | 0,60 (77,08) | — | — | 38,13 / 40,15 | 1,46 |
| 01_variasi1_p | STEP | 2,00 | 0,00 | 0,000 | 26,07 ± 6,03 | 0,055 | 0,088 | 4,20 (41,72) | — | — | 60,04 / 0,00 | 52,60 |
| 02_variasi2_pi_osilasi | STEP | 2,00 | 0,80 | 0,000 | 49,97 ± 7,89 | 0,144 | 1,702 | 7,80 (63,13) | — | 7,90 | 26,35 / 14,78 | 9,15 |
| 03_variasi3_pi_optimal | STEP | 2,00 | 0,20 | 0,000 | 34,85 ± 6,70 | 0,049 | 0,078 | 5,60 (49,21) | — | — | 41,19 / 0,00 | 36,63 |

## Motor Kanan

| File | Mode | $K_p$ | $K_i$ | $K_d$ | $y_{ss} \pm \sigma$ (RPM) | $T_d$ (s) | $T_r$ (s) | $T_p$ (s) / Puncak (RPM) | $T_s$ ±5% $y_{ss}$ (s) | $T_s$ ±5% SP (s) | $M_p$ thd $y_{ss}$ / SP (%) | $e_{ss}$ thd SP (%) |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 00_openloop_pwm110 | OPEN | 0,00 | 0,00 | 0,000 | 66,54 ± 9,61 | 0,176 | 0,312 | 6,90 (90,05) | — | — | 35,33 / 63,73 | 20,98 |
| 01_variasi1_p | STEP | 2,00 | 0,00 | 0,000 | 26,32 ± 12,96 | 0,057 | 0,092 | 2,00 (47,33) | 7,80 | — | 79,79 / 0,00 | 52,14 |
| 02_variasi2_pi_osilasi | STEP | 2,00 | 0,80 | 0,000 | 50,36 ± 8,42 | 0,120 | 2,799 | 5,90 (68,08) | — | — | 35,18 / 23,78 | 8,43 |
| 03_variasi3_pi_optimal | STEP | 2,00 | 0,20 | 0,000 | 39,44 ± 8,18 | 0,057 | 0,095 | 7,60 (59,81) | 7,90 | — | 51,64 / 8,75 | 28,29 |
