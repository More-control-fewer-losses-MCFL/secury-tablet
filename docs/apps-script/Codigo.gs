/**
 * Secury Tablet - Apps Script da "Planilha Oficial".
 *
 * doGet  : leituras RFID do ESP32 (aba Leituras_RFID). Não mudou.
 * doPost : recebe JSON do sistema Secury Tablet. Cada envio traz UMA destas chaves:
 *   {"tablets":  [{asset_code, status, rfid_tag_uid, maintenance_reason,
 *                  maintenance_starts_on, maintenance_return_on}]}  -> aba Tablets
 *   {"agenda":   [{date, when, professor, registration, class_name, purpose,
 *                  quantity, status, withdrawn_at, returned_at, note, windows}]} -> aba Agenda
 *   {"usuarios": [{name, registration, username, status, created_on}]}          -> aba Usuários
 *   {"token": "...", "email": {to, subject, body}}                              -> e-mail de aviso
 *
 * Senha, hash, crachá (UID) e e-mail de contato dos professores NUNCA chegam aqui.
 * O e-mail só sai se "token" for igual à propriedade de script EMAIL_TOKEN
 * (Configurações do projeto > Propriedades do script).
 *
 * Ao colar este arquivo no projeto, mantenha o PLANILHA_ID que já está lá: o ID da planilha
 * não fica no repositório.
 */

const PLANILHA_ID = "COLE_AQUI_O_ID_DA_PLANILHA";
const ABA_LOGS = "Leituras_RFID";
const TERMINAL_PADRAO = "Carrinho_Tablets";

function doGet(e) {
  const p = (e && e.parameter) || {};

  const uid = String(p.uid || "").trim().toUpperCase();
  const terminal = String(p.terminal || TERMINAL_PADRAO).trim();

  if (!/^(?:[0-9A-F]{8}|[0-9A-F]{14}|[0-9A-F]{20})$/.test(uid)) {
    return resposta("erro:UID invalido");
  }

  if (!/^[A-Za-z0-9_-]{1,60}$/.test(terminal)) {
    return resposta("erro:Terminal invalido");
  }

  // Aceita um ID enviado pelo ESP32 ou gera um novo.
  const idRecebido = String(p.event_id || "").trim();

  if (idRecebido &&
      !/^[A-Za-z0-9_-]{1,80}$/.test(idRecebido)) {
    return resposta("erro:event_id invalido");
  }

  const eventId = idRecebido || Utilities.getUuid();

  const lock = LockService.getScriptLock();

  try {
    lock.waitLock(10000);

    const planilha = SpreadsheetApp.openById(PLANILHA_ID);
    let aba = planilha.getSheetByName(ABA_LOGS);

    if (!aba) {
      aba = planilha.insertSheet(ABA_LOGS);
    }

    if (aba.getLastRow() === 0) {
      aba.appendRow([
        "Data/Hora",
        "UID",
        "Terminal",
        "Status",
        "event_id"
      ]);
    } else {
      aba.getRange(1, 5).setValue("event_id");
    }

    // Impede duplicação se o ESP32 reenviar
    // o mesmo evento com o mesmo ID.
    const ultimaLinha = aba.getLastRow();

    if (ultimaLinha > 1) {
      const existente = aba
        .getRange(2, 5, ultimaLinha - 1, 1)
        .createTextFinder(eventId)
        .matchEntireCell(true)
        .findNext();

      if (existente) {
        const uidAnterior = String(
          aba.getRange(existente.getRow(), 2).getValue()
        );

        if (uidAnterior !== uid) {
          return resposta("erro:event_id ja utilizado");
        }

        return resposta("ok:" + uid + ":JaRegistrado:" + eventId);
      }
    }

    const dataHora = Utilities.formatDate(
      new Date(),
      "America/Sao_Paulo",
      "dd/MM/yyyy HH:mm:ss"
    );

    aba.appendRow([
      dataHora,
      uid,
      terminal,
      "RECEBIDO",
      eventId
    ]);

    SpreadsheetApp.flush();

    return resposta("ok:" + uid + ":Registrado:" + eventId);
  } catch (erro) {
    console.error(erro);
    return resposta("erro:Falha ao registrar leitura");
  } finally {
    if (lock.hasLock()) {
      lock.releaseLock();
    }
  }
}

