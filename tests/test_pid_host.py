"""Compile dan jalankan uji host PidController (butuh g++; di-skip bila tidak ada)."""

from __future__ import annotations

import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
FIRMWARE = ROOT / "firmware" / "tubes_pid_motor"
TEST_CPP = ROOT / "tests" / "pid_host_test.cpp"


class TestPidHost(unittest.TestCase):
    def test_pid_host_cpp(self) -> None:
        compiler = shutil.which("g++")
        if not compiler:
            self.skipTest("g++ tidak tersedia")

        with tempfile.TemporaryDirectory() as tmp:
            exe = Path(tmp) / ("pid_host_test.exe" if sys.platform.startswith("win") else "pid_host_test")
            cmd = [
                compiler,
                "-std=c++11",
                "-Wall",
                "-Wextra",
                "-I",
                str(FIRMWARE),
                str(TEST_CPP),
                str(FIRMWARE / "pid.cpp"),
                "-o",
                str(exe),
            ]
            build = subprocess.run(cmd, capture_output=True, text=True)
            self.assertEqual(
                build.returncode,
                0,
                msg=f"Kompilasi gagal:\nSTDOUT:\n{build.stdout}\nSTDERR:\n{build.stderr}",
            )

            run = subprocess.run([str(exe)], capture_output=True, text=True, timeout=30)
            self.assertEqual(
                run.returncode,
                0,
                msg=f"Uji PID gagal:\nSTDOUT:\n{run.stdout}\nSTDERR:\n{run.stderr}",
            )
            self.assertIn("lulus", run.stdout)


if __name__ == "__main__":
    unittest.main()
