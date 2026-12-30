"""Koneksi serial ke firmware TUBES_PID_MOTOR (protokol di docs/PROTOCOL.md)."""

from __future__ import annotations

import time
from pathlib import Path

try:
    import serial  # pyserial
except ImportError:  # pragma: no cover
    serial = None  # type: ignore[assignment]


class ArduinoSession:
    """Satu koneksi serial ke Arduino Uno."""

    def __init__(self, port: str, baud: int = 115200, verbose: bool = False):
        if serial is None:
            raise SystemExit(
                "pyserial belum terpasang. Jalankan: pip install -r requirements.txt"
            )
        self.port = port
        self.baud = int(baud)
        self.verbose = verbose
        self.ser = serial.Serial(
            port=port,
            baudrate=self.baud,
            timeout=0.1,
            write_timeout=1.0,
        )

    def close(self) -> None:
        try:
            self.ser.close()
        except Exception:  # noqa: BLE001
            pass

    def _echo(self, line: str) -> None:
        if self.verbose:
            print(line)

    def _readline(self) -> str | None:
        raw = self.ser.readline()
        if not raw:
            return None
        return raw.decode("utf-8", errors="ignore").rstrip("\r\n")

    def send(self, command: str) -> None:
        self.ser.write((command.strip() + "\n").encode("ascii", errors="ignore"))
        self.ser.flush()

    def connect(self, timeout: float = 8.0) -> None:
        """Handshake dengan PING/PONG (aman terhadap auto-reset saat port dibuka)."""
        deadline = time.time() + timeout
        self.ser.reset_input_buffer()

        while time.time() < deadline:
            self.send("PING")
            window_end = min(deadline, time.time() + 0.5)
            while time.time() < window_end:
                line = self._readline()
                if line is None:
                    time.sleep(0.01)
                    continue
                self._echo(line)
                if line.strip() == "PONG":
                    self.ser.reset_input_buffer()
                    return
            time.sleep(0.05)

        raise TimeoutError(
            f"Arduino di {self.port} tidak merespons PING/PONG dalam {timeout:.0f} s. "
            "Periksa port, kabel USB, dan pastikan firmware sudah di-upload."
        )

    def wait_for(self, marker: str, timeout: float) -> list[str]:
        lines: list[str] = []
        deadline = time.time() + timeout
        while time.time() < deadline:
            line = self._readline()
            if line is None:
                time.sleep(0.005)
                continue
            lines.append(line)
            self._echo(line)
            if line.strip() == marker or line.startswith(marker):
                return lines
        tail = "\n  ".join(lines[-5:]) if lines else "(tidak ada data)"
        raise TimeoutError(
            f"Timeout {timeout:.1f} s menunggu '{marker}'. Baris terakhir:\n  {tail}"
        )

    def run_command(self, command: str, timeout: float = 30.0) -> list[str]:
        """Kirim perintah OPEN/STEP/RUN dan kumpulkan output sampai RUN_DONE."""
        self.send(command)
        lines: list[str] = []
        deadline = time.time() + timeout

        while time.time() < deadline:
            line = self._readline()
            if line is None:
                time.sleep(0.005)
                continue
            lines.append(line)
            self._echo(line)

            if line.startswith("ERR "):
                raise RuntimeError(f"Perintah '{command}' ditolak firmware: {line}")

            if line.startswith("RUN_DONE"):
                try:
                    self.wait_for("READY", timeout=3.0)
                except TimeoutError:
                    pass
                return lines

        tail = "\n  ".join(lines[-5:]) if lines else "(tidak ada data)"
        raise TimeoutError(
            f"Timeout {timeout:.1f} s menunggu RUN_DONE untuk '{command}'. Baris terakhir:\n  {tail}"
        )


def dump_lines(lines: list[str], path: str | Path) -> Path:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return path
