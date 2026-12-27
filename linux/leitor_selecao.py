"""Leitor de Seleção para Linux (X11: Kali, Debian, Ubuntu, Mint...).

Fica perto do relógio e lê em voz alta, em português, qualquer texto que você
selecionar em qualquer programa. Se estiver em inglês, já lê traduzido
(../windows/traducao.py, o mesmo tradutor da versão para Windows).

Enquanto lê, aparece uma barra com pausa, volta e avança 5 segundos,
velocidade, volume e parar (barra.py).

Atalhos:
  Esc            para a leitura
  Ctrl+Alt+P     pausa e continua
  Ctrl+Alt+J     liga e desliga a leitura automática
                 (Ctrl+Alt+L, usado no Windows, bloqueia a tela no Kali)

Como pega o texto: no Linux, o que você seleciona vai sozinho para a "seleção
primária". O programa só lê de lá, então não copia nada e não mexe na sua
área de transferência.
"""

import fcntl
import json
import os
import re
import struct
import sys
import threading
import time
from pathlib import Path

sys.dont_write_bytecode = True
PASTA = Path(__file__).resolve().parent
sys.path.insert(0, str(PASTA.parent / 'windows'))

import gi
gi.require_version('Gtk', '3.0')
gi.require_version('Gdk', '3.0')
from gi.repository import Gdk, GdkPixbuf, GLib, Gtk
from Xlib import X, XK, display, error
from Xlib.ext import res, xinput

import traducao
import voz as modulo_voz
from barra import Barra

NOME = 'Leitor de Texto'
DADOS = modulo_voz.DADOS
ARQ_CONFIG = DADOS / 'config.json'
CONFIG_PADRAO = {'ligado': True, 'traduzir': True, 'velocidade': 1.25, 'volume': 100}
VELOCIDADES = [0.75, 1.0, 1.25, 1.5, 1.75, 2.0]
AUTOSTART = Path(os.environ.get('XDG_CONFIG_HOME') or Path.home() / '.config') / 'autostart/leitor-de-texto.desktop'


def ler_config():
    try:
        return {**CONFIG_PADRAO, **json.loads(ARQ_CONFIG.read_text(encoding='utf-8'))}
    except (OSError, ValueError):
        return dict(CONFIG_PADRAO)


def gravar_config():
    DADOS.mkdir(parents=True, exist_ok=True)
    tmp = ARQ_CONFIG.with_suffix('.tmp')
    tmp.write_text(json.dumps(config, ensure_ascii=False, indent=1), encoding='utf-8')
    tmp.replace(ARQ_CONFIG)


config = ler_config()
trava_registro = threading.Lock()


def registrar(linha):
    """Guarda as últimas leituras em registro.txt, para conferir se está funcionando."""
    arq = DADOS / 'registro.txt'
    with trava_registro:
        try:
            linhas = arq.read_text(encoding='utf-8').splitlines()[-49:]
        except OSError:
            linhas = []
        try:
            DADOS.mkdir(parents=True, exist_ok=True)
            arq.touch(mode=0o600)
            arq.write_text('\n'.join(linhas + [time.strftime('%d/%m %H:%M:%S ') + linha]) + '\n', encoding='utf-8')
        except OSError:
            pass


voz = modulo_voz.Voz(ao_errar=lambda e: registrar(f'erro na voz: {e!r}'))
voz.volume = config['volume'] / 100


# ---------------------------------------------------------------------------
# Mouse e teclado (só observa; roda numa thread própria)
# ---------------------------------------------------------------------------
class Entrada(threading.Thread):
    """Avisa quando o mouse ou o Shift é solto, Esc é apertado ou um atalho é usado."""

    def __init__(self, avisar):
        super().__init__(daemon=True)
        self.avisar = avisar
        self.d = display.Display()
        self.raiz = self.d.screen().root
        # A partir da versão 2.1 o servidor avisa que o mouse foi solto mesmo quando outro programa o
        # está usando. O xinput_query_version() da biblioteca pede a 2.0, então o pedido é feito aqui.
        xinput.XIQueryVersion(display=self.d.display, opcode=self.d.display.get_extension_major(xinput.extname),
                              major_version=2, minor_version=2)
        self.raiz.xinput_select_events([(xinput.AllMasterDevices,
                                         xinput.RawButtonPressMask | xinput.RawButtonReleaseMask |
                                         xinput.RawKeyPressMask | xinput.RawKeyReleaseMask)])
        self.shift = {self.tecla('Shift_L'), self.tecla('Shift_R')}
        self.esc = self.tecla('Escape')
        self.atalhos = {self.tecla('p'): 'pausar', self.tecla('j'): 'ligar'}
        for codigo in self.atalhos:
            for extra in (0, X.LockMask, X.Mod2Mask, X.LockMask | X.Mod2Mask):  # Caps Lock e Num Lock
                self.raiz.grab_key(codigo, X.ControlMask | X.Mod1Mask | extra, False, X.GrabModeAsync,
                                   X.GrabModeAsync, onerror=error.CatchError(error.BadAccess))
        self.d.sync()

    def tecla(self, nome):
        return self.d.keysym_to_keycode(XK.string_to_keysym(nome))

    def run(self):
        while True:
            e = self.d.next_event()
            if e.type == X.KeyPress and e.detail in self.atalhos:
                self.avisar(self.atalhos[e.detail])
                continue
            tipo = getattr(e, 'evtype', None)
            if tipo not in (xinput.RawButtonPress, xinput.RawButtonRelease, xinput.RawKeyPress, xinput.RawKeyRelease):
                continue
            detalhe = struct.unpack_from('=HII', e.data)[2]  # aparelho, hora, botão ou tecla
            if tipo in (xinput.RawButtonPress, xinput.RawButtonRelease):
                if detalhe == 1:
                    self.avisar('apertou' if tipo == xinput.RawButtonPress else 'soltou')
            elif detalhe in self.shift:
                self.avisar('shift_apertou' if tipo == xinput.RawKeyPress else 'shift_soltou')
            elif detalhe == self.esc and tipo == xinput.RawKeyPress:
                self.avisar('esc')


