#include "tile_slot.h"
#include "serial_handler.h"

const unsigned long POLL_MS = 75;
const unsigned long ACTIVATION_DELAY_MS = 250;
const unsigned long TAG_LOSS_MS = 2000;
const unsigned long MAX_HOLD_MS = 900000UL; // 15 minutes before an emergency release of all slots.
const unsigned long RELEASE_TIME_MS = 1500; // Time the released tile must go unread before the slot clears.
const unsigned long RELEASE_FAIL_MS = 3000; // Minimum interval between blocked-release reports.

void TileSlot::init(byte slotIndex, byte magnetPin, byte chipSelectPin, byte resetPin)
{
  this->slotIndex = slotIndex;
  this->magnet = magnetPin;
  this->rfidReader.PCD_Init(chipSelectPin, resetPin);
}

void TileSlot::releaseTile(unsigned long now)
{
  switch (phase)
  {
  case Phase::EMPTY:
  case Phase::RELEASING:
    return;

  case Phase::WAITING:
  case Phase::HOLDING:
  case Phase::LOST:
    digitalWrite(magnet, LOW);
    phase = Phase::RELEASING;
    phaseStartedAt = now;
    lastSeenAt = now; // Start a full quiet period when release begins.
    return;
  }
}

bool TileSlot::holdTimedOut(unsigned long now) const
{
  return phase == Phase::HOLDING && now - phaseStartedAt >= MAX_HOLD_MS;
}

void TileSlot::reportHoldTimeout() const
{
  SerialEvents::errorEvent(SerialEvents::SlotError::HoldTimeout, slotIndex, expectedUid);
}

void TileSlot::checkTimers(unsigned long now)
{
  switch (phase)
  {
  case Phase::EMPTY:
  case Phase::LOST:
    break;
  case Phase::WAITING:
    if (now - lastSeenAt >= TAG_LOSS_MS)
      phase = Phase::EMPTY;
    break;
  case Phase::HOLDING:
    if (now - lastSeenAt >= TAG_LOSS_MS)
    {
      digitalWrite(magnet, LOW);
      phase = Phase::LOST;
      SerialEvents::errorEvent(SerialEvents::SlotError::TagLost, slotIndex, expectedUid);
    }
    break;
  case Phase::RELEASING:
    if (now - lastSeenAt >= RELEASE_TIME_MS)
    {
      phase = Phase::EMPTY;
      SerialEvents::tileReleasedEvent(slotIndex, expectedUid);
    }
    break;
  }
}

void TileSlot::pollIfDue(unsigned long now, bool releaseAllTileInProgress)
{
  if (phase == Phase::LOST || now - lastPollAt < POLL_MS)
    return;
  lastPollAt = now;

  byte atqa[2];
  byte size = sizeof(atqa);
  MFRC522::StatusCode result = rfidReader.PICC_WakeupA(atqa, &size);
  if (result != MFRC522::STATUS_OK && result != MFRC522::STATUS_COLLISION)
    return;
  if (!rfidReader.PICC_ReadCardSerial())
    return;

  now = millis();
  checkTimers(now); // A deadline may have passed during the SPI read.
  // Keep watching for blocked releases without starting new holds in cleared slots.
  if (!releaseAllTileInProgress || phase == Phase::RELEASING)
    processUid(rfidReader.uid, now);
  rfidReader.PICC_HaltA();
}

void TileSlot::processUid(const MFRC522::Uid &uid, unsigned long now)
{
  const bool sameTile = uid.size == expectedUid.size && memcmp(uid.uidByte, expectedUid.uidByte, uid.size) == 0;

  switch (phase)
  {
  case Phase::EMPTY:
    expectedUid = uid;
    lastSeenAt = now;
    phase = Phase::WAITING;
    phaseStartedAt = now;
    return;

  case Phase::WAITING:
    lastSeenAt = now;
    if (!sameTile)
    {
      expectedUid = uid;
      phaseStartedAt = now;
    }
    else if (now - phaseStartedAt >= ACTIVATION_DELAY_MS)
    {
      digitalWrite(magnet, HIGH);
      phase = Phase::HOLDING;
      phaseStartedAt = now;
      SerialEvents::tileDetectedEvent(slotIndex, expectedUid);
    }
    return;

  case Phase::HOLDING:
    if (sameTile)
      lastSeenAt = now;
    return;

  case Phase::LOST:
    // The tag may have been lost while this read was in progress.
    return;

  case Phase::RELEASING:
    if (!sameTile)
      return;
    lastSeenAt = now; // The released tile is still in range. Restart its quiet period.
    if (now - phaseStartedAt >= RELEASE_FAIL_MS)
    {
      SerialEvents::errorEvent(SerialEvents::SlotError::ReleaseBlocked, slotIndex, uid);
      phaseStartedAt = now;
    }
    return;
  }
}
