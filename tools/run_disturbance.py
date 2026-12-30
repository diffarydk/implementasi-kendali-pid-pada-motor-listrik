#!/usr/bin/env python3
"""Jalankan pengujian Bab 3.5 (ketahanan gangguan) secara interaktif.

Alur:
1. Firmware dijalankan mode RUN (closed-loop kontinu) pada setpoint/gain tertentu.
2. Script menunggu warm-up agar sistem mencapai steady-state.
3. Mode interaktif (default): tekan ENTER saat gangguan mulai -> `MARK start`,
   lalu ENTER lagi setelah gangguan dilepas -> `MARK end`.
   Mode otomatis (`--auto-hold 3`): setelah warm-up ada countdown 3-2-1 dengan
   tiga beep pendek, lalu sirene dua nada berbunyi selama 3 detik (tanda mulai
   menahan/memberi beban), kemudian dua beep rendah panjang (tanda LEPAS).
4. Sistem merekam beberapa detik setelah gangguan untuk menghitung recovery time.
5. `STOP`, lalu log disimpan ke data/bab3_5_disturbance/disturbance.csv.

Contoh:
  python tools/run_disturbance.py --port COM3 --setpoint 55 --kp 2 --ki 0.2 --kd 0 --warmup 20 --post 10
  python tools/run_disturbance.py --port COM3 --setpoint 55 --kp 2 --ki 0.8 --kd 0 --warmup 15 --auto-hold 3
"""

from __future__ import annotations

import argparse
import array
import math
import sys
import tempfile
import threading
import time
import wave
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(HERE))

from serial_utils import ArduinoSession, dump_lines  # noqa: E402

_CUE_RATE = 22050
_CUE_DIR = Path(tempfile.gettempdir()) / "tubes_pid_audio_cues"


def _build_cue_wav(path: Path, segments: list[tuple[float | None, int]], volume: float = 0.9) -> Path:
    """Buat file WAV berisi rangkaian nada, mis. [(1200, 200), (None, 100), ...]."""
    samples = array.array("h")
    for freq, dur_ms in segments:
        n = int(_CUE_RATE * dur_ms / 1000)
        if freq is None:
            samples.extend([0] * n)
            continue
        fade = max(1, int(0.006 * _CUE_RATE))
        for i in range(n):
            env = min(1.0, i / fade, (n - i) / fade)
            samples.append(int(32767 * volume * env * math.sin(2 * math.pi * freq * i / _CUE_RATE)))
    path.parent.mkdir(parents=True, exist_ok=True)
    with wave.open(str(path), "wb") as wav:
        wav.setnchannels(1)
        wav.setsampwidth(2)
        wav.setframerate(_CUE_RATE)
        wav.writeframes(samples.tobytes())
    return path


def _prepare_cues(hold_s: float) -> dict[str, Path]:
    """Siapkan pola bunyi yang jelas berbeda untuk hitungan, TAHAN, dan LEPAS."""
    cues = {
        # Hitungan: satu beep pendek sedang (diputar 3x dengan jeda 0,85 s)
        "count": _build_cue_wav(_CUE_DIR / "count.wav", [(900, 160)]),
        # TAHAN: sirene dua nada bergantian selama seluruh durasi tahan,
        # sehingga bunyi berhenti tepat saat gangguan harus dilepas.
        "hold": _build_cue_wav(
            _CUE_DIR / "hold.wav",
            [
                (1250 if k % 2 == 0 else 1750, 150)
                for k in range(max(1, int(math.ceil(hold_s * 1000 / 150))))
            ],
        ),
        # LEPAS: dua beep rendah panjang yang tidak mungkin tertukar dengan sirene.
        "release": _build_cue_wav(
            _CUE_DIR / "release.wav", [(420, 900), (None, 220), (420, 900)]
        ),
    }
    return cues


def _play_wav(path: Path) -> bool:
    """Putar WAV lewat output audio utama Windows (non-blocking)."""
    try:
        import winsound

        winsound.PlaySound(str(path), winsound.SND_FILENAME | winsound.SND_ASYNC)
        return True
    except Exception:  # noqa: BLE001
        return False


