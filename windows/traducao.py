"""Detecta texto em inglês e traduz para o português do Brasil, no próprio computador.

Modelo: Argos Translate en->pt-BR, aberto e gratuito. É baixado uma vez para
%APPDATA%\\LeitorSelecao\\modelo (no Linux, ~/.local/share/leitor-de-texto/modelo)
e depois funciona sem internet.
As listas de palavras são as mesmas da extensão (../palavras.js).

    py traducao.py --baixar            baixa o modelo
    py traducao.py "texto em inglês"   mostra a tradução
"""

import gc
import hashlib
import os
import re
import shutil
import sys
import threading
import time
import urllib.request
import zipfile
from pathlib import Path

PASTA = Path(__file__).resolve().parent
if sys.platform == 'win32':
    DADOS = Path(os.environ.get('APPDATA') or PASTA) / 'LeitorSelecao'
else:
    DADOS = Path(os.environ.get('XDG_DATA_HOME') or Path.home() / '.local/share') / 'leitor-de-texto'
MODELO = DADOS / 'modelo'
URL = 'https://argos-net.com/v1/translate-en_pb-1_9.argosmodel'
SHA256 = '1d1cd5e9540c6b38c258bed002a42d3b311b8a189acb74feaa311ef30d175c5b'

THREADS = 2           # poucos núcleos, para não esquentar o computador
OCIOSO_S = 5 * 60     # sem uso por 5 minutos, tira o modelo da memória
FRASES_POR_VEZ = 8


# ---------------------------------------------------------------------------
# Idioma (mesmas regras de idioma.js)
# ---------------------------------------------------------------------------
_pesos = {}


def _carregar_pesos():
    js = (PASTA.parent / 'palavras.js').read_text(encoding='utf-8')
    valores = {'enFortes': 2, 'enFracas': 1, 'ptFortes': -2, 'ptFracas': -1}
    for nome, lista in re.findall(r'(\w+): "([^"]*)"', js):
        _pesos.update(dict.fromkeys(lista.split(), valores[nome]))


def pontos(texto):
    """Positivo = inglês, negativo = português."""
    if not _pesos:
        _carregar_pesos()
    palavras = re.findall(r"[^\W\d_]+(?:'[^\W\d_]+)*", texto.lower().replace('’', "'"))
    return sum(_pesos.get(p, -2 if re.search('[ãõçáéíóúâêô]', p) else 0) for p in palavras)


def separar(texto):
    """Lista de (é_inglês, frase, separador). Na dúvida, vale o idioma geral do texto e, depois, português."""
    geral = pontos(texto) - 1.5
    contexto = 1.5 if geral > 0 else -1.5
    partes = re.split(r'((?<=[.!?…])\s+|\n+)', texto)
    return [(pontos(f) + contexto > 0, f, partes[i + 1] if i + 1 < len(partes) else '')
            for i, f in ((i, partes[i]) for i in range(0, len(partes), 2))]


# ---------------------------------------------------------------------------
# Modelo
# ---------------------------------------------------------------------------
def modelo_pronto():
    return (MODELO / 'sentencepiece.model').exists() and (MODELO / 'model' / 'model.bin').exists()


def baixar_modelo(progresso=lambda pct: None):
    DADOS.mkdir(parents=True, exist_ok=True)
    zip_, novo = DADOS / 'modelo.zip', DADOS / 'modelo.novo'
    try:
        pedido = urllib.request.Request(URL, headers={'User-Agent': 'leitor-de-texto'})
        soma = hashlib.sha256()
        with urllib.request.urlopen(pedido, timeout=60) as r, open(zip_, 'wb') as f:
            total, lido = int(r.headers.get('Content-Length') or 0), 0
            while bloco := r.read(1 << 18):
                f.write(bloco)
                soma.update(bloco)
                lido += len(bloco)
                if total:
                    progresso(lido * 100 // total)
        if SHA256 and soma.hexdigest() != SHA256:
            raise ValueError('o arquivo do modelo veio diferente do esperado: ' + soma.hexdigest())
        shutil.rmtree(novo, ignore_errors=True)
        with zipfile.ZipFile(zip_) as z:
            for nome in z.namelist():
                rel = nome.partition('/')[2]
                if nome.endswith('/') or not (rel == 'sentencepiece.model' or re.fullmatch(r'model/[\w.-]+', rel)):
                    continue
                destino = novo / rel
                destino.parent.mkdir(parents=True, exist_ok=True)
                with z.open(nome) as origem, open(destino, 'wb') as saida:
                    shutil.copyfileobj(origem, saida)
        shutil.rmtree(MODELO, ignore_errors=True)
        novo.rename(MODELO)
    finally:
        zip_.unlink(missing_ok=True)
        shutil.rmtree(novo, ignore_errors=True)


class _Tradutor:
    def __init__(self):
        self.trava = threading.Lock()
        self.motor = self.sp = self.timer = None

    def _liberar(self):
        with self.trava:
            self.motor = self.sp = None
            gc.collect()

    def traduzir(self, frases):
        with self.trava:
            if self.timer:
                self.timer.cancel()
            if self.motor is None:
                import ctranslate2
                import sentencepiece
                self.sp = sentencepiece.SentencePieceProcessor(model_file=str(MODELO / 'sentencepiece.model'))
                self.motor = ctranslate2.Translator(str(MODELO / 'model'), device='cpu', compute_type='int8',
                                                    inter_threads=1, intra_threads=THREADS)
            saida = self.motor.translate_batch([self.sp.encode(f, out_type=str) for f in frases],
                                               beam_size=4, max_batch_size=FRASES_POR_VEZ, replace_unknowns=True)
            self.timer = threading.Timer(OCIOSO_S, self._liberar)
            self.timer.daemon = True
            self.timer.start()
            return [''.join(r.hypotheses[0]).replace('▁', ' ').strip() for r in saida]


_tradutor = _Tradutor()


def _traduzir_frases(frases):
    # Uma palavra solta sai melhor em minúsculas e sem o ponto final que o modelo às vezes inventa.
    entrada = [f.lower() if re.fullmatch(r"[A-Z][a-z']+", f) else f for f in frases]
    saida = _tradutor.traduzir(entrada)
    return [s.rstrip('.') if not re.search(r'[.!?…]$', f) else s for f, s in zip(frases, saida)]


def para_portugues(texto):
    """Devolve (texto em português, traduziu?). Só mexe nas frases em inglês."""
    partes = separar(texto)
    ingles = [f.strip() for eh, f, _ in partes if eh and f.strip()]
    if not ingles or not modelo_pronto():
        return texto, False
    prontas = iter(_traduzir_frases(ingles))
    return ''.join((next(prontas) if eh and f.strip() else f) + sep for eh, f, sep in partes), True


if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8')
    if '--baixar' in sys.argv:
        if modelo_pronto():
            print('O tradutor já está instalado.')
        else:
            baixar_modelo(lambda p: print(f'\r  Baixando o tradutor: {p}%', end='', flush=True))
            print('\n  Tradutor instalado.')
    else:
        for t in sys.argv[1:]:
            inicio = time.perf_counter()
            r, traduziu = para_portugues(t)
            print(f'{t!r} -> {r!r}  traduziu={traduziu}  {(time.perf_counter() - inicio) * 1000:.0f} ms')
