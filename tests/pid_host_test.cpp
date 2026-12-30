// Uji host untuk PidController (tanpa dependensi Arduino).
#include <cassert>
#include <cmath>
#include <cstdio>

#include "pid.h"

static bool near(float a, float b, float tol = 1e-3f) {
  return std::fabs(a - b) <= tol;
}

int main() {
  PidController pid;

  // --- Hanya P: Kp=2, e=55 -> 110; sampel ke-2 rpm=22 -> e=33 -> 66 ---
  pid.begin(2.0f, 0.0f, 0.0f, 0.1f, 0.0f, 255.0f);
  assert(near(pid.update(55.0f, 0.0f), 110.0f));
  assert(near(pid.update(55.0f, 22.0f), 66.0f));
  assert(near(pid.integralSum(), 0.0f));

  // --- PI: Kp=2, Ki=0.8, Ta=0.1 ---
  // sampel 1: e=55 -> 2*55 + 0.8*0.1*55 = 114.4
  // sampel 2: e=55 -> 2*55 + 0.08*110 = 118.8
  pid.begin(2.0f, 0.8f, 0.0f, 0.1f, 0.0f, 255.0f);
  assert(near(pid.update(55.0f, 0.0f), 114.4f));
  assert(near(pid.update(55.0f, 0.0f), 118.8f));

  // --- Derivatif: sampel pertama tanpa kick, lalu Kd*(de/Ta) ---
  pid.begin(0.0f, 0.0f, 1.0f, 0.1f, 0.0f, 255.0f);
  assert(near(pid.update(55.0f, 0.0f), 0.0f));   // e1=55, sampel pertama -> 0
  assert(near(pid.update(55.0f, 15.0f), 0.0f));  // e2=40, de=-15 -> -150 -> clamp 0
  assert(near(pid.update(55.0f, 12.0f), 30.0f)); // e3=43, de=+3 -> 1*(3/0.1)=30

  // --- Anti-windup: Ki=10, Ta=0.1, e=100 berulang -> keluaran jenuh 255 ---
  pid.begin(0.0f, 10.0f, 0.0f, 0.1f, 0.0f, 255.0f);
  float u = 0.0f;
  for (int i = 0; i < 10; ++i) {
    u = pid.update(100.0f, 0.0f);
  }
  assert(near(u, 255.0f));
  // Integral berhenti di 255 (bukan 1000), error negatif menurunkan keluaran.
  assert(near(pid.integralSum(), 255.0f, 0.01f));
  assert(near(pid.update(100.0f, 120.0f), 235.0f, 0.01f));  // e=-20 -> sum 235

  // --- Error negatif tidak membuat integral negatif (aktuator satu arah) ---
  pid.begin(0.0f, 10.0f, 0.0f, 0.1f, 0.0f, 255.0f);
  assert(near(pid.update(55.0f, 100.0f), 0.0f));
  assert(near(pid.integralSum(), 0.0f));

  // --- Batas bawah: P negatif dijepit 0 ---
  pid.begin(2.0f, 0.0f, 0.0f, 0.1f, 0.0f, 255.0f);
  assert(near(pid.update(0.0f, 50.0f), 0.0f));

  std::printf("OK: seluruh uji host PidController lulus\n");
  return 0;
}
