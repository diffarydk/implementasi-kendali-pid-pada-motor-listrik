#!/usr/bin/env python3
"""Analisis Bab 3.3 — Perbandingan step response closed-loop (dan open-loop).

Input: folder/file CSV hasil perintah `STEP` / `RUN` / `OPEN` PWM 110.
Output:
- results/bab3_3_step_metrics.csv & .md
- figures/bab3_3_step_response.png
"""

from __future__ import annotations

import argparse
import math
import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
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

from load_data import collect_csv, load_log, meta_float, time_seconds  # noqa: E402
from metrics import compute_step_metrics, steady_state  # noqa: E402


def fmt_id(value: float, digits: int = 2, dash: str = "—") -> str:
    if value is None or not math.isfinite(value):
        return dash
    return f"{value:.{digits}f}".replace(".", ",")


def analyze_step(inputs: list[str], yss_samples: int = 20, setpoint_override: float | None = None):
    files = collect_csv(inputs)
    rows: list[dict] = []
    series: list[dict] = []

    for path in files:
        df, meta = load_log(path)
        mode = meta.get("MODE", "").upper() or "UNKNOWN"

        sp_meta = meta_float(meta, "SETPOINT", math.nan)
        if setpoint_override is not None:
            sp = float(setpoint_override)
        elif math.isfinite(sp_meta) and sp_meta > 0.0:
            sp = sp_meta
        else:
            # Open-loop tidak punya setpoint; laporan memakai acuan 55 RPM
            sp = 55.0

        kp = meta_float(meta, "KP", 0.0)
        ki = meta_float(meta, "KI", 0.0)
        kd = meta_float(meta, "KD", 0.0)

        t = time_seconds(df).to_numpy()
        label = path.stem

        for side, col_rpm, col_pwm in (("Kiri", "rpm_l", "pwm_l"), ("Kanan", "rpm_r", "pwm_r")):
            m = compute_step_metrics(t, df[col_rpm].to_numpy(), sp, yss_samples=yss_samples)
            rows.append(
                {
                    "file": path.name,
                    "label": label,
                    "mode": mode,
                    "setpoint_rpm": sp,
                    "kp": kp,
                    "ki": ki,
                    "kd": kd,
                    "side": side,
                    **m,
                }
            )

        series.append(
            {
                "label": label,
                "t": t,
                "rpm_l": df["rpm_l"].to_numpy(),
                "rpm_r": df["rpm_r"].to_numpy(),
                "pwm_l": df["pwm_l"].to_numpy(),
                "pwm_r": df["pwm_r"].to_numpy(),
            }
        )

    return rows, series


def write_results(rows: list[dict], results_dir: Path) -> tuple[Path, Path]:
    results_dir.mkdir(parents=True, exist_ok=True)

    csv_path = results_dir / "bab3_3_step_metrics.csv"
    pd.DataFrame(rows).to_csv(csv_path, index=False)

    md = [
        "# Bab 3.3 — Perbandingan Step Response",
        "",
        "y_ss = rata-rata 20 sampel terakhir (± simpangan baku). "
        "Td = 50% y_ss; Tr = 10–90% y_ss; Mp dihitung terhadap y_ss dan terhadap SP; "
        "e_ss dihitung terhadap SP. Nilai — berarti tidak tercapai.",
        "",
    ]

    for side in ("Kiri", "Kanan"):
        side_rows = [r for r in rows if r["side"] == side]
        md += [
            f"## Motor {side}",
            "",
            "| File | Mode | $K_p$ | $K_i$ | $K_d$ | $y_{ss} \\pm \\sigma$ (RPM) | $T_d$ (s) | $T_r$ (s) | $T_p$ (s) / Puncak (RPM) | $T_s$ ±5% $y_{ss}$ (s) | $T_s$ ±5% SP (s) | $M_p$ thd $y_{ss}$ / SP (%) | $e_{ss}$ thd SP (%) |",
            "|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|",
        ]
        for r in side_rows:
            tp_text = (
                f"{fmt_id(r['tp_s'], 2)} ({fmt_id(r['peak_rpm'])})"
                if math.isfinite(r["tp_s"])
                else f"— ({fmt_id(r['peak_rpm'])})"
            )
            md.append(
                "| {label} | {mode} | {kp} | {ki} | {kd} | {yss} ± {std} | {td} | {tr} | {tp} | {ts5y} | {ts5s} | {mpy} / {mps} | {ess} |".format(
                    label=r["label"],
                    mode=r["mode"],
                    kp=fmt_id(r["kp"], 2),
                    ki=fmt_id(r["ki"], 2),
                    kd=fmt_id(r["kd"], 3),
                    yss=fmt_id(r["yss_mean"]),
                    std=fmt_id(r["yss_std"]),
                    td=fmt_id(r["td_s"], 3),
                    tr=fmt_id(r["tr_s"], 3),
                    tp=tp_text,
                    ts5y=fmt_id(r["ts5_yss_s"], 2),
                    ts5s=fmt_id(r["ts5_sp_s"], 2),
                    mpy=fmt_id(r["mp_yss_pct"], 2),
                    mps=fmt_id(r["mp_sp_pct"], 2),
                    ess=fmt_id(r["ess_pct"], 2),
                )
            )
        md.append("")

    md_path = results_dir / "bab3_3_step_metrics.md"
    md_path.write_text("\n".join(md), encoding="utf-8")
    return csv_path, md_path


