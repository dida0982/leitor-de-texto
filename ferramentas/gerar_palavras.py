"""Gera palavras.js: palavras típicas do inglês e do português, para detectar o idioma.

Uso: pip install wordfreq spylls ; npm i dictionary-pt dictionary-en
     python gerar_palavras.py <pasta node_modules> <saida palavras.js>

Fortes: muito mais comuns num idioma e inexistentes no dicionário do outro ("house", "casa").
Fracas: mais comuns num idioma, mas existem nos dois ("time", "come", "do"); a página desempata.
"""
import re
import sys
from pathlib import Path
from spylls.hunspell import Dictionary
from wordfreq import get_frequency_dict, zipf_frequency

MINIMO, DIFERENCA, DIFERENCA_FORTE = 2.3, 0.5, 1.8
VALIDA = re.compile(r"^[^\W\d_]+(?:'[^\W\d_]+)?$")

nm, saida = Path(sys.argv[1]), Path(sys.argv[2])
dic = {i: Dictionary.from_files(str(nm / f"dictionary-{i}" / "index")) for i in ("pt", "en")}


def listas(de, outro):
    fortes, fracas = [], []
    for p in get_frequency_dict(de, "large"):
        if not VALIDA.match(p) or (len(p) == 1 and p not in "aeoiàéó"):
            continue
        z = zipf_frequency(p, de, wordlist="large")
        diferenca = z - zipf_frequency(p, outro, wordlist="large")
        if z < MINIMO or diferenca < DIFERENCA:
            continue
        ambigua = diferenca < DIFERENCA_FORTE and dic[outro].lookup(p)
        (fracas if ambigua else fortes).append(p)
    return sorted(fortes), sorted(fracas)


enF, enf = listas("en", "pt")
ptF, ptf = listas("pt", "en")
print({"enFortes": len(enF), "enFracas": len(enf), "ptFortes": len(ptF), "ptFracas": len(ptf)})
corpo = ",\n".join(f'  {n}: "{" ".join(l)}"' for n, l in
                   [("enFortes", enF), ("enFracas", enf), ("ptFortes", ptF), ("ptFracas", ptf)])
saida.write_text("// Gerado por ferramentas/gerar_palavras.py. Dados de frequência: wordfreq (CC BY-SA 4.0).\n"
                 f"globalThis.PALAVRAS = {{\n{corpo}\n}};\n", encoding="utf-8")
