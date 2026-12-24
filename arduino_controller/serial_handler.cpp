#include "serial_handler.h"

#include <stdlib.h>
#include <string.h>

namespace SerialEvents
{
  static void sendSlotEvent(const __FlashStringHelper *event, byte slotIndex, const MFRC522::Uid &uid)
  {
    Serial.print(event);
    Serial.print(' ');
    Serial.print(slotIndex);
    Serial.print(' ');
    for (byte i = 0; i < uid.size; ++i)
    {
      // Keep two hex digits per UID byte, including leading zeros.
      if (uid.uidByte[i] < 0x10)
        Serial.print('0');
      Serial.print(uid.uidByte[i], HEX);
    }
    Serial.println();
  }

  void tileDetectedEvent(byte slotIndex, const MFRC522::Uid &uid)
  {
    sendSlotEvent(F("TILE_DETECTED"), slotIndex, uid);
  }

  void tileReleasedEvent(byte slotIndex, const MFRC522::Uid &uid)
  {
    sendSlotEvent(F("TILE_RELEASED"), slotIndex, uid);
  }

  void buttonPressedEvent(byte buttonIndex)
  {
    Serial.print(F("BUTTON_PRESSED "));
    Serial.println(buttonIndex);
  }

  void resetEvent()
  {
    Serial.println(F("RESET"));
  }

  void errorEvent(SlotError type, byte slotIndex, const MFRC522::Uid &uid)
  {
    switch (type)
    {
    case SlotError::TagLost:
      sendSlotEvent(F("ERROR TAG_LOST"), slotIndex, uid);
      break;
    case SlotError::ReleaseBlocked:
      sendSlotEvent(F("ERROR RELEASE_BLOCKED"), slotIndex, uid);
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
    Serial.println('"');
  }

  static void errorEvent(CommandError type, const char *command, size_t length)
  {
    switch (type)
    {
    case CommandError::UnknownCommand:
      Serial.print(F("ERROR UNKNOWN_COMMAND "));
      break;
    case CommandError::InvalidArgument:
      Serial.print(F("ERROR INVALID_ARGUMENT "));
      break;
    case CommandError::CommandTooLong:
      Serial.print(F("ERROR COMMAND_TOO_LONG "));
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
    const byte MAX_COMMAND_LENGTH = 31;
    // Keep one extra command byte for the error and room for an optional '\r'.
    static char buffer[MAX_COMMAND_LENGTH + 2];
    static byte length = 0;

    // Limit this pass to bytes already waiting so the other handlers get a turn.
    const int available = Serial.available();
    for (int i = 0; i < available; ++i)
    {
      const char incoming = Serial.read();

      // Accumulate characters until the end of the line:
      if (incoming != '\n')
      {
        if (length < sizeof(buffer))
          buffer[length++] = incoming;
        continue;
      }

      // Remove the optional carriage return:
      if (length > 0 && buffer[length - 1] == '\r')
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
           (command[length] == ' ' || command[length] == '\0');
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
    return strchr(command, ' ') != nullptr;
  }

  bool getSlotIndex(const char *command, byte &slotIndex, byte numSlots)
  {
    const char *separator = strchr(command, ' ');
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
