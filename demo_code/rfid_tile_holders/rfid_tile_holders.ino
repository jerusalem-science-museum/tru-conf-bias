// Two independent RFID tile holders. One tag per reader.
// Serial Monitor, 115200 baud: 1 releases M0, 2 releases M1, 0 releases both,
// s reports status. A release also cancels a pending activation.
// Support the tiles during testing. Reset or loss of power can release them.
#include <SPI.h>
#include <MFRC522.h>

// Entries at the same index form a pair. Swap one array to change the pairing.
const byte CS_PINS[] = {10, 9};
const byte EM_PINS[] = {7, 6};
const byte RESET_PIN = 4 ;
const unsigned long ACTIVATION_DELAY_MS = 250;
const unsigned long TAG_LOSS_MS = 2000;
const unsigned long MAX_HOLD_MS = 15000UL;
const unsigned long POLL_MS = 75;  // Minimum interval between scans of each reader.

enum Phase { EMPTY, WAITING, HOLDING, RELEASING };
struct Station {
  Phase phase;
  byte uid[10];
  byte size;
  unsigned long detectedAt;
  unsigned long lastSeen;
  unsigned long activatedAt;
  unsigned long lastPoll;
};

MFRC522 readers[2];
Station stations[2] = {};

void printPair(byte i) {
  Serial.print(F("[Reader "));
  Serial.print(i);
  Serial.print(F(" D"));
  Serial.print(CS_PINS[i]);
  Serial.print(F(" / M"));
  Serial.print(i);
  Serial.print(F(" D"));
  Serial.print(EM_PINS[i]);
  Serial.print(F("] "));
}

void printStatus(byte i) {
  printPair(i);
  switch (stations[i].phase) {
    case EMPTY:    Serial.println(F("OFF, ready")); break;
    case WAITING:  Serial.println(F("OFF, confirming tag")); break;
    case HOLDING:  Serial.println(F("ON, holding")); break;
    case RELEASING: Serial.println(F("OFF, waiting for tile change")); break;
  }
}

// A timeout or operator release stays in effect while that same UID remains.
// A different UID, or an absence of TAG_LOSS_MS, allows a new activation.
void releasePair(byte i) {
  digitalWrite(EM_PINS[i], LOW);
  if (stations[i].phase != EMPTY) stations[i].phase = RELEASING;
}

void checkTimers(byte i) {
  Station &st = stations[i];
  unsigned long now = millis();
  if (st.phase == EMPTY) return;
  if (now - st.lastSeen >= TAG_LOSS_MS) {
    digitalWrite(EM_PINS[i], LOW);
    st.phase = EMPTY;
    printPair(i);
    Serial.println(F("Tag lost, OFF, ready"));
  } else if (st.phase == HOLDING && now - st.activatedAt >= MAX_HOLD_MS) {
    releasePair(i);
    printPair(i);
    Serial.println(F("Hold timeout, OFF"));
  }
}

void processCommand(char command) {
  switch (command) {
    case '0':
      releasePair(0);
      releasePair(1);
      Serial.println(F("Both magnets OFF"));
      break;
    case '1': case '2':
      releasePair(command - '1');
      printStatus(command - '1');
      break;
    case 's': case 'S':
      printStatus(0);
      printStatus(1);
      break;
    case ' ': case '\r': case '\n': case '\t': break;
    default: Serial.println(F("1=M0 off, 2=M1 off, 0=both off, s=status")); break;
  }
}

void serviceControls() {
  checkTimers(0);
  checkTimers(1);
  if (Serial.available() > 0) processCommand(Serial.read());
}

void observeTag(byte i) {
  Station &st = stations[i];
  const MFRC522::Uid &tag = readers[i].uid;
  unsigned long now = millis();
  if (st.phase == EMPTY || st.size != tag.size ||
      memcmp(st.uid, tag.uidByte, tag.size) != 0) {
    // A replacement tile gets its own confirmation delay and hold timer.
    digitalWrite(EM_PINS[i], LOW);
    st.phase = WAITING;
    st.size = tag.size;
    memcpy(st.uid, tag.uidByte, tag.size);
    st.detectedAt = now;
    printPair(i);
    Serial.print(F("Detected UID"));
    for (byte j = 0; j < st.size; ++j) {
      Serial.print(' ');
      Serial.print(st.uid[j], DEC);
    }
    Serial.println();
  }
  st.lastSeen = now;
  // Activate only on a successful read, never just because a timer elapsed.
  if (st.phase == WAITING && now - st.detectedAt >= ACTIVATION_DELAY_MS) {
    digitalWrite(EM_PINS[i], HIGH);
    st.activatedAt = millis();
    st.phase = HOLDING;
    printStatus(i);
  }
}

void pollReader(byte i) {
  Station &st = stations[i];
  unsigned long now = millis();
  if (now - st.lastPoll < POLL_MS) return;
  st.lastPoll = now;

  // Wake both newly arrived and previously halted tags. Only a successful
  // UID read refreshes lastSeen. Missed reads leave the loss timer running.
  byte atqa[2];
  byte length = sizeof(atqa);
  MFRC522::StatusCode result = readers[i].PICC_WakeupA(atqa, &length);
  if (result != MFRC522::STATUS_OK && result != MFRC522::STATUS_COLLISION) return;
  serviceControls();
  if (!readers[i].PICC_ReadCardSerial()) return;
  serviceControls();
  observeTag(i);
  readers[i].PICC_HaltA();
  readers[i].PCD_StopCrypto1();
}

void setup() {
  for (byte i = 0; i < 2; ++i) {
    // Set each idle level before enabling its output to avoid a startup pulse.
    digitalWrite(EM_PINS[i], LOW);   // Active-high magnet driver: LOW keeps the magnet off.
    pinMode(EM_PINS[i], OUTPUT);
    digitalWrite(CS_PINS[i], HIGH);  // Active-low chip select: HIGH keeps the reader deselected.
    pinMode(CS_PINS[i], OUTPUT);
  }
  Serial.begin(115200);
  SPI.begin();
  for (byte i = 0; i < 2; ++i) {
    readers[i].PCD_Init(CS_PINS[i], RESET_PIN);
    printPair(i);
    readers[i].PCD_DumpVersionToSerial();
  }
  Serial.println(F("1=M0 off, 2=M1 off, 0=both off, s=status"));
}

void loop() {
  for (byte i = 0; i < 2; ++i) {
    serviceControls();
    pollReader(i);
  }
}
