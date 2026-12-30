// ============================================================
// TUBES SISTEM KENDALI DAN MEKANIKA - KELOMPOK 6
// Dual PID Diskrit Motor DC - Arduino Uno + TB6612FNG + 2 Encoder
//
// Fitur:
//  - Mode OPEN     : karakterisasi open-loop (Bab 3.2)
//  - Mode STEP     : uji step response closed-loop berdurasi (Bab 3.3)
//  - Mode RUN      : closed-loop kontinu + penanda gangguan (Bab 3.5)
//  - Sampling 100 ms berbasis Timer1, PID posisional sesuai Subbab 2.2
//
// Protokol lengkap: docs/PROTOCOL.md
// ============================================================

#include <ctype.h>
#include <math.h>
#include <stdlib.h>
#include <string.h>

#include "config.h"
#include "encoders.h"
#include "motor_driver.h"
#include "pid.h"

enum class RunMode : uint8_t { IDLE, OPEN_LOOP, STEP, PID_CONTINUOUS };

// ------------------------------------------------------------
// Timer1 CTC -> tick kontrol tiap 100 ms
// ------------------------------------------------------------
static volatile bool controlTick = false;

ISR(TIMER1_COMPA_vect) { controlTick = true; }

static void timerBegin() {
  noInterrupts();
  TCCR1A = 0;
  TCCR1B = 0;
  TCNT1 = 0;
  OCR1A = TIMER1_OCR1A;
  TCCR1B |= _BV(WGM12);              // CTC
  TCCR1B |= _BV(CS12) | _BV(CS10);   // prescaler 1024
  TIFR1 |= _BV(OCF1A);
  TIMSK1 |= _BV(OCIE1A);
  interrupts();
}

static void resetTimerPhase() {
  noInterrupts();
  TCNT1 = 0;
  TIFR1 |= _BV(OCF1A);
  controlTick = false;
  interrupts();
}

// ------------------------------------------------------------
// State eksekusi
// ------------------------------------------------------------
struct RunContext {
  RunMode mode = RunMode::IDLE;
  bool active = false;
  float setpoint = 0.0f;
  float kp = 0.0f;
  float ki = 0.0f;
  float kd = 0.0f;
  int pwmLeftTarget = 0;
  int pwmRightTarget = 0;
  int pwmLeft = 0;
  int pwmRight = 0;
  uint32_t durationMs = 0;  // 0 = kontinu sampai STOP
  uint32_t sampleIndex = 0;
  uint32_t loggedSamples = 0;
  float rpmFilteredLeft = 0.0f;
  float rpmFilteredRight = 0.0f;
  char pendingEvent[16] = {0};
  bool hasPendingEvent = false;
};

static RunContext run;
static PidController pidLeft;
static PidController pidRight;

static char cmdBuffer[96];
static uint8_t cmdLength = 0;

// ------------------------------------------------------------
// Utilitas output CSV
// ------------------------------------------------------------
static const char* modeName(RunMode mode) {
  switch (mode) {
    case RunMode::OPEN_LOOP:
      return "OPEN";
    case RunMode::STEP:
      return "STEP";
    case RunMode::PID_CONTINUOUS:
      return "PID";
    default:
      return "IDLE";
  }
}

static void printMetadata() {
  Serial.print(F("# TUBES_PID_MOTOR v2.0 MODE="));
  Serial.print(modeName(run.mode));
  Serial.print(F(" SETPOINT="));
  Serial.print(run.setpoint, 2);
  Serial.print(F(" KP="));
  Serial.print(run.kp, 3);
  Serial.print(F(" KI="));
  Serial.print(run.ki, 3);
  Serial.print(F(" KD="));
  Serial.print(run.kd, 3);
  Serial.print(F(" PWM_L="));
  Serial.print(run.pwmLeftTarget);
  Serial.print(F(" PWM_R="));
  Serial.print(run.pwmRightTarget);
  Serial.print(F(" DURATION_MS="));
  Serial.print(run.durationMs);
  Serial.print(F(" DT_MS="));
  Serial.println(SAMPLE_TIME_MS);
}

