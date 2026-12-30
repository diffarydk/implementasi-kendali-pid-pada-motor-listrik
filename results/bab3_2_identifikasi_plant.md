# Identifikasi Plant Orde Satu dari Step Open-Loop

Model: $G(s) = K/(\tau s + 1)$ dengan $K = y_{ss}/PWM$ (RPM per satuan PWM) dan $\tau$ = waktu mencapai 63,2% $y_{ss}$.

| File | Motor | PWM | $y_{ss}$ ± σ (RPM) | $\tau$ (s) | $K$ (RPM/PWM) | $R^2$ |
|---|---|---:|---:|---:|---:|---:|
| pwm_026 | Kiri | 26 | 0,00 ± 0,00 | — | — | — |
| pwm_026 | Kanan | 26 | 0,00 ± 0,00 | — | — | — |
| pwm_064 | Kiri | 64 | 0,00 ± 0,00 | — | — | — |
| pwm_064 | Kanan | 64 | 0,00 ± 0,00 | — | — | — |
| pwm_128 | Kiri | 128 | 61,38 ± 7,92 | 0,1909 | 0,4795 | 0,6777 |
| pwm_128 | Kanan | 128 | 76,22 ± 5,48 | 0,2483 | 0,5955 | 0,8450 |
| pwm_191 | Kiri | 191 | 90,48 ± 5,33 | 0,1729 | 0,4737 | 0,8843 |
| pwm_191 | Kanan | 191 | 107,78 ± 4,53 | 0,2199 | 0,5643 | 0,9109 |
| pwm_255 | Kiri | 255 | 119,76 ± 2,90 | 0,1967 | 0,4697 | 0,9828 |
| pwm_255 | Kanan | 255 | 142,82 ± 4,31 | 0,1824 | 0,5601 | 0,9730 |
