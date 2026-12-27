"""Leitor de Seleção para o Windows.

Fica perto do relógio do Windows e lê em voz alta, em português, qualquer
texto que você selecionar em qualquer programa (Word, WhatsApp, VS Code,
painel do Claude, PDF, Bloco de Notas...). Você seleciona com o mouse,
solta o botão e a leitura começa. Também lê seleções feitas com Shift e
as setas do teclado.

Se o texto estiver em inglês, já lê traduzido para o português (traducao.py).

No Chrome ele fica quieto por padrão, porque a extensão Leitor de Texto já
faz o mesmo lá (dá para ligar no menu do ícone).

Atalhos:
  Esc            para a leitura (só enquanto está lendo)
  Ctrl+Alt+P     pausa e continua
  Ctrl+Alt+L     liga e desliga a leitura automática

Como pega o texto: manda Ctrl+Insert (o "copiar" que não interrompe
programas no terminal, ao contrário do Ctrl+C), lê a área de transferência
e devolve o que estava nela antes.
"""

import sys
sys.dont_write_bytecode = True  # sem __pycache__: o Chrome recusa pastas que começam com "_"

import ctypes
import ctypes.wintypes as wt
import json
import os
import queue
import re
import subprocess
import threading
import time

import pystray
import pythoncom
import win32clipboard
import win32com.client
from PIL import Image, ImageDraw
from pynput import keyboard, mouse

import traducao

NOME = 'Leitor de Seleção'
PASTA = os.path.dirname(os.path.abspath(__file__))
DADOS = os.path.join(os.environ.get('APPDATA') or PASTA, 'LeitorSelecao')
ARQ_CONFIG = os.path.join(DADOS, 'config.json')

CONFIG_PADRAO = {
    'ligado': True,
    'traduzir': True,
    'velocidade': 1.25,
    'ler_no_chrome': False,
}
# Velocidade mostrada -> taxa do SAPI (-10 a 10)
TAXAS = {0.75: -3, 1.0: 0, 1.25: 2, 1.5: 4, 1.75: 5, 2.0: 7}

# Programas em que o leitor não age
IGNORAR_SEMPRE = {
    'explorer.exe',      # Área de Trabalho e pastas: Ctrl+Insert copiaria arquivos
    'virtualboxvm.exe',  # máquina virtual: lá dentro quem lê é a versão para Linux
}
NAVEGADOR_COM_EXTENSAO = {'chrome.exe'}

user32 = ctypes.windll.user32
kernel32 = ctypes.windll.kernel32


# ---------------------------------------------------------------------------
# Configuração
# ---------------------------------------------------------------------------
def ler_config():
    try:
        with open(ARQ_CONFIG, encoding='utf-8') as f:
            dados = json.load(f)
    except (OSError, ValueError):
        dados = {}
    return {**CONFIG_PADRAO, **dados}


def gravar_config(cfg):
    os.makedirs(DADOS, exist_ok=True)
    tmp = ARQ_CONFIG + '.tmp'
    with open(tmp, 'w', encoding='utf-8') as f:
        json.dump(cfg, f, ensure_ascii=False, indent=1)
    os.replace(tmp, ARQ_CONFIG)


config = ler_config()


# ---------------------------------------------------------------------------
# Iniciar com o Windows (atalho na pasta Inicializar)
# ---------------------------------------------------------------------------
def caminho_inicializar():
    return os.path.join(os.environ.get('APPDATA', ''), r'Microsoft\Windows\Start Menu\Programs\Startup',
                        'Leitor de Selecao.lnk')


def inicia_com_windows():
    return os.path.exists(caminho_inicializar())