function resposta(mensagem) {
  return ContentService
    .createTextOutput(mensagem)
    .setMimeType(ContentService.MimeType.TEXT);
}

// ===== Enviado pelo sistema Secury Tablet =====

const ABA_TABLETS = "Tablets";
const ABA_AGENDA = "Agenda";
const ABA_USUARIOS = "Usuários";
const FUSO = "America/Sao_Paulo";
const STATUS_VALIDOS = ["Disponível", "Retirado", "Manutenção"];
const STATUS_AGENDA = ["Agendado", "Retirado", "Devolvido", "Cancelado"];
const STATUS_USUARIO = ["Ativo", "Inativo"];
const MAX_TABLETS = 200;
const MAX_AGENDA = 1000;
const MAX_USUARIOS = 500;

function doPost(e) {
  let dados;
  try {
    dados = JSON.parse((e && e.postData && e.postData.contents) || "{}");
  } catch (erro) {
    return resposta("erro:JSON invalido");
  }
  if (!dados || typeof dados !== "object" || Array.isArray(dados)) {
    return resposta("erro:JSON invalido");
  }
  if (dados.email !== undefined) {
    return enviarEmail(dados);
  }
  if (dados.agenda !== undefined) {
    return atualizarAgenda(dados.agenda);
  }
  if (dados.usuarios !== undefined) {
    return atualizarUsuarios(dados.usuarios);
  }
  return atualizarTablets(dados.tablets);
}

// ----- e-mail de aviso -----

function enviarEmail(dados) {
  const senha = PropertiesService.getScriptProperties().getProperty("EMAIL_TOKEN");
  if (!senha || typeof dados.token !== "string" || dados.token !== senha) {
    return resposta("erro:Nao autorizado");
  }
  const m = dados.email;
  const para = m && typeof m.to === "string" ? m.to.trim() : "";
  const assunto = m && typeof m.subject === "string"
    ? m.subject.replace(/[\r\n]+/g, " ").trim()
    : "";
  const corpo = m && typeof m.body === "string" ? m.body : "";

  if (para.length > 254 || !/^[^\s@,;<>]+@[^\s@,;<>]+\.[^\s@,;<>]+$/.test(para)) {
    return resposta("erro:Destinatario invalido");
  }
  if (!assunto || assunto.length > 200 || !corpo || corpo.length > 5000) {
    return resposta("erro:Mensagem invalida");
  }
  if (MailApp.getRemainingDailyQuota() < 1) {
    return resposta("erro:Cota diaria de e-mails esgotada");
  }
  try {
    MailApp.sendEmail({ to: para, subject: assunto, body: corpo, name: "Secury Tablet" });
  } catch (erro) {
    console.error("Falha ao enviar e-mail de aviso"); // sem destinatário nem texto no log
    return resposta("erro:Falha ao enviar e-mail");
  }
  return resposta("ok:email");
}

// ----- aba Tablets -----

function dataIso(valor) {
  // "2026-12-07" -> Date (meia-noite no fuso da escola); vazio -> "".
  const texto = String(valor || "");
  if (!texto) {
    return "";
  }
  return Utilities.parseDate(texto, FUSO, "yyyy-MM-dd");
}

function dataOpcionalOk(valor) {
  return valor === undefined || valor === null || valor === "" ||
    /^\d{4}-\d{2}-\d{2}$/.test(String(valor));
}

