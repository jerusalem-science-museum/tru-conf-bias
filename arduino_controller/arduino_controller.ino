#include <SPI.h>
#include <stdint.h>
#include "arduino_controller.h"

void setup()
{
  Serial.begin(115200);
  setup_IO();
}

void loop()
{
  handleButtonPress();
  handleTileDetection();

  // handle commands from the PI:
  if (Serial.available()) {
    handle_cmd(Serial.readStringUntil('\n'));
  }
}