# ---------------------------------------------------------------------------
# De quem é a seleção
# ---------------------------------------------------------------------------
# Programas que põem texto na seleção sem a pessoa selecionar nada: a ponte com o Windows das
# máquinas virtuais e os históricos de área de transferência.
NAO_LER_DE = {'segundo plano', 'VBoxClient', 'vmtoolsd', 'spice-vdagent', 'xfce4-clipman',
              'clipit', 'parcellite', 'copyq', 'klipper'}


class DonoDaSelecao:
    def __init__(self):
        self.d = display.Display()
        self.primaria = self.d.intern_atom('PRIMARY')

    def programa(self):
        try:
            janela = self.d.get_selection_owner(self.primaria)
            if not janela:
                return ''
            for r in self.d.res_query_client_ids([{'client': janela.id, 'mask': res.LocalClientPIDMask}]).ids:
                if r.value:
                    comando = Path(f'/proc/{r.value[0]}/comm')
                    # O processo já saiu: é um serviço de fundo, não um programa com janela.
                    return comando.read_text().strip() if comando.exists() else 'segundo plano'
        except Exception:
            pass
        return ''


# ---------------------------------------------------------------------------
# Programa
# ---------------------------------------------------------------------------
def limpar(texto):
    texto = re.sub(r'[ \t\u00a0]+', ' ', texto.replace('\r', ''))
    return re.sub(r'\n{2,}', '\n\n', texto).strip()[:20000]