def definir_inicio_com_windows(ligar):
    lnk = caminho_inicializar()
    if not ligar:
        if os.path.exists(lnk):
            os.remove(lnk)
        return
    pythonw = os.path.join(os.path.dirname(sys.executable), 'pythonw.exe')
    if not os.path.exists(pythonw):
        pythonw = sys.executable
    comando = (
        "$s=(New-Object -ComObject WScript.Shell).CreateShortcut($env:LNK);"
        "$s.TargetPath=$env:ALVO;$s.Arguments='\"'+$env:SCRIPT+'\"';"
        "$s.WorkingDirectory=$env:PASTA;$s.Save()"
    )
    env = dict(os.environ, LNK=lnk, ALVO=pythonw, SCRIPT=os.path.abspath(__file__), PASTA=PASTA)
    subprocess.run(['powershell', '-NoProfile', '-Command', comando], env=env,
                   creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0), check=False)


# ---------------------------------------------------------------------------
# Janela em foco
# ---------------------------------------------------------------------------
def programa_em_foco():
    hwnd = user32.GetForegroundWindow()
    if not hwnd:
        return ''
    pid = wt.DWORD()
    user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
    h = kernel32.OpenProcess(0x1000, False, pid.value)  # PROCESS_QUERY_LIMITED_INFORMATION
    if not h:
        return ''
    try:
        buf = ctypes.create_unicode_buffer(1024)
        tam = wt.DWORD(1024)
        if kernel32.QueryFullProcessImageNameW(h, 0, buf, ctypes.byref(tam)):
            return os.path.basename(buf.value).lower()
        return ''
    finally:
        kernel32.CloseHandle(h)


def deve_ignorar():
    prog = programa_em_foco()
    if prog in IGNORAR_SEMPRE:
        return True
    if prog in NAVEGADOR_COM_EXTENSAO and not config['ler_no_chrome']:
        return True
    return False


# ---------------------------------------------------------------------------
# Voz (SAPI do Windows, numa thread própria por causa do COM)
# ---------------------------------------------------------------------------
class Voz:
    ASSINCRONO = 1
    LIMPAR_FILA = 2

    def __init__(self):
        self.pedidos = queue.Queue()
        self.lendo = False
        self.pausado = False
        threading.Thread(target=self._rodar, daemon=True).start()

    def _rodar(self):
        pythoncom.CoInitialize()
        voz = win32com.client.Dispatch('SAPI.SpVoice')
        for token in voz.GetVoices():
            if 'pt-BR' in token.GetDescription() or 'Portug' in token.GetDescription():
                voz.Voice = token
                break
        while True:
            try:
                acao, arg = self.pedidos.get(timeout=0.15)
            except queue.Empty:
                # 2 = SRSEIsSpeaking
                self.lendo = voz.Status.RunningState == 2 or self.pausado
                continue
            if acao == 'falar':
                if self.pausado:
                    voz.Resume()
                    self.pausado = False
                voz.Rate = TAXAS.get(config['velocidade'], 0)
                voz.Speak(arg, self.ASSINCRONO | self.LIMPAR_FILA)
                self.lendo = True
            elif acao == 'parar':
                if self.pausado:
                    voz.Resume()
                    self.pausado = False
                voz.Speak('', self.ASSINCRONO | self.LIMPAR_FILA)
                self.lendo = False
            elif acao == 'pausar':
                if self.pausado:
                    voz.Resume()
                    self.pausado = False
                elif voz.Status.RunningState == 2:
                    voz.Pause()
                    self.pausado = True

    def falar(self, texto):
        self.pedidos.put(('falar', texto))

    def parar(self):
        self.pedidos.put(('parar', None))

    def pausar(self):
        self.pedidos.put(('pausar', None))


voz = Voz()


# ---------------------------------------------------------------------------
# Área de transferência
# ---------------------------------------------------------------------------
def abrir_area():
    for _ in range(20):
        try:
            win32clipboard.OpenClipboard()
            return True
        except Exception:
            time.sleep(0.02)
    return False


def guardar_area():
    """Copia o que está na área de transferência, para devolver depois."""
    guardado = []
    if not abrir_area():
        return None
    try:
        fmt = win32clipboard.EnumClipboardFormats(0)
        while fmt:
            try:
                dado = win32clipboard.GetClipboardData(fmt)
                if not isinstance(dado, int):  # handles (bitmaps) não dá para repor
                    guardado.append((fmt, dado))
            except Exception:
                pass
            fmt = win32clipboard.EnumClipboardFormats(fmt)
    finally:
        win32clipboard.CloseClipboard()
    return guardado


