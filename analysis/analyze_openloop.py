#!/usr/bin/env python3
"""Analisis Bab 3.2 — Karakteristik open-loop (PWM vs RPM).

Input: folder/file CSV hasil perintah `OPEN` (atau `OPEN <pwm_l> <pwm_r> <durasi>`).
Output:
- results/bab3_2_openloop_metrics.csv & .md
- figures/bab3_2_openloop_karakteristik.png
- figures/bab3_2_openloop_step_pwm128.png (bila log PWM 128 tersedia)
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

from load_data import collect_csv, load_log, meta_int, time_seconds  # noqa: E402
from metrics import steady_state  # noqa: E402


def fmt_id(value: float, digits: int = 2, dash: str = "—") -> str:
    if value is None or not math.isfinite(value):
        return dash
    return f"{value:.{digits}f}".replace(".", ",")


def analyze_openloop(paths: list[Path], yss_samples: int = 20) -> list[dict]:
    rows: list[dict] = []
    for path in paths:
        df, meta = load_log(path)
        mode = meta.get("MODE", "").upper()
        if mode and mode not in ("OPEN", "OPEN_LOOP"):
            print(f"[lewati] {path.name}: MODE={mode} bukan open-loop")
            continue

        pwm_l = meta_int(meta, "PWM_L", int(round(float(df["pwm_l"].iloc[0]))))
        pwm_r = meta_int(meta, "PWM_R", int(round(float(df["pwm_r"].iloc[0]))))

        yss_l, std_l = steady_state(df["rpm_l"], yss_samples)
        yss_r, std_r = steady_state(df["rpm_r"], yss_samples)
        delta = yss_r - yss_l
        delta_pct = (delta / yss_l * 100.0) if yss_l > 0 else math.nan

        rows.append(
            {
                "file": path.name,
                "path": str(path),
                "pwm_l": pwm_l,
                "pwm_r": pwm_r,
                "rpm_l_mean": yss_l,
                "rpm_l_std": std_l,
                "rpm_r_mean": yss_r,
                "rpm_r_std": std_r,
                "delta_rpm": delta,
                "delta_pct": delta_pct,
                "n_samples": int(len(df)),
            }
        )

    rows.sort(key=lambda r: (r["pwm_l"], r["pwm_r"], r["file"]))
    return rows


def write_results(rows: list[dict], results_dir: Path) -> tuple[Path, Path]:
    results_dir.mkdir(parents=True, exist_ok=True)

    csv_path = results_dir / "bab3_2_openloop_metrics.csv"
    csv_rows = [{k: v for k, v in r.items() if k != "path"} for r in rows]
    pd.DataFrame(csv_rows).to_csv(csv_path, index=False)

    md = [
        "# Bab 3.2 — Karakteristik Open-Loop (PWM vs Output)",
        "",
        f"Rata-rata dan simpangan baku dihitung dari 20 sampel terakhir tiap rekaman.",
        "",
        "| No | File | PWM L | PWM R | RPM Kiri (μ ± σ) | RPM Kanan (μ ± σ) | Selisih (RPM) | Selisih (%) |",
        "|---:|---|---:|---:|---:|---:|---:|---:|",
    ]
    for i, r in enumerate(rows, start=1):
        md.append(
            "| {i} | {f} | {pl} | {pr} | {yl} ± {sl} | {yr} ± {sr} | {d} | {dp} |".format(
                i=i,
                f=r["file"],
                pl=r["pwm_l"],
                pr=r["pwm_r"],
                yl=fmt_id(r["rpm_l_mean"]),
                sl=fmt_id(r["rpm_l_std"]),
                yr=fmt_id(r["rpm_r_mean"]),
                sr=fmt_id(r["rpm_r_std"]),
                d=fmt_id(r["delta_rpm"]),
                dp=fmt_id(r["delta_pct"]),
            )
        )
    md += [
        "",
        "Selisih (%) = (RPM kanan − RPM kiri) / RPM kiri × 100. "
        "Tegangan terminal tetap diukur manual dengan multimeter.",
        "",
    ]
    md_path = results_dir / "bab3_2_openloop_metrics.md"
    md_path.write_text("\n".join(md), encoding="utf-8")
    return csv_path, md_path


def plot_characteristic(rows: list[dict], fig_dir: Path) -> Path:
    fig_dir.mkdir(parents=True, exist_ok=True)
    pwm_l = np.array([r["pwm_l"] for r in rows], dtype=float)
    pwm_r = np.array([r["pwm_r"] for r in rows], dtype=float)
    yl = np.array([r["rpm_l_mean"] for r in rows], dtype=float)
    yr = np.array([r["rpm_r_mean"] for r in rows], dtype=float)
    sl = np.array([r["rpm_l_std"] for r in rows], dtype=float)
    sr = np.array([r["rpm_r_std"] for r in rows], dtype=float)

    order_l = np.argsort(pwm_l)
    order_r = np.argsort(pwm_r)

    fig, ax = plt.subplots(figsize=(8.5, 5))
    ax.errorbar(
        pwm_l[order_l],
        yl[order_l],
        yerr=sl[order_l],
        marker="o",
        capsize=3,
        linewidth=1.8,
        label="Motor kiri",
    )
    ax.errorbar(
        pwm_r[order_r],
        yr[order_r],
        yerr=sr[order_r],
        marker="s",
        capsize=3,
        linewidth=1.8,
        label="Motor kanan",
    )
    ax.set_xlabel("PWM (0–255)")
    ax.set_ylabel("Kecepatan steady-state (RPM)")
    ax.set_title("Karakteristik Kecepatan Motor terhadap PWM (Open-Loop)")
    ax.grid(True, alpha=0.35)
    ax.legend()
    fig.tight_layout()
    out = fig_dir / "bab3_2_openloop_karakteristik.png"
    fig.savefig(out, dpi=160)
    plt.close(fig)
    return out


def plot_step(path: Path, fig_dir: Path) -> Path:
    df, meta = load_log(path)
    t = time_seconds(df)
    pwm_l = meta_int(meta, "PWM_L", 0)
    pwm_r = meta_int(meta, "PWM_R", 0)

    fig, ax = plt.subplots(figsize=(8.5, 5))
    ax.plot(t, df["rpm_l"], linewidth=1.8, label="Motor kiri")
    ax.plot(t, df["rpm_r"], linewidth=1.8, label="Motor kanan")
    ax.set_xlabel("Waktu (s)")
    ax.set_ylabel("Kecepatan (RPM)")
    ax.set_title(
        f"Step Response Open-Loop (PWM L={pwm_l}, R={pwm_r}) — {path.name}"
    )
    ax.grid(True, alpha=0.35)
    ax.legend()
    fig.tight_layout()
    out = fig_dir / f"bab3_2_openloop_step_pwm{max(pwm_l, pwm_r)}.png"
    fig.savefig(out, dpi=160)
    plt.close(fig)
    return out


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "input",
        nargs="*",
        default=[str(ROOT / "data" / "bab3_2_openloop")],
        help="Folder/file CSV hasil OPEN (default: data/bab3_2_openloop)",
    )
    parser.add_argument("--yss-samples", type=int, default=20, help="Jumlah sampel terakhir untuk y_ss (default 20)")
    parser.add_argument("--step-pwm", type=int, default=128, help="PWM untuk grafik step open-loop (default 128)")
    parser.add_argument("--results-dir", type=Path, default=ROOT / "results")
    parser.add_argument("--fig-dir", type=Path, default=ROOT / "figures")
    args = parser.parse_args()

    files = collect_csv(args.input)
    if not files:
        print("Tidak ada file CSV. Jalankan pengujian/openloop dulu.")
        return 1

    rows = analyze_openloop(files, yss_samples=args.yss_samples)
    if not rows:
        print("Tidak ada log open-loop yang bisa dianalisis.")
        return 1

    csv_path, md_path = write_results(rows, args.results_dir)
    char_path = plot_characteristic(rows, args.fig_dir)

    print(md_path.read_text(encoding="utf-8"))
    print(f"Tersimpan: {csv_path}")
    print(f"Tersimpan: {md_path}")
    print(f"Tersimpan: {char_path}")

    step_row = next(
        (r for r in rows if r["pwm_l"] == args.step_pwm or r["pwm_r"] == args.step_pwm),
        None,
    )
    if step_row is not None:
        step_path = plot_step(Path(step_row["path"]), args.fig_dir)
        print(f"Tersimpan: {step_path}")
    else:
        print(f"[info] Log dengan PWM {args.step_pwm} tidak ditemukan; grafik step dilewati.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
