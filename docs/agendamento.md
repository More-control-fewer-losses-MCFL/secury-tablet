# Agendamento de tablets

O professor (ou o admin, em nome dele) reserva uma quantidade de tablets para um dia e um
turno. A reserva só guarda a **quantidade**: os tablets físicos são escolhidos na hora da
retirada, como sempre.

## Horários (Brasília)

O dia tem 4 partes fixas. Cada opção cobre uma ou duas partes.

| Opção | Código | Horário |
|---|---|---|
| Turno 1 completo | `T1` | 07:30–11:30 e 13:00–14:30 |
| Turno 1 · 1ª parte | `T1A` | 07:30–11:30 |
| Turno 1 · 2ª parte | `T1B` | 13:00–14:30 |
| Turno 2 completo | `T2` | 14:45–17:00 e 18:00–21:45 |
| Turno 2 · 1ª parte | `T2A` | 14:45–17:00 |
| Turno 2 · 2ª parte | `T2B` | 18:00–21:45 |

Os horários ficam em `utils/schedule_rules.py`.

## Regras

- Capacidade de cada parte = tablets com etiqueta RFID que não estão em manutenção **naquele
  dia**. O que já foi reservado (ou já retirado por uma reserva) sai dessa conta.
- Não dá para pedir mais do que há livre em **todas** as partes que a opção cobre.
- Um professor não pode ter duas reservas que se sobreponham no mesmo dia.
- Datas: de hoje até `SCHEDULE_MAX_DAYS_AHEAD` dias à frente (padrão 60). Hoje só vale para
  horários que ainda não terminaram.
- A turma é obrigatória, como na retirada.
- Cancelar só é possível enquanto a reserva não foi retirada (dono ou admin).

## Ligação com a retirada

- Na retirada sem reserva, o professor só leva o que **sobra** depois das reservas de outros
  professores para a parte do dia em andamento. Entre as partes (intervalos) nada é reservado.
- Quem tem reserva na parte em andamento pode retirar a quantidade reservada; ao confirmar a
  retirada a reserva passa para `FULFILLED`.
- `GET /tablets/available` devolve `reserved_now` (tablets reservados por outros agora).

## Manutenção depois da reserva

Quando um tablet entra em manutenção, o sistema recalcula a capacidade **de cada dia** em que
ele ficará fora (da saída até a devolução prevista; se a devolução prevista já passou e o admin
ainda não confirmou, o tablet continua fora **só hoje**). Só então corrige as reservas:

- Corta **apenas o que passou da capacidade**, em cada parte do dia. Reserva que ainda cabe
  não é tocada.
- Começa pela reserva **mais recente** e vai subindo; uma reserva que chega a zero é cancelada
  por inteiro. Reserva já retirada nunca é alterada.
- Se a manutenção termina **antes** do dia da reserva, nada muda.
- A reserva guarda a quantidade original (`original_quantity`) e o motivo (`adjustment_note`).
- O professor recebe um **aviso no site** (`GET /notifications`) e, se tiver e-mail cadastrado,
  um **e-mail**. A resposta de `POST /tablets/{id}/maintenance` traz `adjusted_bookings` e
  `cancelled_bookings`.
- O e-mail é enviado em segundo plano; se falhar, a manutenção e o aviso no site continuam
  valendo (`email_status`: `NO_EMAIL`, `DISABLED`, `QUEUED`, `SENT`, `FAILED`).
- Excluir um professor cancela as reservas dele que ainda não foram retiradas e apaga os avisos.

Limitação: encerrar a manutenção antes do previsto ou encurtar as datas **não devolve** as
unidades cortadas. O professor faz uma nova reserva.

## Avisos e e-mail

| Rota | Quem | O que faz |
|---|---|---|
| `GET /notifications?unread_only=` | professor | Lista os avisos e quantos faltam ler |
| `POST /notifications/{id}/read` | professor | Marca um aviso como lido (404 se for de outro) |
| `POST /notifications/read-all` | professor | Marca todos como lidos |

O e-mail sai pelo mesmo app da Web do Apps Script da planilha (`MailApp`). O servidor manda
`{"token", "email": {"to", "subject", "body"}}`; o script confere o token com a propriedade
`EMAIL_TOKEN`. No Railway configure `NOTIFY_EMAIL_TOKEN` com o mesmo valor. Sem a variável,
nenhum e-mail sai. O e-mail de contato do professor é só para avisos, nunca para entrar no site.
O endereço do professor **não** vai para a planilha: só segue para o Apps Script na hora de
mandar o e-mail.

## Planilha

Cada reserva (criada, cancelada, reduzida, retirada) aparece na aba `Agenda` da planilha e
os contadores **Reservados agora** e **Livres agora** do `Resumo` usam essa aba. Detalhes e
fórmulas em [planilha-tablets.md](planilha-tablets.md).

## Banco

Migração `0009`: tabelas `bookings` e `notifications` e coluna `checkout_sessions.booking_id`
(`ON DELETE SET NULL`).
