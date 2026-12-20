#include "tile_slot.h"

const unsigned long POLL_MS = 75;
const unsigned long ACTIVATION_DELAY_MS = 250;
const unsigned long TAG_LOSS_MS = 2000; 
const unsigned long MAX_HOLD_MS = 15000;    // maximal time an electromagnet can stay on before automatic release (the exhibit timeout should be shorter than this).
const unsigned long RELEASE_TIME_MS = 1500; // Continuous time since release or the last UID read.
const unsigned long RELEASE_FAIL_MS = 3000; // Minimum interval between blocked-release reports.

void TileSlot::init(byte slotIndex, byte magnetPin, byte chipSelectPin, byte resetPin)
{
  this->slotIndex = slotIndex;
  magnet = magnetPin;
  reader.PCD_Init(chipSelectPin, resetPin);
}

void TileSlot::checkTimers(unsigned long now)
{
  switch (phase)
  {
    case Phase::EMPTY:
      break;
    case Phase::WAITING:
      if (now - lastSeenAt >= TAG_LOSS_MS)
        phase = Phase::EMPTY;
      break;
    case Phase::HOLDING:
      if (now - lastSeenAt >= TAG_LOSS_MS)
      {
        digitalWrite(magnet, LOW);
        phase = Phase::EMPTY;
        sendEvent(F("ERR TAG_LOST"), expectedUid);
      }
      else if (now - phaseStartedAt >= MAX_HOLD_MS)
      {
        digitalWrite(magnet, LOW);
        phase = Phase::RELEASING;
        phaseStartedAt = now;
        lastSeenAt = now; // Start a full quiet period when the magnet switches off.
      }
      break;
    case Phase::RELEASING:
      if (now - lastSeenAt >= RELEASE_TIME_MS)
        phase = Phase::EMPTY;
      break;
  }
}

void TileSlot::pollIfDue(unsigned long now)
{
  if (now - lastPollAt < POLL_MS)
    return;
  lastPollAt = now;

  byte atqa[2];
  byte size = sizeof(atqa);
  MFRC522::StatusCode result = reader.PICC_WakeupA(atqa, &size);
  if (result != MFRC522::STATUS_OK && result != MFRC522::STATUS_COLLISION)
    return;
  if (!reader.PICC_ReadCardSerial())
    return;

  now = millis();
  checkTimers(now); // A deadline may have passed during the SPI read.
  observe(reader.uid, now);
  reader.PICC_HaltA();
}

void TileSlot::observe(const MFRC522::Uid &uid, unsigned long now)
{
  if (phase == Phase::RELEASING)
  {
    lastSeenAt = now; // Any tile in range keeps the slot from rearming.
    if (now - phaseStartedAt >= RELEASE_FAIL_MS)
    {
      sendEvent(F("ERR RELEASE_BLOCKED"), uid);
      phaseStartedAt = now;
    }
    return;
  }

  bool sameTile = uid.size == expectedUid.size &&
                  memcmp(uid.uidByte, expectedUid.uidByte, uid.size) == 0;
  if (phase == Phase::HOLDING)
  {
    if (sameTile)
      lastSeenAt = now;
    return;
  }

  lastSeenAt = now;
  if (phase == Phase::EMPTY || !sameTile)
  {
    expectedUid = uid;
    phase = Phase::WAITING;
    phaseStartedAt = now;
  }
  else if (now - phaseStartedAt >= ACTIVATION_DELAY_MS)
  {
    digitalWrite(magnet, HIGH);
    phase = Phase::HOLDING;
    phaseStartedAt = now;
    sendEvent(F("TILE"), expectedUid);
  }
}

void TileSlot::sendEvent(const __FlashStringHelper *event, const MFRC522::Uid &uid) const
{
  Serial.print(event);
  Serial.print(' ');
  Serial.print(slotIndex);
  Serial.print(' ');
  for (byte i = 0; i < uid.size; ++i)
  {
    if (uid.uidByte[i] < 0x10)
      Serial.print('0');
    Serial.print(uid.uidByte[i], HEX);
  }
  Serial.println();
}
