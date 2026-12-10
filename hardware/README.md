# Hardware

Código que roda fora do servidor. O guia de montagem do circuito de bancada
(ESP32 + RC522 + servo) está no documento "Secury Tablet — Montagem do circuito
de bancada", com o esquema de ligação e o passo a passo dos testes.

| Pasta | Conteúdo |
|---|---|
| `carrinho-rfid/esp32/teste_rc522/` | Teste 1: confere a ligação do RC522 e mostra o UID de cada etiqueta. |
| `carrinho-rfid/esp32/teste_servo/` | Teste 2: move o servo por comandos no Monitor Serial e ajuda a calibrar os pulsos. |
| `carrinho-rfid/esp32/carrinho_rfid/` | Teste 3: firmware completo (RC522 + servo + envio ao Apps Script). |
| `carrinho-rfid/apps-script/Code.gs` | Script da planilha que recebe as leituras. |

## Ligação (mapa único para os três sketches)

| Peça | Pino | ESP32 |
|---|---|---|
| RC522 | SDA | GPIO5 |
| RC522 | SCK | GPIO18 |
| RC522 | MOSI | GPIO23 |
| RC522 | MISO | GPIO19 |
| RC522 | RST | GPIO27 |
| RC522 | 3.3V | 3V3 (nunca 5 V) |
| RC522 | GND | GND |
| Servo | sinal | GPIO13 |
| Servo | +5 V | VIN (5 V) |
| Servo | GND | GND |

O pino IRQ do RC522 não é ligado. Recomenda-se um capacitor de 470 µF entre +5 V
e GND, junto ao servo.

## Configuração local

O firmware lê `config.local.h` (mesma pasta do `.ino`) se ele existir; copie
`config.example.h` e preencha Wi-Fi (rede de 2,4 GHz), URL do Apps Script e os
pulsos do servo. O `config.local.h` está no `.gitignore`: nunca o envie ao Git.
Sem esse arquivo, o firmware usa os valores de exemplo escritos no próprio
`.ino`, que podem ser editados na bancada (não os envie ao Git).

A hora vem da internet (NTP), então não há mais horário manual.

Requer o pacote `esp32` (Espressif) 3.0.0 ou mais novo e a biblioteca `MFRC522`
(GithubCommunity).

## Estado

Experimental, de bancada. O servo só se move por teste (`a` abre, `f` fecha, pela
serial); o backend continua com `HARDWARE_SIMULATED=true`. Veja
[docs/hardware-sala.md](../docs/hardware-sala.md).
