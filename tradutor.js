// Leitor de Texto — página invisível que detecta o inglês e traduz para o português.
// Usa o tradutor embutido do Chrome, que roda no próprio computador.
(() => {
  'use strict';

  const PAR = { sourceLanguage: 'en', targetLanguage: 'pt' };
  const OCIOSO_MS = 5 * 60 * 1000;

  let tradutor = null; // promessa do tradutor carregado
  let ocioso = null;
  let emAndamento = 0;

  // Sem uso por 5 minutos, fecha a página e libera a memória do modelo.
  function reiniciarOcioso() {
    clearTimeout(ocioso);
    ocioso = setTimeout(() => { if (!emAndamento) window.close(); }, OCIOSO_MS);
  }

  function obterTradutor() {
    if (!tradutor) {
      tradutor = Translator.create(PAR);
      tradutor.catch(() => { tradutor = null; });
    }
    return tradutor;
  }

  async function preparar({ texto, contexto, idiomaPagina }) {
    const blocos = separarPorIdioma(texto, contexto, idiomaPagina);
    if (!blocos.some(b => b.ingles)) return { texto, traduzido: false };

    if (!('Translator' in self)) return { texto, traduzido: false, aviso: 'indisponivel' };
    if (!tradutor) {
      const situacao = await Translator.availability(PAR);
      if (situacao === 'unavailable') return { texto, traduzido: false, aviso: 'indisponivel' };
      if (situacao !== 'available') return { texto, traduzido: false, aviso: 'baixar' };
    }

    const t = await obterTradutor();
    const partes = [];
    for (const b of blocos) partes.push(b.ingles ? (await t.translate(b.texto)).trim() : b.texto);
    return { texto: partes.join(' '), traduzido: true };
  }

  chrome.runtime.onMessage.addListener((msg, _remetente, responder) => {
    if (!msg || msg.alvo !== 'tradutor') return false;
    emAndamento++;
    preparar(msg)
      .catch(e => ({ texto: msg.texto, traduzido: false, aviso: 'erro', detalhe: String(e) }))
      .then(r => { emAndamento--; reiniciarOcioso(); responder(r); });
    return true;
  });

  reiniciarOcioso();
})();