function atualizarTablets(lista) {
  if (!Array.isArray(lista) || lista.length === 0 || lista.length > MAX_TABLETS) {
    return resposta("erro:Lista de tablets invalida");
  }
  for (const t of lista) {
    const codigoOk = t && /^[A-Za-z0-9_-]{1,40}$/.test(String(t.asset_code || ""));
    const statusOk = t && STATUS_VALIDOS.indexOf(t.status) !== -1;
    const rfidOk = t && /^[0-9A-Fa-f]{0,32}$/.test(String(t.rfid_tag_uid || ""));
    const motivoOk = t && String(t.maintenance_reason || "").length <= 200;
    const datasOk = t && dataOpcionalOk(t.maintenance_starts_on) &&
      dataOpcionalOk(t.maintenance_return_on);
    if (!codigoOk || !statusOk || !rfidOk || !motivoOk || !datasOk) {
      return resposta("erro:Tablet invalido");
    }
  }

  const lock = LockService.getScriptLock();
  try {
    lock.waitLock(10000);
    const aba = SpreadsheetApp.openById(PLANILHA_ID).getSheetByName(ABA_TABLETS);
    if (!aba) {
      return resposta("erro:Aba Tablets nao encontrada");
    }
    garantirColunasTablets(aba);

    const ultima = aba.getLastRow();
    const codigos = ultima > 1
      ? aba.getRange(2, 1, ultima - 1, 1).getValues().map(function (l) { return String(l[0]).trim(); })
      : [];
    // Colunas C..G das linhas que já existem: só as linhas enviadas mudam.
    const atuais = ultima > 1 ? aba.getRange(2, 3, ultima - 1, 5).getValues() : [];
    const agora = new Date();
    const novas = [];
    let atualizados = 0;

    for (const t of lista) {
      const emManutencao = t.status === "Manutenção";
      const motivo = emManutencao ? textoSeguro(t.maintenance_reason || "") : "";
      const saida = emManutencao ? dataIso(t.maintenance_starts_on) : "";
      const volta = emManutencao ? dataIso(t.maintenance_return_on) : "";
      const idx = codigos.indexOf(t.asset_code);
      if (idx >= 0) {
        atuais[idx] = [t.status, agora, motivo, saida, volta];
        atualizados++;
      } else {
        novas.push([
          t.asset_code,
          String(t.rfid_tag_uid || "").toUpperCase(),
          t.status,
          agora,
          motivo,
          saida,
          volta
        ]);
        codigos.push(t.asset_code);
      }
    }

    if (atuais.length > 0) {
      aba.getRange(2, 3, atuais.length, 5).setValues(atuais);
    }
    if (novas.length > 0) {
      const primeira = Math.max(ultima, 1) + 1;
      garantirLinhas(aba, primeira + novas.length - 1);
      aba.getRange(primeira, 1, novas.length, 2).setNumberFormat("@");
      aba.getRange(primeira, 1, novas.length, 7).setValues(novas);
    }
    SpreadsheetApp.flush();
    return resposta("ok:atualizados=" + atualizados + ":novos=" + novas.length);
  } catch (erro) {
    console.error(erro);
    return resposta("erro:Falha ao atualizar tablets");
  } finally {
    if (lock.hasLock()) {
      lock.releaseLock();
    }
  }
}

function garantirColunasTablets(aba) {
  const titulos = ["Motivo da manutenção", "Saída para manutenção", "Devolução prevista"];
  if (aba.getMaxColumns() < 7) {
    aba.insertColumnsAfter(aba.getMaxColumns(), 7 - aba.getMaxColumns());
  }
  const atual = aba.getRange(1, 5, 1, 3).getValues()[0];
  if (atual.join("|") === titulos.join("|")) {
    return;
  }
  aba.getRange(1, 5, 1, 3).setValues([titulos]);
  aba.getRange(1, 4).copyTo(
    aba.getRange(1, 5, 1, 3),
    SpreadsheetApp.CopyPasteType.PASTE_FORMAT,
    false
  );
  const corpo = aba.getRange(2, 5, Math.max(aba.getMaxRows() - 1, 1), 3);
  corpo.setFontFamily("Arial").setFontSize(11).setHorizontalAlignment("center");
  aba.getRange(2, 5, Math.max(aba.getMaxRows() - 1, 1), 1)
    .setHorizontalAlignment("left")
    .setNumberFormat("@");
  aba.getRange(2, 6, Math.max(aba.getMaxRows() - 1, 1), 2).setNumberFormat("dd/MM/yyyy");
  aba.setColumnWidth(5, 280);
  aba.setColumnWidth(6, 170);
  aba.setColumnWidth(7, 150);
}

function garantirLinhas(aba, total) {
  if (aba.getMaxRows() < total) {
    aba.insertRowsAfter(aba.getMaxRows(), total - aba.getMaxRows());
  }
}

// ----- abas Agenda e Usuários -----

