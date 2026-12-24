// Run the sketch and real TileSlot state machines with simulated RFID readers.
#include "arduino_controller.ino"
#include <assert.h>

#ifdef _WIN32
#include <fcntl.h>
#include <io.h>
#endif

TestSerial Serial;
MFRC522::Uid MFRC522::tags[20];
static unsigned long clockMs = 0;
static byte pins[20];

unsigned long millis() { return clockMs; }
void digitalWrite(byte pin, byte level) { pins[pin] = level; }

static void runFor(unsigned long durationMs)
{
  for (unsigned long i = 0; i < durationMs; ++i)
  {
    ++clockMs;
    loop();
  }
}

static void setTag(byte slot, byte id)
{
  MFRC522::tags[MFRC_CS_PINS[slot]] = id ? MFRC522::Uid{4, {0, 0, 0, id}, 0} : MFRC522::Uid{};
}

static void releaseAll()
{
  Serial.input = "RELEASE_ALL\r\n";
  loop();
  for (byte pin : EM_PINS)
    assert(pins[pin] == LOW);
}

int main(int argc, char *argv[])
{
#ifdef _WIN32
  _setmode(_fileno(stdout), _O_BINARY);
#endif
  assert(argc == 2);
  setup();

  if (strcmp(argv[1], "empty") == 0)
  {
    releaseAll();
    runFor(10);
    releaseAll();
    runFor(10);
  }
  else if (strcmp(argv[1], "partial") == 0)
  {
    setTag(0, 1);
    runFor(400);
    setTag(1, 2);
    runFor(100); // Slot 1 has a pending read but has not activated yet.
    assert(pins[EM_PINS[0]] == HIGH && pins[EM_PINS[1]] == LOW);
    releaseAll();
    setTag(0, 0);
    setTag(1, 0);
    runFor(1600);
  }
  else if (strcmp(argv[1], "blocked") == 0)
  {
    for (byte i = 0; i < NUM_SLOTS; ++i)
    {
      setTag(i, i + 1);
      runFor(400);
      assert(pins[EM_PINS[i]] == HIGH);
    }

    releaseAll();
    setTag(0, 0);
    setTag(1, 0);
    runFor(1600);
    setTag(0, 4); // A new tile arrives while slot 2 is still blocked.
    runFor(1600);
    assert(pins[EM_PINS[0]] == LOW);

    setTag(2, 0);
    runFor(2000);
    assert(pins[EM_PINS[0]] == HIGH); // Detection resumed after ALL_SLOTS_CLEAR.
    Serial.input = "RELEASE_TILE 0\n";
    loop();
    setTag(0, 0);
    runFor(1600);
  }
  else
    return 1;
}
