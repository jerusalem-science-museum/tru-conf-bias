#pragma once

#include <Arduino.h>
#include <MFRC522.h>

/// One RFID reader and its electromagnet, with independent detection and release timers.
class TileSlot
{
public:
  /// Bind the zero-based slot index to its magnet pin and initialize its RFID reader.
  /// Call once after configuring the output pins and starting SPI.
  void init(byte slotIndex, byte magnetPin, byte chipSelectPin, byte resetPin);

  /// Release a pending, held or lost tile. Repeated requests preserve the release timers.
  void releaseTile(unsigned long now);

  bool isEmpty() const { return phase == Phase::EMPTY; }

  /// The controller releases all slots before reporting the slot that hit its limit.
  bool holdTimedOut(unsigned long now) const;
  void reportHoldTimeout() const;

  /// Check for tag loss and completion of the release quiet period.
  void checkTimers(unsigned long now);

  /// Poll this rfidReader if its scan interval has elapsed at the supplied millis() value.
  /// Wake the tag, then process a complete UID using the time the read finished.
  void pollIfDue(unsigned long now, bool releaseAllTileInProgress);

private:
  enum class Phase : byte { EMPTY, WAITING, HOLDING, LOST, RELEASING };

  MFRC522 rfidReader;
  byte slotIndex;
  byte magnet;
  Phase phase = Phase::EMPTY;
  MFRC522::Uid expectedUid = {};
  unsigned long phaseStartedAt = 0;
  unsigned long lastSeenAt = 0;
  unsigned long lastPollAt = 0;

  /// Update the slot after a successful UID read. A confirming read activates the magnet and reports the tile.
  /// During a hold, only the expected UID refreshes the tag-loss timer. During release,
  /// only that same UID restarts the quiet period and can trigger a blocked-release error.
  void processUid(const MFRC522::Uid &uid, unsigned long now);
};
