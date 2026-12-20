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

  /// Check deadlines on every loop pass using the current millis() value.
  /// Expire unconfirmed tiles, switch the magnet off on tag loss or hold timeout,
  /// and return a releasing slot to EMPTY after a full interval without a UID read.
  void checkTimers(unsigned long now);

  /// Poll this reader if its scan interval has elapsed at the supplied millis() value.
  /// Wake the tag, then process a complete UID using the time the read finished.
  void pollIfDue(unsigned long now);

private:
  enum class Phase : byte { EMPTY, WAITING, HOLDING, RELEASING };

  MFRC522 reader;
  byte slotIndex;
  byte magnet;
  Phase phase = Phase::EMPTY;
  MFRC522::Uid expectedUid = {};
  unsigned long phaseStartedAt = 0;
  unsigned long lastSeenAt = 0;
  unsigned long lastPollAt = 0;

  /// Process a UID sighting. A confirming read activates the magnet and emits TILE.
  /// During a hold, only the expected UID refreshes the tag-loss timer. During release,
  /// any UID restarts the quiet period and can trigger ERR RELEASE_BLOCKED.
  void observe(const MFRC522::Uid &uid, unsigned long now);

  /// Write the event, zero-based slot and UID as one space-separated serial line.
  /// Each UID byte occupies two uppercase hex digits, including any leading zero.
  void sendEvent(const __FlashStringHelper *event, const MFRC522::Uid &uid) const;
};
