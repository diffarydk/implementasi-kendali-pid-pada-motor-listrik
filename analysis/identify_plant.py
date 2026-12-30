#!/usr/bin/env python3
"""Identifikasi plant orde satu dari step response open-loop (opsional, Subbab 2.2).

Model: y(t) = K * pwm * (1 - exp(-(t - t0)/tau))
- y_ss = rata-rata 20 sampel terakhir
- tau  = waktu mencapai 63,2% y_ss
- K    = y_ss / PWM  [RPM per satuan PWM]

Output: results/bab3_2_identifikasi_plant.csv & .md
"""

from __future__ import annotations

import argparse
import math
import sys
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(HERE))

try:  # hindari UnicodeEncodeError saat output dialihkan di Windows (cp1252)
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")
except Exception:  # noqa: BLE001
    pass

from load_data import collect_csv, load_log, meta_int, time_seconds  # noqa: E402
from metrics import first_crossing_time, steady_state  # noqa: E402


def fmt_id(value: float, digits: int = 4, dash: str = "—") -> str:
    if value is None or not math.isfinite(value):
        return dash
    return f"{value:.{digits}f}".replace(".", ",")


def identify(inputs: list[str], yss_samples: int = 20, pwm_override: int | None = None) -> list[dict]:
    rows: list[dict] = []
    for path in collect_csv(inputs):
        df, meta = load_log(path)
        mode = meta.get("MODE", "").upper()
        if mode and mode not in ("OPEN", "OPEN_LOOP"):
            print(f"[lewati] {path.name}: MODE={mode} bukan open-loop")
            continue

        t = time_seconds(df).to_numpy()
        t0 = float(t[0])

        for side, col, meta_key in (("Kiri", "rpm_l", "PWM_L"), ("Kanan", "rpm_r", "PWM_R")):
            pwm = int(pwm_override) if pwm_override is not None else meta_int(meta, meta_key, 0)
            if pwm <= 0:
                continue

            y = df[col].to_numpy(dtype=float)
            yss, yss_std = steady_state(y, yss_samples)
            if not math.isfinite(yss) or yss <= 0:
                rows.append(
                    {
                        "file": path.name,
                        "label": path.stem,
                        "side": side,
                        "pwm": pwm,
                        "yss_rpm": yss,
                        "yss_std_rpm": yss_std,
                        "tau_s": math.nan,
                        "K_rpm_per_pwm": math.nan,
                        "r2": math.nan,
                    }
                )
                continue

            t63 = first_crossing_time(t, y, 0.632 * yss)
            tau = (t63 - t0) if math.isfinite(t63) else math.nan

            # R^2 model orde satu tanpa dead time
            y_hat = yss * (1.0 - np.exp(-(t - t0) / tau)) if math.isfinite(tau) and tau > 0 else np.full_like(y, yss)
            ss_res = float(np.sum((y - y_hat) ** 2))
            ss_tot = float(np.sum((y - np.mean(y)) ** 2))
            r2 = 1.0 - ss_res / ss_tot if ss_tot > 0 else math.nan

            rows.append(
                {
                    "file": path.name,
                    "label": path.stem,
                    "side": side,
                    "pwm": pwm,
                    "yss_rpm": yss,
                    "yss_std_rpm": yss_std,
                    "tau_s": tau,
                    "K_rpm_per_pwm": yss / pwm,
                    "r2": r2,
                }
            )
    return rows


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "input",
        nargs="*",
        default=[str(ROOT / "data" / "bab3_2_openloop")],
        help="Folder/file CSV open-loop (default: data/bab3_2_openloop)",
    )
    parser.add_argument("--pwm", type=int, default=None, help="Paksa nilai PWM untuk semua file")
    parser.add_argument("--yss-samples", type=int, default=20)
    parser.add_argument("--results-dir", type=Path, default=ROOT / "results")
    args = parser.parse_args()

    inputs = args.input if args.input else [str(ROOT / "data" / "bab3_2_openloop")]
    rows = identify(inputs, yss_samples=args.yss_samples, pwm_override=args.pwm)
    if not rows:
        print("Tidak ada log open-loop untuk diidentifikasi.")
        return 1

    args.results_dir.mkdir(parents=True, exist_ok=True)
    csv_path = args.results_dir / "bab3_2_identifikasi_plant.csv"
    pd.DataFrame(rows).to_csv(csv_path, index=False)

    md = [
        "# Identifikasi Plant Orde Satu dari Step Open-Loop",
        "",
        "Model: $G(s) = K/(\\tau s + 1)$ dengan $K = y_{ss}/PWM$ (RPM per satuan PWM) "
        "dan $\\tau$ = waktu mencapai 63,2% $y_{ss}$.",
        "",
        "| File | Motor | PWM | $y_{ss}$ ± σ (RPM) | $\\tau$ (s) | $K$ (RPM/PWM) | $R^2$ |",
        "|---|---|---:|---:|---:|---:|---:|",
    ]
    for r in rows:
        md.append(
            "| {label} | {side} | {pwm} | {yss} ± {std} | {tau} | {k} | {r2} |".format(
                label=r["label"],
                side=r["side"],
                pwm=r["pwm"],
                yss=fmt_id(r["yss_rpm"], 2),
                std=fmt_id(r["yss_std_rpm"], 2),
                tau=fmt_id(r["tau_s"], 4),
                k=fmt_id(r["K_rpm_per_pwm"], 4),
                r2=fmt_id(r["r2"], 4),
            )
        )
    md.append("")
    md_path = args.results_dir / "bab3_2_identifikasi_plant.md"
    md_path.write_text("\n".join(md), encoding="utf-8")

    print(md_path.read_text(encoding="utf-8"))
    print(f"Tersimpan: {csv_path}")
    print(f"Tersimpan: {md_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
