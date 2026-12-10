# Estado da engenharia — Secury Tablet

## Atualização — 2026-12-10

- **Trava solenoide (bancada):** o firmware do ESP32 passou a destravar uma trava
  de 12 V (TIP122 no GPIO13) quando o Apps Script responde que o UID está em
  Professores com `active`. O servo foi retirado do repositório. Testado na bancada
  pelo responsável; não compilado em CI. O backend ainda **não** comanda a trava
  (continua simulado) e a regra "só o professor que pediu" depende da Fase 2.
- Sem sensor de porta; UID RFID é clonável; a planilha é só a lista de autorizados
  da bancada.

## Estado atual — 2026-12-09

Tudo abaixo está na `main` e em produção no Railway (api, web e MySQL), com a CI
verde. O restante deste arquivo é o histórico das entregas, do mais novo para o
mais antigo.

- **Produção:** deploy da `main` (commit 478d24f em 2026-12-04), migrações até a
  `0009`, `/api/health` com banco ok. Hardware **simulado** (`HARDWARE_SIMULATED=true`).
- **Interface Flutter:** barra superior sólida (azul administrador, verde
  professor), "Mais opções", faixa da Início em largura total, sino com painel
  lateral (professor: avisos; administrador: alertas) e página de Perfil
  (clique no avatar).
- **Já integrado:** cadastro de professores com CSV e troca de crachá, planilha
  dos tablets e da agenda, agendamento, manutenção e avisos, e-mail de aviso,
  importação das leituras RFID do carrinho.
- **Firmware do ESP32:** `hardware/carrinho-rfid/` (RC522 + trava solenoide + consulta
  ao Apps Script). Estava só na branch do PR #20; passou para a `main` em 2026-12-09.
- **Segurança:** o log não registra mais a URL das requisições HTTP (a URL do
  Apps Script é a única proteção da escrita na planilha). `config_local.h` e
  `config.local.h` do firmware são ignorados pelo Git.

### Limitações conhecidas

- O leitor RC522 lê uma etiqueta por vez: não há inventário do armário em tempo
  real. A retirada só é confirmada por evento de inventário, ou pela confirmação
  manual de demonstração (`MANUAL_CONFIRMATION_ENABLED`, só com hardware simulado).
- Hoje o pedido do professor destrava o armário (simulado) na hora, sem esperar o
  crachá no leitor do armário.
- A trava solenoide não tem sensor de porta: "destravado" significaria apenas "comando
  executado", nunca confirmação física.
- Planilha compartilhada por link expõe nomes, matrículas e logins; o Apps Script
  tem duas versões no repositório (`docs/apps-script/Codigo.gs` e
  `hardware/carrinho-rfid/apps-script/Code.gs`) a unificar.
- Flutter só é validado pela CI (sem SDK no ambiente de desenvolvimento).

### Próximos itens (Fase 2 — conexão do leitor RFID)

1. Pedido aguarda o crachá no armário; o ESP32 envia o crachá à API e recebe a
   decisão de destravar (professor certo, pedido válido, dentro do prazo).
2. Fila de espera por turno, com agendamentos futuros.
3. Um RFID por tablet e leitura contínua; divergência de quantidade notifica
   administrador e professores envolvidos.

## Cadastro de professores — prévia local

