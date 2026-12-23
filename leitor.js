// Leitor de Texto — content script
// Lê em voz alta (pt-BR) o texto selecionado, com barra de controles flutuante.
// Texto em inglês é traduzido antes (fundo.js -> tradutor.js) e lido já em português.
(() => {
  'use strict';

  if (window.__leitorDeTextoCarregado) return;
  window.__leitorDeTextoCarregado = true;

  const synth = window.speechSynthesis;
  if (!synth || typeof SpeechSynthesisUtterance === 'undefined') return;

  // ---------------------------------------------------------------------------
  // Constantes e estado
  // ---------------------------------------------------------------------------
  const CARACTERES_POR_SEGUNDO = 14;
  const TAMANHO_TRECHO = 200;
  const PULO_SEGUNDOS = 5;
  const VEL_MIN = 0.5;
  const VEL_MAX = 2;
  const VEL_PASSO = 0.25;
  const VOL_PASSO = 0.1;
  const ATRASO_FALA_MS = 60;
  const ESPERA_TRADUCAO_MS = 20000;
  const ID_FRAME = Math.random().toString(36).slice(2) + Date.now().toString(36);

  const config = { ativo: true, traduzir: true, velocidade: 1, voz: '', volume: 1 };

  const estado = {
    texto: '',
    pos: 0,            // posição (índice no texto) de onde a fala atual começou / onde parou
    ativo: false,      // há leitura ativa ou pausada
    pausado: false,
    geracao: 0,        // incrementa a cada fala nova/cancelada; eventos antigos são ignorados
    inicioTrecho: 0,
    fimTrecho: 0,
    taxaTrecho: 1,
    inicioFala: 0,
    ultimoBoundary: -1,
    utterance: null,   // referência mantida para o Chrome não descartar os eventos
    enfileiradoEm: 0
  };

  let pedido = 0;          // número da seleção atual; traduções de seleções antigas são ignoradas
  let preparando = false;  // esperando a tradução
  let textoNoMousedown = '';
  let vigia = null;
  let salvarVelTimer = null;
  let salvarVolTimer = null;

  // ---------------------------------------------------------------------------
  // Utilitários
  // ---------------------------------------------------------------------------
  const limitar = (v, a, b) => Math.min(b, Math.max(a, v));

  function normalizarVelocidade(v) {
    const n = Number(v);
    if (!isFinite(n)) return 1;
    return limitar(Math.round(n / VEL_PASSO) * VEL_PASSO, VEL_MIN, VEL_MAX);
  }

  const formatarVelocidade = v => String(v).replace('.', ',') + 'x';
  const normalizarVolume = v => {
    const n = Number(v);
    if (!isFinite(n)) return 1;
    return limitar(Math.round(n * 10) / 10, 0, 1);
  };
  const formatarVolume = v => Math.round(v * 100) + '%';
  const normalizarTexto = t => (t || '').replace(/\s+/g, ' ').trim();

  function inicioDaPalavra(pos) {
    const t = estado.texto;
    pos = limitar(Math.round(pos), 0, t.length);
    while (pos > 0 && !/\s/.test(t[pos - 1])) pos--;
    return pos;
  }

  // Encontra o fim do trecho que começa em `inicio` (até ~200 caracteres),
  // preferindo cortar em pontuação forte, depois vírgula/travessão, depois espaço.
  function fimDoTrecho(texto, inicio) {
    if (texto.length - inicio <= TAMANHO_TRECHO) return texto.length;
    const janela = texto.slice(inicio, inicio + TAMANHO_TRECHO + 1);
    const minimo = Math.floor(TAMANHO_TRECHO * 0.3);

    const ultimoCorte = re => {
      let melhor = -1;
      let m;
      re.lastIndex = 0;
      while ((m = re.exec(janela)) !== null) {
        const corte = m.index + m[0].length;
        if (corte >= minimo && corte <= TAMANHO_TRECHO) melhor = corte;
      }
      return melhor;
    };

    let corte = ultimoCorte(/[.!?…;:]+["'”’)\]]*(?=\s)/g);
    if (corte < 0) corte = ultimoCorte(/[,—–]+(?=\s)/g);
    if (corte < 0) {
      const espaco = janela.lastIndexOf(' ', TAMANHO_TRECHO);
      corte = espaco >= minimo ? espaco : TAMANHO_TRECHO;
    }
    return inicio + corte;
  }

  // ---------------------------------------------------------------------------
  // Vozes
  // ---------------------------------------------------------------------------
  let vozes = [];
  function carregarVozes() {
    try { vozes = synth.getVoices() || []; } catch (e) { vozes = []; }
  }
  carregarVozes();
  if (typeof synth.addEventListener === 'function') {
    synth.addEventListener('voiceschanged', carregarVozes);
  }

  const idiomaVoz = v => (v.lang || '').replace('_', '-').toLowerCase();

  function escolherVoz() {
    if (!vozes.length) carregarVozes();
    const pt = vozes.filter(v => idiomaVoz(v).startsWith('pt'));
    if (config.voz) {
      const escolhida = pt.find(v => v.voiceURI === config.voz) || pt.find(v => v.name === config.voz);
      if (escolhida) return escolhida;
    }
    const br = pt.filter(v => idiomaVoz(v) === 'pt-br');
    return br.find(v => /google/i.test(v.name)) ||
           br.find(v => /natural|online/i.test(v.name)) ||
           br[0] || pt[0] || null;
  }

  // ---------------------------------------------------------------------------
  // Posição estimada
  // ---------------------------------------------------------------------------
  function posicaoAtual() {
    if (!estado.ativo || estado.pausado) return estado.pos;
    const tamanho = estado.fimTrecho - estado.inicioTrecho;
    let relativo;
    if (estado.ultimoBoundary >= 0) {
      relativo = estado.ultimoBoundary;
    } else {
      const segundos = (performance.now() - estado.inicioFala) / 1000;
      relativo = segundos * CARACTERES_POR_SEGUNDO * estado.taxaTrecho;
    }
    return estado.inicioTrecho + limitar(Math.round(relativo), 0, Math.max(0, tamanho));
  }

  // ---------------------------------------------------------------------------
  // Fala
  // ---------------------------------------------------------------------------
  function falarDe(pos) {
    const g = ++estado.geracao;
    try { synth.cancel(); } catch (e) { /* ignora */ }
    const inicio = inicioDaPalavra(pos);
    Object.assign(estado, {
      pos: inicio,
      ativo: true,
      pausado: false,
      inicioTrecho: inicio,
      fimTrecho: inicio,
      ultimoBoundary: -1,
      inicioFala: performance.now(),
      utterance: null
    });
    mostrarBarra();
    iniciarVigia();
    // Pequeno atraso: o Chrome às vezes ignora speak() logo após cancel().
    setTimeout(() => falarTrecho(g), ATRASO_FALA_MS);
  }

  function falarTrecho(g) {
    if (g !== estado.geracao || !estado.ativo || estado.pausado) return;
    const texto = estado.texto;
    let ini = estado.pos;
    while (ini < texto.length && /\s/.test(texto[ini])) ini++;
    if (ini >= texto.length) { parar(); return; }

    const fim = fimDoTrecho(texto, ini);
    const u = new SpeechSynthesisUtterance(texto.slice(ini, fim));
    const voz = escolherVoz();
    if (voz) { u.voice = voz; u.lang = voz.lang; } else { u.lang = 'pt-BR'; }
    u.rate = config.velocidade;
    u.volume = config.volume;

    Object.assign(estado, {
      pos: ini,
      inicioTrecho: ini,
      fimTrecho: fim,
      taxaTrecho: config.velocidade,
      inicioFala: performance.now(),
      ultimoBoundary: -1,
      utterance: u,
      enfileiradoEm: performance.now()
    });

    const avancar = () => {
      if (g !== estado.geracao || estado.utterance !== u) return;
      estado.utterance = null;
      estado.pos = fim;
      falarTrecho(g);
    };

    u.onstart = () => {
      if (g === estado.geracao) estado.inicioFala = performance.now();
    };
    u.onboundary = e => {
      if (g === estado.geracao && typeof e.charIndex === 'number' && e.charIndex >= 0) {
        estado.ultimoBoundary = e.charIndex;
      }
    };
    u.onend = avancar;
    u.onerror = e => {
      if (g !== estado.geracao || estado.utterance !== u) return;
      const erro = e && e.error;
      if (erro === 'not-allowed') { parar(); return; }
      if (erro === 'interrupted' || erro === 'canceled') {
        // Interrompido por fora (ex.: outra aba): pausa no ponto atual.
        pausar();
        return;
      }
      avancar(); // outro erro: pula este trecho
    };

    try { if (synth.paused) synth.resume(); } catch (e) { /* ignora */ }
    synth.speak(u);
  }

  function pausar() {
    if (!estado.ativo || estado.pausado) return;
    const pos = inicioDaPalavra(posicaoAtual());
    estado.geracao++;
    try { synth.cancel(); } catch (e) { /* ignora */ }
    estado.pos = pos;
    estado.pausado = true;
    estado.utterance = null;
    pararVigia();
    atualizarBarra();
  }

  function continuar() {
    if (!estado.ativo || !estado.pausado) return;
    falarDe(estado.pos);
  }

  function parar() {
    pedido++;
    preparando = false;
    estado.geracao++;
    estado.ativo = false;
    estado.pausado = false;
    estado.utterance = null;
    try { synth.cancel(); } catch (e) { /* ignora */ }
    pararVigia();
    esconderBarra();
  }

  function pular(segundos) {
    if (!estado.ativo) return;
    const atual = posicaoAtual();
    const nova = atual + segundos * CARACTERES_POR_SEGUNDO * config.velocidade;
    if (nova >= estado.texto.length) { parar(); return; }
    const destino = inicioDaPalavra(Math.max(0, nova));
    if (estado.pausado) {
      estado.pos = destino;
      atualizarBarra();
    } else {
      falarDe(destino);
    }
  }

  function definirVelocidade(valor, salvar) {
    const nova = normalizarVelocidade(valor);
    if (nova === config.velocidade) { atualizarBarra(); return; }
    const lendo = estado.ativo && !estado.pausado;
    const pos = lendo ? posicaoAtual() : null;
    config.velocidade = nova;
    if (salvar) {
      clearTimeout(salvarVelTimer);
      salvarVelTimer = setTimeout(() => salvarConfig({ velocidade: config.velocidade }), 400);
    }
    if (lendo) falarDe(pos); else atualizarBarra();
  }

  // O volume de uma fala já iniciada não muda; recomeça do ponto atual com o novo volume.
  function definirVolume(valor, salvar) {
    const novo = normalizarVolume(valor);
    if (novo === config.volume) { atualizarBarra(); return; }
    const lendo = estado.ativo && !estado.pausado;
    const pos = lendo ? posicaoAtual() : null;
    config.volume = novo;
    if (salvar) {
      clearTimeout(salvarVolTimer);
      salvarVolTimer = setTimeout(() => salvarConfig({ volume: config.volume }), 400);
    }
    if (lendo) falarDe(pos); else atualizarBarra();
  }

  async function lerTexto(texto, contexto) {
    parar();
    const meu = pedido;
    avisarOutrasLeituras();

    let r = { texto, traduzido: false };
    if (config.traduzir) {
      preparando = true;
      const demora = setTimeout(() => {
        if (meu === pedido) { mostrarBarra(); mostrarLegenda('Traduzindo…'); }
      }, 250);
      r = await prepararTexto(texto, contexto);
      clearTimeout(demora);
      if (meu !== pedido) return;
      preparando = false;
    }

    estado.texto = normalizarTexto(r.texto) || texto;
    mostrarLegenda(r.traduzido ? estado.texto : AVISOS[r.aviso] || '', r.traduzido);
    falarDe(0);
  }

  const AVISOS = {
    baixar: 'Para ouvir traduzido, clique no ícone da extensão e em "Baixar tradutor".',
    indisponivel: 'Este Chrome não tem o tradutor embutido. Lendo sem traduzir.',
    erro: 'Não consegui traduzir agora. Lendo sem traduzir.'
  };

  // Devolve o texto pronto para ler: traduzido, se estiver em inglês. Em caso de falha, o original.
  async function prepararTexto(texto, contexto) {
    const falha = { texto, traduzido: false, aviso: 'erro' };
    let limite;
    try {
      const resposta = chrome.runtime.sendMessage({
        alvo: 'fundo', texto, contexto, idiomaPagina: document.documentElement.lang || ''
      });
      const tempo = new Promise(ok => { limite = setTimeout(ok, ESPERA_TRADUCAO_MS, falha); });
      return (await Promise.race([resposta, tempo])) || falha;
    } catch (e) {
      return falha; // extensão recarregada: a aba precisa de F5
    } finally {
      clearTimeout(limite);
    }
  }

  // Vigia: se o Chrome "perder" o onend de um trecho, avança mesmo assim.
  function iniciarVigia() {
    if (vigia) return;
    vigia = setInterval(() => {
      if (!estado.ativo || estado.pausado || !estado.utterance) return;
      if (synth.speaking || synth.pending) return;
      if (performance.now() - estado.enfileiradoEm < 2500) return;
      const u = estado.utterance;
      if (u && typeof u.onend === 'function') u.onend();
    }, 1000);
  }
  function pararVigia() {
    if (vigia) { clearInterval(vigia); vigia = null; }
  }

  // ---------------------------------------------------------------------------
  // Configurações (chrome.storage)
  // ---------------------------------------------------------------------------
  function salvarConfig(obj) {
    try { chrome.storage.sync.set(obj); } catch (e) { /* extensão recarregada */ }
  }

  // Avisa outros frames/abas que uma nova leitura começou, para pararem a delas.
  function avisarOutrasLeituras() {
    try { chrome.storage.local.set({ leitorAtual: { id: ID_FRAME, t: Date.now() } }); } catch (e) { /* ignora */ }
  }

  try {
    chrome.storage.sync.get({ ativo: true, traduzir: true, velocidade: 1, voz: '', volume: 1 }, r => {
      if (chrome.runtime.lastError || !r) return;
      config.ativo = r.ativo !== false;
      config.traduzir = r.traduzir !== false;
      config.velocidade = normalizarVelocidade(r.velocidade);
      config.voz = r.voz || '';
      config.volume = normalizarVolume(r.volume);
      atualizarBarra();
    });

    chrome.storage.onChanged.addListener((mud, area) => {
      if (area === 'local') {
        const atual = mud.leitorAtual && mud.leitorAtual.newValue;
        if (atual && atual.id !== ID_FRAME && (estado.ativo || preparando)) parar();
        return;
      }
      if (area !== 'sync') return;
      if (mud.ativo) {
        config.ativo = mud.ativo.newValue !== false;
        if (!config.ativo && (estado.ativo || preparando)) parar();
      }
      if (mud.traduzir) config.traduzir = mud.traduzir.newValue !== false;
      if (mud.voz) {
        config.voz = mud.voz.newValue || '';
        if (estado.ativo && !estado.pausado) falarDe(posicaoAtual());
      }
      if (mud.velocidade) definirVelocidade(mud.velocidade.newValue, false);
      if (mud.volume) definirVolume(mud.volume.newValue, false);
    });
  } catch (e) { /* ignora */ }

  // ---------------------------------------------------------------------------
  // Barra de controles (Shadow DOM)
  // ---------------------------------------------------------------------------
  let host = null;
  const el = {};

  const CSS = `
    :host { all: initial; }
    .barra {
      display: flex; align-items: center; gap: 2px;
      padding: 6px 8px;
      background: #1f2430; color: #fff;
      border: 1px solid rgba(255,255,255,.08);
      border-radius: 12px;
      box-shadow: 0 8px 28px rgba(0,0,0,.35);
      font: 13px/1 system-ui, -apple-system, "Segoe UI", Roboto, Arial, sans-serif;
      user-select: none; -webkit-user-select: none;
    }
    button {
      all: unset; box-sizing: border-box; cursor: pointer;
      min-width: 32px; height: 32px; padding: 0 8px;
      border-radius: 8px;
      display: inline-flex; align-items: center; justify-content: center;
      color: #fff; font: inherit; font-size: 13px; white-space: nowrap;
    }
    button:hover { background: rgba(255,255,255,.12); }
    button:focus-visible { outline: 2px solid #7fb3ff; outline-offset: 1px; }
    button[disabled] { opacity: .35; cursor: default; background: transparent; }
    .principal { background: #3b82f6; min-width: 38px; font-size: 15px; }
    .principal:hover { background: #2f6fe0; }
    .volume { min-width: 40px; text-align: center; font-variant-numeric: tabular-nums; color: #cfd6e4; }
    .velocidade { min-width: 46px; text-align: center; font-variant-numeric: tabular-nums; color: #cfd6e4; }
    .sep { width: 1px; height: 20px; background: rgba(255,255,255,.18); margin: 0 4px; }
    .fechar:hover { background: #e5484d; }
    .legenda {
      box-sizing: border-box; width: 0; min-width: 100%; margin-bottom: 6px; padding: 10px 12px;
      max-height: 118px; overflow-y: auto;
      background: #1f2430; color: #fff;
      border: 1px solid rgba(255,255,255,.08); border-radius: 12px;
      box-shadow: 0 8px 28px rgba(0,0,0,.35);
      font: 14px/1.4 system-ui, -apple-system, "Segoe UI", Roboto, Arial, sans-serif;
    }
    .legenda[hidden] { display: none; }
    .legenda b { display: block; margin-bottom: 2px; font-size: 11px; font-weight: 600; color: #7fb3ff; }
    .legenda b[hidden] { display: none; }
  `;

  function criarBarra() {
    host = document.createElement('leitor-de-texto-barra');
    host.style.cssText = [
      'all: initial !important',
      'position: fixed !important',
      'right: 16px !important',
      'bottom: 16px !important',
      'z-index: 2147483647 !important',
      'display: none !important'
    ].join(';');

    const raiz = host.attachShadow({ mode: 'closed' });
    raiz.innerHTML = `
      <style>${CSS}</style>
      <div class="legenda" role="status" hidden><b>Inglês → Português</b><span></span></div>
      <div class="barra" role="toolbar" aria-label="Leitor de Texto">
        <button data-acao="voltar" title="Voltar 5 segundos">⏪ 5s</button>
        <button data-acao="alternar" class="principal" title="Pausar">⏸</button>
        <button data-acao="avancar" title="Avançar 5 segundos">5s ⏩</button>
        <span class="sep"></span>
        <button data-acao="menos" title="Diminuir velocidade">−</button>
        <span class="velocidade" title="Velocidade">1x</span>
        <button data-acao="mais" title="Aumentar velocidade">+</button>
        <span class="sep"></span>
        <button data-acao="volMenos" title="Diminuir volume">🔉</button>
        <span class="volume" title="Volume">100%</span>
        <button data-acao="volMais" title="Aumentar volume">🔊</button>
        <span class="sep"></span>
        <button data-acao="parar" class="fechar" title="Parar (Esc)">✕</button>
      </div>
    `;

    const barra = raiz.querySelector('.barra');
    el.alternar = raiz.querySelector('[data-acao="alternar"]');
    el.menos = raiz.querySelector('[data-acao="menos"]');
    el.mais = raiz.querySelector('[data-acao="mais"]');
    el.velocidade = raiz.querySelector('.velocidade');
    el.volMenos = raiz.querySelector('[data-acao="volMenos"]');
    el.volMais = raiz.querySelector('[data-acao="volMais"]');
    el.volume = raiz.querySelector('.volume');
    el.legenda = raiz.querySelector('.legenda');
    el.legendaTitulo = el.legenda.querySelector('b');
    el.legendaTexto = el.legenda.querySelector('span');

    // Não deixa o clique na barra apagar a seleção nem roubar o foco.
    barra.addEventListener('mousedown', e => e.preventDefault());

    barra.addEventListener('click', e => {
      const botao = e.target.closest('button');
      if (!botao || botao.disabled) return;
      e.preventDefault();
      e.stopPropagation();
      switch (botao.dataset.acao) {
        case 'voltar': pular(-PULO_SEGUNDOS); break;
        case 'avancar': pular(PULO_SEGUNDOS); break;
        case 'alternar': estado.pausado ? continuar() : pausar(); break;
        case 'menos': definirVelocidade(config.velocidade - VEL_PASSO, true); break;
        case 'mais': definirVelocidade(config.velocidade + VEL_PASSO, true); break;
        case 'volMenos': definirVolume(config.volume - VOL_PASSO, true); break;
        case 'volMais': definirVolume(config.volume + VOL_PASSO, true); break;
        case 'parar': parar(); break;
      }
    });
  }

  function mostrarBarra() {
    if (!host) criarBarra();
    if (!host.isConnected) (document.documentElement || document.body).appendChild(host);
    host.style.setProperty('display', 'block', 'important');
    atualizarBarra();
  }

  function mostrarLegenda(texto, traduzido = false) {
    if (!host) criarBarra();
    el.legendaTexto.textContent = texto;
    el.legendaTitulo.hidden = !traduzido;
    el.legenda.hidden = !texto;
    el.legenda.scrollTop = 0;
  }

  function esconderBarra() {
    if (host) host.style.setProperty('display', 'none', 'important');
  }

  function atualizarBarra() {
    if (!host) return;
    el.alternar.textContent = estado.pausado ? '▶' : '⏸';
    el.alternar.title = estado.pausado ? 'Continuar' : 'Pausar';
    el.velocidade.textContent = formatarVelocidade(config.velocidade);
    el.menos.disabled = config.velocidade <= VEL_MIN;
    el.mais.disabled = config.velocidade >= VEL_MAX;
    el.volume.textContent = formatarVolume(config.volume);
    el.volMenos.disabled = config.volume <= 0;
    el.volMais.disabled = config.volume >= 1;
  }

  // ---------------------------------------------------------------------------
  // Seleção de texto
  // ---------------------------------------------------------------------------
  function textoSelecionado() {
    const ativo = document.activeElement;
    if (ativo && (ativo.tagName === 'TEXTAREA' || ativo.tagName === 'INPUT')) {
      if (ativo.tagName === 'INPUT' && (ativo.type || '').toLowerCase() === 'password') return '';
      try {
        const s = ativo.selectionStart;
        const f = ativo.selectionEnd;
        if (typeof s === 'number' && typeof f === 'number' && f > s) return ativo.value.slice(s, f);
      } catch (e) { /* tipo de input sem seleção */ }
    }
    const sel = window.getSelection ? window.getSelection() : null;
    return sel ? sel.toString() : '';
  }

  // Texto em volta da seleção: ajuda a saber o idioma quando só uma palavra foi selecionada.
  function textoEmVolta() {
    const sel = window.getSelection ? window.getSelection() : null;
    let no = sel && sel.rangeCount ? sel.getRangeAt(0).commonAncestorContainer : null;
    if (no && no.nodeType !== Node.ELEMENT_NODE) no = no.parentElement;
    for (let i = 0; no && no !== document.body && i < 5; i++, no = no.parentElement) {
      if (no.textContent.trim().length >= 80) return no.textContent.slice(0, 1500);
    }
    return '';
  }

  const eventoNaBarra = e => !!host && typeof e.composedPath === 'function' && e.composedPath().includes(host);

  document.addEventListener('mousedown', e => {
    if (e.button !== 0 || eventoNaBarra(e)) return;
    textoNoMousedown = normalizarTexto(textoSelecionado());
  }, true);

  document.addEventListener('mouseup', e => {
    if (!config.ativo || e.button !== 0 || eventoNaBarra(e)) return;
    const antes = textoNoMousedown;
    setTimeout(() => {
      const texto = normalizarTexto(textoSelecionado());
      if (!texto || !/[\p{L}\p{N}]/u.test(texto)) return;
      // Clique que não mudou a seleção (ex.: barra de rolagem) não reinicia a leitura.
      if (texto === antes && (estado.ativo || preparando)) return;
      lerTexto(texto, textoEmVolta());
    }, 10);
  }, true);

  window.addEventListener('keydown', e => {
    if (e.key === 'Escape' && (estado.ativo || preparando)) parar();
  }, true);

  window.addEventListener('pagehide', () => { if (estado.ativo || preparando) parar(); });
})();
