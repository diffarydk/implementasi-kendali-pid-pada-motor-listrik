# Simulasi Bab 2.4 — Respons Step Plant Orde Satu

Model: $G(s) = 1/(0.2s + 1)$, pengendali $C(s) = K_p + K_i/s + K_d s$, setpoint 100 RPM.

| Variasi | $K_p$ | $K_i$ | $K_d$ | $T_d$ (s) | $T_r$ (s) | $T_p$ (s) | $T_s$ ±2% SP (s) | $M_p$ (%) | $e_{ss}$ (%) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Variasi 1 (Hanya P) | 2,0 | 0,0 | 0,00 | 0,046 | 0,146 | — | — | 0,00 | 33,33 |
| Variasi 2 (PI Agresif) | 1,0 | 25,0 | 0,00 | 0,075 | 0,119 | 0,268 | 0,709 | 23,44 | 0,00 |
| Variasi 3 (PID Optimal) | 1,8 | 18,0 | 0,05 | 0,062 | 0,178 | 0,365 | 0,600 | 7,82 | 0,00 |

Catatan definisi metrik: $T_d$ = waktu mencapai 50% $y_{ss}$; $T_r$ = waktu 10%–90% $y_{ss}$; $M_p$ dihitung terhadap $y_{ss}$; $T_s$ = kriteria ±2% terhadap setpoint (target Subbab 1.2); nilai — berarti tidak tercapai/tidak terdefinisi.
