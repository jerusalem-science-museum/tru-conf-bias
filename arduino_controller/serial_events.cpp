#include "serial_events.h"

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

  void tileDetected(byte slotIndex, const MFRC522::Uid &uid)
  {
    sendSlotEvent(F("TILE_DETECTED"), slotIndex, uid);
  }

  void buttonPressed(byte buttonIndex)
  {
    Serial.print(F("BUTTON_PRESSED "));
    Serial.println(buttonIndex);
  }

  void reset()
  {
    Serial.println(F("RESET"));
  }

  void slotError(ErrorType type, byte slotIndex, const MFRC522::Uid &uid)
  {
    switch (type)
    {
    case ErrorType::TagLost:
      sendSlotEvent(F("ERROR TAG_LOST"), slotIndex, uid);
      break;
    case ErrorType::ReleaseBlocked:
      sendSlotEvent(F("ERROR RELEASE_BLOCKED"), slotIndex, uid);
      break;
    }
  }
}
