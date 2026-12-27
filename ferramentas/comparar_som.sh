#!/usr/bin/env bash
# Compara ajustes de som do PipeWire e conta as falhas (xruns) de cada um enquanto a voz fala.
# Uso: bash comparar_som.sh        No fim, deixa como estava.
set -u
base="$HOME/.local/share/leitor-de-texto"
conf="$HOME/.config/wireplumber/wireplumber.conf.d/51-leitor-de-texto.conf"
frase='Esta é uma frase bem comprida, para testar se o som está saindo liso, sem nenhuma travada, do começo até o fim da leitura. Agora vem outra frase, para continuar o teste por mais alguns segundos, com calma. E uma última, para terminar.'
mkdir -p "$(dirname "$conf")"
[ -f "$conf" ] && cp "$conf" /tmp/som-antes.conf

testar() {  # nome, propriedades
  if [ -n "$2" ]; then
    printf 'monitor.alsa.rules = [\n  { matches = [ { node.name = "~alsa_output.*" } ]\n    actions = { update-props = { %s } } }\n]\n' "$2" > "$conf"
  else
    rm -f "$conf"
  fi
  systemctl --user restart wireplumber; sleep 3
  "$base/venv/bin/python" "$base/app/linux/voz.py" "$frase" & local voz=$!
  sleep 3; local a; a=$(falhas)
  sleep 8; local b; b=$(falhas)
  wait "$voz"
  echo "$1: falhas no início=${a:-?}  8 s depois=${b:-?}"
}
falhas() { pw-top -b -n 2 | awk '$1=="R" && /alsa_output/ {e=$9} END {print e}'; }

echo "$(wireplumber --version | tail -1)   virtual: $(systemd-detect-virt)"; grep -m1 '\[' /proc/asound/cards
testar "padrão            " ""
testar "folga 4096        " "api.alsa.headroom = 4096"
testar "folga 8192        " "api.alsa.headroom = 8192"
testar "sem tsched        " "api.alsa.disable-tsched = true, api.alsa.period-size = 1024, api.alsa.period-num = 8"
testar "sem tsched + folga" "api.alsa.disable-tsched = true, api.alsa.period-size = 1024, api.alsa.period-num = 16, api.alsa.headroom = 4096"

if [ -f /tmp/som-antes.conf ]; then mv /tmp/som-antes.conf "$conf"; else rm -f "$conf"; fi
systemctl --user restart wireplumber
echo fim
