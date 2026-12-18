/**
 * Omnibus -> GitHub
 * Copia o Omnibus (Google Docs, com todas as abas) para o repositório do site.
 * O GitHub Actions converte em notas e publica o site.
 *
 * - Roda sozinho todo dia por volta das 23h (função instalarGatilho).
 * - Botão "atualizar agora": abra o link do app da web (Implantar > Implantações).
 *
 * Antes de usar: em Configurações do projeto > Propriedades do script,
 * crie a propriedade GITHUB_TOKEN com o seu token do GitHub.
 */

const DOC_ID = '1JaC4th29csRAQDYuQD0D9IoCrOxohx51EvHxkT9aLyU';
const DONO = 'Guilhermotavio';
const REPO = 'edoran';
const BRANCH = 'main';
const ARQUIVO = '.site/omnibus.json';

/** Rode uma vez para ligar a atualização diária das 23h. */
function instalarGatilho() {
  ScriptApp.getProjectTriggers()
    .filter(t => t.getHandlerFunction() === 'sincronizarAgendado')
    .forEach(t => ScriptApp.deleteTrigger(t));
  ScriptApp.newTrigger('sincronizarAgendado')
    .timeBased()
    .everyDays(1)
    .atHour(23)
    .nearMinute(0)
    .inTimezone('America/Sao_Paulo')
    .create();
  Logger.log('Gatilho diário das 23h instalado.');
}

/** Chamado pelo gatilho diário. */
function sincronizarAgendado() {
  Logger.log(sincronizar());
}

/** Para testar pelo editor: clique em Executar com esta função selecionada. */
function testarAgora() {
  Logger.log(sincronizar());
}

/** O "botão": abrir o link do app da web roda a sincronização na hora. */
function doGet() {
  let msg;
  try {
    msg = sincronizar();
  } catch (e) {
    msg = 'Erro: ' + e.message;
  }
  const site = `https://${DONO.toLowerCase()}.github.io/${REPO}`;
  const acoes = `https://github.com/${DONO}/${REPO}/actions`;
  const html = `<!doctype html><meta charset="utf-8">
    <meta name="viewport" content="width=device-width,initial-scale=1">
    <body style="font-family:system-ui;max-width:32rem;margin:3rem auto;padding:0 1rem;line-height:1.5">
    <h2>Omnibus → site</h2><p>${msg}</p>
    <p><a href="${acoes}" target="_blank">Ver a publicação</a> · <a href="${site}" target="_blank">Abrir o site</a></p></body>`;
  return HtmlService.createHtmlOutput(html).setTitle('Atualizar o site');
}

function sincronizar() {
  const token = PropertiesService.getScriptProperties().getProperty('GITHUB_TOKEN');
  if (!token) throw new Error('Falta a propriedade GITHUB_TOKEN nas configurações do projeto.');

  const doc = Docs.Documents.get(DOC_ID, { includeTabsContent: true });
  const dados = {
    titulo: doc.title,
    abas: (doc.tabs || []).map(simplificarAba),
  };
  const json = JSON.stringify(dados, null, 1);

  const url = `https://api.github.com/repos/${DONO}/${REPO}/contents/${ARQUIVO}`;
  const cab = {
    Authorization: 'Bearer ' + token,
    Accept: 'application/vnd.github+json',
    'X-GitHub-Api-Version': '2022-11-28',
  };

  // Versão que está no GitHub agora
  let sha = null;
  let atual = null;
  const r1 = UrlFetchApp.fetch(`${url}?ref=${BRANCH}`, { headers: cab, muteHttpExceptions: true });
  if (r1.getResponseCode() === 200) {
    const info = JSON.parse(r1.getContentText());
    sha = info.sha;
    atual = Utilities.newBlob(Utilities.base64Decode((info.content || '').replace(/\n/g, '')))
      .getDataAsString('UTF-8');
  } else if (r1.getResponseCode() !== 404) {
    throw new Error('GitHub respondeu ' + r1.getResponseCode() + ': ' + r1.getContentText().slice(0, 300));
  }

  if (atual !== null && atual.trim() === json.trim()) {
    return 'Nada mudou no Omnibus desde a última atualização.';
  }

  const corpo = {
    message: 'Omnibus atualizado pelo Google Docs (' +
      Utilities.formatDate(new Date(), 'America/Sao_Paulo', 'dd/MM/yyyy HH:mm') + ')',
    content: Utilities.base64Encode(json, Utilities.Charset.UTF_8),
    branch: BRANCH,
  };
  if (sha) corpo.sha = sha;
  const r2 = UrlFetchApp.fetch(url, {
    method: 'put',
    headers: cab,
    contentType: 'application/json',
    payload: JSON.stringify(corpo),
    muteHttpExceptions: true,
  });
  if (r2.getResponseCode() >= 300) {
    throw new Error('GitHub respondeu ' + r2.getResponseCode() + ': ' + r2.getContentText().slice(0, 300));
  }
  return 'Omnibus enviado! O site atualiza em uns 2 minutos.';
}

function simplificarAba(tab) {
  const corpo = (tab.documentTab && tab.documentTab.body && tab.documentTab.body.content) || [];
  return {
    id: tab.tabProperties.tabId,
    titulo: tab.tabProperties.title,
    paragrafos: simplificarConteudo(corpo),
    filhas: (tab.childTabs || []).map(simplificarAba),
  };
}

function simplificarConteudo(conteudo) {
  const out = [];
  (conteudo || []).forEach(el => {
    if (el.paragraph) {
      const p = el.paragraph;
      const runs = (p.elements || [])
        .filter(e => e.textRun)
        .map(e => {
          const st = e.textRun.textStyle || {};
          const o = { t: e.textRun.content };
          if (st.bold) o.b = 1;
          if (st.italic) o.i = 1;
          return o;
        });
      const q = { s: (p.paragraphStyle && p.paragraphStyle.namedStyleType) || 'NORMAL_TEXT', r: runs };
      if (p.bullet) q.l = 1;
      out.push(q);
    } else if (el.table) {
      (el.table.tableRows || []).forEach(row =>
        (row.tableCells || []).forEach(cell => out.push(...simplificarConteudo(cell.content))));
    }
  });
  return out;
}
