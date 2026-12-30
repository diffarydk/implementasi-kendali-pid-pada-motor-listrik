#pragma once

// PID diskrit posisional (sama dengan persamaan di Subbab 2.2 laporan):
//
//   u_k = Kp e_k + Ki Ta sum(e_j) + Kd (e_k - e_{k-1}) / Ta
//
// Keluaran langsung berupa PWM 0..255 (tanpa base PWM).
// Modul ini tidak bergantung pada Arduino sehingga bisa diuji di host.
class PidController {
 public:
  PidController();

  void begin(float kp, float ki, float kd, float dt, float outMin, float outMax);
  void reset();

  // Hitung keluaran PWM untuk satu langkah pencuplikan.
  float update(float setpoint, float measurement);

  float kp() const { return kp_; }
  float ki() const { return ki_; }
  float kd() const { return kd_; }
  float dt() const { return dt_; }
  float error() const { return lastError_; }
  float integralSum() const { return integralSum_; }
  float output() const { return lastOutput_; }

 private:
  static float clamp(float value, float lo, float hi);

  float kp_;
  float ki_;
  float kd_;
  float dt_;
  float outMin_;
  float outMax_;

  float integralSum_;  // jumlah galat (belum dikali Ki*Ta)
  float prevError_;
  bool hasPrevError_;
  float lastError_;
  float lastOutput_;
};
