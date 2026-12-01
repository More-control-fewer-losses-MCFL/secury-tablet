# Leituras RFID do carrinho

O ESP32 envia a leitura ao Apps Script. A planilha recebe o registro, e o
administrador pode importá-lo para o MySQL em **Início → Leituras RFID do carrinho
→ Importar da planilha**. **Consultar histórico** lê o MySQL e mostra as últimas
dez leituras, mesmo que o Google esteja indisponível. A importação preserva o
fluxo de confirmação de retiradas e devoluções do armário.

## Configuração local

No `.env` do backend, configure `RFID_SHEETS_SPREADSHEET_ID` e
`RFID_SHEETS_GIDS`. Cada gid é o ID numérico da aba, visível na URL da planilha.
Use uma lista separada por vírgulas para incluir abas antigas. O leitor usa a
exportação CSV do Google Sheets de uma planilha acessível por link. O ID e os
gids ficam no servidor. A URL /exec do Apps Script pertence à configuração do
ESP32. A importação consulta o CSV do Google Sheets.

A aba principal pode usar `event_id,data_hora,uid,terminal`. A importação também
reconhece o cabeçalho de transição `Data/Hora,UID,Terminal,Status,event_id` e o
cabeçalho legado sem ID. Formate o UID como texto e preserve os zeros à esquerda.
Datas em formato local usam America/Sao_Paulo e são armazenadas em UTC.
O limite padrão é 5000 linhas por aba. A importação informa leituras importadas,
repetidas e rejeitadas. Cabeçalhos incompatíveis e abas acima do limite
interrompem o lote antes da gravação.

O mesmo ID enviado novamente é contado como repetição. Eventos com IDs diferentes
são independentes, mesmo que a etiqueta seja a mesma. Para linhas legadas sem ID,
a identificação usa a aba, os dados da linha e a ocorrência entre linhas iguais.
Mantenha essas linhas legadas intactas depois da primeira importação. Para migrar
o histórico entre abas ou preencher IDs retroativamente, é necessário reconciliar
a identificação usada na importação.

## API administrativa

- `POST /admin/rfid/importar` lê as abas configuradas, valida e grava no MySQL.
- `GET /admin/rfid/leituras?limite=10` consulta somente o MySQL, com limite de 1 a 100.

Ambas exigem sessão administrativa. A sincronização é manual.
