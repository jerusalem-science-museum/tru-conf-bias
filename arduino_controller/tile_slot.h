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

  /// Cancel a pending activation or release a held tile. Repeated requests preserve the release timers.
  void releaseTile(unsigned long now);

  bool isEmpty() const { return phase == Phase::EMPTY; }

  /// Check deadlines on every loop pass using the current millis() value.
  /// Expire unconfirmed tiles, switch the magnet off on tag loss or hold timeout,
  /// and return a releasing slot to EMPTY after a full interval without reading the released tile.
  void checkTimers(unsigned long now);

  /// Poll this rfidReader if its scan interval has elapsed at the supplied millis() value.
  /// Wake the tag, then process a complete UID using the time the read finished.
  void pollIfDue(unsigned long now, bool releaseAllTileInProgress);

private:
  enum class Phase : byte { EMPTY, WAITING, HOLDING, RELEASING };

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
