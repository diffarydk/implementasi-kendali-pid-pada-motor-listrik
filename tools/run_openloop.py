#!/usr/bin/env python3
"""Jalankan pengujian Bab 3.2 (open-loop) secara otomatis lewat serial.

Default: PWM 26, 64, 128, 191, 255 masing-masing 5 detik.
File output: data/bab3_2_openloop/pwm_XXX.csv
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(HERE))

from serial_utils import ArduinoSession, dump_lines  # noqa: E402


def parse_pwms(text: str) -> list[int]:
    values: list[int] = []
    for part in text.split(","):
        part = part.strip()
        if not part:
            continue
        value = int(part)
        if not (0 <= value <= 255):
            raise argparse.ArgumentTypeError(f"PWM di luar rentang 0..255: {value}")
        values.append(value)
    if not values:
        raise argparse.ArgumentTypeError("Daftar PWM kosong")
    return values


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", required=True, help="Port serial, mis. COM3")
    parser.add_argument("--baud", type=int, default=115200)
    parser.add_argument("--pwms", type=parse_pwms, default=parse_pwms("26,64,128,191,255"))
    parser.add_argument("--duration-ms", type=int, default=5000, help="Durasi tiap level PWM (default 5000 ms)")
    parser.add_argument("--out-dir", type=Path, default=ROOT / "data" / "bab3_2_openloop")
    parser.add_argument("--quiet", action="store_true")
    args = parser.parse_args()

    args.out_dir.mkdir(parents=True, exist_ok=True)
    session = ArduinoSession(args.port, args.baud, verbose=False)
    try:
        print(f"Menghubungkan ke {args.port} ...")
        session.connect()
        for i, pwm in enumerate(args.pwms, start=1):
            command = f"OPEN {pwm} {args.duration_ms}"
            out_path = args.out_dir / f"pwm_{pwm:03d}.csv"
            print(f"[{i}/{len(args.pwms)}] {command} -> {out_path.name}")
            lines = session.run_command(command, timeout=args.duration_ms / 1000.0 + 15.0)
            dump_lines(lines, out_path)
            if not args.quiet:
                data_rows = [ln for ln in lines if ln and ln[0].isdigit()]
                if data_rows:
                    print(f"    {len(data_rows)} sampel | contoh terakhir: {data_rows[-1]}")
        print("Selesai. Analisis dengan:")
        print(f"  python analysis/analyze_openloop.py {args.out_dir}")
    finally:
        session.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
