# Armário Inteligente de Tablets

Sistema para controlar a **retirada e a devolução de tablets** de um armário por professores identificados com **crachá RFID** (ou usuário e senha), com **agendamento por dia e turno**.

- Interface web: **Flutter Web** (professores, administração e terminal do armário)
- API: **FastAPI** (também recebe os eventos do controlador/leitor)
- Banco: **MySQL 8.4** · ORM: **SQLAlchemy 2** · Migrações: **Alembic**
- Planilha Google espelhada (Tablets, Agenda, Usuários e Resumo) e e-mail de aviso, por **Apps Script**
- Publicado no **Railway** (web, API e MySQL). Começa em **modo simulado**: não precisa de leitor nem de fechadura.

## O que o sistema faz

- **Retirada e devolução** com confirmação por leitura do inventário RFID.
- **Agendamento** de tablets por dia e turno, com calendário; a retirada só usa o que sobra depois das reservas do período em andamento. Veja [agendamento](docs/agendamento.md).
- **Manutenção** de tablets pelo painel do administrador (motivo, saída e devolução prevista); reservas afetadas geram aviso.
- **Avisos** no site e por e-mail ao professor quando uma reserva é reduzida ou cancelada.
- **Planilha**: espelho de tablets, agenda e usuários, com contadores de "reservados agora" e "livres agora". Veja [planilha dos tablets](docs/planilha-tablets.md).
- **Cadastro de professores** pelo painel, importação por CSV, e-mail de contato obrigatório e exclusão (o histórico fica como "Usuário removido").

> Para executar e acessar o cliente web Flutter, configurar o login
> administrativo ou entrar por RFID, consulte o [guia detalhado do Flutter Web](frontend_flutter/README.md).

> **Importante:** neste momento **todo o hardware é simulado**. Nenhuma fechadura real é acionada. Veja [docs/escopo_projeto.md](docs/escopo_projeto.md) para saber o que ainda precisa ser validado.

## Inicialização completa em Docker

Com Docker Desktop ativo, execute `.\scripts\start_local.ps1` na raiz.
Abra http://localhost:8080. O script preserva .env existente e sobe Flutter Web,
API, migrações e MySQL. Use `-Demo` apenas para criar dados falsos.
Veja [guia Docker](docs/docker.md) e [homologação em sala](docs/hardware-sala.md).
Professores podem entrar com usuário/senha individual ou RFID em terminal autorizado.
A administração cria/redefine credenciais; veja [o guia de acesso](docs/professor-password-login.md).

## Produção (Railway)

O Railway publica a branch `main` automaticamente. Antes de cada publicação ele roda
`alembic upgrade head`; se a migração falhar, a versão que está no ar continua. Variáveis e
cuidados em [docs/docker.md](docs/docker.md). O e-mail de aviso exige `NOTIFY_EMAIL_TOKEN` no
serviço da API (mesmo valor do `EMAIL_TOKEN` do Apps Script); sem ele a operação segue normal,
só não envia e-mail.

## O que você precisa ter instalado (Windows)

- Python 3.12 ou mais novo
- Docker Desktop (ligado)
- PowerShell

## Passo a passo (PowerShell)

Abra o PowerShell na pasta do projeto.

