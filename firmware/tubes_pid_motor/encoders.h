#pragma once

#include <Arduino.h>

// Encoder channel A pada D11 (PB3, kiri) dan D12 (PB4, kanan),
// dihitung pada tepi turun (falling edge) melalui PCINT0.
// PPR dikonversi dari jumlah pulsa menjadi putaran poros output.
void encodersBegin();
void encodersReset();
uint32_t encodersTakeLeft();
uint32_t encodersTakeRight();
