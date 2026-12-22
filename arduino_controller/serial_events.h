#pragma once

#include <Arduino.h>
#include <MFRC522.h>

/// Each call sends one complete line as defined in serial_protocol.json.
namespace SerialEvents
{
  enum class ErrorType : byte { TagLost, ReleaseBlocked };

  /// Report a confirmed tile when the slot starts holding it.
  void tileDetected(byte slotIndex, const MFRC522::Uid &uid);

  /// Report one debounced press of a selection button.
  void buttonPressed(byte buttonIndex);

  /// Request an exhibit reset.
  void reset();

  /// Identify the fault, the affected slot and its tile.
  void slotError(ErrorType type, byte slotIndex, const MFRC522::Uid &uid);
}