def plot_step(series: list[dict], fig_dir: Path) -> Path:
    fig_dir.mkdir(parents=True, exist_ok=True)
    fig, axes = plt.subplots(2, 2, figsize=(12, 8), sharex=True)

    for s in series:
        t = s["t"]
        label = s["label"]
        axes[0, 0].plot(t, s["rpm_l"], linewidth=1.6, label=label)
        axes[0, 1].plot(t, s["rpm_r"], linewidth=1.6, label=label)
        axes[1, 0].plot(t, s["pwm_l"], linewidth=1.4, label=label)
        axes[1, 1].plot(t, s["pwm_r"], linewidth=1.4, label=label)

    axes[0, 0].set_title("RPM Motor Kiri")
    axes[0, 1].set_title("RPM Motor Kanan")
    axes[1, 0].set_title("PWM Motor Kiri")
    axes[1, 1].set_title("PWM Motor Kanan")

    for ax in axes[1, :]:
        ax.set_xlabel("Waktu (s)")
    for ax in axes[0, :]:
        ax.set_ylabel("Kecepatan (RPM)")
    for ax in axes[1, :]:
        ax.set_ylabel("PWM (0–255)")

    for ax in axes.flat:
        ax.grid(True, alpha=0.35)

    handles, labels = axes[0, 0].get_legend_handles_labels()
    if handles:
        axes[0, 1].legend(handles, labels, fontsize=7, loc="best")
    fig.suptitle("Perbandingan Respons Step — Bab 3.3", fontsize=13)
    fig.tight_layout(rect=[0, 0, 1, 0.96])
    out = fig_dir / "bab3_3_step_response.png"
    fig.savefig(out, dpi=160)
    plt.close(fig)
    return out


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "input",
        nargs="*",
        default=[str(ROOT / "data" / "bab3_3_step")],
        help="Folder/file CSV hasil STEP/OPEN (default: data/bab3_3_step)",
    )
    parser.add_argument("--yss-samples", type=int, default=20, help="Jumlah sampel terakhir untuk y_ss (default 20)")
    parser.add_argument("--setpoint", type=float, default=None, help="Paksa setpoint RPM untuk semua log")
    parser.add_argument("--results-dir", type=Path, default=ROOT / "results")
    parser.add_argument("--fig-dir", type=Path, default=ROOT / "figures")
    args = parser.parse_args()

    inputs = args.input if args.input else [str(ROOT / "data" / "bab3_3_step")]
    files = collect_csv(inputs)
    if not files:
        print("Tidak ada file CSV. Jalankan tools/run_step.py dulu.")
        return 1

    rows, series = analyze_step(inputs, yss_samples=args.yss_samples, setpoint_override=args.setpoint)
    csv_path, md_path = write_results(rows, args.results_dir)
    fig_path = plot_step(series, args.fig_dir)

    print(md_path.read_text(encoding="utf-8"))
    print(f"Tersimpan: {csv_path}")
    print(f"Tersimpan: {md_path}")
    print(f"Tersimpan: {fig_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