def repor_area(guardado):
    if guardado is None or not abrir_area():
        return
    try:
        win32clipboard.EmptyClipboard()
        for fmt, dado in guardado:
            try:
                win32clipboard.SetClipboardData(fmt, dado)
            except Exception:
                pass
    finally:
        win32clipboard.CloseClipboard()


def texto_da_area():
    if not abrir_area():
        return ''
    try:
        if win32clipboard.IsClipboardFormatAvailable(win32clipboard.CF_UNICODETEXT):
            return win32clipboard.GetClipboardData(win32clipboard.CF_UNICODETEXT) or ''
        return ''
    finally:
        win32clipboard.CloseClipboard()


# ---------------------------------------------------------------------------
# Pegar a seleção e ler
# ---------------------------------------------------------------------------
teclado_falso = keyboard.Controller()
trava = threading.Lock()
ultimo = {'texto': '', 'quando': 0.0}
leitura = {'numero': 0}  # a tradução de uma seleção antiga não fala por cima da nova
estado = {'copiando': False}

VK = {'shift': 0x10, 'ctrl': 0x11, 'alt': 0x12, 'lwin': 0x5B, 'rwin': 0x5C, 'lbutton': 0x01}


def tecla_apertada(vk):
    return bool(user32.GetAsyncKeyState(vk) & 0x8000)


def esperar_soltar(limite=1.5):
    inicio = time.time()
    while time.time() - inicio < limite:
        if not any(tecla_apertada(v) for v in VK.values()):
            return
        time.sleep(0.02)


def limpar(texto):
    texto = texto.replace('\r', '')
    texto = re.sub(r'[ \t ]+', ' ', texto)
    texto = re.sub(r'\n{2,}', '\n\n', texto)
    return texto.strip()[:20000]


def registrar(linha):
    """Guarda as últimas leituras em registro.txt, para conferir se está funcionando."""
    try:
        arq = os.path.join(DADOS, 'registro.txt')
        os.makedirs(DADOS, exist_ok=True)
        try:
            with open(arq, encoding='utf-8') as f:
                linhas = f.read().splitlines()[-49:]
        except OSError:
            linhas = []
        linhas.append(time.strftime('%d/%m %H:%M:%S ') + linha)
        with open(arq, 'w', encoding='utf-8') as f:
            f.write('\n'.join(linhas) + '\n')
    except OSError:
        pass


def pegar_selecao():
    """Texto novo selecionado, ou '' se não houver nada para ler."""
    if not config['ligado'] or deve_ignorar():
        return ''
    if not trava.acquire(blocking=False):
        return ''
    try:
        esperar_soltar()
        guardado = guardar_area()
        seq_antes = user32.GetClipboardSequenceNumber()
        estado['copiando'] = True
        try:
            with teclado_falso.pressed(keyboard.Key.ctrl):
                teclado_falso.press(keyboard.Key.insert)
                teclado_falso.release(keyboard.Key.insert)
        finally:
            estado['copiando'] = False
        mudou = False
        for _ in range(25):
            time.sleep(0.02)
            if user32.GetClipboardSequenceNumber() != seq_antes:
                mudou = True
                time.sleep(0.03)
                break
        if not mudou:
            return ''
        texto = limpar(texto_da_area())
        repor_area(guardado)
        if not texto:
            return ''
        agora = time.time()
        if texto == ultimo['texto'] and agora - ultimo['quando'] < 2:
            return ''
        ultimo.update(texto=texto, quando=agora)
        return texto
    finally:
        trava.release()


