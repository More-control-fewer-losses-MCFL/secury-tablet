// Secury Tablet - leitor RFID + trava solenoide (bancada)
//
// Fluxo: etiqueta aproximada -> o ESP32 pergunta ao Apps Script se o UID esta
// autorizado (aba Professores: badge_uid e active) -> se sim, energiza a trava
// por TEMPO_TRAVA_ABERTA_MS e volta a travar. Qualquer outra resposta (negado,
// erro, sem Wi-Fi, sem hora) mantem a trava FECHADA.
//
// Circuito da trava (driver low-side):
//   GPIO13 -> resistor 1 kohm -> base do TIP122
//   (recomendado: resistor 10 kohm da base ao GND, para a trava nao disparar no boot)
//   TIP122: emissor -> GND comum | coletor -> terminal - da trava
//   Trava: terminal + -> +12 V da fonte
//   Diodo (1N4007/UF4007) em paralelo com a trava: catodo (faixa) no +12 V, anodo no coletor
//   GND da fonte 12 V ligado ao GND do ESP32 (GND comum)
//   O ESP32 nunca recebe os 12 V: ele so entrega o sinal de 3,3 V na base.
//
// Leitor RC522: SDA=D5, SCK=D18, MOSI=D23, MISO=D19, RST=D27, 3.3V=3V3, GND=GND.

#include <Arduino.h>
#include <SPI.h>
#include <MFRC522.h>
#include <WiFi.h>
#include <WiFiClientSecure.h>
#include <HTTPClient.h>
#include <sys/time.h>

// Configuracao: o ideal e criar config_local.h (ou config.local.h) na pasta do
// sketch, fora do Git. Sem ele, valem os valores de exemplo abaixo.
#if __has_include("config_local.h")
#include "config_local.h"
#elif __has_include("config.local.h")
#include "config.local.h"
#else
constexpr char WIFI_NOME[] = "NOME_DA_REDE";
constexpr char WIFI_SENHA[] = "SENHA_DA_REDE";
constexpr char URL_APPS_SCRIPT[] = "https://script.google.com/macros/s/ID_DA_IMPLANTACAO/exec";
#endif

constexpr char TERMINAL[] = "Armario_Teste";

constexpr uint8_t PINO_SCK = 18;
constexpr uint8_t PINO_MISO = 19;
constexpr uint8_t PINO_MOSI = 23;
constexpr uint8_t PINO_CS = 5;
constexpr uint8_t PINO_RST = 27;
constexpr uint8_t PINO_TRAVA = 13;  // Alto = energiza a trava (destravada).

// Tempo que a trava fica energizada. Nao aumente sem necessidade: a bobina
// aquece e o TIP122 dissipa calor enquanto estiver ligado.
constexpr unsigned long TEMPO_TRAVA_ABERTA_MS = 5000;
static_assert(TEMPO_TRAVA_ABERTA_MS >= 500 && TEMPO_TRAVA_ABERTA_MS <= 10000,
              "Tempo da trava deve ficar entre 0,5 s e 10 s");

// Bancada: 't' no Monitor Serial destrava sem consultar a planilha.
// Use false quando a trava sair da bancada.
constexpr bool PERMITIR_TESTE_SERIAL = true;

enum class Resultado { Autorizado, Negado, Falha };

MFRC522 leitor(PINO_CS, PINO_RST);
bool relogioAjustado = false;
bool travaAberta = false;
unsigned long travaAbertaDesde = 0;

void travar() {
  digitalWrite(PINO_TRAVA, LOW);
  if (travaAberta) {
    Serial.println("[Trava] Travada.");
  }
  travaAberta = false;
}

void destravar() {
  digitalWrite(PINO_TRAVA, HIGH);
  travaAberta = true;
  travaAbertaDesde = millis();
  Serial.printf("[Trava] Destravada por %lu ms.\n", TEMPO_TRAVA_ABERTA_MS);
}

