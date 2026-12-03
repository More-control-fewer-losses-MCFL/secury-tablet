# API HTTP

Documentação interativa (Swagger): `http://127.0.0.1:8000/docs`. Rode apenas em rede local protegida. As rotas operacionais exigem sessão autenticada com permissões por perfil.

## Credencial do controlador

`POST /hardware/events` exige o cabeçalho `X-Hardware-Key`, inclusive com hardware
simulado. Configure `HARDWARE_API_KEY` no `.env` do servidor e no controlador com
uma chave aleatória de pelo menos 32 bytes, diferente de `ADMIN_TOKEN_SECRET`.
Gere-a com `python -c "import secrets; print(secrets.token_urlsafe(32))"`.
Não inclua essa chave no Flutter Web, em URLs ou em arquivos versionados. O fluxo
do Flutter não envia eventos de hardware; eles são responsabilidade do controlador.

Chave ausente ou incorreta retorna 401; configuração ausente ou curta retorna 503.
As requisições rejeitadas não acessam os serviços nem alteram inventário/sessões.
O Swagger apresenta a credencial em **Authorize**. Em redes que ultrapassem o
loopback, use transporte HTTPS para não expor a chave. Para revogar a chave, gere
outra, atualize servidor e controlador e reinicie a API.

```powershell
$headers = @{ 'X-Hardware-Key' = $env:HARDWARE_API_KEY }
# $body deve conter o JSON de evento descrito abaixo.
Invoke-RestMethod -Method Post -Uri http://127.0.0.1:8000/hardware/events -Headers $headers -ContentType 'application/json' -Body $body
```

| Método | Rota | Descrição | Sucesso |
|---|---|---|---|
| GET | `/health` | Verifica API e banco | 200 (503 se o banco cair) |
| GET | `/tablets/available` | Tablets disponíveis + contagem | 200 |
| GET | `/tablets?status=` | Todos os tablets (filtro opcional) | 200 |
| GET | `/professors/by-badge/{badge_uid}` | Identifica professor (não devolve o UID) | 200 |
| POST | `/checkout-requests` | Valida, cria a solicitação e destrava (após confirmação da fechadura) | 201 |
| POST | `/returns/reconcile` | Concilia a devolução tablet a tablet | 200 |
| POST | `/hardware/events` | Recebe eventos do controlador (idempotente) | 200 |
| GET | `/history` | Histórico paginado (`status`, `professor_id`, `since`, `until`, `limit`≤100, `offset`) | 200 |
| POST | `/tablets/{id}/maintenance` e `/maintenance/end` | Admin: põe o tablet em manutenção (motivo, saída e devolução prevista, todos obrigatórios) ou confirma a devolução | 200 |
| POST | `/admin/professors/{id}/delete` | Admin: exclui o cadastro (corpo `{"registration"}` confirma). Apaga dados pessoais, e-mail e login; o histórico fica como "Usuário removido". Recusa se há tablet retirado ou retirada em andamento | 204 |
| GET | `/schedule/catalog` | Turnos, partes do dia e horários agendáveis | 200 |
| GET | `/schedule/availability?date=` | Tablets livres em cada parte e em cada opção de turno no dia | 200 |
| GET | `/schedule/calendar?month=AAAA-MM` | Resumo do mês: reservas e tablets reservados por dia e parte | 200 |
| GET | `/bookings?start=&end=` | Admin vê todas (`professor_id`, `include_cancelled`); professor vê só as suas | 200 |
| POST | `/bookings` | Cria agendamento (professor: o próprio; admin: informa `professor_id`) | 201 |
| POST | `/bookings/{id}/cancel` | Cancela agendamento ainda não retirado (dono ou admin) | 200 |
| GET | `/notifications?unread_only=` | Professor: avisos (ex.: reserva reduzida por manutenção) e quantos faltam ler | 200 |
| POST | `/notifications/{id}/read` | Professor: marca um aviso como lido | 200 |
| POST | `/notifications/read-all` | Professor: marca todos como lidos | 200 |

## Erros

Corpo: `{"code": "NomeDoErro", "detail": "mensagem"}`.

| Status | Quando |
|---|---|
| 403 | `ProfessorInactiveError` — cadastro inativo |
| 404 | `ProfessorNotFoundError`, `SessionNotFoundError`, `CabinetNotFoundError`, `BookingNotFoundError` |
| 409 | `InsufficientAvailabilityError`, `CabinetBusyError`, `InvalidSessionStateError`, `BookingUnavailableError`, `BookingStateError` |
| 422 | Corpo inválido ou UID mal formatado (hexadecimal, 4–32 caracteres) |
| 502 | `LockError` (fechadura não confirmou), `ReaderError` (leitor falhou) |

## Exemplos (PowerShell)