def ler_selecao():
    texto = pegar_selecao()
    if not texto:
        return
    leitura['numero'] += 1
    meu = leitura['numero']
    programa = programa_em_foco()
    traduziu = False
    if config['traduzir']:
        try:
            texto, traduziu = traducao.para_portugues(texto)
        except Exception as e:  # sem tradução, lê o original
            registrar(f'erro ao traduzir: {e!r}')
        if meu != leitura['numero']:
            return
    voz.falar(texto)
    registrar(f"{programa}: {'(traduzido) ' if traduziu else ''}{texto[:80]!r}")


def preparar_tradutor():
    """Baixa o modelo na primeira vez, em segundo plano."""
    if not config['traduzir'] or traducao.modelo_pronto():
        return
    try:
        traducao.baixar_modelo()
        registrar('tradutor instalado')
    except Exception as e:
        registrar(f'erro ao baixar o tradutor: {e!r}')


# Espera um pouco depois do clique: um clique duplo pode virar triplo
pendente = {'timer': None}


def agendar(atraso):
    cancelar_pendente()
    t = threading.Timer(atraso, ler_selecao)
    t.daemon = True
    pendente['timer'] = t
    t.start()


def cancelar_pendente():
    if pendente['timer']:
        pendente['timer'].cancel()
        pendente['timer'] = None


# ---------------------------------------------------------------------------
# Mouse: arrastar, clique duplo/triplo, Shift+clique
# ---------------------------------------------------------------------------
gesto = {'x': 0, 'y': 0, 'apertou': 0.0, 'soltou': 0.0, 'sx': 0, 'sy': 0, 'cliques': 0}
DISTANCIA_ARRASTO = 8
TEMPO_DUPLO = 0.5


def no_clique(x, y, botao, apertado):
    if botao != mouse.Button.left:
        return
    agora = time.time()
    if apertado:
        cancelar_pendente()
        perto = abs(x - gesto['sx']) < 6 and abs(y - gesto['sy']) < 6
        if agora - gesto['soltou'] < TEMPO_DUPLO and perto:
            gesto['cliques'] += 1
        else:
            gesto['cliques'] = 1
        gesto.update(x=x, y=y, apertou=agora)
        return
    gesto.update(soltou=agora, sx=x, sy=y)
    arrastou = abs(x - gesto['x']) >= DISTANCIA_ARRASTO or abs(y - gesto['y']) >= DISTANCIA_ARRASTO
    if arrastou and agora - gesto['apertou'] > 0.08:
        agendar(0.15)
    elif gesto['cliques'] >= 2:
        agendar(0.45)
    elif tecla_apertada(VK['shift']):
        agendar(0.15)


# ---------------------------------------------------------------------------
# Teclado: Shift + setas, Esc e atalhos
# ---------------------------------------------------------------------------
TECLAS_SELECAO = {keyboard.Key.left, keyboard.Key.right, keyboard.Key.up, keyboard.Key.down,
                  keyboard.Key.home, keyboard.Key.end, keyboard.Key.page_up, keyboard.Key.page_down}
tec = {'shift': False, 'selecionou': False}


def na_tecla(tecla):
    if estado['copiando']:
        return
    if tecla in (keyboard.Key.shift, keyboard.Key.shift_l, keyboard.Key.shift_r):
        tec['shift'] = True
    elif tec['shift'] and tecla in TECLAS_SELECAO:
        tec['selecionou'] = True
    elif tecla == keyboard.Key.esc:
        leitura['numero'] += 1  # cancela também uma tradução em andamento
        if voz.lendo:
            voz.parar()


def ao_soltar(tecla):
    if estado['copiando']:
        return
    if tecla in (keyboard.Key.shift, keyboard.Key.shift_l, keyboard.Key.shift_r):
        tec['shift'] = False
        if tec['selecionou']:
            tec['selecionou'] = False
            agendar(0.1)


