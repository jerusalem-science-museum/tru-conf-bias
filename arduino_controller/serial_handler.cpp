#include "serial_handler.h"

#include <stdlib.h>
#include <string.h>

namespace SerialEvents
{
  template <typename T>
  static void printFieldWithSeparator(T field)
  {
    Serial.print(field);
    Serial.print(SerialProtocol::FIELD_SEPARATOR);
  }

  static void sendSlotEvent(const __FlashStringHelper *event, byte slotIndex, const MFRC522::Uid &uid)
  {
    printFieldWithSeparator(event);
    printFieldWithSeparator(slotIndex);
    for (byte i = 0; i < uid.size; ++i)
    {
      // Keep two hex digits per UID byte, including leading zeros.
      if (uid.uidByte[i] < 0x10)
        Serial.print('0');
      Serial.print(uid.uidByte[i], HEX);
    }
    Serial.print(SerialProtocol::LINE_ENDING);
  }

  void tileDetectedEvent(byte slotIndex, const MFRC522::Uid &uid)
  {
    sendSlotEvent(F("TILE_DETECTED"), slotIndex, uid);
  }

  void tileReleasedEvent(byte slotIndex, const MFRC522::Uid &uid)
  {
    sendSlotEvent(F("TILE_RELEASED"), slotIndex, uid);
  }

  void allSlotsClearEvent()
  {
    Serial.print(F("ALL_SLOTS_CLEAR"));
    Serial.print(SerialProtocol::LINE_ENDING);
  }

  void buttonPressedEvent(byte buttonIndex)
  {
    printFieldWithSeparator(F("BUTTON_PRESSED"));
    Serial.print(buttonIndex);
    Serial.print(SerialProtocol::LINE_ENDING);
  }

  void resetEvent()
  {
    Serial.print(F("RESET"));
    Serial.print(SerialProtocol::LINE_ENDING);
  }

  void errorEvent(SlotError type, byte slotIndex, const MFRC522::Uid &uid)
  {
    printFieldWithSeparator(F("ERROR"));
    switch (type)
    {
    case SlotError::TagLost:
      sendSlotEvent(F("TAG_LOST"), slotIndex, uid);
      break;
    case SlotError::ReleaseBlocked:
      sendSlotEvent(F("RELEASE_BLOCKED"), slotIndex, uid);
      break;
    case SlotError::HoldTimeout:
      sendSlotEvent(F("HOLD_TIMEOUT"), slotIndex, uid);
      break;
    }
  }

  // Write a JSON string directly to Serial, keeping the entire event on one ASCII line.
  static void printQuotedCommand(const char *command, size_t length)
  {
    Serial.print('"');
    for (size_t i = 0; i < length; ++i)
    {
      const byte c = command[i];
      if (c < 0x20 || c > 0x7E)
      {
        Serial.print(F("\\u00"));
        if (c < 0x10)
          Serial.print('0');
        Serial.print(c, HEX);
      }
      else
      {
        if (c == '"' || c == '\\')
          Serial.print('\\');
        Serial.print(static_cast<char>(c));
      }
    }
    Serial.print('"');
    Serial.print(SerialProtocol::LINE_ENDING);
  }

  static void errorEvent(CommandError type, const char *command, size_t length)
  {
    printFieldWithSeparator(F("ERROR"));
    switch (type)
    {
    case CommandError::UnknownCommand:
      printFieldWithSeparator(F("UNKNOWN_COMMAND"));
      break;
    case CommandError::InvalidArgument:
      printFieldWithSeparator(F("INVALID_ARGUMENT"));
      break;
    case CommandError::CommandTooLong:
      printFieldWithSeparator(F("COMMAND_TOO_LONG"));
      break;
    }

    printQuotedCommand(command, length);
  }

  void errorEvent(CommandError type, const char *command)
  {
    errorEvent(type, command, strlen(command));
  }
}

namespace SerialCommands
{
  const char *readCommand()
  {
    using SerialProtocol::LINE_ENDING;
    using SerialProtocol::MAX_COMMAND_LENGTH;
    constexpr size_t endingLength = sizeof(LINE_ENDING) - 1;
    static_assert(endingLength == 1 || endingLength == 2, "Use a one- or two-byte line ending");
    constexpr char terminator = LINE_ENDING[endingLength - 1];

    // Keep one extra command byte for the error and room for an optional line-ending prefix.
    static char buffer[MAX_COMMAND_LENGTH + 2];
    static byte length = 0;

    // Limit this pass to bytes already waiting so the other handlers get a turn.
    const int available = Serial.available();
    for (int i = 0; i < available; ++i)
    {
      const char incoming = Serial.read();

      // Accumulate characters until the end of the line:
      if (incoming != terminator)
      {
        if (length < sizeof(buffer))
          buffer[length++] = incoming;
        continue;
      }

      // Also accept the terminator alone, so both CRLF and LF work with the default settings.
      if (endingLength == 2 && length > 0 && buffer[length - 1] == LINE_ENDING[0])
        --length;

      // Ignore empty commands:
      if (length == 0)
        continue;

      if (length > MAX_COMMAND_LENGTH)
      {
        length = 0;
        SerialEvents::errorEvent(SerialEvents::CommandError::CommandTooLong, buffer, MAX_COMMAND_LENGTH + 1);
        return nullptr;
      }

      buffer[length] = '\0';
      length = 0;
      return buffer;
    }
    return nullptr;
  }

  static bool matchesCommand(const char *command, const char *name)
  {
    const size_t length = strlen(name);
    return strncmp(command, name, length) == 0 &&
           (command[length] == SerialProtocol::FIELD_SEPARATOR || command[length] == '\0');
  }

  CommandType getCommandType(const char *command)
  {
    if (matchesCommand(command, "RELEASE_TILE"))
      return CommandType::RELEASE_TILE;

    if (matchesCommand(command, "RELEASE_ALL"))
      return CommandType::RELEASE_ALL;

    return CommandType::UNKNOWN;
  }

  bool hasArguments(const char *command)
  {
    return strchr(command, SerialProtocol::FIELD_SEPARATOR) != nullptr;
  }

  bool getSlotIndex(const char *command, byte &slotIndex, byte numSlots)
  {
    const char *separator = strchr(command, SerialProtocol::FIELD_SEPARATOR);
    // Require a decimal digit first, since strtoul also accepts signs and whitespace.
    if (!separator || separator[1] < '0' || separator[1] > '9')
      return false;

    char *end;
    const unsigned long index = strtoul(separator + 1, &end, 10);
    if (*end != '\0' || index >= numSlots)
      return false;

    slotIndex = static_cast<byte>(index);
    return true;
  }
}