```powershell
$body = @{ badge_uid = "DE000001"; quantity = 2; purpose = "Aula de robótica"; class_name = "9A" } | ConvertTo-Json
Invoke-RestMethod -Method Post -Uri http://127.0.0.1:8000/checkout-requests -ContentType "application/json" -Body $body
```

Evento de inventário após a retirada (o controlador informa as etiquetas **presentes**):

```json
{
  "event_id": "7f3c2a10-aaaa-bbbb-cccc-000000000001",
  "cabinet_code": "ARM-01",
  "type": "INVENTORY_AFTER_CHECKOUT",
  "occurred_at": "2026-10-15T15:30:00Z",
  "session_id": 1,
  "details": { "present_tags": ["AA000003", "AA000004", "AA000005"] }
}
```

Reenviar o mesmo `event_id` retorna `"duplicate": true` e **não** cria nova retirada.

Tipos de evento aceitos do hardware: `DOOR_OPENED`, `DOOR_CLOSED`, `INVENTORY_AFTER_CHECKOUT`, `INVENTORY_AFTER_RETURN`, `LOCK_ERROR`, `READER_ERROR`. Um `LOCK_ERROR`/`READER_ERROR` com `session_id` encerra a solicitação em andamento como `FAILED`.

> O UID do crachá na URL de `/professors/by-badge/` pode aparecer em logs de proxies/servidores. Em uso real, prefira consultar por POST ou manter essa rota apenas em `127.0.0.1`. O sistema em si não grava o UID completo nos logs.

## Terminal autorizado e escopo operacional (nova entrega)

O professor pode usar senha individual conforme ADR 0002; esta seção descreve o modo RFID do ADR 0001. O UID não
é prova criptográfica de identidade: o controle confia no terminal autorizado e
permanece vulnerável ao uso de um crachá copiado nesse terminal. Uso supervisionado.

1. Administrador entra em `/admin/login` e usa seu Bearer em `POST /terminal/authorize`.
2. O servidor registra a autorização e grava cookie HttpOnly, SameSite=Strict,
   válido por 8h. HTTPS requer `SESSION_COOKIE_SECURE=true`.
3. O professor envia apenas `badge_uid` em `POST /auth/rfid`; sem terminal válido,
   a requisição é recusada. Cadastro ativo gera Bearer de professor de 10 minutos,
   limitado também pela validade do terminal e vinculado ao cookie daquele terminal.
4. `POST /terminal/revoke` com Bearer administrativo revoga esse terminal no banco;
   inclusive cópias anteriores do cookie deixam de funcionar. Apagar a chave de
   assinatura do servidor invalida todas as sessões (requer reinício).

No Flutter: entre como administrador, marque **Autorizar este terminal e voltar ao
RFID** e efetue login. Depois os professores usam apenas o crachá. No desenvolvimento
local abra `http://127.0.0.1:8502`, com API em `http://127.0.0.1:8000`: cookies Strict
precisam do mesmo hostname. Docker servirá interface e API na mesma origem.

Todas as rotas operacionais exigem sessão. Professor consulta somente seu histórico,
retira em seu nome e concilia suas próprias sessões usando o leitor do servidor.
Não pode substituir `present_tags`, mesmo por lista vazia. Administrador pode
consultar globalmente e informar inventário manual. Hardware continua usando
exclusivamente X-Hardware-Key; essa chave não autoriza operações de professor/admin.
Cadastro desativado invalida a sessão de professor nas próximas requisições.

Sair do Flutter apaga o Bearer da memória; o terminal continua autorizado até sua
revogação/expiração. Recarregar a página exige nova identificação RFID. Cópias de
Bearer + cookie podem ser usadas até expiração/revogação: proteger o terminal.
Não existe autenticação forte do portador do crachá neste modo.

## Login de professor por senha — 2026-11-13

POST `/auth/professor/login` recebe username/password; emite Bearer de professor
por 10 minutos (configurável), vinculado à revisão da credencial. Não exige cookie
de terminal. GET `/auth/professor/session` confirma role e ProfessorOut; não retorna UID.
Credencial inválida/usuário ausente/inativo: 401 genérico. Redefinição revoga o token;
desativação impede operações. Erros 422 não devolvem inputs de requisição.

POST `/admin/professors/{professor_id}/credentials` exige Bearer administrativo e
recebe username/password (12–256 caracteres de senha). Responde professor_id/username;
409 para usuário já vinculado a outro cadastro, 404 para professor inexistente.

POST `/checkout-requests`: professor pode omitir badge_uid; o servidor usa o cadastro
autenticado e rejeita substituição por terceiro. Admin deve informar badge_uid.
Outras validações de operação, inventário e sensores permanecem.
Guia e evidências: [professor-password-login.md](professor-password-login.md).