class Leitor:
    def __init__(self):
        self.apertado = self.shift = self.mudou = False
        self.soltou = -10.0
        self.ultimo_clique = -10.0
        self.cliques = 0
        self.espera = None
        self.ultimo = ('', -10.0)
        self.dono = DonoDaSelecao()
        self.barra = Barra(self, voz, config)
        self.numero = 0  # a tradução de uma seleção antiga não fala por cima da nova

        self.selecao = Gtk.Clipboard.get(Gdk.SELECTION_PRIMARY)
        self.selecao.connect('owner-change', self.selecao_mudou)
        Entrada(lambda acao: GLib.idle_add(self.na_entrada, acao)).start()

        self.icone = Gtk.StatusIcon()
        self.icone.connect('activate', lambda _: self.abrir_menu(1, Gtk.get_current_event_time()))
        self.icone.connect('popup-menu', lambda _, botao, hora: self.abrir_menu(botao, hora))
        self.menu = None
        self.atualizar_icone()

    # --- seleção ---
    def selecao_mudou(self, *_):
        # Só vale o que a pessoa selecionou aqui. Sem mouse nem Shift, é outro programa mexendo na
        # seleção (o VirtualBox faz isso quando se copia algo no Windows).
        if self.apertado or self.shift:
            self.mudou = True
        elif time.monotonic() - self.soltou < 1:
            self.agendar(150)

    def na_entrada(self, acao):
        agora = time.monotonic()
        if acao == 'apertou':
            self.apertado = True
            self.mudou = False
            self.cancelar_espera()
            self.cliques = self.cliques + 1 if agora - self.ultimo_clique < 0.5 else 1
            self.ultimo_clique = agora
        elif acao in ('soltou', 'shift_soltou'):
            if acao == 'soltou':
                self.apertado = False
            else:
                self.shift = False
                self.cliques = 0
            self.soltou = agora
            if self.mudou and not self.apertado:
                self.agendar(150)
        elif acao == 'shift_apertou':
            self.shift = True
        elif acao == 'esc':
            self.parar()
        elif acao == 'pausar':
            voz.pausar()
        elif acao == 'ligar':
            self.alternar('ligado')
        return False

    def agendar(self, ms):
        self.cancelar_espera()
        if self.cliques >= 2:
            ms = max(ms, 450)  # um clique duplo pode virar triplo
        self.espera = GLib.timeout_add(ms, self.pegar)

    def cancelar_espera(self):
        if self.espera:
            GLib.source_remove(self.espera)
            self.espera = None

    def pegar(self):
        self.espera = None
        self.mudou = False
        if config['ligado']:
            programa = self.dono.programa()
            if programa in NAO_LER_DE:
                registrar(f'ignorado: texto de {programa}')
            else:
                self.selecao.request_text(self.recebeu)
        return False

    def recebeu(self, _selecao, texto, *_):
        texto = limpar(texto or '')
        agora = time.monotonic()
        if not re.search(r'\w', texto) or (texto == self.ultimo[0] and agora - self.ultimo[1] < 2):
            return
        self.ultimo = (texto, agora)
        self.numero += 1
        voz.parar()
        threading.Thread(target=self.ler, args=(self.numero, texto), daemon=True).start()

    def ler(self, numero, texto):
        traduziu = False
        if config['traduzir']:
            try:
                texto, traduziu = traducao.para_portugues(texto)
            except Exception as e:  # sem tradução, lê o original
                registrar(f'erro ao traduzir: {e!r}')
        if numero != self.numero:
            return
        voz.falar(texto, config['velocidade'])
        GLib.idle_add(self.barra.mostrar, texto if traduziu else '')
        registrar(f"{'(traduzido) ' if traduziu else ''}{texto[:80]!r}")

    def parar(self):
        self.numero += 1  # cancela também uma tradução em andamento
        voz.parar()

    # --- ícone e menu ---
    def atualizar_icone(self):
        imagem = GdkPixbuf.Pixbuf.new_from_file(str(PASTA.parent / 'icones/icone48.png'))
        if not config['ligado']:
            imagem.saturate_and_pixelate(imagem, 0.0, False)
        self.icone.set_from_pixbuf(imagem)
        self.icone.set_tooltip_text(NOME + (' (lendo seleções)' if config['ligado'] else ' (desligado)'))

    def alternar(self, opcao):
        config[opcao] = not config[opcao]
        gravar_config()
        if opcao == 'ligado' and not config['ligado']:
            self.parar()
        self.atualizar_icone()

    def mudar_velocidade(self, valor):
        config['velocidade'] = valor
        gravar_config()
        voz.mudar_velocidade(valor)

    def mudar_volume(self, valor):
        config['volume'] = valor
        gravar_config()
        voz.volume = valor / 100

    def alternar_inicio(self):
        if AUTOSTART.exists():
            AUTOSTART.unlink()
        else:
            AUTOSTART.parent.mkdir(parents=True, exist_ok=True)
            AUTOSTART.write_text(f'[Desktop Entry]\nType=Application\nName={NOME}\n'
                                 f'Exec="{sys.executable}" "{PASTA / "leitor_selecao.py"}"\n', encoding='utf-8')

    def abrir_menu(self, botao, hora):
        m = self.menu = Gtk.Menu()

        def item(rotulo, fazer, marcado=None, onde=m, radio=False):
            if marcado is None:
                i = Gtk.MenuItem(label=rotulo)
            else:
                i = Gtk.CheckMenuItem(label=rotulo, active=marcado, draw_as_radio=radio)
            i.connect('activate', lambda _: fazer())
            onde.append(i)

        item('Ler ao selecionar (Ctrl+Alt+J)', lambda: self.alternar('ligado'), config['ligado'])
        item('Pausar / continuar (Ctrl+Alt+P)', voz.pausar)
        item('Parar a leitura (Esc)', self.parar)
        m.append(Gtk.SeparatorMenuItem())
        sub, pai = Gtk.Menu(), Gtk.MenuItem(label='Velocidade')
        for v in VELOCIDADES:
            item(f'{v:g}x'.replace('.', ','), lambda v=v: self.mudar_velocidade(v), config['velocidade'] == v, sub, True)
        pai.set_submenu(sub)
        m.append(pai)
        sub2, pai2 = Gtk.Menu(), Gtk.MenuItem(label='Volume')
        for v in (100, 80, 60, 40, 20):
            item(f'{v}%', lambda v=v: self.mudar_volume(v), config['volume'] == v, sub2, True)
        pai2.set_submenu(sub2)
        m.append(pai2)
        item('Traduzir inglês para português', lambda: self.alternar('traduzir'), config['traduzir'])
        item('Abrir ao ligar o computador', self.alternar_inicio, AUTOSTART.exists())
        m.append(Gtk.SeparatorMenuItem())
        item('Sair', Gtk.main_quit)
        m.show_all()
        m.popup(None, None, None, None, botao, hora)


def main():
    if Gdk.Display.get_default() is None:
        sys.exit('Abra o leitor dentro da área de trabalho, não por SSH.')
    DADOS.mkdir(parents=True, exist_ok=True)
    unica = open(DADOS / 'aberto.lock', 'w')
    try:
        fcntl.flock(unica, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError:
        print('O leitor já está aberto.')
        return
    leitor = Leitor()
    if '--mostrar' in sys.argv:
        voz.falar('Leitor de texto ligado. Selecione um texto em qualquer programa para eu ler.', config['velocidade'])
        leitor.barra.mostrar('')
    registrar('leitor aberto')
    Gtk.main()
    leitor.parar()


if __name__ == '__main__':
    main()
