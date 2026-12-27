"""Voz em português do Brasil, no próprio computador (Piper, voz "faber").

A voz é baixada uma vez (cerca de 63 MB) e depois funciona sem internet.

    python voz.py --baixar          baixa a voz
    python voz.py "Olá, mundo"      fala o texto
"""

import fcntl
import gc
import hashlib
import json
import os
import queue
import re
import shutil
import subprocess
import sys
import threading
import time
import urllib.request
from pathlib import Path

DADOS = Path(os.environ.get('XDG_DATA_HOME') or Path.home() / '.local/share') / 'leitor-de-texto'
VOZ = DADOS / 'voz' / 'pt_BR-faber-medium.onnx'
URL = 'https://huggingface.co/rhasspy/piper-voices/resolve/6992629d6fdfcf57cbf19cae34e747a532a390f6/pt/pt_BR/faber/medium/pt_BR-faber-medium.onnx'
SHA256 = '75e913eb463db0b6ac7ddf68d3e4c9ac19ace36dc3b710a81039b448352b8ffc'

THREADS = 2        # poucos núcleos, para não esquentar o computador
OCIOSO_S = 5 * 60  # sem uso por 5 minutos, tira a voz da memória
FOLGA_MS = 500     # som guardado à frente: evita picotar, principalmente em máquina virtual
F_SETPIPE_SZ = 1031


def voz_pronta():
    return VOZ.exists() and Path(f'{VOZ}.json').exists()


