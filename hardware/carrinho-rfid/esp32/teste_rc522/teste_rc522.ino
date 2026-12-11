// Teste 1 - leitor RC522 (Secury Tablet, bancada)
//
// Confere a ligacao do RC522 ao ESP32 e mostra o UID de cada etiqueta.
// Monitor Serial: 115200.
//
// Ligacao (mesmo mapa do firmware carrinho_rfid):
//   RC522 SDA -> D5   | RC522 SCK  -> D18 | RC522 MOSI -> D23
//   RC522 MISO -> D19 | RC522 RST  -> D27 | RC522 3.3V -> 3V3 | RC522 GND -> GND

#include <SPI.h>
#include <MFRC522.h>

constexpr uint8_t PINO_SCK = 18;
constexpr uint8_t PINO_MISO = 19;
constexpr uint8_t PINO_MOSI = 23;
constexpr uint8_t PINO_SS = 5;
constexpr uint8_t PINO_RST = 27;

MFRC522 leitor(PINO_SS, PINO_RST);

void setup() {
  Serial.begin(115200);
  delay(1000);

  Serial.println();
  Serial.println("=== TESTE DO LEITOR RC522 ===");

  SPI.begin(PINO_SCK, PINO_MISO, PINO_MOSI, PINO_SS);
  leitor.PCD_Init();
  delay(100);

  const byte versao = leitor.PCD_ReadRegister(leitor.VersionReg);
  Serial.print("Versao do chip: 0x");
  Serial.println(versao, HEX);

  if (versao == 0x91 || versao == 0x92) {
    Serial.println("RESULTADO: RC522 reconhecido. Ligacao OK.");
  } else if (versao == 0x00 || versao == 0xFF) {
    Serial.println("RESULTADO: SEM COMUNICACAO. Revise SDA, SCK, MOSI, MISO, RST, 3V3 e GND.");
  } else {
    Serial.println("RESULTADO: chip respondeu com versao diferente (pode ser um clone). Teste a leitura abaixo.");
  }

  Serial.println("Aproxime uma etiqueta do leitor.");
}

void loop() {
  if (!leitor.PICC_IsNewCardPresent() || !leitor.PICC_ReadCardSerial()) {
    return;
  }

  Serial.print("TAG DETECTADA. UID: ");
  for (byte i = 0; i < leitor.uid.size; i++) {
    if (leitor.uid.uidByte[i] < 0x10) {
      Serial.print('0');
    }
    Serial.print(leitor.uid.uidByte[i], HEX);
  }
  Serial.println();

  leitor.PICC_HaltA();
  leitor.PCD_StopCrypto1();
  delay(800);
}
