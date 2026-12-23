// Leitor de Texto — popup
(() => {
  'use strict';

  const $ = id => document.getElementById(id);
  const PADRAO = { ativo: true, traduzir: true, velocidade: 1, voz: '', volume: 1 };
  const formatarVolume = v => Math.round(v * 100) + '%';
  const formatarVelocidade = v => String(v).replace('.', ',') + 'x';
  const idiomaVoz = v => (v.lang || '').replace('_', '-').toLowerCase();

  let config = { ...PADRAO };

  function vozesPortugues() {
    const todas = speechSynthesis.getVoices() || [];
    return todas
      .filter(v => idiomaVoz(v).startsWith('pt'))
      .sort((a, b) => {
        const aBr = idiomaVoz(a) === 'pt-br' ? 0 : 1;
        const bBr = idiomaVoz(b) === 'pt-br' ? 0 : 1;
        return aBr - bBr || a.name.localeCompare(b.name, 'pt-BR');
      });
  }

  function vozAutomatica(pt) {
    const br = pt.filter(v => idiomaVoz(v) === 'pt-br');
    return br.find(v => /google/i.test(v.name)) ||
           br.find(v => /natural|online/i.test(v.name)) ||
           br[0] || pt[0] || null;
  }

  function preencherVozes() {
    const select = $('voz');
    const pt = vozesPortugues();
    const auto = vozAutomatica(pt);

    select.textContent = '';
    const opAuto = document.createElement('option');
    opAuto.value = '';
    opAuto.textContent = auto ? `Automática (${auto.name})` : 'Automática';
    select.appendChild(opAuto);

    for (const v of pt) {
      const op = document.createElement('option');
      op.value = v.voiceURI;
      op.textContent = `${v.name} (${v.lang})`;
      select.appendChild(op);
    }

    select.value = pt.some(v => v.voiceURI === config.voz) ? config.voz : '';
    $('semVozes').hidden = pt.length > 0;
  }

  function vozSelecionada() {
    const pt = vozesPortugues();
    const uri = $('voz').value;
    return (uri && pt.find(v => v.voiceURI === uri)) || vozAutomatica(pt);
  }

  chrome.storage.sync.get(PADRAO, r => {
    config = { ...PADRAO, ...r };
    $('ativo').checked = config.ativo !== false;
    $('traduzir').checked = config.traduzir !== false;
    const vel = Math.min(2, Math.max(0.5, Number(config.velocidade) || 1));
    $('velocidade').value = vel;
    $('velValor').textContent = formatarVelocidade(vel);
    const vol = Math.min(1, Math.max(0, Number(config.volume)));
    const volume = isFinite(vol) ? vol : 1;
    $('volume').value = volume;
    $('volValor').textContent = formatarVolume(volume);
    preencherVozes();
  });

  speechSynthesis.addEventListener('voiceschanged', preencherVozes);

  $('ativo').addEventListener('change', e => {
    chrome.storage.sync.set({ ativo: e.target.checked });
  });

  // Tradutor embutido do Chrome: o modelo é baixado uma vez e depois funciona sem internet.
  const PAR = { sourceLanguage: 'en', targetLanguage: 'pt' };

  function mostrarSituacao(texto, podeBaixar) {
    $('situacao').textContent = texto;
    $('baixar').hidden = !podeBaixar;
  }

  async function verificarTradutor() {
    const s = 'Translator' in self ? await Translator.availability(PAR) : 'unavailable';
    if (s === 'available') mostrarSituacao('Tradutor pronto. Funciona no seu computador, sem internet.', false);
    else if (s === 'unavailable') mostrarSituacao('Este Chrome não tem o tradutor embutido. Atualize o Chrome.', false);
    else mostrarSituacao('Falta baixar o tradutor (só na primeira vez).', true);
  }
  verificarTradutor();

  $('traduzir').addEventListener('change', e => {
    chrome.storage.sync.set({ traduzir: e.target.checked });
  });

  $('baixar').addEventListener('click', async () => {
    $('baixar').disabled = true;
    $('situacao').textContent = 'Baixando… deixe esta janela aberta.';
    try {
      const t = await Translator.create({
        ...PAR,
        monitor: m => m.addEventListener('downloadprogress', e => {
          $('situacao').textContent = `Baixando… ${Math.round(e.loaded * 100)}%. Deixe esta janela aberta.`;
        })
      });
      t.destroy();
      await verificarTradutor();
    } catch (e) {
      mostrarSituacao('O download não terminou. Confira a internet e tente de novo.', true);
    }
    $('baixar').disabled = false;
  });

  $('velocidade').addEventListener('input', e => {
    $('velValor').textContent = formatarVelocidade(Number(e.target.value));
  });
  $('velocidade').addEventListener('change', e => {
    const v = Number(e.target.value);
    config.velocidade = v;
    chrome.storage.sync.set({ velocidade: v });
  });

  $('volume').addEventListener('input', e => {
    $('volValor').textContent = formatarVolume(Number(e.target.value));
  });
  $('volume').addEventListener('change', e => {
    chrome.storage.sync.set({ volume: Number(e.target.value) });
  });

  $('voz').addEventListener('change', e => {
    config.voz = e.target.value;
    chrome.storage.sync.set({ voz: e.target.value });
  });

  $('testar').addEventListener('click', () => {
    speechSynthesis.cancel();
    const u = new SpeechSynthesisUtterance('Olá! Esta é a voz que vai ler o texto que você selecionar.');
    const voz = vozSelecionada();
    if (voz) { u.voice = voz; u.lang = voz.lang; } else { u.lang = 'pt-BR'; }
    u.rate = Number($('velocidade').value) || 1;
    u.volume = Number($('volume').value);
    setTimeout(() => speechSynthesis.speak(u), 50);
  });
})();
