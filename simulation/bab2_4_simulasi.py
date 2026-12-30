#!/usr/bin/env python3
"""Simulasi Bab 2.4: respons step plant orde satu G(s) = K/(tau*s+1)
dengan pengendali PID kontinu C(s) = Kp + Ki/s + Kd*s.

Menghasilkan:
- results/bab2_4_simulasi.csv
- results/bab2_4_simulasi.md
- figures/bab2_4_step_response.png
"""

from __future__ import annotations

import argparse
import csv
import math
import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from scipy import signal

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "analysis"))

try:  # hindari UnicodeEncodeError saat output dialihkan di Windows (cp1252)
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")
except Exception:  # noqa: BLE001
    pass

from metrics import compute_step_metrics  # noqa: E402

VARIANTS = [
    ("Variasi 1 (Hanya P)", 2.0, 0.0, 0.0),
    ("Variasi 2 (PI Agresif)", 1.0, 25.0, 0.0),
    ("Variasi 3 (PID Optimal)", 1.8, 18.0, 0.05),
]


def closed_loop_tf(kp: float, ki: float, kd: float, k: float, tau: float):
    """Fungsi transfer closed-loop T(s) = C(s)G(s)/(1 + C(s)G(s))."""
    if ki == 0.0:
        num = [k * kd, k * kp] if kd != 0.0 else [k * kp]
        den = [tau + k * kd, 1.0 + k * kp]
    elif kd == 0.0:
        num = [k * kp, k * ki]
        den = [tau, 1.0 + k * kp, k * ki]
    else:
        num = [k * kd, k * kp, k * ki]
        den = [tau + k * kd, 1.0 + k * kp, k * ki]
    return np.asarray(num, dtype=float), np.asarray(den, dtype=float)


def fmt_id(value: float, digits: int = 2, dash: str = "—") -> str:
    if value is None or not math.isfinite(value):
        return dash
    return f"{value:.{digits}f}".replace(".", ",")