def baixar_voz(progresso=lambda pct: None):
    VOZ.parent.mkdir(parents=True, exist_ok=True)
    for url, destino, sha in ((f'{URL}.json', Path(f'{VOZ}.json'), None), (URL, VOZ, SHA256)):
        tmp = destino.with_name(destino.name + '.tmp')
        soma = hashlib.sha256()
        try:
            pedido = urllib.request.Request(url, headers={'User-Agent': 'leitor-de-texto'})
            with urllib.request.urlopen(pedido, timeout=60) as r, open(tmp, 'wb') as f:
                total, lido = int(r.headers.get('Content-Length') or 0), 0
                while bloco := r.read(1 << 18):
                    f.write(bloco)
                    soma.update(bloco)
                    lido += len(bloco)
                    if total and sha:
                        progresso(lido * 100 // total)
            if sha and soma.hexdigest() != sha:
                raise ValueError('o arquivo da voz veio diferente do esperado: ' + soma.hexdigest())
            tmp.replace(destino)
        finally:
            tmp.unlink(missing_ok=True)


def comando_de_som(taxa):
    """Programa que toca o som: PulseAudio, PipeWire ou ALSA, o que houver."""
    if shutil.which('paplay'):
        return ['paplay', '--raw', '--format=s16le', f'--rate={taxa}', '--channels=1', f'--latency-msec={FOLGA_MS}',
                '--client-name=Leitor de Texto']
    if shutil.which('pw-cat'):
        return ['pw-cat', '--playback', '--raw', '--format=s16', f'--rate={taxa}', '--channels=1',
                f'--latency={FOLGA_MS}ms', '-']
    if shutil.which('aplay'):
        return ['aplay', '-q', '-t', 'raw', '-f', 'S16_LE', '-r', str(taxa), '-c', '1', f'--buffer-time={FOLGA_MS * 1000}']
    raise RuntimeError('nenhum programa de som encontrado (paplay, pw-cat ou aplay)')


def em_trechos(texto, limite=250):
    """Divide em frases curtas: a primeira começa a tocar logo e parar é imediato."""
    for frase in re.split(r'(?<=[.!?…:;])\s+|\n+', texto):
        frase = frase.strip()
        while len(frase) > limite:
            corte = frase.rfind(', ', 0, limite) + 1
            if corte <= 0:
                corte = frase.rfind(' ', 0, limite)
            if corte <= 0:
                corte = limite
            yield frase[:corte].strip()
            frase = frase[corte:].strip()
        if re.search(r'\w', frase):
            yield frase


def _piper():
    try:
        from piper_tts.config import PiperConfig, SynthesisConfig
        from piper_tts.voice import PiperVoice
    except ImportError:  # versões antigas
        from piper.config import PiperConfig, SynthesisConfig
        from piper.voice import PiperVoice
    return PiperVoice, PiperConfig, SynthesisConfig


class Voz:
    def __init__(self, ao_errar=lambda e: None):
        self.pedidos = queue.Queue()
        self.numero = 0  # muda a cada pedido: o que for de um número antigo é descartado
        self.lendo = False
        self.livre = threading.Event()  # desligado = pausado
        self.livre.set()
        self.ao_errar = ao_errar
        self.modelo = None
        threading.Thread(target=self._laco, daemon=True).start()

    # Comandos (podem vir de qualquer thread)
    def falar(self, texto, velocidade=1.0):
        self.numero += 1
        self.livre.set()
        self.lendo = True
        self.pedidos.put((self.numero, texto, velocidade))

    def parar(self):
        self.numero += 1
        self.lendo = False
        self.livre.set()

    def pausar(self):
        if not self.livre.is_set():
            self.livre.set()
        elif self.lendo:
            self.livre.clear()

    # Trabalho
    def _carregar(self):
        if self.modelo is None:
            import onnxruntime
            PiperVoice, PiperConfig, _ = _piper()
            opcoes = onnxruntime.SessionOptions()
            opcoes.intra_op_num_threads = THREADS
            opcoes.inter_op_num_threads = 1
            sessao = onnxruntime.InferenceSession(str(VOZ), sess_options=opcoes, providers=['CPUExecutionProvider'])
            config = PiperConfig.from_dict(json.loads(Path(f'{VOZ}.json').read_text(encoding='utf-8')))
            self.modelo = PiperVoice(session=sessao, config=config)
        return self.modelo

    def _laco(self):
        while True:
            try:
                numero, texto, velocidade = self.pedidos.get(timeout=OCIOSO_S)
            except queue.Empty:
                self.modelo = None
                gc.collect()
                continue
            if numero != self.numero:
                continue
            try:
                self._ler(numero, texto, velocidade)
            except Exception as e:
                if numero == self.numero:
                    self.ao_errar(e)
            if numero == self.numero:
                self.lendo = False

    def _ler(self, numero, texto, velocidade):
        modelo = self._carregar()
        taxa = modelo.config.sample_rate
        ajuste = _piper()[2](length_scale=1 / velocidade)
        sons = queue.Queue(maxsize=2)  # prepara no máximo 2 sons à frente

        def por(item):
            while numero == self.numero:
                try:
                    return sons.put(item, timeout=0.1)
                except queue.Full:
                    pass

        def gerar():
            try:
                for trecho in em_trechos(texto):
                    for som in modelo.synthesize(trecho, ajuste):
                        # respiro entre as frases
                        por(som.audio_int16_bytes + bytes(2 * int(taxa * 0.18 / velocidade)))
                        if numero != self.numero:
                            return
            except Exception as e:
                self.ao_errar(e)
            finally:
                por(None)

        gerador = threading.Thread(target=gerar, daemon=True)
        gerador.start()
        tocador = None  # só abre quando já há som pronto, para não começar engasgando
        pedaco = 2 * (taxa // 20)  # 50 ms
        try:
            while numero == self.numero:
                try:
                    som = sons.get(timeout=0.1)
                except queue.Empty:
                    continue
                if som is None:
                    if tocador is None:
                        break
                    tocador.stdin.close()
                    while tocador.poll() is None and numero == self.numero:
                        time.sleep(0.03)
                    break
                if tocador is None:
                    tocador = subprocess.Popen(comando_de_som(taxa), stdin=subprocess.PIPE, stderr=subprocess.DEVNULL)
                    try:
                        fcntl.fcntl(tocador.stdin, F_SETPIPE_SZ, 16384)  # cerca de 0,4 s
                    except OSError:
                        pass
                for i in range(0, len(som), pedaco):
                    self.livre.wait()
                    if numero != self.numero:
                        break
                    tocador.stdin.write(som[i:i + pedaco])
                    tocador.stdin.flush()
        finally:
            if tocador:
                if tocador.poll() is None:
                    tocador.kill()
                tocador.wait()


if __name__ == '__main__':
    if '--baixar' in sys.argv:
        if voz_pronta():
            print('  A voz já está instalada.')
        else:
            baixar_voz(lambda p: print(f'\r  Baixando a voz: {p}%', end='', flush=True))
            print('\n  Voz instalada.')
    else:
        voz = Voz(ao_errar=lambda e: print('erro:', repr(e)))
        voz.falar(' '.join(sys.argv[1:]) or 'Olá! Eu sou a voz do leitor de texto.')
        while voz.lendo:
            time.sleep(0.05)
