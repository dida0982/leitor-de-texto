"""Testa o programa para Linux de ponta a ponta, com o leitor já aberto.

Mostra frases no terminal, seleciona cada uma com clique triplo (XTEST) e
confere no registro.txt o que o leitor leu.

    ~/.local/share/leitor-de-texto/venv/bin/python testar_linux.py X Y ALTURA

X e Y: posição na tela da primeira linha do terminal. ALTURA: altura de cada linha.
"""

import subprocess
import sys
import time
from pathlib import Path

from Xlib import X, display
from Xlib.ext import xtest

REGISTRO = Path.home() / '.local/share/leitor-de-texto/registro.txt'
FRASES = [
    ('The server returned an error because the file was not found.', True),
    ('Hoje eu aprendi a usar o terminal do Linux.', False),
]
x, y, altura = map(int, sys.argv[1:4])
d = display.Display()

subprocess.run(['clear'])
for frase, _ in FRASES:
    print(frase, flush=True)
time.sleep(1)

certo = 0
for i, (frase, ingles) in enumerate(FRASES):
    antes = REGISTRO.read_text(encoding='utf-8').splitlines()
    xtest.fake_input(d, X.MotionNotify, x=x, y=y + i * altura)
    for _ in range(3):
        xtest.fake_input(d, X.ButtonPress, 1)
        xtest.fake_input(d, X.ButtonRelease, 1)
        d.sync()
        time.sleep(0.08)
    time.sleep(2.5)
    som = subprocess.run(['pgrep', '-x', 'paplay|pw-cat|aplay'], capture_output=True).returncode == 0
    time.sleep(3.5)
    linha = REGISTRO.read_text(encoding='utf-8').splitlines()[-1]
    ok = linha != antes[-1] and ('(traduzido)' in linha) == ingles and som
    certo += ok
    print(f"\n{'OK   ' if ok else 'FALHA'} som={'sim' if som else 'não'}\n  {linha}", flush=True)
print(f'\n{certo} de {len(FRASES)} certos')
sys.exit(certo != len(FRASES))
