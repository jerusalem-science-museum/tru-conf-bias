#include "arduino_controller.h"

#ifdef _WIN32
#include <fcntl.h>
#include <io.h>
#endif

TestSerial Serial;
void digitalWrite(byte, byte) {}
int digitalRead(byte) { return HIGH; }
unsigned long millis() { return 0; }

// Record releases separately from the serial bytes. No RFID hardware is needed.
void TileSlot::releaseTile(unsigned long)
{
  fprintf(stderr, "%d\n", static_cast<int>(this - tileSlots));
}

void TileSlot::init(byte, byte, byte, byte) {}
bool TileSlot::holdTimedOut(unsigned long) const { return false; }
void TileSlot::reportHoldTimeout() const {}
void TileSlot::checkTimers(unsigned long) {}
void TileSlot::pollIfDue(unsigned long, bool) {}

static void emitEvents()
{
  const MFRC522::Uid uid = {4, {0x04, 0xA1, 0x0B, 0x7F}, 0};
  SerialEvents::tileDetectedEvent(1, uid);
  SerialEvents::tileReleasedEvent(1, uid);
  SerialEvents::buttonPressedEvent(2);
  SerialEvents::resetEvent();
  SerialEvents::errorEvent(SerialEvents::SlotError::TagLost, 1, uid);
  SerialEvents::errorEvent(SerialEvents::SlotError::ReleaseBlocked, 1, uid);
  SerialEvents::errorEvent(SerialEvents::SlotError::HoldTimeout, 1, uid);

  const MFRC522::Uid shortPrefix = {7, {0x00, 0x01, 0x0F, 0x10, 0xA0, 0xFE, 0xFF}, 0};
  const MFRC522::Uid fullLength = {10, {0, 1, 2, 3, 4, 5, 6, 7, 8, 9}, 0};
  SerialEvents::tileDetectedEvent(0, shortPrefix);
  SerialEvents::tileDetectedEvent(NUM_SLOTS - 1, fullLength);
  SerialEvents::buttonPressedEvent(0);
  SerialEvents::buttonPressedEvent(NUM_SELECT_BTNS - 1);
}

int main(int argc, char *argv[])
{
#ifdef _WIN32
  // Preserve the exact line endings written by Serial.println().
  _setmode(_fileno(stdout), _O_BINARY);
#endif

  if (argc == 1)
    emitEvents();

  // Each argument delivers another chunk to the same non-blocking reader.
  for (int i = 1; i < argc; ++i)
  {
    Serial.input = argv[i];
    do
    {
      handleCommands();
    } while (Serial.available());
  }
}
