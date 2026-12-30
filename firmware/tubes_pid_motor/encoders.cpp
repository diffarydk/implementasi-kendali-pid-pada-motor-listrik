#include "encoders.h"
#include "config.h"

// Static assert sederhana: modul ini mengasumsikan pin D11/D12 (PB3/PB4).
static_assert(PIN_ENC_LEFT == 11 && PIN_ENC_RIGHT == 12,
              "Modul encoder default memakai D11 (PB3) dan D12 (PB4); "
              "sesuaikan ISR bila wiring diubah.");

static volatile uint32_t pulseLeft = 0;
static volatile uint32_t pulseRight = 0;
static volatile uint8_t previousPortB = 0;
static volatile uint32_t lastAcceptedLeftUs = 0;
static volatile uint32_t lastAcceptedRightUs = 0;

ISR(PCINT0_vect) {
  const uint8_t current = PINB;
  const uint32_t now = micros();

  // Tepi turun pada PB3 -> encoder kiri
  if ((previousPortB & _BV(PB3)) && !(current & _BV(PB3))) {
    if (static_cast<uint32_t>(now - lastAcceptedLeftUs) >= ENCODER_GLITCH_US) {
      ++pulseLeft;
      lastAcceptedLeftUs = now;
    }
  }

  // Tepi turun pada PB4 -> encoder kanan
  if ((previousPortB & _BV(PB4)) && !(current & _BV(PB4))) {
    if (static_cast<uint32_t>(now - lastAcceptedRightUs) >= ENCODER_GLITCH_US) {
      ++pulseRight;
      lastAcceptedRightUs = now;
    }
  }

  previousPortB = current;
}

void encodersBegin() {
  pinMode(PIN_ENC_LEFT, INPUT_PULLUP);
  pinMode(PIN_ENC_RIGHT, INPUT_PULLUP);

  noInterrupts();
  pulseLeft = 0;
  pulseRight = 0;
  previousPortB = PINB;
  lastAcceptedLeftUs = micros();
  lastAcceptedRightUs = micros();

  PCIFR |= _BV(PCIF0);
  PCMSK0 |= _BV(PCINT3) | _BV(PCINT4);
  PCICR |= _BV(PCIE0);
  interrupts();
}

void encodersReset() {
  noInterrupts();
  pulseLeft = 0;
  pulseRight = 0;
  previousPortB = PINB;
  lastAcceptedLeftUs = micros();
  lastAcceptedRightUs = micros();
  interrupts();
}

uint32_t encodersTakeLeft() {
  noInterrupts();
  const uint32_t value = pulseLeft;
  pulseLeft = 0;
  interrupts();
  return value;
}

uint32_t encodersTakeRight() {
  noInterrupts();
  const uint32_t value = pulseRight;
  pulseRight = 0;
  interrupts();
  return value;
}
