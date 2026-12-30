"""Uji integrasi pipeline analisis menggunakan data sintetis."""

from __future__ import annotations

import math
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "analysis"))

from load_data import load_log  # noqa: E402
from analyze_disturbance import analyze_log, write_results as write_dist  # noqa: E402

HEADER = "t_ms,setpoint,rpm_l,rpm_r,pwm_l,pwm_r,err_l,err_r,event"


def write_log(
    path: Path,
    meta: str,
    t_ms,
    setpoint,
    rpm_l,
    rpm_r,
    pwm_l,
    pwm_r,
    events=None,
    trailing: bool = True,
) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    n = len(t_ms)
    if events is None:
        events = [""] * n
    lines = [f"# TUBES_PID_MOTOR v2.0 {meta}", "# header", HEADER]
    for i in range(n):
        sp = setpoint[i] if np.ndim(setpoint) else setpoint
        pl = pwm_l[i] if np.ndim(pwm_l) else pwm_l
        pr = pwm_r[i] if np.ndim(pwm_r) else pwm_r
        lines.append(
            f"{int(t_ms[i])},{sp:.2f},{rpm_l[i]:.2f},{rpm_r[i]:.2f},{int(pl)},{int(pr)},"
            f"{sp - rpm_l[i]:.2f},{sp - rpm_r[i]:.2f},{events[i]}"
        )
    if trailing:
        lines += [f"RUN_DONE reason=duration samples={n}", "READY"]
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


