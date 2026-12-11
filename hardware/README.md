# Hardware

Código que roda fora do servidor: leitor RFID RC522 e trava solenoide comandados
por um ESP32. O firmware consulta a planilha (Apps Script) e só destrava se o UID
estiver autorizado.

| Pasta | Conteúdo |
|---|---|
| `carrinho-rfid/esp32/teste_rc522/` | Teste do leitor: confere a ligação do RC522 e mostra o UID de cada etiqueta. |
| `carrinho-rfid/esp32/carrinho_rfid/` | Firmware oficial: RC522 + trava solenoide + consulta ao Apps Script. |
| `carrinho-rfid/apps-script/Code.gs` | Script da planilha: registra as leituras e responde se o UID é autorizado. |

## Ligação

| Peça | Pino | ESP32 |
|---|---|---|
| RC522 | SDA | GPIO5 |
| RC522 | SCK | GPIO18 |
| RC522 | MOSI | GPIO23 |
| RC522 | MISO | GPIO19 |
| RC522 | RST | GPIO27 |
| RC522 | 3.3V | 3V3 (nunca 5 V) |
| RC522 | GND | GND |
| Driver da trava | base do TIP122, por resistor de 1 kΩ | GPIO13 |

O pino IRQ do RC522 não é ligado.

### Trava solenoide (12 V, 1,2 A)

Driver low-side com TIP122 (NPN), como no esquema do projeto:

- GPIO13 → resistor de 1 kΩ → base do TIP122. Recomendado: resistor de 10 kΩ da base
  ao GND, para a trava não disparar no boot.
- TIP122: emissor no GND comum; coletor no terminal − da trava.
- Trava: terminal + no +12 V da fonte.
- Diodo 1N4007 ou UF4007 em paralelo com a trava: faixa (catodo) no +12 V, outro
  lado no coletor.
- GND da fonte de 12 V ligado ao GND do ESP32. O ESP32 nunca recebe os 12 V.

O TIP122 esquenta com 1,2 A, por isso o firmware limita a trava energizada a 5 s
(`TEMPO_TRAVA_ABERTA_MS`, máximo aceito de 10 s).

## Fluxo do firmware

1. O ESP32 lê o UID da etiqueta.
2. Chama o Apps Script com `acao=acesso`.
3. O Apps Script confere a aba **Professores** (`badge_uid` e `active` verdadeiro),
   registra AUTORIZADO ou NEGADO na aba Logs e responde `autorizado:<UID>` ou
   `negado:<UID>`.
4. Só com `autorizado:<UID>` o ESP32 energiza a trava por 5 s. Negado, erro, sem
   Wi-Fi ou sem hora sincronizada mantêm a trava fechada.

Sem `acao`, o Apps Script apenas registra a leitura (comportamento antigo).
Depois de alterar o `Code.gs`, publique **uma nova versão da implantação**.

## Configuração local

O firmware lê `config_local.h` (ou `config.local.h`), na mesma pasta do `.ino`, se
existir; copie `config.example.h` e preencha Wi-Fi (rede de 2,4 GHz) e URL do Apps
Script. Os dois nomes estão no `.gitignore`: nunca envie esse arquivo ao Git. Sem
ele, valem os valores de exemplo escritos no `.ino`.

A hora vem da internet (NTP). Requer o pacote `esp32` (Espressif) 3.0.0 ou mais novo
e a biblioteca `MFRC522` (GithubCommunity).

## Estado

Experimental, de bancada; testado pelo responsável pelo projeto em 2026-12-10 com a
trava de bancada. O Monitor Serial aceita `t` para destravar sem consultar a
planilha (`PERMITIR_TESTE_SERIAL`; desligue ao sair da bancada). O backend continua
com `HARDWARE_SIMULATED=true` e ainda não comanda a trava. Não há sensor de porta:
"destravado" significa apenas que o comando foi enviado. Veja
[docs/hardware-sala.md](../docs/hardware-sala.md).