### 1. Criar o ambiente Python

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -e ".[dev]"
```

> Se o PowerShell bloquear o script de ativação, rode uma vez:
> `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned`

### 2. Criar o arquivo `.env` e trocar a senha

```powershell
Copy-Item .env.example .env
notepad .env
```

Troque `MYSQL_PASSWORD` por uma senha sua. **Nunca envie o `.env` para o Git** (já está no `.gitignore`).

Para enviar eventos HTTP de hardware, defina também `HARDWARE_API_KEY` com uma
chave aleatória de pelo menos 32 bytes e envie-a no cabeçalho `X-Hardware-Key`.
Isso também se aplica ao controlador simulado. Consulte [API](docs/api.md).

### 3. Subir o MySQL

```powershell
docker compose up -d
docker compose ps          # a coluna STATUS deve mostrar "healthy"
```

### 4. Criar as tabelas e os dados de demonstração

```powershell
alembic upgrade head
python scripts/seed_demo.py
```

O seed cria **dados falsos**: 1 armário, 4 professores e 10 tablets. Crachás de teste: `DE000001`, `DE000002`, `DE000003` (ativos) e `DE000900` (inativo).

### 5. Iniciar a API (um terminal)

```powershell
uvicorn armario_tablets.api.main:app --host 127.0.0.1 --port 8000
```

Abra <http://127.0.0.1:8000/docs> para testar os endpoints.

### 6. (Opcional) Interface de apoio em Streamlit (outro terminal)

```powershell
.\.venv\Scripts\Activate.ps1
streamlit run app/streamlit_app.py
```

Abra <http://localhost:8501>. É uma interface simples de apoio ao desenvolvimento; o uso normal é pelo Flutter Web (veja a seção de Docker acima).

### Como usar a demonstração (Streamlit)

1. **Solicitar Tablets**: digite `DE000001`, quantidade e finalidade → "Validar e destravar".
2. Na área de simulação, escolha **quais tablets saíram de fato** e clique em "Fechar porta e ler inventário". Só então os tablets viram "emprestados".
3. **Devolução**: marque os tablets devolvidos. Se faltar algum, ele fica **pendente** e aparece como **divergência** no Dashboard.
4. **Histórico**: veja todas as solicitações (paginado).

## Comandos do dia a dia

```powershell
docker compose up -d                     # subir o banco
docker compose stop                      # parar (os dados ficam guardados no volume)
docker compose ps                        # ver a saúde do banco
docker exec armario_tablets_db mysqladmin ping -u armario -p"$env:MYSQL_PASSWORD" --silent   # teste de saúde
docker compose down                      # remove o container (o volume e os dados continuam)
# docker compose down -v                 # CUIDADO: apaga também os dados
```

## Backup e restauração

Backup (cria `backups\armario_AAAAMMDD_HHMMSS.sql`; a pasta é ignorada pelo Git):

```powershell
python scripts/backup_database.py
```

Restauração (troque o nome do arquivo):

```powershell
docker cp backups\armario_20261015_120000.sql armario_tablets_db:/tmp/restore.sql
docker exec -i armario_tablets_db mysql -u armario -p"$env:MYSQL_PASSWORD" armario_tablets < /tmp/restore.sql
```

> Se mudou `MYSQL_USER`/`MYSQL_DATABASE` no `.env`, use os mesmos valores nos comandos acima.

## Testes e qualidade

```powershell
pytest tests/unit -q          # rápido, não precisa de Docker
ruff check .
ruff format --check .
```

Testes de integração (MySQL real, em banco **separado**; apagam o schema do banco de teste):

```powershell
docker exec -i armario_tablets_db mysql -uroot -p"$env:MYSQL_ROOT_PASSWORD" -e "CREATE DATABASE armario_tablets_test;"
$env:TEST_DATABASE_URL = "mysql+pymysql://armario:$($env:MYSQL_PASSWORD)@127.0.0.1:3306/armario_tablets_test"
pytest tests/integration -q
```

## Regras importantes do sistema

- A **quantidade pedida nunca é a quantidade retirada**: só contam os tablets cuja etiqueta RFID individual foi confirmada pela leitura do inventário.
- Retirada e devolução usam **transações**; dois pedidos ao mesmo tempo não conseguem pegar o mesmo tablet.
- Eventos repetidos (mesmo `event_id`) **não** geram uma segunda retirada.
- Comando enviado à fechadura **não** é confirmação: o sistema espera o sensor, com timeout, e registra erro.
- O **UID do crachá não é uma credencial segura** (pode ser clonado). Use apenas em rede local protegida e veja [docs/arquitetura.md](docs/arquitetura.md).

## Estrutura

```
app/                interface de apoio em Streamlit (opcional)
frontend_flutter/   cliente web Flutter (interface principal)
src/armario_tablets/
  api/              endpoints FastAPI
  models/           tabelas (SQLAlchemy)
  schemas/          contratos de entrada/saída (Pydantic)
  repositories/     consultas e gravações
  services/         regras de negócio
  views/            telas do Streamlit (chamam services)
  integrations/     leitores/fechadura (interfaces + simulados)
  utils/            funções auxiliares
migrations/         migrações Alembic
scripts/            início local, seed de demonstração e backup
tests/              unit/ e integration/
docs/               escopo, arquitetura, banco, API, testes e guias
docs/apps-script/   script da planilha Google (Codigo.gs)
hardware/           firmware do ESP32 (RC522 + trava solenoide) e script do carrinho RFID
```

## Documentação

[Escopo](docs/escopo_projeto.md) · [Arquitetura](docs/arquitetura.md) · [Banco de dados](docs/banco_de_dados.md) · [API](docs/api.md) · [Testes](docs/testes.md)

Guias: [Docker e Railway](docs/docker.md) · [Agendamento](docs/agendamento.md) · [Planilha dos tablets](docs/planilha-tablets.md) · [Professores: e-mail e exclusão](docs/professores-email-exclusao.md) · [Login por senha](docs/professor-password-login.md) · [Leituras RFID](docs/leituras-rfid.md) · [Autorização operacional](docs/operational-authorization.md) · [Homologação em sala](docs/hardware-sala.md)