Branch `feat/melhorias-cadastro-professores`, baseada em `ed4fb3a`. Entregue
na `main` (PR #27) e em produção.

- Diretório administrativo no Flutter com busca e filtros, ficha com acesso por
  senha, crachá mascarado e número de tablets a devolver.
- CSV privado com revisão de inclusões, mudanças e erros. A aplicação revalida o
  lote e exige confirmação para trocas de crachá e desativações.
- A migração `0006` adiciona a revisão da sessão RFID do professor. A troca de
  crachá invalida as sessões RFID anteriores e preserva o ID do cadastro.
- **Buscar último UID** consulta as abas RFID configuradas no Google Sheets e
  preenche o campo do crachá no cadastro ou na troca. O administrador confere o
  UID antes de salvar a ficha.
- A prévia usa MySQL isolado e hardware simulado. Roteiro em
  [Cadastro de professores](google-sheets-professors.md#prévia--importação-de-csv-privado).
- Validação local: 191 testes unitários Python, 85 testes Flutter, Ruff e
  `flutter analyze`. A API local respondeu com MySQL ativo, abriu uma ficha e
  produziu a prévia CSV sem gravar o cadastro. No Edge, foram verificados o
  seletor do arquivo, os erros por linha e a gravação de um lote fictício com
  confirmação explícita de troca de crachá e desativação.

## Planilha dos tablets ligada ao pedido do professor — 2026-12-02

Estado: **em revisão**. Branch `feat/tablets-planilha` a partir de `main` af7f081.
Sem PR, merge ou deploy; nada alterado no Railway.

Pedido do usuário: 25 tablets na planilha e o pedido do professor conectado a ela
(pede 5, tem 10, retira, a planilha passa a mostrar 5). Detalhes em
[planilha-tablets.md](planilha-tablets.md).

- Planilha "Planilha Oficial": abas `Resumo`, `Tablets` (TAB-001..025, etiquetas
  provisórias fictícias AA000001..AA000025) e `Leituras_RFID` (só visual).
- Apps Script: `doPost` novo (versão 5 da implantação); `doGet` do ESP32 inalterado.
- API: `POST /admin/tablets/importar`, `POST /admin/tablets/publicar`,
  `POST /checkout-requests/{id}/confirm-simulated`; `CheckoutOut` ganha
  `manual_confirmation_available`.
- Status vai para a planilha depois do commit, em segundo plano; falha da planilha
  nunca desfaz retirada/devolução.
- Sem migração de banco.

Decisões que dependem do Gabriel: (1) confirmação manual de demonstração
(`MANUAL_CONFIRMATION_ENABLED`) foge da regra "retirada confirmada por inventário";
fica desligada por padrão e só vale com hardware simulado; (2) a URL do Apps Script
é a única proteção da escrita na planilha.

Hardware: o ESP32 + RC522 atual lê uma etiqueta por vez, então ainda não existe
controle em tempo real da quantidade no armário (ver `hardware-sala.md`).

## Professores pelo link público da planilha — 2026-11-26

Estado: **em revisão**. Branch `feat/sheets-public-csv` a partir de `main` f86cd4d,
em worktree separada. Sem PR, merge ou deploy.

Motivo: sem permissão para criar projeto no Google Cloud não há token OAuth.
Novo modo opcional `GOOGLE_SHEETS_PUBLIC_CSV=true` lê a aba `Professores` pelo
export CSV do link público (gviz), sem credenciais, e reaproveita
`parse_professors` sem mudar regras. O modo OAuth segue padrão e intacto.
Sem mudança de autorização (endpoint exclusivo do admin), Flutter, banco,
migrações ou regras de negócio. `docker-compose.yml` passa a repassar a nova
variável (padrão `false`). Guia em
[google-sheets-professors.md](google-sheets-professors.md#modo-link-público-sem-oauth).

Risco aceito pelo usuário: quem tiver o link vê nomes, matrículas e UIDs; RFID é
clonável. Restringir o link e voltar ao OAuth quando houver conta com permissão.

Validação local (Docker `python:3.12-slim`, `pip install -e '.[dev]'`; `.venv`
ausente): 154 testes unitários aprovados (130 na linha de base + 24 novos),
Ruff check e format aprovados nos Python alterados, `git diff --check` aprovado.
Integração MySQL não executada (sem `TEST_DATABASE_URL` isolada; a mudança não
toca banco). Nenhuma chamada real ao Google. CI remoto não observado.

Próximos três itens:
1. Abrir o PR para `main` e acompanhar os jobs da CI.
2. Compartilhar a planilha por link, ativar o modo no ambiente de teste e
   sincronizar os 3 cadastros fictícios.
3. Voltar ao OAuth quando houver conta com permissão no Google Cloud.

## Glassmorphism visível no Flutter (v2) — 2026-11-26

Estado: **em revisão**, não commitado. Branch `feat/ui-glass-v2` a partir de
`main` f86cd4d (PR #21 `feat/ui-redesign-glass` já integrado). PR, merge e deploy
não feitos.

Problema: o vidro branco a 0,90 parecia opaco, o fundo do login não tinha cor
para o blur mostrar, e botões/barra eram chapados. Entrega somente visual:
vidro escuro (véu navy + tint branco 0,12, borda 0,26) com texto branco no login
e no cartão da faixa do início; vidro claro 0,68 na barra com pílula no item
ativo; fundo do login com manchas ciano/violeta/azul-claro (professor em
verde-água); novo `GlassButton` (primary/secondary/ghost); `GlassBackdrop`;
`GlassSurface` com variantes, realce de topo e `RepaintBoundary`. No máximo 2
`BackdropFilter` por tela; totem segue com `blur: false`. Sem dependência nova,
sem mudança de rotas, API, autenticação, modelos, backend ou Streamlit.
Parâmetros e justificativas em
[frontend-ux.md](frontend-ux.md#glassmorphism-visível-v2--2026-11-26).

Validação local (Flutter 3.47.8 em Docker): format sem pendências, analyze sem
problemas, 85 testes aprovados, build Web release e `git diff --check` aprovados. Sem Python alterado:
pytest/Ruff não se aplicam. Prévias renderizadas com dados fictícios, fora do Git.
CI remoto não observado.

Riscos: manchas contidas pelo pior caso de contraste; blur não medido em
hardware modesto nem em navegador real; atalho "Passe o crachá" perdeu a linha
auxiliar ao virar botão.

Próximos três itens:
1. Revisar as prévias, commitar em etapas e abrir o PR para `main`; acompanhar CI.
2. Conferir no navegador real (Chrome/Edge) e num tablet modesto o custo do blur.
3. Aceite assistivo (leitor de tela, teclado, alto contraste do sistema).

## Redesign visual do frontend Flutter — 2026-11-26

Estado: **em revisão**. Branch `feat/ui-redesign-glass` a partir de `main` 9b665fd,
desenvolvida em worktree separada para preservar a pasta principal (branch
`deploy/render-free` com alterações locais não commitadas, intocadas).
PR para `main` a ser aberto pelo usuário; sem merge e sem deploy.

Somente camada visual do Flutter: tokens de design, `GlassSurface`, login,
app shell, homes e páginas operacionais. Sem mudança de API, rotas, guardas,
autenticação, regras de negócio, backend, banco, migrações ou Streamlit; sem
dependência nova. Detalhes e regras de uso do vidro em
[frontend-ux.md](frontend-ux.md#redesign-visual-e-glassmorphism--2026-11-26).

Commits: 9122fa4 (tokens), 57fb0ec (GlassSurface), 93e88eb (contraste do vidro),
add2bb8 (login), c3cf004 (shell), 074d168 (vidro 0,90), 53bfd8c (homes),
cf7a627 (contraste dos atalhos), bea475a (páginas), e74cada (atalhos do
professor), cc4ccc5 e o commit desta documentação.

Validação local (Flutter 3.47.8 em Docker): format sem pendências, analyze sem
problemas, 51 testes Flutter aprovados (44 de base + 7 novos), build Web release
e `git diff --check` aprovados. Sem Python alterado: pytest/Ruff não reexecutados.
Capturas antes/depois com dados fictícios e servidor simulado local, fora do Git.
CI remoto ainda não observado (PR não aberto).

Pendências: diálogo de credenciais não redesenhado; `LockerIllustration` com cores
próprias; tablets/professores/agenda/configurações/alertas sem captura; leitor de
tela real e navegação assistiva manual; desempenho do blur em hardware modesto.

Deploy de teste no Railway (informado pelo usuário, não verificado nesta sessão):
serviços MySQL (template), `api` e `web`; referências `${{MySQL.*}}` resolveram
vazias e foram substituídas por valores fixos/cópia manual da senha. Detalhes,
riscos e cuidados em [docker.md](docker.md#deploy-de-teste-no-railway--informado-em-2026-11-26).
Nenhum valor secreto ou domínio público registrado.

Próximos três itens:
1. Abrir o PR para `main`, conferir CI (unit, mysql, flutter, docker) e revisar.
2. Validar com leitor de tela real e teclado; capturar as páginas sem evidência.
3. Restaurar as referências de variáveis no Railway e validar o deploy de teste
   com os passos do guia Docker, sem expor credenciais.

## Integração autorizada em main — 2026-11-19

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


## Integração Nginx/Railway — 2026-11-19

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
[docs/docker.md](docker.md#integração-railway-nginx-configurado-na-inicialização--2026-11-19).

Próximos três itens:
1. Confirmar domínio/target 80 no Railway e inspecionar DNS/logs privados em leitura.
2. Revisar PR #18 e seu CI, conferindo a dependência #17 antes de integrar.
3. Autorizar e validar publicação apenas do frontend, com plano de reversão do guia.


## SEC-004 — foco e clareza dos formulários — 2026-11-19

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


## Integração autorizada em main — 2026-11-13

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

## Histórico anterior ao merge dos PRs #14 e #15

## Professor por usuário e senha — 2026-11-13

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


## Portais personalizados por perfil — 2026-11-13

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


## Padronização da marca SENAI — 2026-11-13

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


## Tela de acesso institucional — 2026-11-13

Estado: em revisão. Branch `feat/professional-access-screen`, base `main`
`8716f5c557dcf6902c73d45cc3b79d18efcd22e7`, confirmada no remoto nesta sessão.
Clone selecionado: raiz do workspace; clone aninhado não encontrado nesta sessão.
SEC-004: acesso com cadastro administrativo em destaque, painel azul/branco inspirado
na referência e área “Passe o crachá” para o fluxo de professor. Sem acesso Google.
Backend, sessão assinada, autorização do terminal e perfis preservados.
Detalhes/BDD: [frontend-ux.md](frontend-ux.md).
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


## Histórico anterior à revisão de acesso

Atualizado em 2026-11-12 (America/Sao_Paulo). Estado: em revisão.
Branch atual: feat/SEC-007-integration-review, baseada em
feat/terminal-rfid-authorization (árvore compatível com feat/docker-full-stack).
Commits funcionais examinados: 0138744 (locks), f3ffee8 (autorização),
581b8dc (navegação da autorização do terminal). Main observada: 14002e6;
base desta entrega: 8fb19a9 (árvore compatível com 76e32a4).
Versão VERSION: 1.2.0; metadados Python/FastAPI ainda indicam 0.1.0 (débito conhecido).

## Preparação de integração em main — 2026-11-12

O usuário autorizou explicitamente o merge para main. Cadeia revisada: PR #11
(perfis), #12 (cadastro Sheets) e #13 (interface). Não ativar auto-merge do GitHub;
executar merges explícitos somente depois de conferir checks e SHAs remotos.

Falha remota investigada nos três PRs: canal stable resolveu Flutter 3.50.0 e
analyze recusou os imports Material depreciados. Python e MySQL aprovados.
CI agora fixa Flutter 3.47.8, alinhado ao Docker e à validação local; não houve
supressão de avisos nem retry sem investigar. Correção publicada nas dependências.
Os novos checks precisam ser conferidos antes da integração de cada PR.

Esta seção registra a preparação; a confirmação do merge e do CI pós-merge deve
ser verificada no GitHub. Continuam pendentes a aba Professores no Google e o
aceite assistivo/manual. Não houve importação de dados reais ou mudança de hardware.

## Revisão da interface Flutter — 2026-11-12

Branch `feat/frontend-clarity-accessibility`, base 827b326 (integração Sheets/PR #12).
Tema e componentes consistentes; login prioriza formulário no celular; menu por
perfil agrupado, drawer corrigido e atalhos inferiores do professor; painel com
métricas reais; totem, retirada/devolução e consulta de professor responsivos.
Corrige estado vazio indevido da retirada quando available > 0 e tablets vazio.
Preserva rotas, confirmação de operações, sincronização e autorização backend.
Ilustração nativa reutilizada, ícones explicativos, contraste e áreas de toque
reforçados. Sem nova dependência, alteração de banco ou hardware físico.

Flutter Analyze sem problemas; 17 testes aprovados, incluindo navegação em
360/1440px com texto1,5x e contraste; Build Web concluído. Três prévias com dados
fictícios inspecionadas. Validação assistiva manual/CI pendentes: em revisão.
Guia em frontend-ux.md. Interface local atualizada em 8081; página, health e bootstrap HTTP 200. PR a publicar.

## Integração de cadastro Google Sheets — 2026-11-12

Branch feat/google-sheets-professor-sync, dependente da revisão SEC-004 do PR #11.
Importação manual administrativa da aba Professores, sem usar leituras RFID como
permissão. Atualiza cadastro MySQL por matrícula, preservando ID/histórico;
validação estrita, idempotência e rollback de todo o lote em caso de conflito.
Botão de sincronização na área administrativa; credenciais apenas no servidor.

109 testes Python, Ruff, Flutter Analyze, 12 testes Flutter e build Web aprovados.
Credenciais fornecidas validaram OAuth/read com HTTP 200. Criação da aba vazia foi
recusada com 403; o proprietário precisa criar Professores e preencher os dados.
Nenhum cadastro real importado. Sem migração; MySQL local desta revisão, CI e
aceite real pendentes. Estado em revisão. Guia em google-sheets-professors.md.

## Revisão SEC-004 — 2026-11-12

Branch `feat/SEC-004-separate-role-access`, base `origin/main` em 1d87ba0
(SEC-007 já integrado por outra ação no PR #10). Logins Flutter separados por
rota: professor `/#/login`, administrador `/#/admin/login`. Professor acessa
apenas início pessoal, totem, retirada, devolução e próprio histórico; agenda
sem agendamento real não é mais exposta nesse perfil. API de disponibilidade
omite detalhes individuais do patrimônio para professor e mantém-os para admin.

90 unitários Python aprovados; Ruff/formatação dos 3 Python alterados e diff
aprovados. Flutter analyze, 11 testes e build Web aprovados em Docker. Sem novas
migrações ou alteração de dados reais; hardware simulado. Integração MySQL local,
CI remoto e aceite visual manual pendentes nesta revisão. Estado em revisão.
Documentação em role-access-mobile.md; PR [#11](https://github.com/More-control-fewer-losses-MCFL/secury-tablet/pull/11) em rascunho, sem merge automático.
Runtime local atualizado em localhost:8081, API/web saudáveis; smoke HTTP e acesso administrativo aprovados. Commit funcional 505490a.

## Atualização SEC-007 — 2026-11-05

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

## Arquitetura e escopo

Monólito modular Python 3.12/FastAPI, SQLAlchemy 2, MySQL 8.4 e Alembic;
Flutter Web 3.47.8/Dart 3.13.7; Streamlit adicional preservado no código.
Hardware continua simulado. Equipamentos e protocolo real serão definidos em sala.
Não houve homologação física nem exposição pública.

## Entregas atuais

| Item | Resultado | Revisão |
|---|---|---|
| CI-001 | Ordem de locks armário antes de sessão; sem repetir comandos físicos | PR #6, commit 0138744 |
| SEC-002/003 | Terminal autorizado pelo admin, RFID sem senha, sessão curta e ownership | PR #7, commits f3ffee8/581b8dc |
| DOCKER-001 | Flutter/Nginx + API + migrações + MySQL persistente; início por script | PR #8, commit inicial 2746808 |

PRs: [#6](https://github.com/More-control-fewer-losses-MCFL/secury-tablet/pull/6),
[#7](https://github.com/More-control-fewer-losses-MCFL/secury-tablet/pull/7),
[#8](https://github.com/More-control-fewer-losses-MCFL/secury-tablet/pull/8).
São mudanças empilhadas: main → #6 → #7 → Docker. Nenhum merge executado pelo Codex.
O PR #4 antigo foi integrado apenas na branch de hardware; #7 implementa a proteção
do inventário manual na cadeia atual de entrega, junto do controle por proprietário.

## Evidências

- 78 testes unitários Python aprovados; Ruff check/format dos Python alterados aprovado.
- 25 integrações locais MySQL aprovadas, incluindo 20 cenários concorrentes.
  Somente armario_tablets_test foi limpo; banco demo preservado.
- Flutter analyze sem problemas; 6 testes Flutter aprovados; build Web Linux no Docker concluído.
- Docker Compose config válido, migração 0003 concluída e db/api/web saudáveis.
- HTTP /, /healthz, /api/health, /api/docs e /api/openapi.json respondendo 200.
- Smoke: login admin, autorização de terminal, RFID sem senha, acesso ao próprio
  histórico, bloqueio de retirada por outro professor e inventário manual,
  revogação e recusa da sessão revogada aprovados.
- API como UID 10001, nginx -t aprovado, API recuperada após restart.
- Backup anterior à migração restaurado no schema descartável
  secury_restore_1793198766_test: 4 professores e 10 tablets conferidos.
- Inventário demo de 10 tablets preservado; nenhuma retirada criada pelo smoke test.
- CI de #6 (40706716082) e primeira revisão de #7 (40708316632) aprovado.
  Revisões posteriores e job Docker devem ter seus resultados remotos conferidos.

## Uso local

[Aplicação](http://localhost:8080), [Swagger](http://localhost:8080/api/docs).
Na raiz: `.\scripts\start_local.ps1`; `-Demo` somente se desejar dados falsos.
.env existente e senha de teste preservados por solicitação do PO.
No login admin marcar **Autorizar este terminal e voltar ao RFID**, autenticar e
então usar crachá de professor (demo DE000001). Admin usa ADMIN_PASSWORD do .env.
Serviços anteriores 8000/8501/8502 encerrados após a stack ficar disponível.
Pasta não rastreada secury-tablet/ preservada, fora de todos os commits/contextos.

## Limites e próximos itens

RFID-only foi escolha explícita do PO. UID copiado pode personificar alguém no
terminal autorizado: não há autenticação forte do portador (ADR 0001).
Autorização do terminal é revogável; cookie e Bearer roubados são risco até revogação
ou expiração. HTTPS e cookie Secure necessários fora do loopback; não configurados.
Proteção completa contra replay e credenciais por dispositivo dependem do protocolo
real. Streamlit não faz parte da stack protegida e não deve ser exposto paralelamente.
Cadastros/edição de professores, agenda futura e integrações externas continuam
limitados ao que a API já oferece; não foram declarados completos neste ciclo.
Aviso de depreciação Starlette/httpx permanece na suíte Python.

Prioridades: revisar/integrar a cadeia de PRs com CI aprovado; homologar adaptadores
e equipamentos em sala conforme hardware-sala.md; validar requisitos restantes da
primeira versão e proteção HTTPS para eventual acesso em rede.
Notion não alterado. Evidência e instruções em coordination/CODEX_HANDOFF.md.

Integração Google Sheets: commit 66cf422; PR [#12](https://github.com/More-control-fewer-losses-MCFL/secury-tablet/pull/12) em rascunho sobre a branch do PR #11. Credenciais privadas não versionadas; aba e CI pendentes, sem merge.

Revisão visual: commit a07204f; PR [#13](https://github.com/More-control-fewer-losses-MCFL/secury-tablet/pull/13) em rascunho sobre feat/google-sheets-professor-sync (dependência PR #12). Runtime local atualizado; CI remoto e aceite assistivo manual pendentes. Sem merge.

Commit da marca: [3d28117](https://github.com/More-control-fewer-losses-MCFL/secury-tablet/commit/3d2811745842232e48321b2c2713e73253db4725), incluído no PR [#14](https://github.com/More-control-fewer-losses-MCFL/secury-tablet/pull/14).

Commit dos portais: [5328625](https://github.com/More-control-fewer-losses-MCFL/secury-tablet/commit/5328625785cdc134468f532cb563f4f7c7f82ab8), PR [#14](https://github.com/More-control-fewer-losses-MCFL/secury-tablet/pull/14) para main.

Implementação: [c9e3c01](https://github.com/More-control-fewer-losses-MCFL/secury-tablet/commit/c9e3c0136cb19a032df153b3b60839846b5e9ada); PR [#15](https://github.com/More-control-fewer-losses-MCFL/secury-tablet/pull/15) em rascunho para feat/professional-access-screen. Sem merge; CI a conferir.


## RFID do carrinho — importação para MySQL

A nova importação administrativa lê o formato legado e o formato com `event_id`,
preserva os registros existentes e mostra o histórico a partir do MySQL.
Consulte [Leituras RFID](leituras-rfid.md) e o [PR do protótipo](https://github.com/More-control-fewer-losses-MCFL/secury-tablet/pull/20).

Validação local em 2026-12-01. A migração 0005 foi aplicada, o primeiro lote
importou 20 registros e a repetição retornou os 20 como já existentes.
A sincronização permanece manual nesta entrega.


## Experimento local — cadastro de professores pelo painel

A branch experimental tem formulário administrativo para criar e editar
professores, vincular ou substituir crachá e alterar a situação do cadastro.
A consulta administrativa inclui cadastros inativos para permitir reativação.
A tela grava no MySQL. O teste roda em uma instância separada com dados fictícios.

No PR #24, o teste MySQL passou a comparar a revisão aplicada com a revisão
atual do Alembic. A suíte passou duas vezes no mesmo banco isolado.


## Agendamento de tablets, manutenção e avisos (em revisão)

Branch de trabalho empilhada sobre o PR #27. Reservas por dia e por turno (turno 1:
07:30–11:30 e 13:00–14:30; turno 2: 14:45–17:00 e 18:00–21:45; o professor escolhe o
turno inteiro ou só uma parte), calendário e tela **Agendar** no Flutter. Na retirada
sem reserva, o professor leva só o que sobra depois das reservas da parte do dia em
andamento.

Manutenção exige motivo, data de saída e devolução prevista. Se já houver reservas nos
dias em que o tablet ficará fora, o sistema corta **só as unidades em excesso** (reserva
mais recente primeiro), não mexe em nada se a manutenção termina antes do dia reservado,
grava um aviso no site e envia e-mail ao professor (Apps Script/MailApp, em segundo
plano). O professor informa um e-mail de contato no cadastro (não serve para entrar no
site). O admin exclui usuários: o cadastro é anonimizado, o histórico fica como
"Usuário removido" e as reservas futuras são canceladas.

Migrações 0007 (manutenção), 0008 (e-mail e exclusão) e 0009 (reservas e avisos).
Validação local: pytest tests/unit e Ruff nos arquivos alterados. Flutter **não** foi
executado localmente (sem SDK no ambiente): analyze, test e build web dependem do CI.
Limitações: encerrar a manutenção antes do previsto não devolve as unidades cortadas;
e-mail exige redeploy do Apps Script e a variável NOTIFY_EMAIL_TOKEN. Sem merge nem deploy.

### Parte 4: planilha (Agenda, Usuários, contadores e e-mail) — em revisão

Código em PR separado, empilhado sobre o PR #29. O servidor passa a enviar, além dos
tablets (agora com motivo e datas de manutenção), a aba `Agenda` (reservas e retiradas, com
`Sem agendamento` para retirada sem reserva) e a aba `Usuários` (nome, matrícula, usuário de
login, situação). Senha, hash, UID do crachá e e-mail de contato **não** vão para a planilha.
O envio sai depois de retirada, devolução, manutenção, agendar/cancelar e mudanças de
cadastro de professor ou de login; falha da planilha nunca desfaz a operação.
`docs/apps-script/Codigo.gs` é o script completo (o `PLANILHA_ID` fica de fora do
repositório). `docs/planilha-tablets.md` tem os passos de publicação e as fórmulas do
Resumo ("Reservados agora" e "Livres agora").

Validação: pytest tests/unit (todos passando) e Ruff nos arquivos alterados. O Apps Script
foi testado em Node, com uma planilha simulada (tablets, agenda, usuários, e-mail com senha,
texto que parece fórmula) e com os envios reais gerados pelo Python, e depois na planilha
real (2026-12-03), com dados fictícios que já foram apagados: abas Agenda e Usuários criadas
na ordem certa, cores, colunas ocultas, colunas novas de Tablets, manutenção, lista vazia e
contadores do Resumo ("Reservados agora" e "Livres agora", já criados). O teste real achou um
defeito que o simulador não via: o Apps Script grava como fórmula todo texto que começa com
`=`, mesmo em célula de formato texto. Corrigido com um apóstrofo na frente (não aparece na
planilha) e o simulador passou a imitar esse comportamento. O script já está salvo no projeto
da planilha, mas a implantação publicada ainda é a versão antiga. Nenhum e-mail real foi
enviado. Pendente, com autorização do usuário: criar `EMAIL_TOKEN`, publicar nova versão da
implantação (a URL `/exec` não muda; o Google pede autorização do `MailApp`), definir
`NOTIFY_EMAIL_TOKEN` no Railway ao integrar e conferir as abas no site real. Risco: a
planilha é compartilhada por link, então nomes, matrículas e usuários de login ficam visíveis
a quem tiver o link.