const COR_CABECALHO = "#1F2A44";
// Aumente quando mudar o visual (colunas, cores, larguras) para o script refazer a formatação.
const VERSAO_LAYOUT = "1";

const LAYOUT_AGENDA = {
  nome: ABA_AGENDA,
  depoisDe: [ABA_TABLETS],
  cor: "#2563EB",
  colunas: [
    { titulo: "Data", largura: 140, alinhar: "center", formato: "ddd, dd/MM/yyyy" },
    { titulo: "Horário", largura: 340, alinhar: "left", formato: "@" },
    { titulo: "Professor", largura: 200, alinhar: "left", formato: "@" },
    { titulo: "Matrícula", largura: 110, alinhar: "center", formato: "@" },
    { titulo: "Turma", largura: 90, alinhar: "center", formato: "@" },
    { titulo: "Finalidade", largura: 260, alinhar: "left", formato: "@" },
    { titulo: "Quantidade", largura: 100, alinhar: "center", formato: "0" },
    { titulo: "Situação", largura: 120, alinhar: "center", formato: "@" },
    { titulo: "Retirado em", largura: 150, alinhar: "center", formato: "dd/MM/yyyy HH:mm" },
    { titulo: "Devolvido em", largura: 150, alinhar: "center", formato: "dd/MM/yyyy HH:mm" },
    { titulo: "Observação", largura: 380, alinhar: "left", formato: "@" },
    // Usadas pelas fórmulas "Reservados agora" / "Livres agora" da aba Resumo. Ficam ocultas.
    { titulo: "Início 1", largura: 140, alinhar: "center", formato: "dd/MM/yyyy HH:mm" },
    { titulo: "Fim 1", largura: 140, alinhar: "center", formato: "dd/MM/yyyy HH:mm" },
    { titulo: "Início 2", largura: 140, alinhar: "center", formato: "dd/MM/yyyy HH:mm" },
    { titulo: "Fim 2", largura: 140, alinhar: "center", formato: "dd/MM/yyyy HH:mm" }
  ],
  visiveis: 11,
  colunaSituacao: 8,
  situacoes: {
    "Agendado": ["#DCE8F8", "#1F3A8A"],
    "Retirado": ["#FDF3C6", "#B45208"],
    "Devolvido": ["#E6F4EA", "#127333"],
    "Cancelado": ["#E8EAEC", "#5E6368"]
  }
};

const LAYOUT_USUARIOS = {
  nome: ABA_USUARIOS,
  depoisDe: [ABA_AGENDA, ABA_TABLETS],
  cor: "#7C3AED",
  colunas: [
    { titulo: "Nome", largura: 260, alinhar: "left", formato: "@" },
    { titulo: "Matrícula", largura: 130, alinhar: "center", formato: "@" },
    { titulo: "Usuário (login)", largura: 200, alinhar: "left", formato: "@" },
    { titulo: "Situação", largura: 110, alinhar: "center", formato: "@" },
    { titulo: "Cadastrado em", largura: 150, alinhar: "center", formato: "dd/MM/yyyy" }
  ],
  visiveis: 5,
  colunaSituacao: 4,
  situacoes: {
    "Ativo": ["#E6F4EA", "#127333"],
    "Inativo": ["#E8EAEC", "#5E6368"]
  },
  notaCabecalho: { coluna: 3, texto: "Só o nome de usuário aparece aqui. A senha nunca vai para a planilha." }
};

function textoCurto(valor, maximo) {
  return typeof valor === "string" && valor.length <= maximo ? valor : null;
}

// O Apps Script grava como fórmula todo texto que começa com "=", mesmo em célula de formato texto.
// O apóstrofo força texto e não aparece na planilha.
function textoSeguro(valor) {
  const texto = String(valor);
  return texto.charAt(0) === "=" ? "'" + texto : texto;
}

function dataHoraIso(valor) {
  // "2026-12-07T10:05:00-03:00" -> Date; vazio -> "".
  if (valor === undefined || valor === null || valor === "") {
    return "";
  }
  if (typeof valor !== "string" ||
      !/^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(?:Z|[+-]\d{2}:\d{2})$/.test(valor)) {
    return null;
  }
  const data = new Date(valor);
  return isNaN(data.getTime()) ? null : data;
}

