#pragma once

#include <Arduino.h>

// Driver TB6612FNG: arah putaran tetap maju, kecepatan diatur PWM 0..255.
void motorsBegin();
void motorsForward();
void motorsSetPwm(int pwmLeft, int pwmRight);
void motorsStop();
