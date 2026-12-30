"""Uji unit definisi metrik respons transien."""

from __future__ import annotations

import math
import sys
import unittest
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "analysis"))

from metrics import (  # noqa: E402
    compute_step_metrics,
    delay_time,
    first_crossing_time,
    rise_time,
    settling_time,
    steady_state,
)


class TestMetrics(unittest.TestCase):
    def test_first_crossing_interpolation(self) -> None:
        t = np.array([0.0, 1.0])
        y = np.array([0.0, 10.0])
        self.assertAlmostEqual(first_crossing_time(t, y, 5.0), 0.5)
        self.assertTrue(math.isnan(first_crossing_time(t, y, 11.0)))

    def test_first_order_analytics(self) -> None:
        tau = 0.2
        t = np.arange(0.0, 2.0, 0.0005)
        y = 100.0 * (1.0 - np.exp(-t / tau))
        # Td = tau ln 2 ; Tr (10-90%) = tau ln 9
        self.assertAlmostEqual(delay_time(t, y, 100.0), tau * math.log(2.0), delta=2e-3)
        self.assertAlmostEqual(rise_time(t, y, 100.0), tau * math.log(9.0), delta=2e-3)

        m = compute_step_metrics(t, y, setpoint=100.0, yss=100.0)
        self.assertAlmostEqual(m["td_s"], 0.1386, delta=2e-3)
        self.assertAlmostEqual(m["tr_s"], 0.4394, delta=2e-3)
        self.assertTrue(math.isnan(m["tp_s"]))  # tanpa overshoot
        self.assertAlmostEqual(m["mp_yss_pct"], 0.0, places=6)
        self.assertAlmostEqual(m["ess_pct"], 0.0, places=6)
        # ±2% SP -> t = tau ln(50)
        self.assertAlmostEqual(m["ts2_sp_s"], tau * math.log(50.0), delta=2e-3)

    def test_p_only_never_reaches_setpoint(self) -> None:
        # Plant 1/(0.2s+1), Kp=2 -> closed-loop yss = 2/3 * 100 RPM
        tau_cl = 0.2 / 3.0
        t = np.arange(0.0, 2.0, 0.0005)
        y = (100.0 * 2.0 / 3.0) * (1.0 - np.exp(-t / tau_cl))
        m = compute_step_metrics(t, y, setpoint=100.0, yss=100.0 * 2.0 / 3.0)
        self.assertAlmostEqual(m["td_s"], 0.0462, delta=2e-3)
        self.assertAlmostEqual(m["tr_s"], 0.1465, delta=2e-3)
        self.assertAlmostEqual(m["mp_yss_pct"], 0.0, places=6)
        self.assertAlmostEqual(m["ess_pct"], 33.3333, delta=0.05)
        self.assertTrue(math.isnan(m["tp_s"]))
        self.assertTrue(math.isnan(m["ts2_sp_s"]))
        self.assertTrue(math.isnan(m["ts5_sp_s"]))
        # terhadap yss sendiri tetap bisa dihitung
        self.assertFalse(math.isnan(m["ts5_yss_s"]))

    def test_overshoot_and_ess(self) -> None:
        t = np.arange(0.0, 5.0, 0.1)
        y = 100.0 * (1.0 - np.exp(-t / 0.3)) + 35.0 * np.exp(-(((t - 0.5) / 0.15) ** 2))
        m = compute_step_metrics(t, y, setpoint=100.0, yss=100.0)
        self.assertAlmostEqual(m["tp_s"], 0.5, delta=0.11)
        self.assertGreater(m["mp_yss_pct"], 15.0)
        self.assertLess(m["mp_yss_pct"], 25.0)
        self.assertGreaterEqual(m["ts5_sp_s"], 0.0)

        m2 = compute_step_metrics(t, y * 0.8, setpoint=100.0, yss=80.0)
        self.assertAlmostEqual(m2["ess_pct"], 20.0, places=6)

    def test_settling_time_exact(self) -> None:
        t = np.array([0.0, 1.0, 2.0, 3.0, 4.0, 5.0])
        y = np.array([0.0, 100.0, 120.0, 90.0, 99.0, 101.0])
        # di luar pita ±5%: indeks 0, 2, 3 -> sampel pertama setelah = indeks 4
        self.assertEqual(settling_time(t, y, 100.0, 0.05), 4.0)
        # masih di luar pita di akhir -> NaN
        y2 = np.array([0.0, 100.0, 120.0, 90.0, 99.0, 120.0])
        self.assertTrue(math.isnan(settling_time(t, y2, 100.0, 0.05)))

    def test_steady_state_mean_std(self) -> None:
        y = list(range(30))
        mean, std = steady_state(y, 20)
        self.assertAlmostEqual(mean, np.mean(range(10, 30)))
        self.assertAlmostEqual(std, np.std(range(10, 30), ddof=1))


if __name__ == "__main__":
    unittest.main()
