// node ferramentas/testar_idioma.js
const fs = require('fs'), path = require('path'), vm = require('vm'), assert = require('assert');
for (const f of ['palavras.js', 'idioma.js']) vm.runInThisContext(fs.readFileSync(path.join(__dirname, '..', f), 'utf8'));
const PT = 'O time do Brasil jogou muito bem ontem e a torcida ficou feliz com o resultado da partida.';
const EN = 'The quick brown fox jumps over the lazy dog while people are watching from the house.';
const idiomas = (t, c = '', l = '') => separarPorIdioma(t, c, l).map(b => (b.ingles ? 'en' : 'pt')).join(',');
const casos = [
  ['house', PT, '', 'en'], ['beautiful', PT, '', 'en'], ['learning', '', 'pt-BR', 'en'], ['House', '', '', 'en'],
  ['casa', EN, '', 'pt'], ['saudade', EN, '', 'pt'], ['coração', '', '', 'pt'],
  ['time', PT, '', 'pt'], ['time', EN, '', 'en'], ['come', PT, '', 'pt'], ['come', EN, '', 'en'],
  ['software', PT, '', 'pt'], ['software', EN, '', 'en'], ['do', EN, '', 'en'], ['2026', '', '', 'pt'],
  ["I don't know what to do.", '', 'pt-BR', 'en'], ['Machine learning is fun', PT, '', 'en'],
  ['Fiz o deploy do software no servidor e o time gostou do feedback.', '', 'en', 'pt'],
  ['Hoje eu aprendi uma frase. The house is beautiful. Gostei muito dela.', '', '', 'pt,en,pt'],
  ['It costs 3.14 dollars. Buy it now!', '', '', 'en'],
];
let falhas = 0;
for (const [t, c, l, esperado] of casos) {
  const r = idiomas(t, c, l);
  if (r !== esperado) { falhas++; console.log('FALHOU:', t, '->', r, 'esperado', esperado); }
}
console.log(`${casos.length - falhas}/${casos.length} certos`);
assert.strictEqual(falhas, 0);
