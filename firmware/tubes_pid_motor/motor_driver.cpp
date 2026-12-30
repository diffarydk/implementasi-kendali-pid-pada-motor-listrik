#include "motor_driver.h"
#include "config.h"

void motorsBegin() {
  pinMode(PIN_PWMA, OUTPUT);
  pinMode(PIN_AIN1, OUTPUT);
  pinMode(PIN_AIN2, OUTPUT);

  pinMode(PIN_PWMB, OUTPUT);
  pinMode(PIN_BIN1, OUTPUT);
  pinMode(PIN_BIN2, OUTPUT);

  pinMode(PIN_STBY, OUTPUT);

  motorsStop();
}

void motorsForward() {
  // Arah mengikuti repo lama: IN1 = LOW, IN2 = HIGH.
  digitalWrite(PIN_AIN1, INVERT_LEFT ? HIGH : LOW);
  digitalWrite(PIN_AIN2, INVERT_LEFT ? LOW : HIGH);

  digitalWrite(PIN_BIN1, INVERT_RIGHT ? HIGH : LOW);
  digitalWrite(PIN_BIN2, INVERT_RIGHT ? LOW : HIGH);

  digitalWrite(PIN_STBY, HIGH);
}

void motorsSetPwm(int pwmLeft, int pwmRight) {
  pwmLeft = constrain(pwmLeft, 0, 255);
  pwmRight = constrain(pwmRight, 0, 255);
  analogWrite(PIN_PWMA, static_cast<uint8_t>(pwmLeft));
  analogWrite(PIN_PWMB, static_cast<uint8_t>(pwmRight));
}

void motorsStop() {
  analogWrite(PIN_PWMA, 0);
  analogWrite(PIN_PWMB, 0);
  digitalWrite(PIN_STBY, LOW);
}
