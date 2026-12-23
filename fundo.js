// Leitor de Texto — service worker: liga as páginas ao tradutor.
'use strict';

const PAGINA = 'tradutor.html';
let abrindo = null;

async function garantirTradutor() {
  if (await chrome.offscreen.hasDocument()) return;
  if (!abrindo) {
    abrindo = chrome.offscreen.createDocument({
      url: PAGINA,
      reasons: ['DOM_PARSER'],
      justification: 'Traduzir do inglês para o português com o tradutor embutido do Chrome.'
    }).finally(() => { abrindo = null; });
  }
  await abrindo;
}

chrome.runtime.onMessage.addListener((msg, _remetente, responder) => {
  if (!msg || msg.alvo !== 'fundo') return false;
  garantirTradutor()
    .then(() => chrome.runtime.sendMessage({ ...msg, alvo: 'tradutor' }))
    .then(responder)
    .catch(() => responder({ texto: msg.texto, traduzido: false, aviso: 'erro' }));
  return true;
});

// Na instalação ou ao atualizar da versão sem tradução, abre a página para baixar o tradutor.
chrome.runtime.onInstalled.addListener(({ reason, previousVersion }) => {
  const semTraducao = reason === 'update' && /^1\.[01]\./.test(previousVersion || '');
  if (reason === 'install' || semTraducao) chrome.tabs.create({ url: 'popup.html' });
});