function dataSimples(valor) {
  if (typeof valor !== "string" || !/^\d{4}-\d{2}-\d{2}$/.test(valor)) {
    return null;
  }
  return Utilities.parseDate(valor, FUSO, "yyyy-MM-dd");
}

function linhaAgenda(item) {
  if (!item || typeof item !== "object") {
    return null;
  }
  const dia = dataSimples(item.date);
  const quando = textoCurto(item.when, 120);
  const professor = textoCurto(item.professor, 120);
  const matricula = textoCurto(item.registration, 30);
  const turma = textoCurto(item.class_name, 100);
  const finalidade = textoCurto(item.purpose, 200);
  const observacao = textoCurto(item.note || "", 300);
  const quantidade = item.quantity;
  const retirado = dataHoraIso(item.withdrawn_at);
  const devolvido = dataHoraIso(item.returned_at);
  const janelas = item.windows === undefined ? [] : item.windows;

  if (!dia || quando === null || professor === null || matricula === null || turma === null ||
      finalidade === null || observacao === null) {
    return null;
  }
  if (!Number.isInteger(quantidade) || quantidade < 0 || quantidade > 9999) {
    return null;
  }
  if (STATUS_AGENDA.indexOf(item.status) === -1 || retirado === null || devolvido === null) {
    return null;
  }
  if (!Array.isArray(janelas) || janelas.length > 2) {
    return null;
  }
  const inicios = ["", "", "", ""];
  for (let i = 0; i < janelas.length; i++) {
    const par = janelas[i];
    if (!Array.isArray(par) || par.length !== 2) {
      return null;
    }
    const inicio = dataHoraIso(par[0]);
    const fim = dataHoraIso(par[1]);
    if (!inicio || !fim) {
      return null;
    }
    inicios[i * 2] = inicio;
    inicios[i * 2 + 1] = fim;
  }
  return [
    dia, textoSeguro(quando), textoSeguro(professor), textoSeguro(matricula),
    textoSeguro(turma), textoSeguro(finalidade), quantidade, item.status,
    retirado, devolvido, textoSeguro(observacao)
  ].concat(inicios);
}

function linhaUsuario(item) {
  if (!item || typeof item !== "object") {
    return null;
  }
  const nome = textoCurto(item.name, 120);
  const matricula = textoCurto(item.registration, 30);
  const login = textoCurto(item.username || "", 80);
  const criado = dataSimples(item.created_on);
  if (!nome || matricula === null || login === null || !criado) {
    return null;
  }
  if (login && !/^[A-Za-z0-9._-]{3,80}$/.test(login)) {
    return null;
  }
  if (STATUS_USUARIO.indexOf(item.status) === -1) {
    return null;
  }
  return [textoSeguro(nome), textoSeguro(matricula), login || "—", item.status, criado];
}

function atualizarAgenda(lista) {
  if (!Array.isArray(lista) || lista.length > MAX_AGENDA) {
    return resposta("erro:Agenda invalida");
  }
  const linhas = [];
  for (const item of lista) {
    const linha = linhaAgenda(item);
    if (!linha) {
      return resposta("erro:Linha da agenda invalida");
    }
    linhas.push(linha);
  }
  return gravarTabela(LAYOUT_AGENDA, linhas, "agenda");
}

function atualizarUsuarios(lista) {
  if (!Array.isArray(lista) || lista.length > MAX_USUARIOS) {
    return resposta("erro:Usuarios invalidos");
  }
  const linhas = [];
  for (const item of lista) {
    const linha = linhaUsuario(item);
    if (!linha) {
      return resposta("erro:Usuario invalido");
    }
    linhas.push(linha);
  }
  return gravarTabela(LAYOUT_USUARIOS, linhas, "usuarios");
}