static void printHeader() {
  Serial.println(F("t_ms,setpoint,rpm_l,rpm_r,pwm_l,pwm_r,err_l,err_r,event"));
}

static void emitSample(uint32_t tMs, float rpmLeft, float rpmRight, float errLeft,
                       float errRight) {
  Serial.print(tMs);
  Serial.print(',');
  Serial.print(run.setpoint, 2);
  Serial.print(',');
  Serial.print(rpmLeft, 2);
  Serial.print(',');
  Serial.print(rpmRight, 2);
  Serial.print(',');
  Serial.print(run.pwmLeft);
  Serial.print(',');
  Serial.print(run.pwmRight);
  Serial.print(',');
  Serial.print(errLeft, 2);
  Serial.print(',');
  Serial.print(errRight, 2);
  Serial.print(',');

  if (run.hasPendingEvent) {
    Serial.print(run.pendingEvent);
    run.hasPendingEvent = false;
    run.pendingEvent[0] = '\0';
  }
  Serial.println();

  ++run.loggedSamples;
}

static void finishRun(const char* reason) {
  if (!run.active) return;

  motorsStop();

  Serial.print(F("RUN_DONE reason="));
  Serial.print(reason);
  Serial.print(F(" samples="));
  Serial.println(run.loggedSamples);
  Serial.println(F("READY"));

  run.active = false;
  run.mode = RunMode::IDLE;
  run.hasPendingEvent = false;
  run.pendingEvent[0] = '\0';
}

// ------------------------------------------------------------
// Eksekusi kontrol
// ------------------------------------------------------------
static int pwmFromOutput(float output) {
  // Output sudah dijepit 0..255 oleh PidController; bulatkan ke integer terdekat.
  return static_cast<int>(output + 0.5f);
}

static void startRun(RunMode mode, float setpoint, float kp, float ki, float kd,
                     int pwmLeftTarget, int pwmRightTarget, uint32_t durationMs) {
  run = RunContext();
  run.mode = mode;
  run.setpoint = (mode == RunMode::OPEN_LOOP) ? 0.0f : setpoint;
  run.kp = (mode == RunMode::OPEN_LOOP) ? 0.0f : kp;
  run.ki = (mode == RunMode::OPEN_LOOP) ? 0.0f : ki;
  run.kd = (mode == RunMode::OPEN_LOOP) ? 0.0f : kd;
  run.pwmLeftTarget = pwmLeftTarget;
  run.pwmRightTarget = pwmRightTarget;
  run.durationMs = durationMs;

  printMetadata();
  printHeader();

  encodersReset();
  pidLeft.begin(run.kp, run.ki, run.kd, SAMPLE_TIME_S, PWM_MIN_F, PWM_MAX_F);
  pidRight.begin(run.kp, run.ki, run.kd, SAMPLE_TIME_S, PWM_MIN_F, PWM_MAX_F);

  motorsForward();
  motorsSetPwm(0, 0);
  resetTimerPhase();

  run.active = true;
  run.sampleIndex = 0;
  run.loggedSamples = 0;

  // Sampel t = 0 (kondisi awal sebelum motor berputar).
  if (mode == RunMode::OPEN_LOOP) {
    run.pwmLeft = pwmLeftTarget;
    run.pwmRight = pwmRightTarget;
    motorsSetPwm(run.pwmLeft, run.pwmRight);
    emitSample(0, 0.0f, 0.0f, 0.0f, 0.0f);
  } else {
    const float outLeft = pidLeft.update(run.setpoint, 0.0f);
    const float outRight = pidRight.update(run.setpoint, 0.0f);
    run.pwmLeft = pwmFromOutput(outLeft);
    run.pwmRight = pwmFromOutput(outRight);
    motorsSetPwm(run.pwmLeft, run.pwmRight);
    emitSample(0, 0.0f, 0.0f, run.setpoint, run.setpoint);
  }
}

