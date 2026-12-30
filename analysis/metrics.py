"""Metrik respons transien untuk data 10 Hz / simulasi.

Definisi yang dipakai (konsisten dengan tabel laporan):
- y_ss          : rata-rata `yss_samples` sampel terakhir (hardware) atau
                  nilai akhir teoretis (simulasi).
- Td            : waktu pertama kali y mencapai 50% dari y_ss.
- Tr            : waktu 10% -> 90% dari y_ss (interpolasi linear antar sampel).
- Tp            : waktu puncak pertama bila terjadi overshoot terhadap y_ss.
- Mp (thd y_ss) : (puncak - y_ss) / y_ss * 100, minimum 0.
- Mp (thd SP)   : (puncak - SP) / SP * 100, minimum 0.
- Ts (band)     : sampel terakhir di luar pita center*(1 +/- band);
                  Ts = waktu sampel pertama setelahnya yang tetap di dalam pita.
                  Bernilai NaN bila di akhir rekaman masih di luar pita.
- e_ss          : |SP - y_ss| / SP * 100.
"""

from __future__ import annotations

import math
from typing import Optional

import numpy as np


def steady_state(y, n: int = 20) -> tuple[float, float]:
    """Rata-rata dan simpangan baku (ddof=1) dari n sampel terakhir."""
    arr = np.asarray(y, dtype=float)
    if arr.size == 0:
        return math.nan, math.nan
    n = max(1, min(int(n), int(arr.size)))
    tail = arr[-n:]
    mean = float(np.mean(tail))
    std = float(np.std(tail, ddof=1)) if tail.size > 1 else 0.0
    return mean, std


def first_crossing_time(t: np.ndarray, y: np.ndarray, level: float) -> float:
    """Waktu pertama y(t) >= level dengan interpolasi linear antar sampel."""
    if t.size == 0 or y.size == 0:
        return math.nan
    if not math.isfinite(level):
        return math.nan

    if y[0] >= level:
        return float(t[0])

    idx = np.flatnonzero(y >= level)
    if idx.size == 0:
        return math.nan

    i = int(idx[0])
    y0, y1 = float(y[i - 1]), float(y[i])
    if y1 == y0:
        return float(t[i])

    frac = (level - y0) / (y1 - y0)
    frac = min(1.0, max(0.0, frac))
    return float(t[i - 1] + frac * (t[i] - t[i - 1]))


def delay_time(t, y, yss: float) -> float:
    if not math.isfinite(yss) or yss <= 0.0:
        return math.nan
    return first_crossing_time(np.asarray(t, float), np.asarray(y, float), 0.5 * yss)


def rise_time(t, y, yss: float) -> float:
    if not math.isfinite(yss) or yss <= 0.0:
        return math.nan
    t_arr = np.asarray(t, float)
    y_arr = np.asarray(y, float)
    t10 = first_crossing_time(t_arr, y_arr, 0.10 * yss)
    t90 = first_crossing_time(t_arr, y_arr, 0.90 * yss)
    if not math.isfinite(t10) or not math.isfinite(t90):
        return math.nan
    return float(t90 - t10)


def settling_time(t, y, center: float, band: float) -> float:
    """Waktu penetapan: sampel terakhir di luar pita -> sampel pertama setelahnya."""
    if not math.isfinite(center) or center == 0.0:
        return math.nan

    t_arr = np.asarray(t, float)
    y_arr = np.asarray(y, float)
    if t_arr.size == 0:
        return math.nan

    lo = center * (1.0 - band)
    hi = center * (1.0 + band)
    outside = np.flatnonzero((y_arr < lo) | (y_arr > hi))

    if outside.size == 0:
        return float(t_arr[0])

    last_out = int(outside[-1])
    if last_out >= t_arr.size - 1:
        return math.nan
    return float(t_arr[last_out + 1])


def compute_step_metrics(
    t,
    y,
    setpoint: float,
    yss_samples: int = 20,
    yss: Optional[float] = None,
) -> dict[str, float]:
    """Hitung seluruh metrik respons step untuk satu sinyal.

    Jika `yss` diberikan (mis. nilai akhir teoretis simulasi), nilai itu yang
    dipakai sebagai y_ss; jika tidak, y_ss = rata-rata yss_samples terakhir.
    """
    t_arr = np.asarray(t, dtype=float)
    y_arr = np.asarray(y, dtype=float)

    if yss is None:
        yss_mean, yss_std = steady_state(y_arr, yss_samples)
    else:
        yss_mean = float(yss)
        yss_std = 0.0

    result = {
        "yss_mean": yss_mean,
        "yss_std": yss_std,
        "td_s": math.nan,
        "tr_s": math.nan,
        "tp_s": math.nan,
        "peak_rpm": math.nan,
        "peak_time_s": math.nan,
        "ts5_yss_s": math.nan,
        "ts5_sp_s": math.nan,
        "ts2_sp_s": math.nan,
        "ts2_yss_s": math.nan,
        "mp_yss_pct": math.nan,
        "mp_sp_pct": math.nan,
        "ess_pct": math.nan,
    }

    if t_arr.size == 0 or y_arr.size == 0:
        return result

    if not math.isfinite(yss_mean) or yss_mean <= 0.0:
        return result

    result["td_s"] = delay_time(t_arr, y_arr, yss_mean)
    result["tr_s"] = rise_time(t_arr, y_arr, yss_mean)

    peak_idx = int(np.argmax(y_arr))
    peak = float(y_arr[peak_idx])
    peak_time = float(t_arr[peak_idx])
    result["peak_rpm"] = peak
    result["peak_time_s"] = peak_time

    overshoot = peak > yss_mean * (1.0 + 1e-9)
    result["mp_yss_pct"] = max(0.0, (peak - yss_mean) / yss_mean * 100.0)
    if overshoot:
        result["tp_s"] = peak_time

    result["ts5_yss_s"] = settling_time(t_arr, y_arr, yss_mean, 0.05)
    result["ts2_yss_s"] = settling_time(t_arr, y_arr, yss_mean, 0.02)

    if math.isfinite(setpoint) and setpoint > 0.0:
        result["mp_sp_pct"] = max(0.0, (peak - setpoint) / setpoint * 100.0)
        result["ess_pct"] = abs(setpoint - yss_mean) / setpoint * 100.0
        result["ts5_sp_s"] = settling_time(t_arr, y_arr, setpoint, 0.05)
        result["ts2_sp_s"] = settling_time(t_arr, y_arr, setpoint, 0.02)

    return result
