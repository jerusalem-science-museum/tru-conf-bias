#include <SPI.h>
#include <MFRC522.h>//https://github.com/miguelbalboa/rfid

//Constants
const byte NUMBER_OF_READERS = 2;
const byte CS_PINS[] = {10, 9};
const byte RESET_PIN = 4;

//Variables
MFRC522 mfrc522[NUMBER_OF_READERS];

void setup() {
  //Init Serial USB
  Serial.begin(115200);
  delay(2000);
  Serial.println(F("Initialize System"));

  SPI.begin();
  for (uint8_t i = 0; i < NUMBER_OF_READERS; i++) {
    mfrc522[i].PCD_Init(CS_PINS[i], RESET_PIN);
    Serial.print(F("Reader :"));
    mfrc522[i].PCD_DumpVersionToSerial();
  }
}

void loop() {
  readRFID();
}

void readRFID(void ) { /* function readRFID */
  ////Read RFID card

  for (uint8_t i = 0; i < NUMBER_OF_READERS; i++) {
    if (!mfrc522[i].PICC_IsNewCardPresent())
      continue;

    if (!mfrc522[i].PICC_ReadCardSerial())
      continue;

    Serial.print(F("[Reader "));
    Serial.print(i);
    Serial.print(F("] "));
    printDec(mfrc522[i].uid.uidByte, mfrc522[i].uid.size);
    Serial.println();

    // Halt PICC
    mfrc522[i].PICC_HaltA();

    // Stop encryption on PCD
    mfrc522[i].PCD_StopCrypto1();
  }
}

// Helper routine to dump a byte array as dec values to Serial.
void printDec(byte *buffer, byte bufferSize) {
  for (byte i = 0; i < bufferSize; i++) {
    Serial.print(buffer[i] < 0x10 ? " 0" : " ");
    Serial.print(buffer[i], DEC);
  }
}