# ---------------------------------------------------------------------------
# Ícone perto do relógio
# ---------------------------------------------------------------------------
def desenhar_icone(ligado=True):
    img = Image.new('RGBA', (64, 64), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    cor = (228, 0, 43) if ligado else (120, 120, 120)
    d.ellipse((2, 2, 62, 62), fill=cor)
    branco = (255, 255, 255)
    d.rectangle((14, 25, 23, 39), fill=branco)
    d.polygon([(23, 25), (34, 15), (34, 49), (23, 39)], fill=branco)
    d.arc((30, 20, 46, 44), -50, 50, fill=branco, width=4)
    d.arc((30, 12, 54, 52), -50, 50, fill=branco, width=4)
    return img


icone = None


def atualizar_icone():
    if icone:
        icone.icon = desenhar_icone(config['ligado'])
        icone.title = NOME + (' (lendo seleções)' if config['ligado'] else ' (desligado)')
        icone.update_menu()


def alternar_ligado(*_):
    config['ligado'] = not config['ligado']
    gravar_config(config)
    if not config['ligado']:
        voz.parar()
    atualizar_icone()


def alternar_chrome(*_):
    config['ler_no_chrome'] = not config['ler_no_chrome']
    gravar_config(config)
    atualizar_icone()


def alternar_traducao(*_):
    config['traduzir'] = not config['traduzir']
    gravar_config(config)
    atualizar_icone()
    threading.Thread(target=preparar_tradutor, daemon=True).start()


def alternar_inicio(*_):
    definir_inicio_com_windows(not inicia_com_windows())
    atualizar_icone()


def item_velocidade(valor):
    def escolher(*_):
        config['velocidade'] = valor
        gravar_config(config)
        atualizar_icone()
    rotulo = f'{valor:g}x'.replace('.', ',')
    return pystray.MenuItem(rotulo, escolher, checked=lambda _: config['velocidade'] == valor, radio=True)


def sair(*_):
    voz.parar()
    icone.stop()
    os._exit(0)


def montar_menu():
    return pystray.Menu(
        pystray.MenuItem('Ler ao selecionar (Ctrl+Alt+L)', alternar_ligado,
                         checked=lambda _: config['ligado'], default=True),
        pystray.MenuItem('Pausar / continuar (Ctrl+Alt+P)', lambda *_: voz.pausar()),
        pystray.MenuItem('Parar a leitura (Esc)', lambda *_: voz.parar()),
        pystray.Menu.SEPARATOR,
        pystray.MenuItem('Velocidade', pystray.Menu(*[item_velocidade(v) for v in TAXAS])),
        pystray.MenuItem('Traduzir inglês para português', alternar_traducao,
                         checked=lambda _: config['traduzir']),
        pystray.MenuItem('Ler também no Chrome', alternar_chrome,
                         checked=lambda _: config['ler_no_chrome']),
        pystray.MenuItem('Iniciar com o Windows', alternar_inicio,
                         checked=lambda _: inicia_com_windows()),
        pystray.Menu.SEPARATOR,
        pystray.MenuItem('Sair', sair),
    )


# ---------------------------------------------------------------------------
# Início
# ---------------------------------------------------------------------------
def unica_instancia():
    kernel32.CreateMutexW(None, False, 'LeitorDeSelecao_Guilherme')
    return kernel32.GetLastError() != 183  # ERROR_ALREADY_EXISTS


def main():
    global icone
    if not unica_instancia():
        return
    if '--iniciar-com-windows' in sys.argv and not inicia_com_windows():
        definir_inicio_com_windows(True)

    threading.Thread(target=preparar_tradutor, daemon=True).start()
    mouse.Listener(on_click=no_clique, daemon=True).start()
    keyboard.Listener(on_press=na_tecla, on_release=ao_soltar, daemon=True).start()
    keyboard.GlobalHotKeys({
        '<ctrl>+<alt>+l': alternar_ligado,
        '<ctrl>+<alt>+p': voz.pausar,
    }).start()

    icone = pystray.Icon('leitor_selecao', desenhar_icone(config['ligado']), NOME, montar_menu())
    if '--mostrar' in sys.argv:
        voz.falar('Leitor de seleção ligado. Selecione um texto em qualquer programa para eu ler.')
    atualizar_icone()
    icone.run()


if __name__ == '__main__':
    main()
