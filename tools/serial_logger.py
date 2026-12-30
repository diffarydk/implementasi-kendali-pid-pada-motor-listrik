#!/usr/bin/env python3
"""Kirim satu perintah ke firmware dan simpan outputnya ke file log.

Contoh:
  python tools/serial_logger.py --port COM3 --cmd "OPEN 128 5000" --out data/bab3_2_openloop/pwm_128.csv
  python tools/serial_logger.py --port COM3 --cmd "STEP 55 2 0.2 0 8000" --out data/coba.csv
  python tools/serial_logger.py --port COM3 --cmd "STATUS" --duration 1
"""

from __future__ import annotations

import argparse
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(HERE))

from serial_utils import ArduinoSession, dump_lines  # noqa: E402


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", required=True, help="Port serial, mis. COM3 atau /dev/ttyUSB0")
    parser.add_argument("--baud", type=int, default=115200)
    parser.add_argument("--cmd", required=True, help="Perintah firmware, mis. 'OPEN 128 5000'")
    parser.add_argument("--out", type=Path, default=None, help="File log output (opsional untuk perintah non-run)")
    parser.add_argument("--timeout", type=float, default=30.0, help="Timeout perintah run (default 30 s)")
    parser.add_argument("--duration", type=float, default=1.5, help="Lama baca untuk perintah non-run (default 1,5 s)")
    parser.add_argument("--quiet", action="store_true")
    args = parser.parse_args()

    session = ArduinoSession(args.port, args.baud, verbose=not args.quiet)
    try:
        session.connect()
        first = args.cmd.strip().split()[0].upper() if args.cmd.strip() else ""
        if first in ("OPEN", "STEP", "RUN"):
            if not args.out:
                parser.error("--out wajib untuk perintah OPEN/STEP/RUN")
            lines = session.run_command(args.cmd, timeout=args.timeout)
            path = dump_lines(lines, args.out)
            print(f"Tersimpan: {path} ({len(lines)} baris)")
        else:
            session.send(args.cmd)
            lines = []
            deadline = time.time() + args.duration
            while time.time() < deadline:
                line = session._readline()
                if line is None:
                    time.sleep(0.01)
                    continue
                lines.append(line)
                if not args.quiet:
                    print(line)
            if args.out:
                path = dump_lines(lines, args.out)
                print(f"Tersimpan: {path} ({len(lines)} baris)")
    finally:
        session.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
