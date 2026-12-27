"""Mede se o computador dá conta da voz sem picotar (Linux).

    ~/.local/share/leitor-de-texto/venv/bin/python ~/.local/share/leitor-de-texto/app/ferramentas/medir_som.py

Mostra as pausas do sistema (acima de 20 ms picotam o som) e quantas vezes a
voz é gerada mais rápido do que é falada (precisa ser bem maior que 1).
"""

import sys
import time
from pathlib import Path

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path.home() / '.local/share/leitor-de-texto/app/linux'))
import voz

pausas, antes, fim = [], time.perf_counter(), time.perf_counter() + 8
while antes < fim:
    time.sleep(0.002)
    agora = time.perf_counter()
    pausas.append((agora - antes) * 1000)
    antes = agora
longas = [p for p in pausas if p > 20]
print(f'Pausas acima de 20 ms em 8 s: {len(longas)}   maior: {max(pausas):.0f} ms')

v = voz.Voz()
modelo = v._carregar()
texto = 'O servidor devolveu um erro porque o arquivo não foi encontrado na pasta do projeto.'
list(modelo.synthesize(texto))
inicio = time.perf_counter()
sons = [s for _ in range(3) for s in modelo.synthesize(texto)]
gasto = time.perf_counter() - inicio
fala = sum(len(s.audio_int16_bytes) for s in sons) / 2 / modelo.config.sample_rate
print(f'Voz gerada {fala / gasto:.1f}x mais rápido do que é falada')
