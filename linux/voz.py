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
FOLGA_MS = 500     # som guardado dentro do sistema de som
RESERVA_S = 2.5    # som entregue à frente: a voz não picota se o computador parar por um instante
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
    """Fala em segundo plano. Os comandos podem vir de qualquer thread e valem na hora."""

    def __init__(self, ao_errar=lambda e: None):
        self.pedidos = queue.Queue()
        self.acoes = queue.Queue()
        self.numero = 0  # muda a cada pedido: o que for de um número antigo é descartado
        self.lendo = False
        self.pausado = False
        self.volume = 1.0
        self.ao_errar = ao_errar
        self.modelo = None
        threading.Thread(target=self._laco, daemon=True).start()

    # Comandos
    def falar(self, texto, velocidade=1.0):
        self.numero += 1
        self.pausado = False
        self.lendo = True
        self.pedidos.put((self.numero, texto, velocidade))

    def parar(self):
        self.numero += 1
        self.lendo = self.pausado = False

    def pausar(self):
        if self.lendo:
            self.pausado = not self.pausado

    def pular(self, segundos):
        if self.lendo:
            self.acoes.put((self.numero, 'pular', segundos))

    def mudar_velocidade(self, velocidade):
        if self.lendo:
            self.acoes.put((self.numero, 'velocidade', velocidade))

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
                _Leitura(self, numero, texto, velocidade).tocar()
            except Exception as e:
                if numero == self.numero:
                    self.ao_errar(e)
            if numero == self.numero:
                self.lendo = self.pausado = False


class _Leitura:
    """Uma leitura: gera cada trecho pouco antes de precisar e toca, podendo pular e pausar."""

    def __init__(self, voz, numero, texto, velocidade):
        self.voz, self.numero, self.velocidade = voz, numero, velocidade
        self.modelo = voz._carregar()
        self.taxa = self.modelo.config.sample_rate
        self.trechos = list(em_trechos(texto))
        self.sons = {}     # trecho -> som pronto
        self.i = self.pos = 0  # trecho e byte que vão para o tocador
        self.falta = 0     # trecho de que se precisa agora
        self.tocador = None
        self.fim = 0.0     # quando acaba o som já entregue ao tocador
        self.volume = voz.volume
        self.erro = None
        self.acabou = False

    def valendo(self):
        return self.numero == self.voz.numero and self.erro is None and not self.acabou

    # --- gerar ---
    def _gerar(self):
        Ajuste = _piper()[2]
        try:
            while self.valendo():
                quero = [k for k in range(self.falta, min(self.falta + 3, len(self.trechos))) if k not in self.sons]
                if not quero:
                    time.sleep(0.03)
                    continue
                v = self.velocidade
                som = b''.join(s.audio_int16_bytes for s in
                               self.modelo.synthesize(self.trechos[quero[0]], Ajuste(length_scale=1 / v)))
                som += bytes(2 * int(self.taxa * 0.18 / v))  # respiro entre as frases
                if v == self.velocidade:
                    self.sons[quero[0]] = som
        except Exception as e:
            self.erro = e

    def _som(self, k):
        self.falta = k
        while k not in self.sons and self.valendo():
            time.sleep(0.01)
        return self.sons.get(k, b'')

    # --- tocador ---
    def _abrir(self):
        self.tocador = subprocess.Popen(comando_de_som(self.taxa), stdin=subprocess.PIPE, stderr=subprocess.DEVNULL)
        try:
            fcntl.fcntl(self.tocador.stdin, F_SETPIPE_SZ, 1 << 18)  # cabe a reserva inteira
        except OSError:
            pass
        self.fim = 0.0

    def _fechar(self):
        """Corta o som na hora e volta para o ponto que estava sendo ouvido."""
        if not self.tocador:
            return
        if self.tocador.poll() is None:
            self.tocador.kill()
        self.tocador.wait()
        try:
            self.tocador.stdin.close()
        except OSError:
            pass
        self.tocador = None
        nao_ouvido = max(0.0, self.fim - time.monotonic())
        self._andar(-2 * int(nao_ouvido * self.taxa))

    def _andar(self, n):
        self.pos += n
        while self.pos < 0 and self.i > 0:
            self.i -= 1
            self.pos += len(self._som(self.i))
        self.pos = max(0, self.pos)
        while self.i < len(self.trechos) and self.pos >= len(self._som(self.i)):
            if not self.valendo():
                return
            self.pos -= len(self.sons[self.i])
            self.i += 1
        if self.i >= len(self.trechos):
            self.pos = 0

    def _acoes(self):
        if self.volume != self.voz.volume:  # o som já entregue tem o volume antigo
            self._fechar()
            self.volume = self.voz.volume
        while True:
            try:
                numero, acao, valor = self.voz.acoes.get_nowait()
            except queue.Empty:
                return
            if numero != self.numero:
                continue
            self._fechar()
            if acao == 'pular':
                self._andar(2 * int(valor * self.taxa))
            elif valor != self.velocidade:
                parte = self.pos / max(1, len(self._som(self.i))) if self.i < len(self.trechos) else 0
                self.velocidade = valor
                self.sons.clear()
                if self.i < len(self.trechos):
                    self.pos = 2 * int(len(self._som(self.i)) * parte / 2)

    def _volume(self, som):
        if self.volume >= 1:
            return som
        import numpy
        return (numpy.frombuffer(som, '<i2') * self.volume).astype('<i2').tobytes()

    def tocar(self):
        gerador = threading.Thread(target=self._gerar, daemon=True)
        gerador.start()
        pedaco = 2 * (self.taxa // 20)  # 50 ms
        try:
            while self.valendo():
                self._acoes()
                if self.voz.pausado:
                    self._fechar()
                    time.sleep(0.03)
                elif self.i >= len(self.trechos):
                    if not self.tocador or self.tocador.poll() is not None:
                        break
                    if not self.tocador.stdin.closed:
                        self.tocador.stdin.close()
                    time.sleep(0.03)
                else:
                    self.falta = self.i
                    som = self.sons.get(self.i)
                    if som is None:
                        time.sleep(0.01)
                        continue
                    if self.pos >= len(som):
                        self.i, self.pos = self.i + 1, 0
                        continue
                    if not self.tocador:
                        self._abrir()
                    elif self.fim - time.monotonic() > RESERVA_S:
                        time.sleep(0.02)
                        continue
                    parte = som[self.pos:self.pos + pedaco]
                    self.tocador.stdin.write(self._volume(parte))
                    self.tocador.stdin.flush()
                    self.pos += len(parte)
                    self.fim = max(self.fim, time.monotonic() + 0.2) + len(parte) / 2 / self.taxa
            if self.erro:
                raise self.erro
        finally:
            if self.tocador:
                if self.tocador.poll() is None:
                    self.tocador.kill()
                self.tocador.wait()
            self.acabou = True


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
