# Hardware

Código que roda fora do servidor.

| Pasta | Conteúdo |
|---|---|
| `carrinho-rfid/esp32/carrinho_rfid/` | Firmware do ESP32 com leitor RC522 e servo. Lê a etiqueta e envia ao Apps Script. |
| `carrinho-rfid/esp32/diagnostico_rc522/` | Sketch de diagnóstico do leitor RC522. |
| `carrinho-rfid/apps-script/Code.gs` | Script da planilha que recebe as leituras. |

## Configuração local

Copie `config.example.h` para `config.local.h` (mesma pasta do `.ino`) e preencha
o Wi-Fi e a URL do Apps Script. O `config.local.h` está no `.gitignore`: nunca o
envie ao Git.

## Estado

Experimental. O servo ainda não é comandado pelo sistema, só por teste de bancada
(`a` abre, `f` fecha, pela serial). O backend continua com
`HARDWARE_SIMULATED=true`; veja [docs/hardware-sala.md](../docs/hardware-sala.md).
