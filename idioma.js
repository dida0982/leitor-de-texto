// Leitor de Texto — descobre se um texto está em inglês ou em português.
// Funciona até com uma palavra só, usando listas de palavras e o texto em volta dela.
(() => {
  'use strict';

  const conjunto = s => new Set(s.split(' '));
  const enFortes = conjunto(PALAVRAS.enFortes);
  const enFracas = conjunto(PALAVRAS.enFracas);
  const ptFortes = conjunto(PALAVRAS.ptFortes);
  const ptFracas = conjunto(PALAVRAS.ptFracas);
  delete globalThis.PALAVRAS;

  const PESO_CONTEXTO = 1.5;

  function pontosDaPalavra(p) {
    if (enFortes.has(p)) return 2;
    if (enFracas.has(p)) return 1;
    if (ptFortes.has(p)) return -2;
    if (ptFracas.has(p)) return -1;
    return /[ãõçáéíóúâêô]/.test(p) ? -2 : 0;
  }

  // Positivo = inglês, negativo = português, zero = não dá para saber.
  function pontos(texto) {
    const palavras = texto.toLowerCase().replace(/’/g, "'").match(/\p{L}+(?:'\p{L}+)*/gu) || [];
    return palavras.reduce((soma, p) => soma + pontosDaPalavra(p), 0);
  }

  const ehIngles = (texto, contexto) => pontos(texto) + Math.sign(contexto) * PESO_CONTEXTO > 0;

  // Separa o texto em blocos seguidos do mesmo idioma, frase por frase.
  function separarPorIdioma(texto, textoEmVolta, idiomaPagina) {
    const dica = /^en/i.test(idiomaPagina) ? 1 : /^pt/i.test(idiomaPagina) ? -1 : 0;
    const contexto = pontos(textoEmVolta || '') || dica;
    const geral = pontos(texto) + Math.sign(contexto) * PESO_CONTEXTO;
    const blocos = [];
    for (const frase of texto.split(/(?<=[.!?…]["'”’)\]]*)\s+/)) {
      const ingles = ehIngles(frase, geral);
      const ultimo = blocos[blocos.length - 1];
      if (ultimo && ultimo.ingles === ingles) ultimo.texto += ' ' + frase;
      else blocos.push({ ingles, texto: frase });
    }
    return blocos;
  }

  globalThis.separarPorIdioma = separarPorIdioma;
})();
