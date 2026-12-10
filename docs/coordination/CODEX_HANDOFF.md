# Handoff Codex → ChatGPT

## Prévia local do cadastro de professores

A branch `feat/melhorias-cadastro-professores` está no worktree
`secury-tablet-professores`, com base `ed4fb3a`, para revisão na `main`.
Nesta prévia, a interface usa a porta 8503, a API usa 8011 e o MySQL isolado usa
3308. O administrador é `admin`, com a senha indicada por `ADMIN_PASSWORD` no
`.env` do worktree. A migração `0006` dá suporte à revogação de sessões RFID.

A avaliação tem três cenários: encontrar um professor sem o crachá, confirmar
uma troca de crachá ou desativação na ficha, e revisar um lote CSV antes da
gravação. Usar cadastros fictícios na stack de prévia.

Atualização mais recente: seção W, 2026-11-26 — sincronização de professores pelo link público da planilha (sem OAuth) em revisão na branch feat/sheets-public-csv.

## A. Identificação

Data: 2026-11-05 (America/Sao_Paulo). Estado: em revisão.
Branch atual: feat/SEC-007-integration-review, criada sobre
feat/terminal-rfid-authorization (árvore compatível com feat/docker-full-stack).
Commits: 0138744 (CI-001), f3ffee8 (SEC-002/003), 581b8dc (navegação de enrollment).
Issues não criadas; IDs locais preservados. PRs:
[#6](https://github.com/More-control-fewer-losses-MCFL/secury-tablet/pull/6) para main,
[#7](https://github.com/More-control-fewer-losses-MCFL/secury-tablet/pull/7) sobre #6.
Docker: [PR #8](https://github.com/More-control-fewer-losses-MCFL/secury-tablet/pull/8)
sobre #7, commit inicial 2746808. Codex não executou merges.
Objetivo: corrigir concorrência, proteger operações preservando RFID-only e entregar
execução local em Docker; hardware será montado em sala. Senha de teste mantida.

## B. Desenvolvimento realizado

- CI-001: CheckoutRepository adquire armário antes da sessão em caminhos mutantes;
  professor carregado separadamente. Removida inversão causadora do deadlock 1213.
- SEC-002/003: novo operational_auth.py, rotas terminal/RFID e modelo/migração 0003
  terminal_authorizations. Cookie Strict/HttpOnly de 8h revogável no MySQL, Bearer
  professor de 10min vinculado ao terminal; cadastro ativo revalidado em cada acesso.
- Rotas de histórico, retirada, devolução, cadastro e tablets protegidas; professor
  opera em seu nome e concilia próprias sessões; present_tags manual exige admin.
- Flutter usa cookies no navegador, Bearer em memória, expiração e opção de admin
  para autorizar terminal e retornar ao RFID sem abrir painel administrativo.
- Dockerfiles API/Flutter/Nginx, .dockerignore e Compose com migrações/healthchecks;
  script start_local.ps1 preserva .env, gera configuração se ausente e seed é opt-in.
- Nginx encaminha /api na mesma origem, limita login e omite logs com UIDs.
  API não publica porta no host e usa UID 10001. Segredos fora das imagens.
- README, docs/docker.md, docs/hardware-sala.md, PROJECT_STATUS e ADR 0001 atualizados.
  Contratos físicos documentados, sem implementar protocolo de equipamento desconhecido.

## C. Validação

Python do .venv: pytest tests/unit -q (78 aprovados), pytest tests/integration -q
com URL segura explícita (25 aprovados, incluindo 20 cenários concorrentes).
Ruff check e format --check aprovados nos Python alterados.
Flutter analyze sem problemas, flutter test: 6 aprovados; build Web Linux no Docker.
Compose config --quiet e up -d --build --wait aprovados; migração 0003 exit 0.
MySQL, API e Web saudáveis; nginx -t aprovado; UID da API verificado como 10001.
Smoke real via Nginx: interface, health, Swagger/OpenAPI, admin, terminal, RFID,
recusa de operações cruzadas/manual e revogação aprovados. Sem criar retirada demo.
API reiniciada e recuperada com banco disponível. Backup local restaurado em
secury_restore_1793198766_test: 4 professores/10 tablets; banco demo intacto.
CI #6 run 40706716082 e primeira revisão #7 run 40708316632 passaram; conferir
revisões posteriores e job Docker. Testes físicos e HTTPS não executados.
Aviso Starlette/httpx permanece. Não alegar homologação de produção.

## D. Segurança e qualidade

PO respondeu **apenas o RFID** à escolha de autenticação. Decisão explícita no
ADR 0001: terminal supervisionado, não autenticação forte do portador. UID copiado
ainda funciona no terminal autorizado. Cadastro/ownership são verificados no servidor.
Terminal e professor não substituem token admin; hardware usa chave separada.
Sem migração destrutiva nem reset de dados. Nova tabela só controla revogação.
.env e senha de teste preservados; nenhuma credencial real publicada.
Nenhum leitor/fechadura física acionado. Proteção ampliada contra replay depende
protocolo futuro. Stack limitada ao loopback; HTTPS e cookie Secure fora dele.
Serviços legados sem as novas proteções foram encerrados em 8000/8501/8502 após
validar Docker em 8080. Clone aninhado preservado, nunca adicionado ao Git.
Regressão de contrato intencional: clientes operacionais precisam Bearer; leitor
HTTP precisa X-Hardware-Key; professores usam RFID após autorização do terminal.

## E. Estado da tarefa

Em revisão. Implementação local validada no escopo simulado. Sem merge pelo Codex,
sem publicação em produção e sem sincronização do Notion. Funcionalidades de
cadastro/edição/agenda além da API existente não foram incluídas implicitamente.

## F. Próximo trabalho recomendado

1. Revisar a cadeia #6 → #7 → Docker, conferir CI e ajustar bases após merges humanos.
2. Levantar equipamentos/protocolo em sala e implementar adaptadores com os critérios
   de hardware-sala.md; testar sensor, falhas, energia, inventário e duplicação.
3. Fechar requisitos da primeira versão (cadastros/agenda/relatórios) e, se houver
   acesso pela rede, planejar HTTPS e revisar ameaças do modo RFID-only.

## G. Mensagem pronta para o ChatGPT

Secury Tablet agora tem correção de locks MySQL, autorização por terminal e dono,
e stack Docker local com Flutter/Nginx, API, migrações e MySQL persistente. Mantido
RFID sem senha por escolha do PO; não afirmar autenticação forte de crachá. Senha
local de teste preservada. Validação: 78 unitários, 25 integrações MySQL, 6 Flutter,
análise e build Web; smoke Docker com login/escopo/revogação e backup restaurado.
Revisar PRs #6/#7 e entrega Docker, PROJECT_STATUS, ADR 0001 e guia físico. Hardware
continua simulado e será construído em sala. Notion ainda não foi atualizado.

## H. Ciclo SEC-007 — 2026-11-05

Branch `feat/SEC-007-integration-review`, PR em rascunho
[#9](https://github.com/More-control-fewer-losses-MCFL/secury-tablet/pull/9),
base `feat/terminal-rfid-authorization` (8fb19a9); main observada em 14002e6.
Totem, central de alertas e dashboard implementados, conciliando SEC-004 e
preservando alterações locais. Rotas, serviços, repositórios e schemas separados.
Professor bloqueado no monitoramento e no inventário completo. Sem schema novo.

Pacote encontrado em Downloads, extraído fora do projeto. --check retornou 2
por contexto main.py já integrado/formatado; reconciliação manual, sem --apply.

Validação concluída: 88 unitários Python, Ruff src/tests, formatação dos 9 Python
alterados, diff --check; Flutter 3.47.8 em Docker com analyze, 10 testes e build Web.
Oito cenários adicionais de monitoramento executados em MySQL 8.4 novo e isolado:
migrações até 0003 aprovadas, autenticação/contagem/ordenação/redação/limites
aprovados. Usados dados fictícios e rollback por cenário, sem DROP/TRUNCATE.
Contêiner sec007-review-5f708f3d parado e preservado, sem tocar bancos existentes.
A suíte completa de integração local não foi executada; CI cobre sua configuração.
Aviso preexistente Starlette/httpx permanece.

Push concluído pela autenticação Git local. Conector GitHub continua com 403
para escrita; PR aberto via API com a credencial Git em memória, sem exposição.
CI Quality iniciado no PR; resultado final a conferir. Jornada visual manual e
homologação física pendentes. Hardware continua simulado; sem deploy ou merge.
Estado: em revisão. Notion não alterado.
Commits: a4373f4 (implementação), c029d8c (evidências iniciais), 9310114
(rascunho e bloqueio inicial, agora resolvido para push/API Git local).
Descrição: [SEC-007_PR_DRAFT.md](../SEC-007_PR_DRAFT.md).

Próximos três itens:
1. Conferir CI do PR #9 e revisar a base após integrar as dependências.
2. Executar aceite visual manual professor/admin sem alterar dados reais.
3. Homologar hardware e configurar HTTPS antes de acesso pela rede.

## I. Revisão SEC-004 — 2026-11-12

Branch `feat/SEC-004-separate-role-access`, base main 1d87ba0. Mudanças anteriores
SEC-007 já integradas por outra ação pelo PR #10; não executar merge automático.
Acesso professor `/#/login`; admin `/#/admin/login`. Formulários separados por
rota, redirecionamento de professor autenticado ao tentar login administrativo,
menu professor sem agenda não implementada. Retirada/devolução/histórico próprio
mantidos. Disponibilidade da API omite detalhes de patrimônio para professor,
sem sequer carregar esses registros; admin mantém detalhes. Mesma resposta JSON
com tablets vazio para professor. Autorização no backend permanece obrigatória.

90 testes Python, Ruff e format dos 3 Python alterados aprovados. Flutter analyze,
11 testes e build Web aprovados em Docker. Aviso Starlette/httpx preexistente.
Sem migração ou escrita em dados reais, segredos preservados. Hardware simulado.
MySQL local e aceite visual manual não executados nesta revisão; CI remoto pendente; PR [#11](https://github.com/More-control-fewer-losses-MCFL/secury-tablet/pull/11)
publicado em rascunho, commit funcional 505490a. Stack local atualizada em 8081,
API/web saudáveis, smoke HTTP e acesso administrativo aprovados; MySQL existente em 3307; preservar ScadaBR em 8080. Notion não alterado.

Próximos três itens: conferir CI/PR; validar visualmente os dois perfis; homologar
terminal e HTTPS antes de uso fora da máquina. Estado em revisão.

Entradas locais: professor http://localhost:8081/#/login; administrador http://localhost:8081/#/admin/login.

## J. Cadastro Google Sheets — 2026-11-12

Branch feat/google-sheets-professor-sync, base 393abd4 (PR #11 pendente em main).
Fonte confirmada pelo usuário: aba de cadastro, não campo Status de Leituras_RFID.
Professores!A1:D exige registration,name,badge_uid,active. Importação por Bearer
admin em POST /admin/professors/sync-google-sheets e botão Professores/Sincronizar.
Adapter somente leitura, serviço transacional e repositório, sem nova migração.
Google não entra no login: professor precisa de cadastro MySQL ativo e terminal
autorizado. Sincronizar após mudar cadastro; active FALSE bloqueia próximas ações.
Ausência de linha não exclui nem desativa; IDs/histórico preservados, conflitos
não transferem crachás e anulam o lote. Tokens Google nunca seguem para Flutter.

109 unitários Python, Ruff e format, Flutter Analyze, 12 testes e build Web
aprovados. OAuth refresh e leitura Google com credenciais do ZIP: ambos HTTP 200.
Credenciais privadas fora do Git; .env preservado. Fonte sem aba Professores;
tentativa de criar só cabeçalhos via conector recusada com 403, sem mudança.
Nenhum professor real importado. Arquivo de cabeçalho e guia em
[google-sheets-professors.md](../google-sheets-professors.md).
Runtime local atualizado em 8081: interface/API 200, importação anônima 401.
Credencial privada montada somente no backend. Sem migrações; CI, MySQL local e aceite real
pendentes. Notion não alterado. Sem merge automático ou hardware físico.

Próximos três itens: proprietário criar/preencher Professores; sincronizar como
admin e validar jornada controlada; conferir PR/CI e dependência SEC-004.

Integração Google Sheets: commit 66cf422; PR [#12](https://github.com/More-control-fewer-losses-MCFL/secury-tablet/pull/12) em rascunho sobre a branch do PR #11. Credenciais privadas não versionadas; aba e CI pendentes, sem merge.

## K. Interface Flutter — 2026-11-12

Branch feat/frontend-clarity-accessibility sobre 827b326, dependente do PR #12.
Tema com tipografia/espaçamento/contraste consistentes; componentes se adaptam a
texto ampliado. Login móvel começa pelo formulário e mantém orientação de RFID;
menu por finalidade/perfil, atalhos móveis e drawer funcional. Conta professor
não oferece Configurações; notificação admin abre alertas. Dashboard tem métricas
reais e histórico recente; formulários/cartões de retirada, devolução, totem e
consulta fluem em tela estreita. A lista de patrimônio omitida do professor não
é confundida com estoque vazio. Handlers/API/permissões/diálogos preservados.

17 testes Flutter aprovados; Analyze sem problemas, build Web concluído com SDK
3.47.8 em Docker. Novos cenários em 360/1440px e texto1,5x; contraste >=4.5 para
rótulos/status; cancelamentos não enviam POST de negócio. Três prévias renderizadas
inspecionadas (dados fictícios; imagens temporárias fora do Git). Ilustração
LockerIllustration e ícones Material reutilizados; nenhuma dependência adicionada.
Sem alteração de Python/schema, escrita em dados reais ou hardware físico.
CI e avaliação com leitor de tela/teclado reais pendentes; estado em revisão.
Runtime local atualizado em 8081, sem reiniciar API/MySQL. Página, health e bootstrap HTTP 200. Guia frontend-ux.md.
Notion não alterado. PR a publicar, sem merge automático.

Próximos três itens: conferir PR/CI e dependências; aceite assistivo manual;
proprietário preencher a aba de cadastro e validar jornada real controlada.

Revisão visual: commit a07204f; PR [#13](https://github.com/More-control-fewer-losses-MCFL/secury-tablet/pull/13) em rascunho sobre feat/google-sheets-professor-sync (dependência PR #12). Runtime local atualizado; CI remoto e aceite assistivo manual pendentes. Sem merge.

## L. Merge autorizado — 2026-11-12

Pedido explícito do usuário: fazer merge para main. Workspace limpo, sem mexer
no .env, dados ou serviços. PRs #11 -> #12 -> #13 dependentes e sem conflitos.
Antes de integrar, os CIs falharam apenas no analyze: stable instalou Flutter
3.50.0, diferente do SDK 3.47.8 validado no Docker/local. Python e MySQL passaram.
Ajuste mínimo: flutter-version 3.47.8 no workflow; sem silenciar deprecateds ou
migrar a arquitetura durante o merge. Fixes nas branches de acesso e Sheets
foram publicados; aguardando checks completos. Conferir heads antes de merge.

Preparação registrada antes da integração final. Confirmar PRs/commits no GitHub
e separar sucesso dos PRs de execução pós-merge. Não habilitar auto-merge nem
bypassar proteção da branch. Permissão para merge se limita ao pedido atual.

Próximos três itens: integrar a cadeia com CI aprovado; conferir main e sincronizar
clone local sem reset; proprietário criar cadastro Sheets e executar aceite real.
Notion não alterado. Hardware simulado, nenhum cadastro real importado.

## M. Tela de acesso institucional — 2026-11-13

Estado: em revisão. Branch `feat/professional-access-screen`, base `main`
`8716f5c557dcf6902c73d45cc3b79d18efcd22e7`, confirmada no remoto nesta sessão.
Clone selecionado: raiz do workspace; clone aninhado não encontrado nesta sessão.
SEC-004: acesso com cadastro administrativo em destaque, painel azul/branco inspirado
na referência e área “Passe o crachá” para o fluxo de professor. Sem acesso Google.
Backend, sessão assinada, autorização do terminal e perfis preservados.
Detalhes/BDD: [frontend-ux.md](../frontend-ux.md).
Validação local: Flutter 3.47.8/Dart 3.13.7 em Docker, analyze sem problemas,
17 testes Flutter aprovados e build Web release concluído. 109 testes unitários
Python aprovados com `.venv/Scripts/python.exe`; aviso Starlette/httpx preexistente.
`git diff --check` aprovado. Sem Python alterado: Ruff não se aplica ao diff.
Integração MySQL não executada nesta alteração de interface.
Capturas desktop/crachá em 1440px e celular real em 390px conferidas no Chrome
headless com perfil isolado; testes cobrem 360px/texto 1,5x e fluxos em 1440px.
Prévia local separada em http://localhost:8082; página/healthz e API health HTTP 200.
Build e capturas temporários fora do Git. Não houve login com credenciais reais.
Aceite assistivo manual e CI remoto pendentes: estado em revisão.
Implementação: [7172693](https://github.com/More-control-fewer-losses-MCFL/secury-tablet/commit/71726938c2fd4685e9f5e728941ac041cd291ee8);
PR [#14](https://github.com/More-control-fewer-losses-MCFL/secury-tablet/pull/14) em rascunho para `main`, sem dependências pendentes. CI a conferir. Sem deploy em produção ou merge.
Sem alteração de banco, `.env`, credenciais reais ou hardware. Notion não alterado.

Próximos três itens:
1. Conferir CI e revisar PR para main, sem merge automático.
2. Realizar aceite assistivo manual de teclado/leitor de tela.
3. Validar jornada de cadastro/crachá em terminal autorizado; hardware segue simulado.

## N. Padronização da marca SENAI — 2026-11-13

Estado: em revisão. Continuação de SEC-004 na branch `feat/professional-access-screen`,
PR [#14](https://github.com/More-control-fewer-losses-MCFL/secury-tablet/pull/14) em rascunho para `main` (base remota 8716f5c confirmada).
Substituição de todas as marcas visuais SENAI do Flutter pelo logotipo branco
da referência: painel de acesso desktop, login móvel e menu lateral/drawer dos
perfis professor e administrador. `BrandMark` usa um único WebP local original do
AVA SENAI/SC, com proporção preservada, descrição semântica e fundo azul em área clara.
Removido o escudo com texto genérico da marca. Nenhum login/permissão foi alterado.
Fonte e SHA-256 registrados em `frontend_flutter/assets/branding/README.md`.

Validação desta troca: analyze sem problemas, 17 testes Flutter existentes aprovados,
build Web release e `git diff --check` aprovados. Capturas Chrome desktop 1440px e
celular 390px conferidas; testes abrangem 360px/texto 1,5x e menus por perfil.
Prévia http://localhost:8082 atualizada; imagem empacotada responde HTTP 200.
Sem novo teste para imagem estática, nova dependência ou chamada de rede para a marca.
Python/MySQL não reexecutados nesta troca estática; sem backend/schema alterado.
CI remoto/aceite assistivo manual pendentes. Sem merge, produção ou hardware físico.
Notion não alterado; `.env` e dados reais preservados.

Próximos três itens:
1. Conferir CI do head atualizado no PR #14.
2. Revisar marca e navegação assistiva em desktop/celular.
3. Validar jornada de crachá com cadastro/terminal autorizado no ambiente de testes.

Commit da marca: [3d28117](https://github.com/More-control-fewer-losses-MCFL/secury-tablet/commit/3d2811745842232e48321b2c2713e73253db4725), incluído no PR [#14](https://github.com/More-control-fewer-losses-MCFL/secury-tablet/pull/14).

## O. Portais personalizados por perfil — 2026-11-13

Estado: em revisão. SEC-004/SEC-007, branch `feat/professional-access-screen`,
continuação do PR [#14](https://github.com/More-control-fewer-losses-MCFL/secury-tablet/pull/14) para `main` (8716f5c confirmado no remoto).
Interface autenticada personalizada por perfil: professor em verde e administrador
em azul SENAI (#075DA8). Referência verde #3A9988; cabeçalho #2C8375 e ações #17695D
preservam contraste com branco. Estados de aviso/erro mantêm significado próprio.
Desktop usa menu superior com ícones; celular/texto ampliado mantém drawer e atalhos
inferiores do professor. Boas-vindas mostram nome/perfil/matrícula reais, resumo da
API e atalhos permitidos. Cartões claros organizam disponibilidade, movimentos,
patrimônio e ocorrências existentes; não cria notícias, agenda ou dados fictícios no app.
Logotipo SENAI padrão preservado. Autenticação, API, regras e permissões não alteradas.

Validação: Flutter 3.47.8, analyze sem problemas, 20 testes aprovados e build Web
release concluído. Cobertura: portais desktop 1440px dos dois perfis, navegação por
rota/permissão, mobile 360px/texto 1,5x, fluxos administrativos e contraste >=4,5:1.
Quatro prévias adicionais de professor/admin em desktop/celular com dados fictícios
foram renderizadas e conferidas; arquivos temporários fora do Git.
A validação revelou uma falha de layout ao recriar ThemeData por navegação;
temas agora são reutilizados por perfil. Os cenários móveis passaram após a correção,
sem suprimir assertions nem aplicar retries para encobrir a falha.
Prévia local http://localhost:8082 atualizada; página e API health HTTP 200.
`git diff --check` aprovado. Python/MySQL não reexecutados: mudança somente Flutter.
CI remoto do novo head e aceite assistivo manual pendentes. Sem merge ou produção.
Hardware simulado, `.env`/dados reais preservados; Notion não alterado.

Próximos três itens:
1. Conferir CI do PR #14 no head publicado e revisar para main.
2. Realizar aceite manual de teclado/leitor de tela e confirmar as cores por perfil.
3. Validar jornada real controlada de cadastro/terminal, mantendo hardware simulado.

Commit dos portais: [5328625](https://github.com/More-control-fewer-losses-MCFL/secury-tablet/commit/5328625785cdc134468f532cb563f4f7c7f82ab8), PR [#14](https://github.com/More-control-fewer-losses-MCFL/secury-tablet/pull/14) para main.

## P. Professor por usuário e senha — 2026-11-13

Estado: em revisão. Branch `feat/professor-password-login`, base e08b5b1,
dependente do PR #14 (`feat/professional-access-screen`), main remota 8716f5c.
Pedido explícito do usuário autoriza senha individual; ADR 0002 complementa RFID.
Login verde de professor, credencial gerenciada pelo admin, sessão assinada revogável
por redefinição e sem requisito de cookie do terminal no modo senha. RFID preservado.
MySQL/Alembic 0004 adiciona tabela opcional de credenciais scrypt; nenhum segredo no
Flutter ou no Git. Retirada deriva o cadastro da sessão; perfis/ownership mantidos.

130 unitários Python e 28 integrações MySQL aprovados; Ruff check/format e diff aprovados.
MySQL novo/isolado, bancos secury_professor_auth_test e secury_professor_demo_test,
credenciais exclusivas. Migração, FK, unicidade, reset e persistência validados.
Flutter 3.47.8: análise sem problemas, 24 testes e build Web aprovados; tela real em
1440px/390px conferida. Casos cobrem sessão, erros, escopo, ausência de UID e admin.
Smoke real via prévia: login/sessão 200, senha inválida 401, admin/inventário negados.
Conta `professor.demo`, Professora Ana (demo)/DEMO-001 criada só no runtime isolado.
Senha gerada em arquivo privado no perfil do usuário, fora do workspace/Git/logs.
Prévia 8082 usa API isolada; banco/API anteriores preservados, `.env` não alterado.
Sem retirada real ou hardware físico; sem produção, merge ou atualização do Notion.
Aviso Starlette/httpx preexistente. CI e aceite assistivo pendentes; PR referenciado abaixo.
Guia/BDD: docs/professor-password-login.md. Decisão: docs/adr/0002-professor-password-login.md.

Próximos três itens:
1. Revisar PR dependente de #14 e conferir CI do head publicado.
2. Confirmar aceite do login/cadastro de credencial em ambos os perfis e teclado.
3. Planejar integração das migrações/HTTPS conforme ambiente, sem homologação física implícita.

Implementação: [c9e3c01](https://github.com/More-control-fewer-losses-MCFL/secury-tablet/commit/c9e3c0136cb19a032df153b3b60839846b5e9ada); PR [#15](https://github.com/More-control-fewer-losses-MCFL/secury-tablet/pull/15) em rascunho para feat/professional-access-screen. Sem merge; CI a conferir.

## Q. Integração autorizada em main — 2026-11-13

Pedido explícito do usuário: “de merge na main”. Integração funcional concluída.

- PR [#14](https://github.com/More-control-fewer-losses-MCFL/secury-tablet/pull/14) integrado em `main` por
  [c7a8d3d](https://github.com/More-control-fewer-losses-MCFL/secury-tablet/commit/c7a8d3ded48576b3e029e06df750e413ee0c3297):
  acesso institucional, logotipo SENAI e portais professor/admin.
- PR [#15](https://github.com/More-control-fewer-losses-MCFL/secury-tablet/pull/15) teve base alterada da branch do #14 para `main`
  e foi integrado por [0138c06](https://github.com/More-control-fewer-losses-MCFL/secury-tablet/commit/0138c069661c33b341f29a30215b1922556f1852):
  credencial individual de professor e migração Alembic 0004.
- Heads conferidos antes dos merges: e08b5b1 e 42307ea. Jobs unit, mysql, flutter
  e docker aprovados em ambos: [CI #14](https://github.com/More-control-fewer-losses-MCFL/secury-tablet/actions/runs/43495926122),
  [CI #15](https://github.com/More-control-fewer-losses-MCFL/secury-tablet/actions/runs/43517103551).
- Merges explícitos com SHA esperado; sem habilitar auto-merge ou ignorar proteções.
  Árvore final de `main` conferida igual à do head validado 42307ea.

Main funcional desta integração: `0138c069661c33b341f29a30215b1922556f1852`.
Registro documental separado, sem alteração funcional. CI pós-merge acompanhado em
[Actions da main](https://github.com/More-control-fewer-losses-MCFL/secury-tablet/actions?query=branch%3Amain); o resultado final deve ser
conferido no head vigente, distinguindo-o do CI dos PRs e de execuções intermediárias.
Validação local anterior: 130 unitários, 28 integrações em MySQL isolado, 24 Flutter,
análise/build Web e Ruff aprovados; não reexecutados neste merge sem mudança de código.

Clone local sincronizado por fast-forward; `.env`, segredos, dados e serviços
preservados. Nenhum deploy, custo, importação ou comando de hardware executado.
Conta professor.demo continua somente na demonstração local isolada; não está
embutida no repositório nem será criada automaticamente ao hospedar. Notion não alterado.
Aceite assistivo, homologação física e preparo do Render continuam pendentes.

Próximos três itens:
1. Preparar a configuração do Render para frontend, API e MySQL persistente.
2. Aplicar Alembic 0004 e criar credenciais no banco hospedado quando o deploy for autorizado.
3. Concluir aceite de teclado/leitor de tela e validação física no escopo apropriado.

## R. SEC-004 — foco e clareza dos formulários — 2026-11-19

Estado: em revisão. Branch `fix/SEC-004-form-focus-feedback`, base main c5b28bc
confirmada no remoto. Somente frontend Flutter; critérios e referência em
[frontend-ux.md](frontend-ux.md#formulários-foco-e-mensagens-de-erro--2026-11-19).
Perda de foco por rolagem reproduzida em teste antes da correção.
Ajustes de foco persistente, confirmação por teclado, obrigatórios, avisos
classificados e apresentação responsiva do acesso. Nenhum segredo incorporado.

Validação local: Flutter 3.47.8/Dart 3.13.7 em Docker, analyze sem apontamentos,
44 testes aprovados e build Web release concluído. Inclui regressão de foco com
teclado/rolagem/health assíncrono, obrigatórios sem POST, mostrar senha e seleção,
Enter repetido e 17 cenários de API (HTTP/HTML/422/rede/timeout/resposta inválida/RFID).
Chrome real com perfil isolado: digitação sem POST, Enter para Senha, uma única
confirmação, erro 401 com instruções e layout em 1440px/390px conferidos.
Usados apenas dados fictícios. Prévia http://localhost:8082 atualizada;
página, healthz e saúde API/banco HTTP 200. `git diff --check` aprovado.
Python/MySQL não reexecutados localmente: backend e schema sem alteração.
PR [#17](https://github.com/More-control-fewer-losses-MCFL/secury-tablet/pull/17) em rascunho para main;
implementação [0ebb7dd](https://github.com/More-control-fewer-losses-MCFL/secury-tablet/commit/0ebb7dd7c9fd8075ebbd9e277d57bd982d8b63be).
CI remoto do head final e aceite com leitor de tela real pendentes. Sem merge.
Backend, MySQL/schema, regras e hardware simulado preservados. Notion não alterado.

Próximos três itens:
1. Revisar PR #17 para main e conferir CI do head exato.
2. Confirmar o aceite do usuário no login do professor; sem merge automático.
3. Concluir validação com leitor de tela real; hardware permanece simulado.

## S. Integração Nginx/Railway — 2026-11-19

Estado: **pronto para validação no Railway**; publicação Git autorizada pelo
usuário em 2026-11-19. Branch `fix/railway-nginx-runtime`, criada a partir de
`da279fd` na branch `fix/SEC-004-form-focus-feedback` (PR #17).
Main remota observada `c5b28bc`. PR desta tarefa deve ter a branch do #17 como
base enquanto essa dependência estiver aberta. Sem autorização de merge/deploy.
A proteção do TXT privado no `.dockerignore` foi registrada separadamente em
`2425a25`; nenhum arquivo de credenciais foi incluído.

Branch publicada no GitHub; PR [#18](https://github.com/More-control-fewer-losses-MCFL/secury-tablet/pull/18) em rascunho,
base `fix/SEC-004-form-focus-feedback`, dependente do PR #17.
Commits: [2425a25](https://github.com/More-control-fewer-losses-MCFL/secury-tablet/commit/2425a25)
(proteção do contexto Docker) e
[603c754](https://github.com/More-control-fewer-losses-MCFL/secury-tablet/commit/603c75495092c7e9aea5295720d6fb6db0b7dbf5)
(configuração runtime, testes e documentação).
CI do head documental final a conferir; sem merge ou deploy.


Template oficial Nginx em runtime, upstream por variável, DNS de resolv.conf
com re-resolução/IPv6, validação de host/porta, envsubst restrito e headers HTTPS
compartilhados. Prefixo, query, Authorization, cookies e limites preservados.
Backend, modelos, migrações, timeout Flutter de 12 s e hardware não alterados.

Evidência pública: domínio informado retornou 404 Railway `Application not found`
em ~0,4 s para /, /healthz e /api/health. Não comprovada a causa histórica do
timeout na plataforma. DNS/logs/domínio privado real continuam pendentes.
Projeto/ambiente e nomes foram informados pelo usuário, não confirmados via painel.
Referência exata: `API_UPSTREAM_HOST=${{security-tablet.RAILWAY_PRIVATE_DOMAIN}}`,
porta 8000; frontend target 80. Não adivinhar hostname privado.

Validação: build frontend real; nginx -t/-T; 20 testes proxy; 5 testes da stack
Compose descartável; 130 unitários e 28 MySQL isolados aprovados.
Flutter analyze, 44 testes e build release /api aprovados. Ruff e diff aprovados.
API existente reutilizada: 84 arquivos Python conferidos sem diferenças.
Backend de 13 s excedeu o deadline de 12 s no teste específico; limite preservado. Aviso Starlette/httpx
preexistente. Sem validação privada Railway, Notion ou dados reais.

Guia completo, comandos, variáveis, diagnóstico e rollback:
[docs/docker.md](../docker.md#integração-railway-nginx-configurado-na-inicialização--2026-11-19).

Próximos três itens:
1. Confirmar domínio/target 80 no Railway e inspecionar DNS/logs privados em leitura.
2. Revisar PR #18 e seu CI, conferindo a dependência #17 antes de integrar.
3. Autorizar e validar publicação apenas do frontend, com plano de reversão do guia.

## T. Integração autorizada em main — 2026-11-19

Pedido explícito do usuário: “de um merge na main para poder dar tudo certo”.
Integração do código confirmada; validação operacional no Railway continua pendente.

- PR [#17](https://github.com/More-control-fewer-losses-MCFL/secury-tablet/pull/17)
  integrado por [32b9994](https://github.com/More-control-fewer-losses-MCFL/secury-tablet/commit/32b999409ab820c3023f41f0948bd3155d5eb98e):
  foco persistente nos formulários, mensagens de erro e apresentação do acesso.
- PR [#18](https://github.com/More-control-fewer-losses-MCFL/secury-tablet/pull/18)
  rebaseado em termos de base do PR para main após integrar #17, sem reescrever
  commits, e integrado por
  [ab979ce](https://github.com/More-control-fewer-losses-MCFL/secury-tablet/commit/ab979ce3c18a0a54bc76bacd86bf80059c48b557):
  upstream/DNS de runtime no Nginx, headers, testes e proteção do contexto Docker.
- Heads conferidos: `da279fd8f78020960bcef1c0c5ecffe2fa9629cd` (#17)
  e `be034c343190cfaf15c0733acebb4ace978b168d` (#18).
  Jobs unit, mysql, flutter e docker aprovados em ambos:
  [CI #17](https://github.com/More-control-fewer-losses-MCFL/secury-tablet/actions/runs/44595691961)
  e [CI #18](https://github.com/More-control-fewer-losses-MCFL/secury-tablet/actions/runs/44603672769).
- Merges explícitos com SHA esperado; auto-merge não habilitado e proteções não
  ignoradas. Árvore funcional da main `ab979ce` conferida igual à do head #18
  validado. Branches de origem preservadas.
- Clone local sincronizado por fast-forward. Arquivos privados ignorados e
  serviços locais preservados; nenhum segredo incluído no Git.
- [CI pós-merge ab979ce](https://github.com/More-control-fewer-losses-MCFL/secury-tablet/actions/runs/44604987763)
  em andamento na consulta. Distinguir esse resultado dos checks dos PRs.
  Registro documental posterior não altera código funcional; conferir também
  os checks do head vigente da main.

Validações locais anteriores: 130 unitários Python, 28 integrações MySQL isoladas,
44 testes Flutter, 20 cenários proxy e 5 da stack Compose, análise/build e Ruff.
Não repetidas apenas pelo merge, pois o código resultante é o mesmo validado.

Estado: código integrado; CI pós-merge em acompanhamento; **pronto para validação
no Railway**, sem confirmação de funcionamento da plataforma. Não houve mudança
direta de configuração ou comando de deploy no Railway. A integração Git pode
acionar automações já configuradas; seu resultado não foi observado.
O último diagnóstico público foi 404 `Application not found`; domínio/target 80,
referência privada real, DNS e configuração de proxy/backend ainda exigem
validação no projeto `glistening-communication`, ambiente `production`.
Hardware segue simulado; sem alteração de schema ou de regras. Notion não alterado.

Próximos três itens:
1. Conferir CI pós-merge do head vigente e revisar o registro documental.
2. Confirmar domínio/target 80 e referência `${{security-tablet.RAILWAY_PRIVATE_DOMAIN}}`.
3. Autorizar e validar eventual deploy/configuração no Railway, usando o rollback
   e os testes do guia Docker.

## U. Redesign visual do frontend — 2026-11-26

Pedido explícito do usuário: redesign visual profissional do Flutter com
glassmorphism, sem mudar comportamento, em etapas com checkpoints aprovados
(tokens + vidro + login; shell; homes; páginas; documentação).

- Branch `feat/ui-redesign-glass` a partir de `main` 9b665fd, em worktree separada;
  pasta principal (`deploy/render-free`, alterações locais) preservada.
- Commits: 9122fa4, 57fb0ec, 93e88eb, add2bb8, c3cf004, 074d168, 53bfd8c,
  cf7a627, bea475a, e74cada, cc4ccc5 e o commit desta documentação.
- Entregas: tokens (`AppSpacing`, `AppRadius`, `AppShadows`, `AppMotion`,
  `AppGlass`), `GlassSurface` com fallback sem blur, login em vidro, barra do
  shell em vidro, homes com métricas tabulares e prioridade para pendências,
  páginas com variações de cartão, totem com `blur: false`, ícones outlined
  (filled só no item ativo). Decisões em `docs/frontend-ux.md`.
- Validação: Flutter 3.47.8 em Docker; format, analyze sem problemas, 51 testes
  (44 de base + 7 novos), build Web release e `git diff --check` aprovados.
  Python não alterado; pytest/Ruff não reexecutados. CI remoto não observado.
- Capturas antes/depois com servidor simulado e dados fictícios do seed, fora do
  Git; nenhuma API real, banco ou credencial real usados.
- Segurança: sem mudança de autorização, rotas ou chamadas de API; nenhum segredo
  no Flutter ou no Git.
- Railway: deploy de teste com MySQL/api/web informado pelo usuário e registrado
  em `docs/docker.md` sem valores secretos; não verificado nem alterado aqui.

Pendências: diálogo de credenciais não redesenhado; `LockerIllustration` com
cores próprias; páginas tablets/professores/agenda/configurações/alertas sem
captura; verificação com leitor de tela real; desempenho do blur não medido.
Estado: em revisão; PR será aberto pelo usuário; sem merge, sem deploy e Notion
não atualizado.

Próximos três itens:
1. Abrir o PR para `main` e acompanhar os jobs unit, mysql, flutter e docker.
2. Aceite assistivo (leitor de tela, teclado) e capturas das páginas pendentes.
3. Restaurar referências de variáveis no Railway e validar o deploy de teste.

Mensagem pronta para o ChatGPT: o frontend Flutter do Secury Tablet recebeu um
redesign visual na branch `feat/ui-redesign-glass` (tokens, vidro com fallback,
login, shell, homes e páginas), sem mudança de comportamento, API ou backend.
Validação local: analyze sem problemas, 51 testes e build Web aprovados no
Flutter 3.47.8. PR para `main` a abrir pelo usuário; CI e aceite assistivo
pendentes. Deploy de teste no Railway informado e documentado sem segredos.

## W. Professores pelo link público da planilha — 2026-11-26

Seção W porque a V está reservada à branch `feat/ui-glass-v2` (ainda não mesclada).
Pedido do usuário: sincronizar professores sem OAuth, pois a conta não pode criar
projeto no Google Cloud.

- Branch `feat/sheets-public-csv` a partir de `main` f86cd4d, em worktree separada;
  pasta principal e `deploy/render-free` preservadas.
- Entregas: `GOOGLE_SHEETS_PUBLIC_CSV` (padrão `false`) em `Settings`,
  `.env.example` e `docker-compose.yml`; `GoogleProfessorSheet` separa o fluxo
  OAuth (inalterado) da leitura pública por CSV gviz em `docs.google.com`, com
  timeout de 10 s, sem redirecionamentos, só 200 + `text/csv`, e reaproveita
  `parse_professors`. Erros viram 503 sem URL, ID, UIDs ou conteúdo.
- Sem mudança de autorização, Flutter, banco, migrações ou regras de negócio.
- Validação: Docker `python:3.12-slim` (sem `.venv`); 154 testes unitários
  (130 de base + 24 novos), Ruff check/format e `git diff --check` aprovados.
  Integração MySQL não executada; nenhuma chamada real ao Google; CI não observado.
- Risco aceito pelo usuário e registrado no guia: quem tiver o link vê nomes,
  matrículas e UIDs; RFID é clonável.

Estado: em revisão; branch enviada ao remoto; sem PR, merge ou deploy; Notion não
atualizado.

Próximos três itens:
1. Abrir o PR para `main` e acompanhar a CI.
2. Compartilhar a planilha por link e sincronizar os cadastros fictícios em teste.
3. Retornar ao OAuth quando houver conta com permissão no Google Cloud.

Mensagem pronta para o ChatGPT: a sincronização de professores ganhou um modo
opcional por link público da planilha (`GOOGLE_SHEETS_PUBLIC_CSV=true`), sem
OAuth, na branch `feat/sheets-public-csv`; o modo OAuth continua padrão. 154
testes unitários e Ruff aprovados localmente em Docker. Risco aceito: o link
expõe nomes, matrículas e UIDs. PR e CI pendentes.

## V. Glassmorphism visível (v2) — 2026-11-26

Pedido do usuário: o redesign com vidro não aparecia (cartão branco no login,
barra branca lisa). Somente camada visual do Flutter.

- Branch `feat/ui-glass-v2` a partir de `main` f86cd4d (PR #21 já integrado).
  Sem commit, PR ou merge nesta sessão; pasta não rastreada e arquivos locais de
  `deploy/render-free` preservados.
- Entregas: `AppGlass` com variantes claro/escuro e `AppBackdrop` (manchas);
  `GlassSurface` com realce de topo e `RepaintBoundary`; `GlassBackdrop` e
  `GlassButton` novos; login com fundo colorido, painel e benefícios em vidro
  escuro, campos translúcidos e entrada animada; barra em vidro claro com
  pílula; faixa do início com manchas, atalhos em `GlassButton` e cartão em vidro
  escuro; `InlineNotice` com cores explícitas.
- Regras mantidas: >=4,5:1 calculado no pior caso; máximo 2 `BackdropFilter`
  por tela (testado); totem `blur: false`; sem dependência nova; sem mudança de
  rotas, API, autenticação, modelos, backend ou Streamlit.
- Validação: Flutter 3.47.8 em Docker; format e analyze sem problemas; 85 testes
  aprovados; build Web release e `git diff --check` aprovados. Python não alterado. CI não observado.
- Prévias (dados fictícios, fora do Git) de login admin/professor, login 390px
  e início admin/professor.

Pendências: manchas contidas pelo contraste; blur não medido em navegador real e
hardware modesto; aceite assistivo manual. Estado: em revisão; Notion não
atualizado.

Próximos três itens:
1. Revisar as prévias, commitar e abrir o PR para `main`; acompanhar CI.
2. Medir o blur no navegador real e em tablet modesto.
3. Aceite assistivo (leitor de tela, teclado, alto contraste).

Mensagem pronta para o ChatGPT: o frontend Flutter recebeu o glassmorphism v2 na
branch `feat/ui-glass-v2` (vidro escuro com texto branco no login e na faixa do
início, barra em vidro claro, `GlassButton`, fundo com manchas), sem mudança de
comportamento, API ou backend. Validação local: analyze sem problemas e 85
testes aprovados no Flutter 3.47.8. Commit, PR e CI pendentes.


## X. Carrinho RFID — importação manual para MySQL

A versão do PR #20 consultava Sheets diretamente no painel. A nova branch,
baseada em main, importa as abas configuradas pelo gid e consulta o MySQL.
O adaptador usa o CSV de leitura da planilha. A aba antiga e a aba que tem
`event_id` podem ser importadas juntas. O /exec continua sendo a entrada
do firmware. Nenhuma alteração na implantação do Apps Script faz parte desta revisão.

Validação em 2026-12-01. 157 testes Python e 85 testes Flutter passaram.
Também passaram Ruff, Flutter Analyze e build web. O portal local consultou
20 leituras persistidas no MySQL após importar as duas abas. A reimportação
não criou novas linhas. A validação física do ESP32 segue pendente.


## Experimento local — gestão de professores

Ponto de retorno: `05ff0ad`, branch `feat/rfid-sheets-mysql`.
A branch `test/cadastro-professores-painel` usa as rotas administrativas
`POST /admin/professors`, `POST /admin/professors/lookup` e
`POST /admin/professors/{professor_id}`. A edição preserva o ID do professor
e conserva o crachá caso o campo fique em branco. O formulário substitui
o card de sincronização na tela experimental. A API de importação legada
segue disponível para clientes existentes.

Validação: 159 testes Python, 85 testes Flutter, Flutter Analyze e build web.
Cadastro, consulta, edição, inativação e bloqueio de conflito conferidos
também em MySQL isolado. Alterações salvas localmente para avaliação.

CI do PR #24: o job MySQL aplicou 0005, mas o teste de credenciais exigia
0004. A checagem agora acompanha as revisões do Alembic e a preparação
dos testes limpa a tabela de leituras RFID. Duas execuções locais no mesmo
MySQL 8.4 descartável passaram com 28 testes cada.


## Agendamento, manutenção com reservas e avisos

Escopo e regras: `docs/agendamento.md`, `docs/planilha-tablets.md` e
`docs/professores-email-exclusao.md`. Cadeia de migrações: 0006 (PR #27) → 0007
manutenção → 0008 e-mail/exclusão → 0009 reservas e avisos. A branch depende do PR #27
estar integrado; o rascunho PR #28 (manutenção v1, migração 0006 repetida) deve ser
substituído, não integrado.

Pontos para o próximo revisor: capacidade por dia em `ScheduleService`
(`_out_on`, `reconcile_capacity`); corte parcial e avisos em
`NotificationService`; e-mail em `integrations/google_mailer.py` (falha nunca desfaz a
operação); telas em `frontend_flutter/lib/features/schedule` e `notices`.
Flutter só foi conferido pelo CI; o CI do PR #28 mostrou estouro de largura na janela
de manutenção (Row com texto longo na fonte de teste), já corrigido com Wrap.

Parte 4 (planilha), PR separado sobre o #29: `services/sheet_snapshot.py` monta o retrato
(tablets, Agenda, Usuários); `TabletSheetPublisher.publish` envia nessa ordem e
`Services.sheet_changed` é chamado depois do commit em agendar/cancelar e nas rotas de
professor (criar, editar, ativar, excluir, login, importações). Os testes antigos do
publicador passaram a procurar o último envio de `tablets`, porque agora a Agenda e os
Usuários saem depois. `docs/apps-script/Codigo.gs` foi validado em Node e na planilha real
(abas, formatos, contadores do Resumo). Lá apareceu que o Apps Script transforma em fórmula
todo texto que começa com `=`, mesmo em célula de texto; o script agora põe um apóstrofo na
frente (`textoSeguro`). O código já está salvo no projeto da planilha, mas a implantação
ainda é a versão antiga (ver `docs/planilha-tablets.md`).

Três próximos itens: criar `EMAIL_TOKEN`, publicar a nova versão do Apps Script e conferir
as abas no site real (com autorização do usuário); integrar o PR #27 e reapontar a cadeia; decidir se o admin poderá
reservar em nome do professor.

## Y. Trava solenoide na bancada — 2026-12-10

Branch `feat/trava-solenoide-etapa1` (firmware e documentação; sem backend).
`carrinho_rfid.ino` agora comanda uma trava solenoide de 12 V (TIP122, GPIO13) após
resposta `autorizado:<UID>` do Apps Script (`acao=acesso`, aba Professores com
`active`); qualquer outro resultado mantém a trava fechada. Servo e `teste_servo`
removidos. `config_local.h` também ignorado pelo Git.

Validação: lógica do Apps Script testada com dados simulados (Node); o responsável
testou o firmware na bancada. Firmware não compilado em CI e sem teste físico
independente. Backend continua `HARDWARE_SIMULATED=true`; o pedido ainda destrava
na hora (Fase 2 muda isso). Nada foi implantado: a nova versão do Apps Script é
publicada pelo usuário.

Três próximos itens: publicar a nova implantação do Apps Script; Fase 2A (pedido
aguarda o crachá; endpoint do ESP32 com `X-Hardware-Key`); unificar os dois Apps
Scripts do repositório.