static void serviceControlTick() {
  if (!controlTick) return;
  controlTick = false;

  if (!run.active) return;

  ++run.sampleIndex;
  const uint32_t tMs = run.sampleIndex * static_cast<uint32_t>(SAMPLE_TIME_MS);

  // Sampel terakhir yang dicetak adalah t = durationMs - SAMPLE_TIME_MS.
  if (run.durationMs > 0 && tMs >= run.durationMs) {
    finishRun("duration");
    return;
  }

  const uint32_t countLeft = encodersTakeLeft();
  const uint32_t countRight = encodersTakeRight();

  const float rawRpmLeft =
      (static_cast<float>(countLeft) * 60.0f) / (ENCODER_PPR_LEFT * SAMPLE_TIME_S);
  const float rawRpmRight =
      (static_cast<float>(countRight) * 60.0f) / (ENCODER_PPR_RIGHT * SAMPLE_TIME_S);

  // Tolak pembacaan yang tidak mungkin secara fisik (lonjakan noise encoder),
  // lalu haluskan kuantisasi dengan filter EMA.
  const bool validLeft =
      (rawRpmLeft <= RPM_MAX_PLAUSIBLE) &&
      (fabs(rawRpmLeft - run.rpmFilteredLeft) <= RPM_MAX_STEP);
  const bool validRight =
      (rawRpmRight <= RPM_MAX_PLAUSIBLE) &&
      (fabs(rawRpmRight - run.rpmFilteredRight) <= RPM_MAX_STEP);

  if (validLeft) {
    run.rpmFilteredLeft += RPM_FILTER_ALPHA * (rawRpmLeft - run.rpmFilteredLeft);
  }
  if (validRight) {
    run.rpmFilteredRight += RPM_FILTER_ALPHA * (rawRpmRight - run.rpmFilteredRight);
  }

  const float rpmLeft = run.rpmFilteredLeft;
  const float rpmRight = run.rpmFilteredRight;

  float errLeft = 0.0f;
  float errRight = 0.0f;

  if (run.mode == RunMode::OPEN_LOOP) {
    run.pwmLeft = constrain(run.pwmLeftTarget, 0, 255);
    run.pwmRight = constrain(run.pwmRightTarget, 0, 255);
    motorsSetPwm(run.pwmLeft, run.pwmRight);
  } else {
    errLeft = run.setpoint - rpmLeft;
    errRight = run.setpoint - rpmRight;

    const float outLeft = pidLeft.update(run.setpoint, rpmLeft);
    const float outRight = pidRight.update(run.setpoint, rpmRight);

    run.pwmLeft = pwmFromOutput(outLeft);
    run.pwmRight = pwmFromOutput(outRight);
    motorsSetPwm(run.pwmLeft, run.pwmRight);
  }

  emitSample(tMs, rpmLeft, rpmRight, errLeft, errRight);
}

// ------------------------------------------------------------
// Parser perintah serial
// ------------------------------------------------------------
static bool parseFloatStrict(const char* text, float& value) {
  if (text == nullptr || *text == '\0') return false;
  char* end = nullptr;
  const double parsed = strtod(text, &end);
  if (end == text || *end != '\0') return false;
  if (!isfinite(parsed)) return false;
  value = static_cast<float>(parsed);
  return true;
}

static bool parseULongStrict(const char* text, uint32_t& value) {
  if (text == nullptr || *text == '\0') return false;
  char* end = nullptr;
  const unsigned long parsed = strtoul(text, &end, 10);
  if (end == text || *end != '\0') return false;
  value = static_cast<uint32_t>(parsed);
  return true;
}

static bool validGains(float kp, float ki, float kd) {
  if (kp < 0.0f || ki < 0.0f || kd < 0.0f) return false;
  if (kp == 0.0f && ki == 0.0f && kd == 0.0f) return false;
  return true;
}

static bool validSetpoint(float setpoint) {
  return (setpoint > 0.0f) && (setpoint <= MAX_SETPOINT_RPM);
}

