#include <Arduino.h>
#include <SPI.h>
#include <MFRC522.h>
#include <WiFi.h>
#include <WiFiClientSecure.h>
#include <HTTPClient.h>
#include <sys/time.h>

// Configuracao: o ideal e criar o arquivo config.local.h (veja config.example.h),
// que fica fora do Git. Na bancada, e possivel editar os valores abaixo.
#if __has_include("config.local.h")
#include "config.local.h"
#else
constexpr char WIFI_NOME[] = "SUA_REDE_2_4_GHZ";
constexpr char WIFI_SENHA[] = "SUA_SENHA";
constexpr char URL_APPS_SCRIPT[] = "https://script.google.com/macros/s/ID_DA_IMPLANTACAO/exec";
constexpr uint16_t SERVO_ABERTO_US = 1700;   // Calibre com o teste_servo, helice solta.
constexpr uint16_t SERVO_FECHADO_US = 1300;  // Calibre com o teste_servo, helice solta.
#endif

constexpr uint8_t PINO_SCK = 18;
constexpr uint8_t PINO_MISO = 19;
constexpr uint8_t PINO_MOSI = 23;
constexpr uint8_t PINO_CS = 5;
constexpr uint8_t PINO_RST = 27;
constexpr uint8_t PINO_SERVO = 13;
constexpr uint32_t FREQUENCIA_SERVO = 50;
constexpr uint8_t RESOLUCAO_SERVO = 14;
constexpr uint32_t PERIODO_SERVO_US = 1000000UL / FREQUENCIA_SERVO;

static_assert(SERVO_ABERTO_US >= 1000 && SERVO_ABERTO_US <= 2000,
              "Pulso de abertura fora da faixa de teste");
static_assert(SERVO_FECHADO_US >= 1000 && SERVO_FECHADO_US <= 2000,
              "Pulso de fechamento fora da faixa de teste");
static_assert(SERVO_ABERTO_US != SERVO_FECHADO_US, "Calibre duas posicoes diferentes");

MFRC522 leitor(PINO_CS, PINO_RST);
bool relogioAjustado = false;
bool servoConectado = false;

// Hora da internet (NTP). O HTTPS precisa do relogio certo para validar o certificado.
bool sincronizarRelogio() {
  configTime(0, 0, "pool.ntp.org", "time.google.com");

  const unsigned long inicio = millis();
  while (time(nullptr) < 1700000000 && millis() - inicio < 15000) {
    delay(250);
  }
  return time(nullptr) >= 1700000000;
}

void processarComandoServo() {
  const int comando = Serial.read();
  if (comando != 'a' && comando != 'f') {
    return;
  }

  if (!servoConectado) {
    servoConectado = ledcAttach(PINO_SERVO, FREQUENCIA_SERVO, RESOLUCAO_SERVO);
    if (!servoConectado) {
      Serial.println("[Servo] Falha ao configurar PWM.");
      return;
    }
  }

  const uint16_t pulso = comando == 'a' ? SERVO_ABERTO_US : SERVO_FECHADO_US;
  const uint32_t duty = (1UL << RESOLUCAO_SERVO) * pulso / PERIODO_SERVO_US;
  if (!ledcWrite(PINO_SERVO, duty)) {
    Serial.println("[Servo] Falha ao enviar comando.");
    return;
  }
  Serial.println(comando == 'a' ? "[Servo] Comando de abertura enviado."
                                : "[Servo] Comando de fechamento enviado.");
}

void enviarUID(const String& uid) {
  if (WiFi.status() != WL_CONNECTED) {
    Serial.println("[Wi-Fi] Sem conexao. Aproxime a tag quando a rede voltar.");
    return;
  }

  if (!relogioAjustado) {
    relogioAjustado = sincronizarRelogio();
  }
  if (!relogioAjustado) {
    Serial.println("[Hora] Relogio sem sincronizar. Envio cancelado.");
    return;
  }

  WiFiClientSecure cliente;
  cliente.useBuiltinCACertBundle();

  HTTPClient http;
  http.setConnectTimeout(10000);
  http.setTimeout(15000);
  http.setFollowRedirects(HTTPC_STRICT_FOLLOW_REDIRECTS);

  const String url = String(URL_APPS_SCRIPT) + "?uid=" + uid;

  if (!http.begin(cliente, url)) {
    Serial.println("[HTTP] Falha ao iniciar a chamada.");
    return;
  }

  Serial.println("[Planilha] Enviando leitura.");

  const int codigo = http.GET();
  Serial.printf("[HTTP] Codigo: %d\n", codigo);

  if (codigo > 0) {
    String resposta = http.getString();
    resposta.trim();
    if (codigo == HTTP_CODE_OK && resposta == String("ok:") + uid + ":Registrado") {
      Serial.println("[Apps Script] Leitura registrada.");
    } else {
      Serial.println("[Apps Script] Registro nao confirmado.");
    }
  } else {
    Serial.println(HTTPClient::errorToString(codigo));

    char detalhe[160] = {};
    const int erroTLS = cliente.lastError(detalhe, sizeof(detalhe));

    if (erroTLS != 0) {
      Serial.printf("[TLS] %d: %s\n", erroTLS, detalhe);
    }
  }

  http.end();
}

void setup() {
  Serial.begin(115200);
  delay(500);

  SPI.begin(PINO_SCK, PINO_MISO, PINO_MOSI, PINO_CS);
  leitor.PCD_Init();
  delay(4);

  WiFi.mode(WIFI_STA);
  WiFi.setAutoReconnect(true);
  WiFi.begin(WIFI_NOME, WIFI_SENHA);

  Serial.print("[Wi-Fi] Conectando");
  const unsigned long inicio = millis();

  while (WiFi.status() != WL_CONNECTED && millis() - inicio < 20000) {
    Serial.print(".");
    delay(500);
  }
  Serial.println();

  if (WiFi.status() == WL_CONNECTED) {
    Serial.print("[Wi-Fi] IP: ");
    Serial.println(WiFi.localIP());
  } else {
    Serial.println("[Wi-Fi] Falha na conexao inicial.");
  }

  if (WiFi.status() == WL_CONNECTED) {
    relogioAjustado = sincronizarRelogio();
  }

  if (relogioAjustado) {
    Serial.println("[Hora] Relogio sincronizado pela internet.");
  } else {
    Serial.println("[Hora] Relogio sem sincronizar. Sera tentado de novo no primeiro envio.");
  }

  Serial.println("[RFID] Aproxime uma tag.");
  Serial.println("[Servo] Bancada: envie a para abrir ou f para fechar.");
}

void loop() {
  processarComandoServo();
  if (!leitor.PICC_IsNewCardPresent() || !leitor.PICC_ReadCardSerial()) {
    return;
  }

  String uid;
  uid.reserve(leitor.uid.size * 2);

  for (byte i = 0; i < leitor.uid.size; i++) {
    const byte valor = leitor.uid.uidByte[i];
    if (valor < 0x10) {
      uid += '0';
    }
    uid += String(valor, HEX);
  }

  uid.toUpperCase();
  leitor.PICC_HaltA();
  leitor.PCD_StopCrypto1();

  Serial.print("[RFID] Tag detectada. UID: ");
  Serial.println(uid);
  enviarUID(uid);
}
