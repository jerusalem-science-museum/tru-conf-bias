// RFID scans are diagnostic only. Only serial commands can start a pulse.
// Reader 0 corresponds to M0 in the log, reader 1 to M1.
// Swap CS_PINS to change reader numbering without changing the magnet wiring.
#include <SPI.h>
#include <MFRC522.h>

const byte CS_PINS[] = {9, 10};
const byte RESET_PIN = 7;
MFRC522 readers[2];

// Bench test only. Send single characters in Serial Monitor at 115200 baud.
// Use a supported tile: switching off or resetting the Nano releases the magnet.
// These active-HIGH modules need only digital ON/OFF control, including on D4.
const byte MAGNET_PINS[] = {4, 3};  // M0, M1. Swap entries to reverse the labels.
const unsigned long PULSE_MS = 1000;  // On time per command, in milliseconds.
const unsigned long REST_MS = 1000;   // Minimum off time before another pulse.
static_assert(PULSE_MS > 0, "Pulse duration must be positive");
static_assert(REST_MS >= 1000, "Allow at least one second between pulses");

bool active[2] = {false, false};
bool resting[2] = {false, false};
unsigned long changedAt[2] = {0, 0};

void initMagnets() {
  for (byte i = 0; i < 2; ++i) {
    digitalWrite(MAGNET_PINS[i], LOW);
    pinMode(MAGNET_PINS[i], OUTPUT);
  }
}

void printStatus() {
  for (byte i = 0; i < 2; ++i) {
    Serial.print(F("M"));
    Serial.print(i);
    Serial.print(F(" D"));
    Serial.print(MAGNET_PINS[i]);
    if (active[i]) Serial.println(F(" ON"));
    else if (resting[i]) Serial.println(F(" OFF (resting)"));
    else Serial.println(F(" OFF (ready)"));
  }
}

void stopMagnet(byte i) {
  if (!active[i]) return;
  digitalWrite(MAGNET_PINS[i], LOW);
  changedAt[i] = millis();
  active[i] = false;
  resting[i] = true;
}

void updateTimers() {
  bool changed = false;
  for (byte i = 0; i < 2; ++i) {
    // Unsigned subtraction also works when millis() wraps around.
    unsigned long elapsed = millis() - changedAt[i];
    if (active[i] && elapsed >= PULSE_MS) {
      stopMagnet(i);
      changed = true;
    } else if (resting[i] && elapsed >= REST_MS) {
      resting[i] = false;
      changed = true;
    }
  }
  if (changed) printStatus();
}

void pulse(bool useM0, bool useM1) {
  // Reject the entire request if a requested magnet is busy. Never extend a pulse.
  if ((useM0 && (active[0] || resting[0])) ||
      (useM1 && (active[1] || resting[1]))) {
    Serial.println(F("Ignored: requested magnet busy or resting."));
    return;
  }
  for (byte i = 0; i < 2; ++i) {
    if (i == 0 ? useM0 : useM1) {
      digitalWrite(MAGNET_PINS[i], HIGH);
      changedAt[i] = millis();
      active[i] = true;
    }
  }
  printStatus();
}

void serviceMagnets() {
  updateTimers();
  while (Serial.available() > 0) {
    char command = Serial.read();
    switch (command) {
      case '0':
        stopMagnet(0);
        stopMagnet(1);
        printStatus();
        break;
      case '1': pulse(true, false); break;
      case '2': pulse(false, true); break;
      case '3': pulse(true, true); break;
      case 's': case 'S': printStatus(); break;
      case '\r': case '\n': case ' ': case '\t': break;
      default: Serial.println(F("Use 1, 2, 3, 0 or s.")); break;
    }
    updateTimers();
  }
}

void printControls() {
  Serial.println(F("1=M0  2=M1  3=both  0=stop both  s=status"));
  Serial.print(F("Pulse ms: "));
  Serial.print(PULSE_MS);
  Serial.print(F("  Rest ms: "));
  Serial.println(REST_MS);
  printStatus();
}

void printReader(byte i) {
  Serial.print(F("[Reader "));
  Serial.print(i);
  Serial.print(F(" CS D"));
  Serial.print(CS_PINS[i]);
  Serial.print(F(" / M"));
  Serial.print(i);
  Serial.print(F(" D"));
  Serial.print(MAGNET_PINS[i]);
  Serial.print(F("] "));
}

void setup() {
  initMagnets();
  Serial.begin(115200);
  Serial.println(F("RFID + magnet test. Tags only print UIDs."));
  // Deselect both SPI devices before talking to either reader.
  for (byte i = 0; i < 2; ++i) {
    digitalWrite(CS_PINS[i], HIGH);
    pinMode(CS_PINS[i], OUTPUT);
  }
  SPI.begin();
  for (byte i = 0; i < 2; ++i) {
    readers[i].PCD_Init(CS_PINS[i], RESET_PIN);
    printReader(i);
    readers[i].PCD_DumpVersionToSerial();
  }
  printControls();
}

void loop() {
  // Check timers and input between synchronous RFID calls. A call in progress
  // can briefly delay a stop command or the end of a pulse.
  for (byte i = 0; i < 2; ++i) {
    serviceMagnets();
    if (!readers[i].PICC_IsNewCardPresent()) continue;
    serviceMagnets();
    if (!readers[i].PICC_ReadCardSerial()) continue;
    serviceMagnets();
    printReader(i);
    Serial.print(F("UID"));
    for (byte j = 0; j < readers[i].uid.size; ++j) {
      Serial.print(' ');
      Serial.print(readers[i].uid.uidByte[j], DEC);
    }
    Serial.println();
    // Remove and present the tag again to trigger a fresh read.
    readers[i].PICC_HaltA();
    readers[i].PCD_StopCrypto1();
  }
}