static bool validDuration(uint32_t durationMs) {
  return (durationMs >= MIN_DURATION_MS) && (durationMs <= MAX_DURATION_MS);
}

static bool validPwm(long pwm) { return (pwm >= 0) && (pwm <= 255); }

static void printHelp() {
  Serial.println(F("# Perintah:"));
  Serial.println(F("#   PING"));
  Serial.println(F("#   STATUS"));
  Serial.println(F("#   OPEN <pwm> <durasi_ms>"));
  Serial.println(F("#   OPEN <pwm_l> <pwm_r> <durasi_ms>"));
  Serial.println(F("#   STEP <sp> <kp> <ki> <kd> [durasi_ms=8000]"));
  Serial.println(F("#   RUN <sp> <kp> <ki> <kd>        (kontinu, hentikan dgn STOP)"));
  Serial.println(F("#   MARK <label>                   (penanda event pada sampel berikutnya)"));
  Serial.println(F("#   STOP"));
  Serial.println(F("#   HELP"));
}

static void printStatus() {
  Serial.print(F("STATUS mode="));
  Serial.print(modeName(run.mode));
  Serial.print(F(" active="));
  Serial.print(run.active ? 1 : 0);
  if (run.active) {
    Serial.print(F(" setpoint="));
    Serial.print(run.setpoint, 2);
    Serial.print(F(" kp="));
    Serial.print(run.kp, 3);
    Serial.print(F(" ki="));
    Serial.print(run.ki, 3);
    Serial.print(F(" kd="));
    Serial.print(run.kd, 3);
    Serial.print(F(" samples="));
    Serial.print(run.loggedSamples);
  }
  Serial.println();
}

