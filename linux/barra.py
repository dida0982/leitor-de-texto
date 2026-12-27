"""Barra de controles que aparece no canto da tela enquanto a voz lê."""

from gi.repository import Gdk, GLib, Gtk

ESTILO = b'''
#leitor { background: #1f2230; border: 1px solid #3b4056; border-radius: 12px; }
#leitor label { color: #f2f3f8; font-size: 13px; }
#leitor .traducao { color: #cfd6f5; font-size: 14px; }
#leitor button { background: #2d3246; color: #f2f3f8; border: none; border-radius: 8px; box-shadow: none;
                 text-shadow: none; padding: 6px 10px; min-width: 18px; min-height: 22px; }
#leitor button label { font-size: 14px; }
#leitor button:hover { background: #414967; }
#leitor button.principal { background: #2f6fed; }
#leitor button.principal:hover { background: #4a84f5; }
#leitor button.parar:hover { background: #c4314b; }
'''
VELOCIDADES = [0.5, 0.75, 1.0, 1.25, 1.5, 1.75, 2.0]


class Barra:
    def __init__(self, leitor, voz, config):
        self.leitor, self.voz, self.config = leitor, voz, config
        self.relogio = None
        self.lugar = None  # onde a pessoa deixou a barra, se arrastou

        css = Gtk.CssProvider()
        css.load_from_data(ESTILO)
        Gtk.StyleContext.add_provider_for_screen(Gdk.Screen.get_default(), css,
                                                 Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION)
        j = self.janela = Gtk.Window(title='Leitor de Texto', decorated=False, resizable=False,
                                     skip_taskbar_hint=True, skip_pager_hint=True, accept_focus=False,
                                     type_hint=Gdk.WindowTypeHint.UTILITY)
        j.set_keep_above(True)
        j.stick()
        visual = j.get_screen().get_rgba_visual()
        if visual:
            j.set_visual(visual)
        j.set_app_paintable(True)
        j.connect('delete-event', lambda *_: self.leitor.parar() or True)
        j.connect('size-allocate', lambda *_: GLib.idle_add(self._posicionar))

        area = Gtk.EventBox(name='leitor')
        area.connect('button-press-event', self._arrastar)
        caixa = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8, margin=10)
        self.traducao = Gtk.Label(wrap=True, max_width_chars=48, xalign=0, lines=4, ellipsize=3, no_show_all=True)
        self.traducao.get_style_context().add_class('traducao')
        linha = Gtk.Box(spacing=6)
        caixa.add(self.traducao)
        caixa.add(linha)
        area.add(caixa)
        j.add(area)

        def botao(texto, dica, fazer, classe=None):
            b = Gtk.Button(label=texto, tooltip_text=dica, can_focus=False)
            b.get_accessible().set_name(dica)
            if classe:
                b.get_style_context().add_class(classe)
            b.connect('clicked', lambda _: (fazer(), self._atualizar()))
            linha.add(b)
            return b

        def valor(largura):
            r = Gtk.Label(width_chars=largura)
            linha.add(r)
            return r

        botao('\u2212 5s', 'Voltar 5 segundos', lambda: voz.pular(-5))
        self.pausa = botao('Pausar', 'Pausar ou continuar (Ctrl+Alt+P)', voz.pausar, 'principal')
        self.pausa.set_size_request(92, -1)
        botao('+ 5s', 'Avançar 5 segundos', lambda: voz.pular(5))
        linha.add(Gtk.Separator(orientation=Gtk.Orientation.VERTICAL))
        botao('\u2212', 'Mais devagar', lambda: self._velocidade(-1))
        self.velocidade = valor(5)
        botao('+', 'Mais rápido', lambda: self._velocidade(1))
        linha.add(Gtk.Separator(orientation=Gtk.Orientation.VERTICAL))
        botao('\u2212', 'Diminuir o volume', lambda: self._volume(-10))
        self.volume = valor(9)
        botao('+', 'Aumentar o volume', lambda: self._volume(10))
        linha.add(Gtk.Separator(orientation=Gtk.Orientation.VERTICAL))
        botao('\u2715', 'Parar a leitura (Esc)', leitor.parar, 'parar')

    def mostrar(self, traducao):
        self.traducao.set_text(traducao)
        self.traducao.set_visible(bool(traducao))
        self._atualizar()
        self.janela.show_all()
        self._posicionar()
        if not self.relogio:
            self.relogio = GLib.timeout_add(150, self._vigiar)
        return False

    def _vigiar(self):
        if self.voz.lendo:
            self._atualizar()
            return True
        self.janela.hide()
        self.relogio = None
        return False

    def _atualizar(self):
        texto = 'Continuar' if self.voz.pausado else 'Pausar'
        if self.pausa.get_label() != texto:
            self.pausa.set_label(texto)
        self.velocidade.set_text(f"{self.config['velocidade']:g}x".replace('.', ','))
        self.volume.set_text(f"Vol {self.config['volume']}%")

    def _velocidade(self, passo):
        atual = min(range(len(VELOCIDADES)), key=lambda k: abs(VELOCIDADES[k] - self.config['velocidade']))
        novo = VELOCIDADES[max(0, min(len(VELOCIDADES) - 1, atual + passo))]
        if novo != self.config['velocidade']:
            self.leitor.mudar_velocidade(novo)

    def _volume(self, passo):
        self.leitor.mudar_volume(max(0, min(100, self.config['volume'] + passo)))

    def _posicionar(self):
        if self.lugar:
            return False
        tela = Gdk.Display.get_default()
        area = (tela.get_primary_monitor() or tela.get_monitor(0)).get_workarea()
        largura, altura = self.janela.get_size()
        self.janela.move(area.x + area.width - largura - 20, area.y + area.height - altura - 20)
        return False

    def _arrastar(self, _area, e):
        if e.button == 1:
            self.lugar = True
            self.janela.begin_move_drag(e.button, int(e.x_root), int(e.y_root), e.time)
        return True