def play_cue(cues: dict[str, Path], name: str, freq_hz: int, duration_ms: int) -> None:
    """Putar isyarat suara; fallback ke winsound.Beep bila WAV gagal diputar."""
    if not _play_wav(cues[name]):
        try:
            import winsound

            winsound.Beep(int(freq_hz), int(duration_ms))
        except Exception:  # noqa: BLE001
            pass


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", required=True, help="Port serial, mis. COM3")
    parser.add_argument("--baud", type=int, default=115200)
    parser.add_argument("--setpoint", type=float, default=55.0)
    parser.add_argument("--kp", type=float, default=2.0)
    parser.add_argument("--ki", type=float, default=0.2)
    parser.add_argument("--kd", type=float, default=0.0)
    parser.add_argument("--warmup", type=float, default=20.0, help="Detik sebelum gangguan diberikan (default 20)")
    parser.add_argument("--post", type=float, default=10.0, help="Detik perekaman setelah gangguan dilepas (default 10)")
    parser.add_argument(
        "--auto-hold",
        type=float,
        default=0.0,
        metavar="DETIK",
        help="Mode otomatis: beri countdown beep lalu tahan gangguan selama DETIK (0 = mode interaktif ENTER)",
    )
    parser.add_argument("--out", type=Path, default=ROOT / "data" / "bab3_5_disturbance" / "disturbance.csv")
    args = parser.parse_args()

    cues = _prepare_cues(args.auto_hold if args.auto_hold > 0 else 3.0)

    session = ArduinoSession(args.port, args.baud, verbose=False)
    lines: list[str] = []
    lock = threading.Lock()
    done_event = threading.Event()
    stop_reader = threading.Event()
    reader_error: list[BaseException] = []

    def reader() -> None:
        try:
            while not stop_reader.is_set():
                line = session._readline()
                if line is None:
                    time.sleep(0.005)
                    continue
                with lock:
                    lines.append(line)
                if line.startswith("RUN_DONE"):
                    done_event.set()
                    return
        except BaseException as exc:  # noqa: BLE001
            reader_error.append(exc)
            done_event.set()

    try:
        print(f"Menghubungkan ke {args.port} ...")
        session.connect()

        command = f"RUN {args.setpoint:g} {args.kp:g} {args.ki:g} {args.kd:g}"
        print(f"Mengirim: {command}")
        session.send(command)

        thread = threading.Thread(target=reader, daemon=True)
        thread.start()

        # Tunggu sebentar agar header/metadata masuk
        time.sleep(0.3)
        with lock:
            err_lines = [ln for ln in lines if ln.startswith("ERR ")]
        if err_lines:
            raise RuntimeError(f"Firmware menolak perintah: {err_lines[0]}")

        print(
            f"Warm-up {args.warmup:g} s ... jangan beri gangguan dulu. "
            "Pastikan kecepatan sudah mendekati setpoint.",
            flush=True,
        )
        deadline = time.time() + args.warmup
        while time.time() < deadline:
            if done_event.is_set():
                raise RuntimeError("Firmware berhenti lebih awal saat warm-up.")
            time.sleep(0.1)

        if args.auto_hold > 0:
            print(
                "Bersiap... gangguan akan dimulai dalam 3 detik "
                "(3 beep pendek, lalu SIRENE = mulai tahan).",
                flush=True,
            )
            for count in (3, 2, 1):
                print(f"  {count}...", flush=True)
                threading.Thread(
                    target=play_cue, args=(cues, "count", 900, 160), daemon=True
                ).start()
                time.sleep(0.85)

            time.sleep(0.80)
            session.send("MARK start")
            print(
                f">>> TAHAN / BERI GANGGUAN SEKARANG ({args.auto_hold:g} s, "
                "selama sirene berbunyi) <<<",
                flush=True,
            )
            # Sirene diputar non-blocking; durasinya sama dengan durasi tahan.
            _play_wav(cues["hold"])

            hold_deadline = time.time() + args.auto_hold
            while time.time() < hold_deadline:
                if done_event.is_set():
                    raise RuntimeError("Firmware berhenti saat gangguan diberikan.")
                time.sleep(0.05)

            session.send("MARK end")
            print(">>> LEPAS GANGGUAN SEKARANG (beep rendah panjang) <<<", flush=True)
            _play_wav(cues["release"])
            print(f"Merekam pemulihan selama {args.post:g} s ...", flush=True)
        else:
            input(
                ">> Saat gangguan AKAN diberikan, tekan ENTER (lalu langsung tahan poros / beri beban)... "
            )
            session.send("MARK start")
            print(">> Gangguan dicatat mulai. Tahan/beri beban sesuai skenario (mis. 2 detik).", flush=True)

            input(">> Setelah gangguan DILEPAS, tekan ENTER... ")
            session.send("MARK end")
            print(f">> Gangguan dicatat selesai. Merekam pemulihan selama {args.post:g} s ...", flush=True)

        time.sleep(args.post)

        if done_event.is_set():
            raise RuntimeError("Firmware berhenti sebelum STOP dikirim.")
        session.send("STOP")

        if not done_event.wait(timeout=5.0):
            raise TimeoutError("Tidak menerima RUN_DONE setelah STOP.")
        thread.join(timeout=2.0)

        with lock:
            saved = list(lines)

        if reader_error:
            raise RuntimeError(f"Error pembacaan serial: {reader_error[0]}")

        out_path = dump_lines(saved, args.out)
        data_rows = [ln for ln in saved if ln and ln[0].isdigit()]
        has_start = any(r.split(",")[-1].strip().lower().find("start") >= 0 for r in data_rows)
        print(f"Tersimpan: {out_path} ({len(data_rows)} sampel data)")
        if not has_start:
            print("[peringatan] Penanda start tidak terlihat pada log.")
        print("Analisis dengan:")
        print(f"  python analysis/analyze_disturbance.py {out_path}")

    except KeyboardInterrupt:
        print("\nDibatalkan pengguna. Menghentikan motor ...")
        try:
            session.send("STOP")
        except Exception:  # noqa: BLE001
            pass
        time.sleep(0.5)
        stop_reader.set()
        try:
            session.close()
        except Exception:  # noqa: BLE001
            pass
        if lines:
            out_path = dump_lines(lines, args.out)
            print(f"Log parsial tersimpan: {out_path}")
        return 130
    except Exception as exc:  # noqa: BLE001
        print(f"Gagal: {exc}")
        try:
            session.send("STOP")
        except Exception:  # noqa: BLE001
            pass
        return 1
    finally:
        stop_reader.set()
        session.close()

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