class TestLoadData(unittest.TestCase):
    def test_load_with_trailing_non_data_lines(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "x.csv"
            t = np.arange(0, 500, 100)
            write_log(
                p,
                "MODE=OPEN SETPOINT=0.00 KP=0.000 KI=0.000 KD=0.000 PWM_L=128 PWM_R=128 DURATION_MS=500 DT_MS=100",
                t,
                0.0,
                np.full(5, 10.0),
                np.full(5, 12.0),
                128,
                128,
                trailing=True,
            )
            df, meta = load_log(p)
            self.assertEqual(len(df), 5)
            self.assertEqual(meta["MODE"], "OPEN")
            self.assertEqual(meta["PWM_L"], "128")
            self.assertEqual(df["event"].iloc[0], "")
            self.assertTrue((df["rpm_l"] == 10.0).all())


class TestPipeline(unittest.TestCase):
    def test_openloop_cli(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            data = tmp_path / "data"
            results = tmp_path / "results"
            figs = tmp_path / "figures"
            t = np.arange(0, 5000, 100)

            for pwm, yl, yr in ((128, 66.4, 92.06), (255, 115.26, 146.56)):
                write_log(
                    data / f"pwm_{pwm:03d}.csv",
                    f"MODE=OPEN SETPOINT=0.00 KP=0.000 KI=0.000 KD=0.000 PWM_L={pwm} PWM_R={pwm} DURATION_MS=5000 DT_MS=100",
                    t,
                    0.0,
                    np.full(t.size, yl),
                    np.full(t.size, yr),
                    pwm,
                    pwm,
                )

            proc = subprocess.run(
                [
                    sys.executable,
                    str(ROOT / "analysis" / "analyze_openloop.py"),
                    str(data),
                    "--results-dir",
                    str(results),
                    "--fig-dir",
                    str(figs),
                ],
                capture_output=True,
                text=True,
                timeout=120,
            )
            self.assertEqual(proc.returncode, 0, msg=proc.stdout + proc.stderr)

            metrics_csv = results / "bab3_2_openloop_metrics.csv"
            self.assertTrue(metrics_csv.exists())
            self.assertTrue((results / "bab3_2_openloop_metrics.md").exists())
            self.assertTrue((figs / "bab3_2_openloop_karakteristik.png").exists())
            self.assertTrue((figs / "bab3_2_openloop_step_pwm128.png").exists())

            df = pd.read_csv(metrics_csv)
            self.assertEqual(len(df), 2)
            row = df[df["pwm_l"] == 128].iloc[0]
            self.assertAlmostEqual(row["rpm_l_mean"], 66.4, places=3)
            self.assertAlmostEqual(row["rpm_r_mean"], 92.06, places=3)
            self.assertAlmostEqual(row["delta_pct"], (92.06 - 66.4) / 66.4 * 100, places=2)

    def test_step_cli(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            data = tmp_path / "data"
            results = tmp_path / "results"
            figs = tmp_path / "figures"
            t = np.arange(0, 8000, 100)
            ts = t / 1000.0

            # Open-loop PWM 110 referensi
            write_log(
                data / "00_openloop_pwm110.csv",
                "MODE=OPEN SETPOINT=0.00 KP=0.000 KI=0.000 KD=0.000 PWM_L=110 PWM_R=110 DURATION_MS=8000 DT_MS=100",
                t,
                0.0,
                np.full(t.size, 46.7),
                np.full(t.size, 57.4),
                110,
                110,
            )

            # Closed-loop P-only sintetis: yss = 50 (sin), 60 (kanan), tau 0.05 s
            yl = 50.0 * (1.0 - np.exp(-np.maximum(ts - 0.1, 0.0) / 0.05))
            yr = 60.0 * (1.0 - np.exp(-np.maximum(ts - 0.1, 0.0) / 0.05))
            write_log(
                data / "01_variasi1_p.csv",
                "MODE=STEP SETPOINT=55.00 KP=2.000 KI=0.000 KD=0.000 PWM_L=0 PWM_R=0 DURATION_MS=8000 DT_MS=100",
                t,
                55.0,
                yl,
                yr,
                110,
                120,
            )

            proc = subprocess.run(
                [
                    sys.executable,
                    str(ROOT / "analysis" / "analyze_step.py"),
                    str(data),
                    "--results-dir",
                    str(results),
                    "--fig-dir",
                    str(figs),
                ],
                capture_output=True,
                text=True,
                timeout=120,
            )
            self.assertEqual(proc.returncode, 0, msg=proc.stdout + proc.stderr)

            csv_path = results / "bab3_3_step_metrics.csv"
            self.assertTrue(csv_path.exists())
            self.assertTrue((results / "bab3_3_step_metrics.md").exists())
            self.assertTrue((figs / "bab3_3_step_response.png").exists())

            df = pd.read_csv(csv_path)
            self.assertEqual(len(df), 4)  # 2 file x 2 motor

            p_left = df[(df["file"] == "01_variasi1_p.csv") & (df["side"] == "Kiri")].iloc[0]
            self.assertAlmostEqual(p_left["yss_mean"], 50.0, delta=1e-6)
            self.assertAlmostEqual(p_left["ess_pct"], 5.0 / 55.0 * 100.0, delta=0.01)
            # delay time diukur dari t=0 (sampel t=0..100ms bernilai 0 -> baru naik setelah 0.2 s)
            self.assertTrue(math.isfinite(p_left["td_s"]))
            self.assertTrue(math.isfinite(p_left["tr_s"]))
            self.assertAlmostEqual(p_left["mp_yss_pct"], 0.0, places=6)

            open_left = df[(df["file"] == "00_openloop_pwm110.csv") & (df["side"] == "Kiri")].iloc[0]
            self.assertAlmostEqual(open_left["yss_mean"], 46.7, places=6)
            self.assertAlmostEqual(open_left["ess_pct"], (55 - 46.7) / 55 * 100, delta=0.01)

    def test_identify_plant_cli(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            data = tmp_path / "data"
            data.mkdir()
            t = np.arange(0, 5000, 100)
            ts = t / 1000.0
            y = 64.0 * (1.0 - np.exp(-ts / 0.5))  # yss=64, tau=0.5 s
            write_log(
                data / "pwm_128.csv",
                "MODE=OPEN SETPOINT=0.00 KP=0.000 KI=0.000 KD=0.000 PWM_L=128 PWM_R=128 DURATION_MS=5000 DT_MS=100",
                t,
                0.0,
                y,
                y,
                128,
                128,
            )
            proc = subprocess.run(
                [
                    sys.executable,
                    str(ROOT / "analysis" / "identify_plant.py"),
                    str(data),
                    "--results-dir",
                    str(tmp_path / "results"),
                ],
                capture_output=True,
                text=True,
                timeout=120,
            )
            self.assertEqual(proc.returncode, 0, msg=proc.stdout + proc.stderr)
            csv_path = tmp_path / "results" / "bab3_2_identifikasi_plant.csv"
            self.assertTrue(csv_path.exists())
            df = pd.read_csv(csv_path)
            self.assertEqual(len(df), 2)
            left = df[df["side"] == "Kiri"].iloc[0]
            self.assertAlmostEqual(left["K_rpm_per_pwm"], 0.5, delta=0.02)
            self.assertAlmostEqual(left["tau_s"], 0.5, delta=0.1)
            self.assertGreater(left["r2"], 0.99)

    def test_disturbance_pipeline(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            path = tmp_path / "disturbance.csv"
            t = np.arange(0, 10100, 100)
            t_s = t / 1000.0
            rpm = np.full(t.size, 55.0)
            # Gangguan aktif mulai indeks 40 (4,0 s) sampai 55 (5,5 s)
            rpm[40:61] = 40.0
            events = [""] * t.size
            events[40] = "start"
            events[56] = "end"

            write_log(
                path,
                "MODE=PID SETPOINT=55.00 KP=2.000 KI=0.200 KD=0.000 PWM_L=0 PWM_R=0 DURATION_MS=0 DT_MS=100",
                t,
                55.0,
                rpm,
                rpm,
                100,
                100,
                events=events,
                trailing=False,
            )

            rows, ctx = analyze_log(path, band_pct=5.0, baseline_samples=20)
            self.assertEqual(len(rows), 2)
            left = rows[0]
            self.assertEqual(left["side"], "Kiri")
            self.assertTrue(left["baseline_in_band"])
            self.assertAlmostEqual(left["baseline_mean_rpm"], 55.0, places=6)
            self.assertAlmostEqual(left["max_dev_rpm"], 15.0, places=6)
            self.assertAlmostEqual(left["max_dev_pct_sp"], 15.0 / 55.0 * 100.0, places=4)
            # Recovery dari mulai: t[61]-t[40] = 2,1 s
            self.assertAlmostEqual(left["recovery_from_start_s"], 2.1, places=6)
            # Recovery dari lepas: t[61]-t[56] = 0,5 s
            self.assertAlmostEqual(left["recovery_from_release_s"], 0.5, places=6)

            csv_path, md_path = write_dist(rows, tmp_path / "results")
            self.assertTrue(csv_path.exists())
            self.assertTrue(md_path.exists())

    def test_disturbance_cli(self) -> None:
        # Pastikan entrypoint CLI (termasuk plot) berjalan pada log dengan penanda
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            data = tmp_path / "data"
            data.mkdir()
            path = data / "disturbance.csv"
            t = np.arange(0, 8100, 100)
            rpm = np.full(t.size, 55.0)
            rpm[40:56] = 42.0
            events = [""] * t.size
            events[40] = "start"
            events[56] = "end"
            write_log(
                path,
                "MODE=PID SETPOINT=55.00 KP=2.000 KI=0.200 KD=0.000 PWM_L=0 PWM_R=0 DURATION_MS=0 DT_MS=100",
                t,
                55.0,
                rpm,
                rpm,
                100,
                100,
                events=events,
                trailing=False,
            )
            proc = subprocess.run(
                [
                    sys.executable,
                    str(ROOT / "analysis" / "analyze_disturbance.py"),
                    str(data),
                    "--results-dir",
                    str(tmp_path / "results"),
                    "--fig-dir",
                    str(tmp_path / "figs"),
                ],
                capture_output=True,
                text=True,
                timeout=120,
            )
            self.assertEqual(proc.returncode, 0, msg=proc.stdout + proc.stderr)
            self.assertTrue((tmp_path / "results" / "bab3_5_disturbance_metrics.csv").exists())
            self.assertTrue((tmp_path / "figs" / "bab3_5_disturbance.png").exists())


if __name__ == "__main__":
    unittest.main()