// Substitui todo o conteúdo da aba pelas linhas recebidas (o sistema sempre envia o retrato inteiro).
function gravarTabela(layout, linhas, rotulo) {
  const lock = LockService.getScriptLock();
  try {
    lock.waitLock(10000);
    const planilha = SpreadsheetApp.openById(PLANILHA_ID);
    const existente = planilha.getSheetByName(layout.nome);
    const aba = existente || criarAba(planilha, layout);
    garantirLinhas(aba, Math.max(linhas.length + 1, 2));
    // O visual só é refeito quando a aba é nova ou o layout mudou (assim cada envio é rápido).
    const props = PropertiesService.getScriptProperties();
    const chave = "layout_" + layout.nome;
    if (!existente || props.getProperty(chave) !== VERSAO_LAYOUT) {
      prepararAba(aba, layout);
      props.setProperty(chave, VERSAO_LAYOUT);
    }
    const total = layout.colunas.length;
    aba.getRange(2, 1, aba.getMaxRows() - 1, total).clearContent();
    if (linhas.length > 0) {
      aba.getRange(2, 1, linhas.length, total).setValues(linhas);
    }
    SpreadsheetApp.flush();
    return resposta("ok:" + rotulo + "=" + linhas.length);
  } catch (erro) {
    console.error(erro);
    return resposta("erro:Falha ao atualizar " + rotulo);
  } finally {
    if (lock.hasLock()) {
      lock.releaseLock();
    }
  }
}

function criarAba(planilha, layout) {
  // Fica logo depois da primeira aba conhecida (Resumo, Tablets, Agenda, Usuários, Leituras_RFID).
  const abas = planilha.getSheets();
  let posicao = abas.length;
  for (const nome of layout.depoisDe) {
    const indice = abas.findIndex(function (a) { return a.getName() === nome; });
    if (indice !== -1) {
      posicao = indice + 1;
      break;
    }
  }
  return planilha.insertSheet(layout.nome, posicao);
}

// Cabeçalho, larguras, formatos e cores. Só mexe no visual; nunca apaga dados.
function prepararAba(aba, layout) {
  const total = layout.colunas.length;
  const linhasCorpo = Math.max(aba.getMaxRows() - 1, 1);
  aba.setTabColor(layout.cor);
  aba.setFrozenRows(1);
  if (aba.getMaxColumns() < total) {
    aba.insertColumnsAfter(aba.getMaxColumns(), total - aba.getMaxColumns());
  }

  const cabecalho = aba.getRange(1, 1, 1, total);
  cabecalho.setValues([layout.colunas.map(function (c) { return c.titulo; })]);
  cabecalho
    .setBackground(COR_CABECALHO)
    .setFontColor("#FFFFFF")
    .setFontWeight("bold")
    .setFontFamily("Arial")
    .setFontSize(11)
    .setHorizontalAlignment("center")
    .setVerticalAlignment("middle");
  aba.setRowHeight(1, 32);

  for (let i = 0; i < total; i++) {
    const coluna = layout.colunas[i];
    aba.setColumnWidth(i + 1, coluna.largura);
    aba.getRange(2, i + 1, linhasCorpo, 1)
      .setNumberFormat(coluna.formato) // "@" mantém texto como texto (nada vira fórmula)
      .setHorizontalAlignment(coluna.alinhar)
      .setVerticalAlignment("middle")
      .setFontFamily("Arial")
      .setFontSize(11);
  }
  aba.getRange(1, 1, aba.getMaxRows(), layout.visiveis)
    .setBorder(true, true, true, true, true, true, "#D0D5DD", SpreadsheetApp.BorderStyle.SOLID);

  if (total > layout.visiveis) {
    aba.hideColumns(layout.visiveis + 1, total - layout.visiveis);
  }
  if (layout.notaCabecalho) {
    aba.getRange(1, layout.notaCabecalho.coluna).setNote(layout.notaCabecalho.texto);
  }

  const letra = String.fromCharCode(64 + layout.colunaSituacao);
  const faixa = aba.getRange(letra + "2:" + letra);
  const regras = Object.keys(layout.situacoes).map(function (texto) {
    return SpreadsheetApp.newConditionalFormatRule()
      .whenTextEqualTo(texto)
      .setBackground(layout.situacoes[texto][0])
      .setFontColor(layout.situacoes[texto][1])
      .setBold(true)
      .setRanges([faixa])
      .build();
  });
  aba.setConditionalFormatRules(regras);

  if (!aba.getFilter()) {
    aba.getRange(1, 1, aba.getMaxRows(), layout.visiveis).createFilter();
  }
}
