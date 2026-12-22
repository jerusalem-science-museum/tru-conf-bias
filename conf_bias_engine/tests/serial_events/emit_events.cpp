#include "serial_events.h"

#ifdef _WIN32
#include <fcntl.h>
#include <io.h>
#endif

TestSerial Serial;

int main()
{
#ifdef _WIN32
  // Preserve the exact line endings written by Serial.println().
  _setmode(_fileno(stdout), _O_BINARY);
#endif

  const MFRC522::Uid uid = {4, {0x04, 0xA1, 0x0B, 0x7F}, 0};
  SerialEvents::tileDetected(1, uid);
  SerialEvents::buttonPressed(2);
  SerialEvents::reset();
  SerialEvents::slotError(SerialEvents::ErrorType::TagLost, 1, uid);
  SerialEvents::slotError(SerialEvents::ErrorType::ReleaseBlocked, 1, uid);

  const MFRC522::Uid shortPrefix = {7, {0x00, 0x01, 0x0F, 0x10, 0xA0, 0xFE, 0xFF}, 0};
  const MFRC522::Uid fullLength = {10, {0, 1, 2, 3, 4, 5, 6, 7, 8, 9}, 0};
  SerialEvents::tileDetected(0, shortPrefix);
  SerialEvents::tileDetected(2, fullLength);
  SerialEvents::buttonPressed(0);
  SerialEvents::buttonPressed(4);
}