def simulate_variant(kp, ki, kd, k, tau, setpoint, t_end, dt):
    num, den = closed_loop_tf(kp, ki, kd, k, tau)
    system = signal.TransferFunction(num, den)
    t = np.arange(0.0, t_end + dt * 0.5, dt)
    _, y_unit = signal.step(system, T=t)
    y = y_unit * setpoint

    dc_gain = float(num[-1] / den[-1])
    yss_theory = dc_gain * setpoint

    metrics = compute_step_metrics(t, y, setpoint, yss=yss_theory)
    metrics["t"] = t
    metrics["y"] = y
    return metrics


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--K", type=float, default=1.0, help="Gain statis plant (default 1.0)")
    parser.add_argument("--tau", type=float, default=0.2, help="Konstanta waktu plant detik (default 0.2)")
    parser.add_argument("--setpoint", type=float, default=100.0, help="Setpoint RPM (default 100)")
    parser.add_argument("--t-end", type=float, default=3.0, help="Lama simulasi detik (default 3)")
    parser.add_argument("--dt", type=float, default=0.0005, help="Langkah waktu simulasi detik")
    parser.add_argument("--results-dir", type=Path, default=ROOT / "results")
    parser.add_argument("--fig-dir", type=Path, default=ROOT / "figures")
    args = parser.parse_args()

    args.results_dir.mkdir(parents=True, exist_ok=True)
    args.fig_dir.mkdir(parents=True, exist_ok=True)

    results = []
    for label, kp, ki, kd in VARIANTS:
        m = simulate_variant(kp, ki, kd, args.K, args.tau, args.setpoint, args.t_end, args.dt)
        results.append(
            {
                "label": label,
                "Kp": kp,
                "Ki": ki,
                "Kd": kd,
                **{k: v for k, v in m.items() if k not in ("t", "y")},
                "t": m["t"],
                "y": m["y"],
            }
        )

    # ---------- CSV ----------
    csv_path = args.results_dir / "bab2_4_simulasi.csv"
    fieldnames = [
        "Variasi",
        "Kp",
        "Ki",
        "Kd",
        "Td_s",
        "Tr_s",
        "Tp_s",
        "Ts_2persen_SP_s",
        "Ts_5persen_SP_s",
        "Mp_terhadap_yss_persen",
        "ess_persen",
        "y_ss_RPM",
        "puncak_RPM",
    ]
    with csv_path.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        for r in results:
            writer.writerow(
                {
                    "Variasi": r["label"],
                    "Kp": r["Kp"],
                    "Ki": r["Ki"],
                    "Kd": r["Kd"],
                    "Td_s": f"{r['td_s']:.6f}" if math.isfinite(r["td_s"]) else "",
                    "Tr_s": f"{r['tr_s']:.6f}" if math.isfinite(r["tr_s"]) else "",
                    "Tp_s": f"{r['tp_s']:.6f}" if math.isfinite(r["tp_s"]) else "",
                    "Ts_2persen_SP_s": f"{r['ts2_sp_s']:.6f}" if math.isfinite(r["ts2_sp_s"]) else "",
                    "Ts_5persen_SP_s": f"{r['ts5_sp_s']:.6f}" if math.isfinite(r["ts5_sp_s"]) else "",
                    "Mp_terhadap_yss_persen": f"{r['mp_yss_pct']:.4f}",
                    "ess_persen": f"{r['ess_pct']:.4f}",
                    "y_ss_RPM": f"{r['yss_mean']:.4f}",
                    "puncak_RPM": f"{r['peak_rpm']:.4f}",
                }
            )

    # ---------- Markdown ----------
    md_lines = [
        "# Simulasi Bab 2.4 — Respons Step Plant Orde Satu",
        "",
        f"Model: $G(s) = {args.K:g}/({args.tau:g}s + 1)$, "
        f"pengendali $C(s) = K_p + K_i/s + K_d s$, setpoint {args.setpoint:g} RPM.",
        "",
        "| Variasi | $K_p$ | $K_i$ | $K_d$ | $T_d$ (s) | $T_r$ (s) | $T_p$ (s) | $T_s$ ±2% SP (s) | $M_p$ (%) | $e_{ss}$ (%) |",
        "|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for r in results:
        tp = fmt_id(r["tp_s"], 3)
        md_lines.append(
            "| {label} | {kp} | {ki} | {kd} | {td} | {tr} | {tp} | {ts} | {mp} | {ess} |".format(
                label=r["label"],
                kp=fmt_id(r["Kp"], 1),
                ki=fmt_id(r["Ki"], 1),
                kd=fmt_id(r["Kd"], 2),
                td=fmt_id(r["td_s"], 3),
                tr=fmt_id(r["tr_s"], 3),
                tp=tp,
                ts=fmt_id(r["ts2_sp_s"], 3),
                mp=fmt_id(r["mp_yss_pct"], 2),
                ess=fmt_id(r["ess_pct"], 2),
            )
        )
    md_lines += [
        "",
        "Catatan definisi metrik: $T_d$ = waktu mencapai 50% $y_{ss}$; "
        "$T_r$ = waktu 10%–90% $y_{ss}$; $M_p$ dihitung terhadap $y_{ss}$; "
        "$T_s$ = kriteria ±2% terhadap setpoint (target Subbab 1.2); "
        "nilai — berarti tidak tercapai/tidak terdefinisi.",
        "",
    ]
    md_path = args.results_dir / "bab2_4_simulasi.md"
    md_path.write_text("\n".join(md_lines), encoding="utf-8")

    # ---------- Figure ----------
    fig, ax = plt.subplots(figsize=(9, 5.2))
    styles = ["-", "--", "-."]
    for r, style in zip(results, styles):
        ax.plot(r["t"], r["y"], style, linewidth=1.8, label=r["label"])
    ax.axhline(args.setpoint, color="black", linestyle=":", linewidth=1.2, label="Setpoint")
    ax.set_xlim(0.0, min(args.t_end, 1.5))
    ax.set_xlabel("Waktu (s)")
    ax.set_ylabel("Kecepatan (RPM)")
    ax.set_title(
        f"Simulasi Step Response Plant G(s) = {args.K:g}/({args.tau:g}s + 1), "
        f"Setpoint {args.setpoint:g} RPM"
    )
    ax.grid(True, alpha=0.35)
    ax.legend(loc="lower right", fontsize=9)
    fig.tight_layout()
    fig_path = args.fig_dir / "bab2_4_step_response.png"
    fig.savefig(fig_path, dpi=160)
    plt.close(fig)

    # ---------- Console ----------
    print("\n".join(md_lines[2:]))
    print(f"\nTersimpan: {csv_path}")
    print(f"Tersimpan: {md_path}")
    print(f"Tersimpan: {fig_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
