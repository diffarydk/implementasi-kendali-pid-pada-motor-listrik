#!/usr/bin/env python3
"""Analisis Bab 3.5 — Uji ketahanan gangguan (disturbance rejection).

Input: CSV hasil `RUN <sp> <kp> <ki> <kd>` yang diberi penanda `MARK start`
dan (opsional) `MARK end` pada kolom event.

Output:
- results/bab3_5_disturbance_metrics.csv & .md
- figures/bab3_5_disturbance.png (atau ber-suffix nama file bila >1 log)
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
from metrics import steady_state  # noqa: E402

END_TOKENS = ("end", "lepas", "release", "selesai", "stop", "akhir")
START_TOKENS = ("start", "mulai", "gangguan", "disturb", "begin", "awal")


def fmt_id(value: float, digits: int = 2, dash: str = "—") -> str:
    if value is None or not math.isfinite(value):
        return dash
    return f"{value:.{digits}f}".replace(".", ",")


def _is_end_event(label: str) -> bool:
    low = label.lower()
    return any(tok in low for tok in END_TOKENS)


def _is_start_event(label: str) -> bool:
    low = label.lower()
    return any(tok in low for tok in START_TOKENS)


def find_disturbance_window(
    df: pd.DataFrame,
    start_ms: float | None = None,
    end_ms: float | None = None,
) -> tuple[int, int | None]:
    t_ms = df["t_ms"].to_numpy(dtype=float)
    events = df["event"].astype(str).str.strip()

    start_idx = None
    end_idx = None

    if start_ms is not None:
        idx = np.flatnonzero(t_ms >= start_ms)
        if idx.size == 0:
            raise ValueError(f"start_ms={start_ms} di luar jangkauan log (maks {t_ms[-1]:.0f} ms)")
        start_idx = int(idx[0])
    else:
        for idx, ev in enumerate(events):
            if ev and not _is_end_event(ev):
                if _is_start_event(ev) or start_idx is None:
                    start_idx = idx
                    break

    if start_idx is None:
        raise ValueError(
            "Penanda mulai gangguan tidak ditemukan. Beri `MARK start` saat gangguan "
            "diberikan atau pakai opsi --start-ms."
        )

    if end_ms is not None:
        idx = np.flatnonzero(t_ms >= end_ms)
        if idx.size > 0:
            end_idx = int(idx[0])
    else:
        for idx in range(start_idx + 1, len(events)):
            ev = events.iloc[idx]
            if ev and _is_end_event(ev):
                end_idx = idx
                break

    if end_idx is not None and end_idx <= start_idx:
        raise ValueError("Penanda selesai gangguan harus setelah penanda mulai.")

    return start_idx, end_idx


def recovery_time(
    t: np.ndarray,
    y: np.ndarray,
    from_idx: int,
    lo: float,
    hi: float,
) -> tuple[float, int | None]:
    """Waktu sejak from_idx sampai y masuk pita [lo, hi] dan bertahan sampai akhir."""
    if from_idx >= len(y):
        return math.nan, None
    outside = (y < lo) | (y > hi)
    tail = np.flatnonzero(outside[from_idx:])
    if tail.size == 0:
        return 0.0, from_idx
    last_out = from_idx + int(tail[-1])
    recover_idx = last_out + 1
    if recover_idx >= len(y):
        return math.nan, None
    return float(t[recover_idx] - t[from_idx]), recover_idx


def analyze_log(
    path: Path,
    band_pct: float = 5.0,
    baseline_samples: int = 20,
    start_ms: float | None = None,
    end_ms: float | None = None,
) -> tuple[list[dict], dict, dict]:
    df, meta = load_log(path)
    t = time_seconds(df).to_numpy()
    start_idx, end_idx = find_disturbance_window(df, start_ms=start_ms, end_ms=end_ms)

    if start_idx == 0:
        raise ValueError(
            "Belum ada sampel sebelum gangguan (warm-up 0). Perpanjang warm-up sebelum MARK start."
        )

    sp = meta_float(meta, "SETPOINT", math.nan)
    if not math.isfinite(sp) or sp <= 0.0:
        sp = float(df["setpoint"].iloc[start_idx])
    if not math.isfinite(sp) or sp <= 0.0:
        raise ValueError("Setpoint tidak ditemukan di metadata/kolom setpoint.")

    lo = sp * (1.0 - band_pct / 100.0)
    hi = sp * (1.0 + band_pct / 100.0)

    # Baris aktif gangguan: start_idx .. (end_idx - 1) bila end ditandai.
    active_end = (end_idx - 1) if end_idx is not None else (len(df) - 1)
    if active_end < start_idx:
        active_end = start_idx

    kp = meta_float(meta, "KP", 0.0)
    ki = meta_float(meta, "KI", 0.0)
    kd = meta_float(meta, "KD", 0.0)
    t_start = float(t[start_idx])
    t_release = float(t[end_idx]) if end_idx is not None else math.nan

    rows: list[dict] = []
    for side, col in (("Kiri", "rpm_l"), ("Kanan", "rpm_r")):
        y = df[col].to_numpy(dtype=float)
        pre = y[:start_idx]
        baseline, baseline_std = steady_state(pre, baseline_samples)

        active = y[start_idx : active_end + 1]
        dev = np.abs(active - sp)
        max_dev_rpm = float(np.max(dev)) if dev.size else math.nan
        max_dev_pct = (max_dev_rpm / sp * 100.0) if sp > 0 else math.nan

        rec_start, rec_idx_start = recovery_time(t, y, start_idx, lo, hi)
        rec_release = math.nan
        rec_idx_release = None
        if end_idx is not None:
            rec_release, rec_idx_release = recovery_time(t, y, end_idx, lo, hi)

        rows.append(
            {
                "file": path.name,
                "label": path.stem,
                "side": side,
                "setpoint_rpm": sp,
                "kp": kp,
                "ki": ki,
                "kd": kd,
                "band_pct": band_pct,
                "start_s": t_start,
                "release_s": t_release,
                "baseline_mean_rpm": baseline,
                "baseline_std_rpm": baseline_std,
                "baseline_dev_pct_sp": (baseline - sp) / sp * 100.0,
                "baseline_in_band": bool(lo <= baseline <= hi),
                "max_dev_rpm": max_dev_rpm,
                "max_dev_pct_sp": max_dev_pct,
                "recovery_from_start_s": rec_start,
                "recovery_from_release_s": rec_release,
                "recovery_idx_start": rec_idx_start,
                "recovery_idx_release": rec_idx_release,
            }
        )

    context = {
        "df": df,
        "t": t,
        "meta": meta,
        "start_idx": start_idx,
        "end_idx": end_idx,
        "sp": sp,
        "lo": lo,
        "hi": hi,
        "band_pct": band_pct,
        "label": path.stem,
        "rows": rows,
    }
    return rows, context


def write_results(rows: list[dict], results_dir: Path) -> tuple[Path, Path]:
    results_dir.mkdir(parents=True, exist_ok=True)

    csv_path = results_dir / "bab3_5_disturbance_metrics.csv"
    csv_rows = [
        {k: v for k, v in r.items() if not k.startswith("recovery_idx")}
        for r in rows
    ]
    pd.DataFrame(csv_rows).to_csv(csv_path, index=False)

    md = [
        "# Bab 3.5 — Uji Ketahanan Gangguan (Disturbance Rejection)",
        "",
        "Penyimpangan maksimum = maks |RPM − setpoint| / setpoint × 100% selama fase gangguan aktif. "
        "Waktu pemulihan = waktu sejak gangguan diberikan (atau sejak gangguan dilepas) sampai "
        "RPM kembali ke pita toleransi ±band terhadap setpoint dan bertahan hingga akhir rekaman. "
        "Nilai — berarti belum/tidak pulih hingga akhir rekaman.",
        "",
        "| File | Motor | Mulai (s) | Lepas (s) | Baseline $y_{ss} \\pm \\sigma$ (RPM) | Deviasi baseline (%) | Penyimpangan maks (% SP) | Penyimpangan maks (RPM) | Recovery dari mulai (s) | Recovery dari lepas (s) |",
        "|---|---|---:|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for r in rows:
        md.append(
            "| {f} | {side} | {ts} | {tr} | {b} ± {bs} | {bd} | {md} | {mr} | {rs} | {rr} |".format(
                f=r["label"],
                side=r["side"],
                ts=fmt_id(r["start_s"], 2),
                tr=fmt_id(r["release_s"], 2),
                b=fmt_id(r["baseline_mean_rpm"]),
                bs=fmt_id(r["baseline_std_rpm"]),
                bd=fmt_id(r["baseline_dev_pct_sp"], 2),
                md=fmt_id(r["max_dev_pct_sp"], 2),
                mr=fmt_id(r["max_dev_rpm"], 2),
                rs=fmt_id(r["recovery_from_start_s"], 2),
                rr=fmt_id(r["recovery_from_release_s"], 2),
            )
        )
    md.append("")
    not_in_band = sorted({r["label"] for r in rows if not r["baseline_in_band"]})
    if not_in_band:
        md += [
            "> **Catatan:** baseline sebelum gangguan belum berada di dalam pita toleransi "
            f"untuk log: {', '.join(not_in_band)}. Pastikan sistem sudah steady-state sebelum "
            "gangguan diberikan (perpanjang warm-up atau perbaiki tuning).",
            "",
        ]

    md_path = results_dir / "bab3_5_disturbance_metrics.md"
    md_path.write_text("\n".join(md), encoding="utf-8")
    return csv_path, md_path


def plot_disturbance(context: dict, fig_dir: Path, multiple: bool) -> Path:
    fig_dir.mkdir(parents=True, exist_ok=True)
    df = context["df"]
    t = context["t"]

    fig, axes = plt.subplots(2, 1, figsize=(10, 7), sharex=True)
    t_start = t[context["start_idx"]]
    t_end = t[context["end_idx"]] if context["end_idx"] is not None else t[-1]

    for ax, side, col in ((axes[0], "Kiri", "rpm_l"), (axes[1], "Kanan", "rpm_r")):
        row = next(r for r in context["rows"] if r["side"] == side)
        ax.plot(t, df[col], linewidth=1.8, label=f"RPM {side.lower()}")
        ax.axhline(context["sp"], color="black", linestyle="--", linewidth=1.1, label="Setpoint")
        ax.axhline(context["hi"], color="green", linestyle=":", linewidth=1.0, label=f"±{context['band_pct']:g}%")
        ax.axhline(context["lo"], color="green", linestyle=":", linewidth=1.0)
        ax.axvspan(t_start, t_end, color="red", alpha=0.08, label="Fase gangguan")
        ax.axvline(t_start, color="red", linestyle="--", linewidth=1.0)
        if context["end_idx"] is not None:
            ax.axvline(t_end, color="red", linestyle="-.", linewidth=1.0)

        if row["recovery_idx_start"] is not None:
            ax.plot(t[row["recovery_idx_start"]], df[col].iloc[row["recovery_idx_start"]], "ro", markersize=5)
        ax.set_ylabel("Kecepatan (RPM)")
        ax.set_title(
            f"Motor {side} — deviasi maks {row['max_dev_pct_sp']:.2f}% SP, "
            f"recovery dari mulai {row['recovery_from_start_s']:.2f} s"
            if math.isfinite(row["recovery_from_start_s"])
            else f"Motor {side} — deviasi maks {row['max_dev_pct_sp']:.2f}% SP, belum pulih"
        )
        ax.grid(True, alpha=0.35)
        ax.legend(fontsize=8, loc="lower right")

    axes[1].set_xlabel("Waktu (s)")
    fig.suptitle(f"Respons terhadap Gangguan Mekanis — {context['label']}", fontsize=13)
    fig.tight_layout(rect=[0, 0, 1, 0.96])

    name = "bab3_5_disturbance.png" if not multiple else f"bab3_5_disturbance_{context['label']}.png"
    out = fig_dir / name
    fig.savefig(out, dpi=160)
    plt.close(fig)
    return out


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "input",
        nargs="*",
        default=[str(ROOT / "data" / "bab3_5_disturbance")],
        help="Folder/file CSV uji gangguan (default: data/bab3_5_disturbance)",
    )
    parser.add_argument("--band", type=float, default=5.0, help="Pita toleransi recovery dalam %% setpoint (default 5)")
    parser.add_argument("--baseline-samples", type=int, default=20, help="Jumlah sampel sebelum gangguan untuk baseline (default 20)")
    parser.add_argument("--start-ms", type=float, default=None, help="Paksa waktu mulai gangguan (ms)")
    parser.add_argument("--end-ms", type=float, default=None, help="Paksa waktu selesai gangguan (ms)")
    parser.add_argument("--results-dir", type=Path, default=ROOT / "results")
    parser.add_argument("--fig-dir", type=Path, default=ROOT / "figures")
    args = parser.parse_args()

    inputs = args.input if args.input else [str(ROOT / "data" / "bab3_5_disturbance")]
    files = collect_csv(inputs)
    if not files:
        print("Tidak ada file CSV. Jalankan tools/run_disturbance.py dulu.")
        return 1

    all_rows: list[dict] = []
    contexts: list[dict] = []
    for path in files:
        try:
            rows, ctx = analyze_log(
                path,
                band_pct=args.band,
                baseline_samples=args.baseline_samples,
                start_ms=args.start_ms,
                end_ms=args.end_ms,
            )
        except Exception as exc:  # noqa: BLE001
            print(f"[lewati] {path.name}: {exc}")
            continue
        all_rows.extend(rows)
        contexts.append(ctx)

    if not all_rows:
        print("Tidak ada log gangguan yang bisa dianalisis.")
        return 1

    csv_path, md_path = write_results(all_rows, args.results_dir)
    multiple = len(contexts) > 1
    fig_paths = [plot_disturbance(ctx, args.fig_dir, multiple) for ctx in contexts]

    print(md_path.read_text(encoding="utf-8"))
    print(f"Tersimpan: {csv_path}")
    print(f"Tersimpan: {md_path}")
    for p in fig_paths:
        print(f"Tersimpan: {p}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
