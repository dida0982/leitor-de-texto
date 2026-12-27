#!/usr/bin/env bash
# Instala o Leitor de Texto no Linux (Kali, Debian, Ubuntu e derivados, com X11).
#   curl -fsSL https://raw.githubusercontent.com/dida0982/leitor-de-texto/main/linux/instalar.sh | bash
# Rodar de novo atualiza. Tudo fica em ~/.local/share/leitor-de-texto.
set -euo pipefail

main() {
  local dados="${XDG_DATA_HOME:-${HOME:?}/.local/share}/leitor-de-texto"
  local app="$dados/app" py="$dados/venv/bin/python" falta=()

  if [ "$(id -u)" = 0 ]; then echo "Rode sem sudo, com o seu usuário normal."; exit 1; fi
  if [ "${XDG_SESSION_TYPE:-x11}" = wayland ]; then
    echo "Aviso: esta sessão usa Wayland. O leitor precisa de X11 (escolha 'Xorg' na tela de login)."
  fi

  echo; echo "[1/5] Conferindo o sistema"
  /usr/bin/python3 -c 'import ensurepip, venv' 2>/dev/null || falta+=(python3-venv)
  /usr/bin/python3 -c 'import gi; gi.require_version("Gtk","3.0"); from gi.repository import Gtk' 2>/dev/null \
    || falta+=(python3-gi gir1.2-gtk-3.0)
  command -v paplay >/dev/null || command -v pw-cat >/dev/null || command -v aplay >/dev/null || falta+=(pulseaudio-utils)
  command -v curl >/dev/null || falta+=(curl)
  if [ ${#falta[@]} -gt 0 ]; then
    echo "  Falta instalar: ${falta[*]} (o sistema vai pedir a sua senha)"
    sudo apt-get update -qq
    sudo apt-get install -y "${falta[@]}"
  fi

  echo "[2/5] Baixando o leitor"
  mkdir -p "$app"
  curl -fsSL https://codeload.github.com/dida0982/leitor-de-texto/tar.gz/refs/heads/main \
    | tar xz -C "$app" --strip-components=1

  echo "[3/5] Preparando a voz e o tradutor (pode demorar alguns minutos)"
  [ -x "$py" ] || /usr/bin/python3 -m venv --system-site-packages "$dados/venv"
  "$py" -m pip install --quiet --disable-pip-version-check --only-binary=:all: -r "$app/linux/requirements.txt"

  echo "[4/5] Baixando a voz brasileira e o tradutor (uma vez só)"
  "$py" "$app/linux/voz.py" --baixar
  "$py" "$app/windows/traducao.py" --baixar

  # Em máquina virtual, o som do sistema fica sem folga e pode picotar.
  local som="${XDG_CONFIG_HOME:-$HOME/.config}/wireplumber/wireplumber.conf.d/51-leitor-de-texto.conf"
  if systemd-detect-virt --quiet --vm 2>/dev/null && command -v wireplumber >/dev/null && [ ! -f "$som" ]; then
    mkdir -p "$(dirname "$som")"
    cat > "$som" <<'FIM'
# Criado pelo Leitor de Texto: folga de som para máquina virtual. Pode apagar para voltar ao padrão.
monitor.alsa.rules = [
  { matches = [ { node.name = "~alsa_output.*" } ]
    actions = { update-props = { api.alsa.headroom = 4096 } } }
]
FIM
    systemctl --user restart wireplumber || true
    sleep 2
  fi

  echo "[5/5] Criando os atalhos"
  local apps="${XDG_DATA_HOME:-$HOME/.local/share}/applications" auto="${XDG_CONFIG_HOME:-$HOME/.config}/autostart"
  mkdir -p "$apps" "$auto"
  cat > "$apps/leitor-de-texto.desktop" <<FIM
[Desktop Entry]
Type=Application
Name=Leitor de Texto
Comment=Lê em voz alta o texto selecionado e traduz do inglês
Exec="$py" "$app/linux/leitor_selecao.py" --mostrar
Icon=$app/icones/icone128.png
Categories=Utility;Accessibility;
FIM
  sed 's/ --mostrar$//' "$apps/leitor-de-texto.desktop" > "$auto/leitor-de-texto.desktop"

  pkill -u "$(id -u)" -f "$app/linux/leitor_selecao.py" 2>/dev/null || true
  sleep 1
  if [ -n "${DISPLAY:-}" ]; then
    setsid "$py" "$app/linux/leitor_selecao.py" --mostrar </dev/null >"$dados/erros.txt" 2>&1 &
    sleep 3
    if pgrep -u "$(id -u)" -f "$app/linux/leitor_selecao.py" >/dev/null; then
      echo; echo "Pronto! O leitor está aberto, perto do relógio. Selecione um texto para ouvir."
    else
      echo; echo "O leitor não abriu. Veja o motivo:"; cat "$dados/erros.txt"; exit 1
    fi
  else
    echo; echo "Pronto! Abra 'Leitor de Texto' no menu de aplicativos."
  fi
}

main "$@"
