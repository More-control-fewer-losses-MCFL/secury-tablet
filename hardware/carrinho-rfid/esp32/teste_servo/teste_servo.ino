// Teste 2 - servo da tranca (Secury Tablet, bancada)
//
// Move o servo por comandos no Monitor Serial (115200) e ajuda a achar os
// pulsos de "aberto" e "fechado". Deixe a helice do servo SOLTA neste teste.
//
// Ligacao: servo marrom/preto -> GND | vermelho -> 5V (VIN) | laranja/amarelo -> D13
//
// Comandos (uma letra por vez):
//   a = abrir (1700 us)   f = fechar (1300 us)   c = centro (1500 us)
//   + = aumenta 50 us     - = diminui 50 us   (limite de 1000 a 2000 us)

#include <Arduino.h>

constexpr uint8_t PINO_SERVO = 13;
constexpr uint32_t FREQUENCIA_SERVO = 50;
constexpr uint8_t RESOLUCAO_SERVO = 14;
constexpr uint32_t PERIODO_SERVO_US = 1000000UL / FREQUENCIA_SERVO;

bool pwmPronto = false;
uint16_t pulsoUs = 1500;

void enviarPulso() {
  const uint32_t duty = (1UL << RESOLUCAO_SERVO) * pulsoUs / PERIODO_SERVO_US;
  ledcWrite(PINO_SERVO, duty);
  Serial.print("[Servo] Pulso: ");
  Serial.print(pulsoUs);
  Serial.println(" us");
}

void setup() {
  Serial.begin(115200);
  delay(500);

  pwmPronto = ledcAttach(PINO_SERVO, FREQUENCIA_SERVO, RESOLUCAO_SERVO);
  if (!pwmPronto) {
    Serial.println("[Servo] Falha ao configurar o PWM. Confira se a placa esp32 esta na versao 3.0.0 ou mais nova.");
    return;
  }

  Serial.println("=== TESTE DO SERVO ===");
  Serial.println("Comandos: a = abrir | f = fechar | c = centro | + / - = ajuste fino de 50 us");
  enviarPulso();
}

void loop() {
  if (!pwmPronto || !Serial.available()) {
    return;
  }

  const int comando = Serial.read();

  if (comando == 'a') {
    pulsoUs = 1700;
  } else if (comando == 'f') {
    pulsoUs = 1300;
  } else if (comando == 'c') {
    pulsoUs = 1500;
  } else if (comando == '+') {
    pulsoUs = pulsoUs + 50 > 2000 ? 2000 : pulsoUs + 50;
  } else if (comando == '-') {
    pulsoUs = pulsoUs < 1050 ? 1000 : pulsoUs - 50;
  } else {
    return;
  }

  enviarPulso();
}
