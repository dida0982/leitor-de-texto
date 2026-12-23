// Testa a extensão no Chrome de verdade (Windows), num perfil temporário e sem som, e gera os prints.
// node ferramentas/testar_no_chrome.js <pasta da extensão> <pasta de saída>
const { spawn } = require('child_process'), http = require('http'), fs = require('fs'), os = require('os'), path = require('path');

const EXT = path.resolve(process.argv[2] || path.join(__dirname, '..'));
const OUT = path.resolve(process.argv[3] || '.');
const PERFIL = path.join(os.tmpdir(), 'leitor-teste-perfil');
const CHROME = process.env.CHROME || 'C:\\Program Files\\Google\\Chrome\\Application\\chrome.exe';
const espera = ms => new Promise(r => setTimeout(r, ms));

const HTML = `<!doctype html><html lang="pt-BR"><meta charset=utf-8><title>Caderno de estudos</title>
<style>body{margin:0;background:#f4f5f8;font:19px/1.65 "Segoe UI",sans-serif;color:#232733}
main{max-width:760px;margin:30px auto;background:#fff;padding:26px 44px;border-radius:14px}
h1{font-size:27px;margin:0 0 10px}h2{font-size:18px;color:#2f6fe0;margin:22px 0 4px}p{margin:6px 0}</style>
<main><h1>Caderno de estudos</h1>
<p id=pt>Hoje eu estudei como as redes neurais aprendem com exemplos e o time ajudou bastante.</p>
<h2>Leitura em inglês</h2><p id=en>Learning a new language takes time and patience. Read a little every day, listen to the words, and do not be afraid of making mistakes.</p>
<h2>Vocabulário</h2><p>A palavra <span id=w>house</span> aparece muito nos textos, assim como <span>beautiful</span> e <span>weather</span>.</p></main></html>`;

(async () => {
  fs.mkdirSync(OUT, { recursive: true });
  const srv = http.createServer((q, r) => { r.setHeader('content-type', 'text/html; charset=utf-8'); r.end(HTML); }).listen(8231, '127.0.0.1');
  const ch = spawn(CHROME, ['--remote-debugging-pipe', '--enable-unsafe-extension-debugging', '--user-data-dir=' + PERFIL,
    '--no-first-run', '--no-default-browser-check', '--mute-audio', '--window-position=-3000,0', '--window-size=1100,760',
    '--disable-features=CalculateNativeWinOcclusion', 'about:blank'], { stdio: ['ignore', 'ignore', 'ignore', 'pipe', 'pipe'] });

  let id = 0, buf = Buffer.alloc(0);
  const pend = {};
  ch.stdio[4].on('data', d => {
    buf = Buffer.concat([buf, d]);
    for (let i; (i = buf.indexOf(0)) >= 0; buf = buf.subarray(i + 1)) {
      const m = JSON.parse(buf.subarray(0, i));
      if (m.id && pend[m.id]) { pend[m.id](m); delete pend[m.id]; }
    }
  });
  const cmd = (method, params = {}, sessionId) => new Promise((ok, no) => {
    const n = ++id;
    pend[n] = m => (m.error ? no(new Error(method + ': ' + m.error.message)) : ok(m.result));
    ch.stdio[3].write(JSON.stringify({ id: n, method, params, sessionId }) + '\0');
  });
  const abrir = async url => {
    const { targetId } = await cmd('Target.createTarget', { url });
    const { sessionId } = await cmd('Target.attachToTarget', { targetId, flatten: true });
    await espera(2500);
    return sessionId;
  };
  const js = async (s, expression) => {
    const r = await cmd('Runtime.evaluate', { expression, awaitPromise: true, returnByValue: true }, s);
    return r.exceptionDetails ? 'EXCECAO ' + JSON.stringify(r.exceptionDetails).slice(0, 300) : r.result.value;
  };
  const foto = async (s, nome) => fs.writeFileSync(path.join(OUT, nome), Buffer.from((await cmd('Page.captureScreenshot', { format: 'png' }, s)).data, 'base64'));
  const tela = (s, width, height, deviceScaleFactor) => cmd('Emulation.setDeviceMetricsOverride', { width, height, deviceScaleFactor, mobile: false }, s);
  const mouse = (s, type, x, y) => cmd('Input.dispatchMouseEvent', { type, x, y, button: 'left', buttons: type === 'mouseReleased' ? 0 : 1, clickCount: 1 }, s);
  const situacao = s => js(s, "document.getElementById('situacao').textContent");

  try {
    const { id: ext } = await cmd('Extensions.loadUnpacked', { path: EXT });
    const p = await abrir(`chrome-extension://${ext}/popup.html`);
    await tela(p, 310, 640, 2);
    await espera(1500);
    console.log('antes:', await situacao(p));
    const b = await js(p, "(()=>{const e=document.getElementById('baixar');if(e.hidden)return null;const r=e.getBoundingClientRect();return [r.x+r.width/2,r.y+r.height/2]})()");
    if (b) {
      await foto(p, 'popup-baixar.png');
      await mouse(p, 'mousePressed', ...b);
      await mouse(p, 'mouseReleased', ...b);
      for (let i = 0; i < 90; i++) {
        await espera(2000);
        const s = await situacao(p);
        if (i % 5 === 0) console.log(i * 2 + 's', s);
        if (/pronto|não terminou/.test(s)) { console.log('fim:', s); break; }
      }
    }
    await tela(p, 310, await js(p, 'document.body.scrollHeight'), 2);
    await foto(p, 'popup.png');
    console.log(await js(p, `(async()=>{const l=[];for(const texto of ['house','beautiful','weather','Learning a new language takes time and patience.','O time jogou bem.']){
      const t=performance.now();const r=await chrome.runtime.sendMessage({alvo:'fundo',texto,contexto:'',idiomaPagina:'pt-BR'});
      l.push(texto+' -> '+JSON.stringify(r)+' '+Math.round(performance.now()-t)+'ms')}return l.join('\\n')})()`));

    const g = await abrir('http://localhost:8231/');
    await tela(g, 1000, 640, 1.5);
    await espera(1500);
    console.log('vozes pt:', await js(g, "speechSynthesis.getVoices().filter(v=>/^pt/i.test(v.lang)).map(v=>v.name).join('; ')"));
    for (const [alvo, nome] of [['w', 'palavra-em-ingles.png'], ['en', 'frase-em-ingles.png'], ['pt', 'texto-em-portugues.png']]) {
      const [x0, y0, x1, y1] = await js(g, `(()=>{getSelection().removeAllRanges();const n=document.getElementById('${alvo}').firstChild,k=document.createRange();
        k.setStart(n,0);k.setEnd(n,1);const a=k.getBoundingClientRect();k.setStart(n,n.length-1);k.setEnd(n,n.length);const z=k.getBoundingClientRect();
        return [a.left+1,a.top+a.height/2,z.right-1,z.top+z.height/2]})()`);
      await mouse(g, 'mousePressed', x0, y0);
      await mouse(g, 'mouseMoved', x1, y1);
      await mouse(g, 'mouseReleased', x1, y1);
      let falou = false;
      for (let i = 0; i < 12; i++) { await espera(100); falou = falou || await js(g, 'speechSynthesis.speaking'); }
      console.log(alvo, '| selecionado:', await js(g, 'getSelection().toString()'), '| falou:', falou);
      await foto(g, nome);
    }
  } catch (e) {
    console.log('ERRO', e.message);
  }
  cmd('Browser.close').catch(() => {});
  await espera(2000);
  srv.close();
  process.exit(0);
})();
