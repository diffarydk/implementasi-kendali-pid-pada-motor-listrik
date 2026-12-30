#include "pid.h"

PidController::PidController()
    : kp_(0.0f),
      ki_(0.0f),
      kd_(0.0f),
      dt_(0.1f),
      outMin_(0.0f),
      outMax_(255.0f),
      integralSum_(0.0f),
      prevError_(0.0f),
      hasPrevError_(false),
      lastError_(0.0f),
      lastOutput_(0.0f) {}

float PidController::clamp(float value, float lo, float hi) {
  if (value > hi) return hi;
  if (value < lo) return lo;
  return value;
}

void PidController::begin(float kp, float ki, float kd, float dt, float outMin, float outMax) {
  kp_ = kp;
  ki_ = ki;
  kd_ = kd;
  dt_ = (dt > 0.0f) ? dt : 0.1f;
  outMin_ = outMin;
  outMax_ = outMax;
  reset();
}

void PidController::reset() {
  integralSum_ = 0.0f;
  prevError_ = 0.0f;
  hasPrevError_ = false;
  lastError_ = 0.0f;
  lastOutput_ = 0.0f;
}

float PidController::update(float setpoint, float measurement) {
  const float error = setpoint - measurement;

  // Derivatif backward difference; sampel pertama tidak memberi kick.
  float derivative = 0.0f;
  if (hasPrevError_) {
    derivative = (error - prevError_) / dt_;
  }

  const float pTerm = kp_ * error;
  const float dTerm = kd_ * derivative;

  float output = 0.0f;

  if (ki_ > 0.0f) {
    const float candidateSum = integralSum_ + error;
    const float iScale = ki_ * dt_;
    const float candidateRaw = pTerm + (iScale * candidateSum) + dTerm;

    if (candidateRaw > outMax_ && error > 0.0f) {
      // Anti-windup: jepit integral agar keluaran tepat di batas atas.
      const float allowedSum = (outMax_ - pTerm - dTerm) / iScale;
      integralSum_ = clamp(allowedSum, 0.0f, candidateSum);
    } else {
      // Saat error negatif integral boleh turun (unwind) hingga nol; pada
      // aktuator satu arah (PWM >= 0) akumulasi integral tidak negatif.
      integralSum_ = (candidateSum > 0.0f) ? candidateSum : 0.0f;
    }

    output = clamp(pTerm + (iScale * integralSum_) + dTerm, outMin_, outMax_);
  } else {
    integralSum_ = 0.0f;
    output = clamp(pTerm + dTerm, outMin_, outMax_);
  }

  prevError_ = error;
  hasPrevError_ = true;
  lastError_ = error;
  lastOutput_ = output;
  return output;
}
