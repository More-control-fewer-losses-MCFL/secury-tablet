# Planilha dos tablets

A planilha "Planilha Oficial" tem três abas:

| Aba | Para que serve | Quem escreve |
|---|---|---|
| `Resumo` | Cartões com Total, Disponíveis, Retirados e Manutenção (fórmulas sobre `Tablets`) | ninguém (só fórmulas) |
| `Tablets` | Patrimônio, Etiqueta RFID, Status e Atualizado em | cadastro: pessoas; status: sistema |
| `Leituras_RFID` | Leituras do ESP32 (ver [leituras-rfid.md](leituras-rfid.md)) | ESP32 via Apps Script |

**O MySQL continua sendo o banco principal.** A planilha informa quais tablets
existem e qual etiqueta cada um usa (importação) e espelha o status (envio).
O status nunca é lido da planilha: editar a coluna Status à mão não muda nada no
sistema e o próximo envio sobrescreve.

## Fluxo

1. Admin cadastra/edita linhas na aba `Tablets` e clica em **Importar tablets da
   planilha** (ou `POST /admin/tablets/importar`). Cria tablets novos (status
   Disponível) e troca etiqueta de existentes; não apaga nem mexe no status.
   Recusa tudo, sem salvar nada, se houver cabeçalho errado, linha inválida,
   patrimônio/etiqueta repetidos ou etiqueta de outro tablet. Também recusa trocar a
   etiqueta de um tablet retirado.
2. Professor pede N tablets. Pedir só reserva a vez; a quantidade disponível não muda.
3. A retirada é confirmada (ver abaixo). Só então os N tablets viram `Retirado`
   no MySQL e o sistema envia o status de todos os tablets para a planilha
   (em segundo plano, melhor esforço). Na devolução acontece o mesmo ao contrário.
4. Se a planilha estiver fora do ar, a retirada vale do mesmo jeito. Use
   `POST /admin/tablets/publicar` para reenviar o status depois.

## Confirmação da retirada

- **Leitor físico (futuro):** evento `INVENTORY_AFTER_CHECKOUT` em `POST /hardware/events`,
  como já descrito em [api.md](api.md). O ESP32 + RC522 atual lê uma etiqueta por vez
  e não faz inventário do armário; veja `hardware-sala.md`.
- **Demonstração:** com `HARDWARE_SIMULATED=true` e `MANUAL_CONFIRMATION_ENABLED=true`,
  a tela mostra **Confirmar retirada** depois do pedido
  (`POST /checkout-requests/{id}/confirm-simulated`). O sistema confirma como se
  o leitor tivesse deixado de ver os N primeiros tablets disponíveis. Na devolução,
  **Ler devolução** considera que todos os tablets em uso voltaram.
  Passa pelo mesmo caminho do evento real (`confirm_checkout`/`reconcile`), com
  `source="manual"` no histórico. **Desligue quando o leitor real entrar.**

## Configuração

| Variável | Para quê |
|---|---|
| `RFID_SHEETS_SPREADSHEET_ID` | ID da planilha (a mesma das leituras RFID) |
| `TABLETS_SHEETS_TAB` | Nome da aba (padrão `Tablets`) |
| `TABLETS_SHEETS_WEBAPP_URL` | URL `.../exec` do app da Web do Apps Script. **Segredo.** Vazia = sem envio |
| `NOTIFY_EMAIL_TOKEN` | Senha dos e-mails de aviso (igual à propriedade `EMAIL_TOKEN` do script). **Segredo.** Vazia = sem e-mail |
| `MANUAL_CONFIRMATION_ENABLED` | Liga a confirmação manual de demonstração |

A planilha precisa estar compartilhada por link (leitura) para a importação, igual
às leituras RFID. Risco aceito pelo usuário: quem tiver o link vê patrimônios e etiquetas.

## Apps Script

O projeto de Apps Script da planilha tem `doGet` (leituras do ESP32, inalterado) e
`doPost` (status dos tablets). `doPost` recebe `{"tablets":[{"asset_code","status",
"rfid_tag_uid"}]}`, aceita só os status `Disponível`, `Retirado` e `Manutenção`,
atualiza `Status` e `Atualizado em` na aba `Tablets` e cria a linha se o patrimônio
não existir. O app roda como o dono da planilha e é aberto a "Qualquer pessoa": a
única proteção é a URL longa e secreta. Se vazar, crie uma nova implantação, atualize
`TABLETS_SHEETS_WEBAPP_URL` e arquive a antiga.

## Etiquetas provisórias

Enquanto os tablets físicos não chegam, `AA000001`…`AA000025` são etiquetas
**fictícias**. Troque pela etiqueta real na coluna `Etiqueta RFID` e importe de novo.

## Manutenção de tablets

O admin abre a tela **Tablets**, toca no tablet e informa **três dados, todos obrigatórios**:
o motivo, o dia em que o tablet saiu e o dia previsto para a devolução. O tablet passa a
`MAINTENANCE` (a planilha mostra "Manutenção") e deixa de contar como disponível. Quando o
tablet volta, o admin clica em **Confirmar devolução** na mesma janela. Tablet retirado só
entra em manutenção depois da devolução.

- A saída é hoje ou uma data passada; a devolução prevista não pode ser antes da saída nem
  uma data que já passou (máximo de 1 ano à frente).
- A devolução prevista serve para planejar os agendamentos; o tablet só volta ao estoque
  quando o admin confirma.
- `POST /tablets/{id}/maintenance` com `{"reason", "starts_on", "return_on"}` (admin).
- `POST /tablets/{id}/maintenance/end` (admin).
- Migração `0007` cria `maintenance_reason`, `maintenance_starts_on` e
  `maintenance_return_on` em `tablets`.
- Se já houver reservas nos dias em que o tablet ficará fora, só as unidades que passarem da
  capacidade são cortadas e o professor é avisado (veja `docs/agendamento.md`).
