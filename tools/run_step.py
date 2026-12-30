#!/usr/bin/env python3
"""Jalankan pengujian Bab 3.3 (perbandingan step response) lewat serial.

Default (sesuai Tabel 3.3.2 laporan, setpoint 55 RPM, durasi 8 s):
  00_openloop_pwm110.csv        OPEN 110 8000
  01_variasi1_p.csv             STEP 55 2.0 0.0 0 8000
  02_variasi2_pi_osilasi.csv    STEP 55 2.0 0.8 0 8000
  03_variasi3_pi_optimal.csv    STEP 55 2.0 0.2 0 8000

Variasi lain dapat ditambahkan dengan opsi:
  --variant "PID_Kd:55:2.0:0.2:0.05"
"""

from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(HERE))

from serial_utils import ArduinoSession, dump_lines  # noqa: E402

DEFAULT_VARIANTS = [
    ("variasi1_p", 55.0, 2.0, 0.0, 0.0),
    ("variasi2_pi_osilasi", 55.0, 2.0, 0.8, 0.0),
    ("variasi3_pi_optimal", 55.0, 2.0, 0.2, 0.0),
]


def slugify(label: str) -> str:
    slug = re.sub(r"[^A-Za-z0-9_-]+", "_", label.strip()).strip("_")
    return slug or "variasi"


def parse_variant(text: str) -> tuple[str, float, float, float, float]:
    parts = text.split(":")
    if len(parts) != 5:
        raise argparse.ArgumentTypeError(
            "Format --variant harus LABEL:SETPOINT:KP:KI:KD, mis. 'PID_Kd:55:2.0:0.2:0.05'"
        )
    label = slugify(parts[0])
    try:
        sp, kp, ki, kd = (float(p) for p in parts[1:])
    except ValueError as exc:
        raise argparse.ArgumentTypeError(f"Angka tidak valid pada --variant: {text}") from exc
    return label, sp, kp, ki, kd


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", required=True, help="Port serial, mis. COM3")
    parser.add_argument("--baud", type=int, default=115200)
    parser.add_argument("--duration-ms", type=int, default=8000, help="Durasi tiap step (default 8000 ms = 80 sampel)")
    parser.add_argument("--out-dir", type=Path, default=ROOT / "data" / "bab3_3_step")
    parser.add_argument("--no-openloop", action="store_true", help="Jangan jalankan referensi open-loop PWM 110")
    parser.add_argument("--openloop-pwm", type=int, default=110)
    parser.add_argument(
        "--variant",
        action="append",
        type=parse_variant,
        default=None,
        metavar="LABEL:SP:KP:KI:KD",
        help="Variasi closed-loop kustom (boleh diulang; menggantikan daftar default)",
    )
    args = parser.parse_args()

    variants = args.variant if args.variant else DEFAULT_VARIANTS

    plan: list[tuple[str, str]] = []
    if not args.no_openloop:
        plan.append(
            (
                f"00_openloop_pwm{args.openloop_pwm}.csv",
                f"OPEN {args.openloop_pwm} {args.duration_ms}",
            )
        )
    offset = 0 if args.no_openloop else 1
    for i, (label, sp, kp, ki, kd) in enumerate(variants, start=offset):
        filename = f"{i:02d}_{slugify(label)}.csv"
        command = f"STEP {sp:g} {kp:g} {ki:g} {kd:g} {args.duration_ms}"
        plan.append((filename, command))

    args.out_dir.mkdir(parents=True, exist_ok=True)
    session = ArduinoSession(args.port, args.baud, verbose=False)
    try:
        print(f"Menghubungkan ke {args.port} ...")
        session.connect()
        for i, (filename, command) in enumerate(plan, start=1):
            out_path = args.out_dir / filename
            print(f"[{i}/{len(plan)}] {command} -> {out_path.name}")
            lines = session.run_command(command, timeout=args.duration_ms / 1000.0 + 15.0)
            dump_lines(lines, out_path)
            data_rows = [ln for ln in lines if ln and ln[0].isdigit()]
            if data_rows:
                print(f"    {len(data_rows)} sampel | contoh terakhir: {data_rows[-1]}")
        print("Selesai. Analisis dengan:")
        print(f"  python analysis/analyze_step.py {args.out_dir}")
    finally:
        session.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
