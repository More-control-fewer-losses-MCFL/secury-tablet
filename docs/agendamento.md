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

- Capacidade de cada parte = tablets fora de manutenção e com etiqueta RFID. O que já foi
  reservado (ou já retirado por uma reserva) sai dessa conta.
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

## Limitação conhecida

Pôr um tablet em manutenção **depois** de a reserva existir não bloqueia nem cancela a
reserva: a capacidade cai e a parte pode ficar acima do que há. O admin vê isso no
calendário e ajusta as reservas.

## Banco

Migração `0009`: tabela `bookings` e coluna `checkout_sessions.booking_id`
(`ON DELETE SET NULL`).