static void handleCommand(char* line) {
  // Tokenisasi
  char* tokens[8];
  int argc = 0;
  char* token = strtok(line, " \t");
  while (token != nullptr && argc < 8) {
    tokens[argc++] = token;
    token = strtok(nullptr, " \t");
  }
  if (argc == 0) return;

  // Nama perintah tidak case-sensitive
  for (char* p = tokens[0]; *p != '\0'; ++p) {
    *p = static_cast<char>(tolower(static_cast<unsigned char>(*p)));
  }

  if (strcmp(tokens[0], "ping") == 0) {
    Serial.println(F("PONG"));
    return;
  }

  if (strcmp(tokens[0], "help") == 0) {
    printHelp();
    return;
  }

  if (strcmp(tokens[0], "status") == 0) {
    printStatus();
    return;
  }

  if (strcmp(tokens[0], "stop") == 0) {
    if (run.active) {
      finishRun("stop");
    } else {
      Serial.println(F("OK idle"));
    }
    return;
  }

  if (strcmp(tokens[0], "mark") == 0) {
    if (!run.active) {
      Serial.println(F("ERR not_running"));
      return;
    }
    const char* label = (argc >= 2 && tokens[1][0] != '\0') ? tokens[1] : "mark";
    strncpy(run.pendingEvent, label, sizeof(run.pendingEvent) - 1);
    run.pendingEvent[sizeof(run.pendingEvent) - 1] = '\0';
    run.hasPendingEvent = true;
    return;
  }

  const bool isOpen = (strcmp(tokens[0], "open") == 0);
  const bool isStep = (strcmp(tokens[0], "step") == 0);
  const bool isRun = (strcmp(tokens[0], "run") == 0);

  if (!isOpen && !isStep && !isRun) {
    Serial.println(F("ERR unknown_command"));
    return;
  }

  if (run.active) {
    Serial.println(F("ERR busy"));
    return;
  }

  if (isOpen) {
    if (argc != 3 && argc != 4) {
      Serial.println(F("ERR usage: OPEN <pwm> <durasi_ms> | OPEN <pwm_l> <pwm_r> <durasi_ms>"));
      return;
    }

    long pwmLeft = 0;
    long pwmRight = 0;
    uint32_t durationMs = 0;

    if (argc == 3) {
      uint32_t pwmValue = 0;
      if (!parseULongStrict(tokens[1], pwmValue) || !validPwm(static_cast<long>(pwmValue)) ||
          !parseULongStrict(tokens[2], durationMs) || !validDuration(durationMs)) {
        Serial.println(F("ERR invalid_argument"));
        return;
      }
      pwmLeft = static_cast<long>(pwmValue);
      pwmRight = static_cast<long>(pwmValue);
    } else {
      uint32_t pwmLeftValue = 0;
      uint32_t pwmRightValue = 0;
      if (!parseULongStrict(tokens[1], pwmLeftValue) ||
          !parseULongStrict(tokens[2], pwmRightValue) ||
          !validPwm(static_cast<long>(pwmLeftValue)) ||
          !validPwm(static_cast<long>(pwmRightValue)) ||
          !parseULongStrict(tokens[3], durationMs) || !validDuration(durationMs)) {
        Serial.println(F("ERR invalid_argument"));
        return;
      }
      pwmLeft = static_cast<long>(pwmLeftValue);
      pwmRight = static_cast<long>(pwmRightValue);
    }

    startRun(RunMode::OPEN_LOOP, 0.0f, 0.0f, 0.0f, 0.0f, static_cast<int>(pwmLeft),
             static_cast<int>(pwmRight), durationMs);
    return;
  }

  // STEP atau RUN: <sp> <kp> <ki> <kd> [durasi_ms]
  if ((isStep && (argc != 5 && argc != 6)) || (isRun && argc != 5)) {
    Serial.println(F("ERR usage: STEP <sp> <kp> <ki> <kd> [durasi_ms] | RUN <sp> <kp> <ki> <kd>"));
    return;
  }

  float setpoint = 0.0f;
  float kp = 0.0f;
  float ki = 0.0f;
  float kd = 0.0f;

  if (!parseFloatStrict(tokens[1], setpoint) || !parseFloatStrict(tokens[2], kp) ||
      !parseFloatStrict(tokens[3], ki) || !parseFloatStrict(tokens[4], kd) ||
      !validSetpoint(setpoint) || !validGains(kp, ki, kd)) {
    Serial.println(F("ERR invalid_argument"));
    return;
  }

  if (isStep) {
    uint32_t durationMs = DEFAULT_STEP_DURATION_MS;
    if (argc == 6) {
      if (!parseULongStrict(tokens[5], durationMs) || !validDuration(durationMs)) {
        Serial.println(F("ERR invalid_argument"));
        return;
      }
    }
    startRun(RunMode::STEP, setpoint, kp, ki, kd, 0, 0, durationMs);
  } else {
    startRun(RunMode::PID_CONTINUOUS, setpoint, kp, ki, kd, 0, 0, 0);
  }
}

static void pollSerial() {
  while (Serial.available() > 0) {
    const int incoming = Serial.read();
    if (incoming < 0) break;
    const char c = static_cast<char>(incoming);

    if (c == '\r') continue;

    if (c == '\n') {
      cmdBuffer[cmdLength] = '\0';
      cmdLength = 0;
      handleCommand(cmdBuffer);
    } else if (cmdLength < sizeof(cmdBuffer) - 1) {
      cmdBuffer[cmdLength++] = c;
    } else {
      // Buffer penuh: buang sampai newline berikutnya.
      cmdLength = 0;
      Serial.println(F("ERR line_too_long"));
    }
  }
}

// ------------------------------------------------------------
// setup & loop
// ------------------------------------------------------------
void setup() {
  Serial.begin(SERIAL_BAUD);

  motorsBegin();
  encodersBegin();
  timerBegin();

  Serial.println(F("# TUBES_PID_MOTOR v2.0 - Dual PID Diskrit Motor DC"));
  Serial.println(F("# Arduino Uno + TB6612FNG + 2 rotary encoder"));
  Serial.println(F("# Ketik HELP untuk daftar perintah"));
  Serial.println(F("READY"));
}

void loop() {
  pollSerial();
  serviceControlTick();
}
