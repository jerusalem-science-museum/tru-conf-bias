#pragma once

#include <Arduino.h>
#include <MFRC522.h>

namespace SerialProtocol
{
  constexpr char FIELD_SEPARATOR = ' ';
  constexpr char LINE_ENDING[] = "\r\n";
  constexpr byte MAX_COMMAND_LENGTH = 31;
}

/// Each call sends one complete line as defined in serial_protocol.json.
namespace SerialEvents
{
  enum class SlotError : byte { TagLost, ReleaseBlocked, HoldTimeout };
  enum class CommandError : byte { UnknownCommand, InvalidArgument, CommandTooLong };

  /// Report a confirmed tile when the slot starts holding it.
  void tileDetectedEvent(byte slotIndex, const MFRC522::Uid &uid);

  /// Report the released UID when the slot becomes ready again.
  void tileReleasedEvent(byte slotIndex, const MFRC522::Uid &uid);

  /// Confirm completion of a full release, including an already empty board.
  void allSlotsClearEvent();

  /// Report one debounced press of a selection button.
  void buttonPressedEvent(byte buttonIndex);

  /// Request an exhibit reset.
  void resetEvent();

  /// Identify the fault, the affected slot and its tile.
  void errorEvent(SlotError type, byte slotIndex, const MFRC522::Uid &uid);

  /// Quote the rejected command or its captured prefix.
  void errorEvent(CommandError type, const char *command);
}

namespace SerialCommands
{
  enum class CommandType : byte { RELEASE_TILE, RELEASE_ALL, UNKNOWN };

  /// Read without blocking. Return nullptr for incomplete or rejected commands.
  /// A complete command remains valid until the next call.
  const char *readCommand();

  /// Identify the first word of a command without checking its arguments.
  CommandType getCommandType(const char *command);

  /// A trailing separator also counts as an argument.
  bool hasArguments(const char *command);

  /// Set slotIndex only if the command contains exactly one decimal argument in range.
  bool getSlotIndex(const char *command, byte &slotIndex, byte numSlots);
}
