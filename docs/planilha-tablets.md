# Planilha dos tablets

A planilha "Planilha Oficial" tem cinco abas:

| Aba | Para que serve | Quem escreve |
|---|---|---|
| `Resumo` | Cartões com Total, Disponíveis, Retirados e Manutenção, mais **Reservados agora** e **Livres agora** (fórmulas sobre `Tablets` e `Agenda`) | ninguém (só fórmulas) |
| `Tablets` | Patrimônio, Etiqueta RFID, Status, Atualizado em e, em manutenção, motivo, saída e devolução prevista | cadastro: pessoas; resto: sistema |
| `Agenda` | Quem agendou e quem retirou, por dia e horário | sistema |
| `Usuários` | Nome, matrícula, usuário de login e situação dos professores | sistema |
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
   no MySQL e o sistema envia o retrato completo para a planilha (tablets, `Agenda` e
   `Usuários`, em segundo plano, melhor esforço). Na devolução acontece o mesmo ao contrário.
   O mesmo envio sai quando alguém agenda ou cancela, quando um tablet entra ou sai de
   manutenção e quando um cadastro de professor ou o usuário de login muda.
4. Se a planilha estiver fora do ar, a retirada vale do mesmo jeito. Use
   `POST /admin/tablets/publicar` para reenviar tudo depois.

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

O código completo está em [apps-script/Codigo.gs](apps-script/Codigo.gs). Ele tem `doGet`
(leituras do ESP32, inalterado) e `doPost`. Cada `doPost` traz **uma** destas chaves:

| Chave | O que faz | Resposta |
|---|---|---|
| `tablets` | atualiza `Status`, `Atualizado em` e, em manutenção, motivo/saída/devolução na aba `Tablets`; cria a linha se o patrimônio não existir | `ok:atualizados=N:novos=M` |
| `agenda` | **substitui** o conteúdo da aba `Agenda` (cria a aba se faltar) | `ok:agenda=N` |
| `usuarios` | **substitui** o conteúdo da aba `Usuários` (cria a aba se faltar) | `ok:usuarios=N` |
| `email` + `token` | manda um e-mail de aviso com `MailApp`, só se `token` for igual à propriedade `EMAIL_TOKEN` | `ok:email` |

Texto livre (finalidade, observação, nomes, motivo de manutenção) que começa com `=` é
gravado com um apóstrofo na frente: sem ele o Apps Script o trataria como fórmula, mesmo na
coluna de formato texto. O apóstrofo não aparece na planilha.

O app roda como o dono do projeto e é aberto a "Qualquer pessoa": a proteção é a URL longa
e secreta; para o e-mail há ainda a senha `EMAIL_TOKEN` (quem só conhece a URL não consegue
mandar e-mail). Se a URL vazar, crie uma nova implantação, atualize
`TABLETS_SHEETS_WEBAPP_URL` e arquive a antiga.

### Publicar o script novo (uma vez)

1. No Apps Script, cole [apps-script/Codigo.gs](apps-script/Codigo.gs) **mantendo a linha
   `const PLANILHA_ID` que já existe** (o ID da planilha não fica no repositório).
2. Configurações do projeto > Propriedades do script: crie `EMAIL_TOKEN` com uma senha longa
   e aleatória. Use a mesma senha na variável `NOTIFY_EMAIL_TOKEN` do servidor.
3. Implantar > Gerenciar implantações > editar a implantação do app da Web > **Nova versão**.
   A URL `/exec` não muda. O Google pede para autorizar o envio de e-mails (`MailApp`).
4. Envie `POST /admin/tablets/publicar` (ou faça uma retirada) para criar as abas e preencher.

Cota de e-mails do `MailApp`: costuma ser 100 por dia em conta pessoal e mais em Google
Workspace; passando disso o script responde `erro:Cota diaria de e-mails esgotada` e o
aviso fica só no site.

## Aba Agenda

Uma linha por agendamento ou retirada, dos últimos 30 dias até o limite de agendamento (no
máximo 1000 linhas, as mais recentes). Colunas: Data, Horário, Professor, Matrícula, Turma,
Finalidade, Quantidade, Situação, Retirado em, Devolvido em, Observação.

- Situação: `Agendado`, `Retirado` (tablets ainda fora), `Devolvido` ou `Cancelado`.
- Retirada sem agendamento aparece com Horário `Sem agendamento`.
- Reserva reduzida ou cancelada por manutenção mostra o motivo em Observação.
- Professor excluído aparece como `Usuário removido`, sem matrícula.
- As colunas ocultas L a O (Início 1, Fim 1, Início 2, Fim 2) guardam as janelas de horário
  da reserva; as fórmulas do `Resumo` usam essas colunas.
- Editar a aba à mão não muda nada no sistema e o próximo envio sobrescreve.

## Aba Usuários

Nome, Matrícula, Usuário (login), Situação (`Ativo`/`Inativo`) e Cadastrado em. Não existem
colunas de senha nem de hash, e a planilha **nunca** recebe o UID do crachá nem o e-mail de
contato. Professores excluídos saem da aba.

**Atenção:** a planilha é compartilhada por link (leitura) para a importação. Quem tiver o
link vê também nomes, matrículas, usuários de login e o que foi agendado/retirado.

## Contadores "agora" do Resumo

`Resumo!G8` (**Reservados agora**) soma os tablets reservados e ainda não retirados na
parte do dia em andamento; entre uma parte e outra (almoço, intervalo) é 0. `Resumo!G9`
(**Livres agora**) é `Disponíveis − Reservados agora`, nunca negativo: é o que sobra para
quem chega sem agendamento. As fórmulas usam `NOW()`, então mudam sozinhas com o horário
(a planilha recalcula ao abrir e de tempos em tempos). Em planilha com idioma pt_BR:

```
G8: =IFERROR(SUMPRODUCT((Agenda!H2:H1500="Agendado")*(((NOW()>=Agenda!L2:L1500)*(NOW()<Agenda!M2:M1500)+(NOW()>=Agenda!N2:N1500)*(NOW()<Agenda!O2:O1500))>0)*Agenda!G2:G1500);0)
G9: =MAX(0;C6-G8)
```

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