void atualizarTrava() {
  if (travaAberta && millis() - travaAbertaDesde >= TEMPO_TRAVA_ABERTA_MS) {
    travar();
  }
}

// Hora da internet (NTP). O HTTPS precisa do relogio certo para validar o certificado.
bool sincronizarRelogio() {
  configTime(0, 0, "pool.ntp.org", "time.google.com");

  const unsigned long inicio = millis();
  while (time(nullptr) < 1700000000 && millis() - inicio < 15000) {
    delay(250);
  }
  return time(nullptr) >= 1700000000;
}

Resultado consultarAcesso(const String& uid) {
  if (WiFi.status() != WL_CONNECTED) {
    Serial.println("[Wi-Fi] Sem conexao. Trava mantida fechada.");
    return Resultado::Falha;
  }

  if (!relogioAjustado) {
    relogioAjustado = sincronizarRelogio();
  }
  if (!relogioAjustado) {
    Serial.println("[Hora] Relogio sem sincronizar. Trava mantida fechada.");
    return Resultado::Falha;
  }

  WiFiClientSecure cliente;
  cliente.useBuiltinCACertBundle();

  HTTPClient http;
  http.setConnectTimeout(10000);
  http.setTimeout(15000);
  http.setFollowRedirects(HTTPC_STRICT_FOLLOW_REDIRECTS);

  const String url = String(URL_APPS_SCRIPT) + "?acao=acesso&uid=" + uid + "&terminal=" + TERMINAL;

  if (!http.begin(cliente, url)) {
    Serial.println("[HTTP] Falha ao iniciar a chamada.");
    return Resultado::Falha;
  }

  Serial.println("[Planilha] Consultando acesso.");

  const int codigo = http.GET();
  Serial.printf("[HTTP] Codigo: %d\n", codigo);

  Resultado resultado = Resultado::Falha;

  if (codigo > 0) {
    String resposta = http.getString();
    resposta.trim();
    if (codigo == HTTP_CODE_OK && resposta == String("autorizado:") + uid) {
      resultado = Resultado::Autorizado;
    } else if (codigo == HTTP_CODE_OK && resposta == String("negado:") + uid) {
      resultado = Resultado::Negado;
    } else {
      Serial.println("[Apps Script] Resposta inesperada. Trava mantida fechada.");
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
  return resultado;
}

void setup() {
  // A trava precisa nascer travada: configure o pino antes de qualquer outra coisa.
  pinMode(PINO_TRAVA, OUTPUT);
  digitalWrite(PINO_TRAVA, LOW);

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
    relogioAjustado = sincronizarRelogio();
  } else {
    Serial.println("[Wi-Fi] Falha na conexao inicial.");
  }

  if (relogioAjustado) {
    Serial.println("[Hora] Relogio sincronizado pela internet.");
  } else {
    Serial.println("[Hora] Relogio sem sincronizar. Sera tentado de novo na primeira leitura.");
  }

  Serial.println("[RFID] Aproxime uma tag.");
  if (PERMITIR_TESTE_SERIAL) {
    Serial.println("[Trava] Bancada: envie t para testar a trava.");
  }
}

void loop() {
  atualizarTrava();

  if (PERMITIR_TESTE_SERIAL && Serial.available()) {
    const int comando = Serial.read();
    if (comando == 't' && !travaAberta) {
      Serial.println("[Trava] Teste manual.");
      destravar();
    }
  }

  // Com a trava aberta nao se processa nova leitura: evita pedidos de rede
  // longos que atrasariam o fechamento.
  if (travaAberta) {
    return;
  }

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

  switch (consultarAcesso(uid)) {
    case Resultado::Autorizado:
      Serial.println("[Acesso] AUTORIZADO.");
      destravar();
      break;
    case Resultado::Negado:
      Serial.println("[Acesso] NEGADO. Trava mantida fechada.");
      break;
    case Resultado::Falha:
      Serial.println("[Acesso] Sem resposta valida. Trava mantida fechada.");
      break;
  }
}
