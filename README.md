# Leitor de Texto: lê em voz alta e traduz do inglês

São três ferramentas que se completam:

| Ferramenta | Onde lê |
|---|---|
| **Extensão do Chrome** | qualquer site |
| **[Programa para Windows](#programa-para-windows)** | qualquer programa: Word, WhatsApp, VS Code, PDF, Bloco de Notas... |
| **[Programa para Linux](#programa-para-linux)** | qualquer programa no Kali, Debian, Ubuntu e derivados |

A extensão do Google Chrome (Manifest V3) lê em voz alta, em português do Brasil, **qualquer texto que você selecionar em qualquer site**. Se a palavra ou o texto estiver **em inglês, a voz já lê traduzido para o português**. Você seleciona com o mouse, solta o botão e a leitura começa. Uma barra flutuante permite pausar, voltar, avançar, mudar a velocidade e o volume.

É grátis e não tem servidor nem cadastro: usa as vozes do navegador (Web Speech API) e o tradutor embutido do Chrome, que roda no próprio computador.

![Frase em inglês selecionada: a voz lê em português e a tradução aparece acima da barra de controles](prints/frase-em-ingles.png)

Funciona também com uma palavra só:

![A palavra "house" selecionada, com a tradução "casa"](prints/palavra-em-ingles.png)

E textos em português são lidos normalmente:

![Texto selecionado numa página de questões, com a barra de controles no canto inferior direito](prints/barra-lendo.png)

## Para que serve no dia a dia

- **Concursos e estudos:** selecione o enunciado ou o comentário de uma questão (em sites como o TEC Concursos) e ouça enquanto acompanha com os olhos. Ajuda a manter o foco em textos longos.
- **Notícias e artigos:** ouça uma matéria enquanto faz outra coisa no computador.
- **Revisar o que você escreveu:** selecione o seu próprio e-mail, relatório ou TCC. Ouvir em voz alta revela frases truncadas e erros que passam despercebidos na leitura.
- **Respostas de IA:** selecione a resposta do ChatGPT, do Claude ou do Gemini e ouça em vez de ler.
- **Acessibilidade:** ajuda pessoas com dislexia, baixa visão, TDAH ou cansaço visual.
- **Ler em inglês sem travar:** achou uma palavra ou um parágrafo que não entendeu numa documentação, notícia ou fórum? Selecione e ouça em português, sem abrir outra aba.
- **Aprender vocabulário:** a tradução também aparece escrita, acima da barra.

## Recursos

- **Tradução automática do inglês:** detecta o idioma sozinha, até com uma palavra só, e lê em português. Num texto misturado, traduz só as frases em inglês.
- Leitura automática ao **soltar o mouse** depois de selecionar um texto, em qualquer site e dentro de iframes.
- Funciona também em campos de texto (`textarea` e `input`), **nunca** em campos de senha.
- Escolhe sozinha a melhor voz pt-BR: primeiro as vozes "Google", depois as "Natural/Online" da Microsoft e, por último, qualquer voz pt-BR.
- Textos longos são divididos em trechos de até ~200 caracteres, cortados em pontuação ou espaço, porque o Chrome interrompe falas muito longas.
- Selecionar um texto novo para a leitura anterior e lê o novo, mesmo que a leitura anterior esteja em outra aba.
- **Barra de controles** flutuante, dentro de um Shadow DOM para o CSS do site não interferir:

![Barra de controles](prints/barra-zoom.png)

| Botão | O que faz |
|---|---|
| ⏪ 5s | volta 5 segundos |
| ⏸ / ▶ | pausa e continua do mesmo ponto |
| 5s ⏩ | avança 5 segundos |
| − 1,25x + | velocidade de 0,5x a 2x, em passos de 0,25 |
| 🔉 80% 🔊 | volume de 0% a 100%, em passos de 10% |
| ✕ | para a leitura (a tecla **Esc** também para) |

- **Popup** (ao clicar no ícone da extensão): liga e desliga a leitura automática e a tradução, ajusta velocidade e volume, escolhe a voz e tem o botão "Testar voz". Tudo fica salvo em `chrome.storage.sync` e vale na hora em todas as abas abertas.

<p align="center"><img src="prints/popup.png" alt="Popup da extensão" width="310"></p>

## Instalação da extensão

1. Baixe este repositório (botão verde **Code → Download ZIP**) e extraia, ou faça `git clone`.
2. No Chrome, abra `chrome://extensions`.
3. Ligue o **Modo do desenvolvedor**, no canto superior direito.
4. Clique em **Carregar sem compactação** e escolha a pasta da extensão (a que tem o `manifest.json`).
5. Recarregue as abas que já estavam abertas (F5).
6. Na página que se abre sozinha, clique em **Baixar tradutor**. É só na primeira vez; depois a tradução funciona sem internet.
7. Para deixar o ícone sempre visível: clique na peça de quebra-cabeça da barra do Chrome e no alfinete 📌 ao lado de "Leitor de Texto".

<p align="center"><img src="prints/popup-baixar.png" alt="Botão Baixar tradutor" width="310"></p>

Precisa do Chrome 138 ou mais novo, no computador.

Para atualizar depois de mudar algum arquivo, volte em `chrome://extensions` e clique em recarregar (↻) no cartão da extensão.

> O Chrome não permite extensões nas páginas internas (`chrome://`), na Chrome Web Store e no leitor de PDF embutido.

## Programa para Windows

Fica perto do relógio e lê o que você selecionar em **qualquer programa**, com o mouse ou com Shift e as setas. Se estiver em inglês, já lê em português. No Chrome ele fica quieto por padrão, para não falar junto com a extensão.

![Menu do programa, perto do relógio do Windows](prints/menu-windows.png)

**Instalar:** com o [Python](https://www.python.org/downloads/) instalado, baixe o repositório inteiro e abra `windows/instalar.bat`. Ele instala o necessário, baixa o tradutor (cerca de 66 MB, uma vez) e passa a abrir com o Windows. Para abrir manualmente, use `windows/abrir.bat`.

| Atalho | O que faz |
|---|---|
| Esc | para a leitura |
| Ctrl+Alt+P | pausa e continua |
| Ctrl+Alt+L | liga e desliga a leitura automática |

Exemplos de traduções feitas pelo programa:

| Selecionado | O que a voz lê |
|---|---|
| house | Casa |
| weather | tempo |
| The server returned an error because the file was not found. | O servidor devolveu um erro porque o arquivo não foi encontrado. |
| Hoje aprendi uma frase. The house is beautiful. Gostei muito dela. | Hoje aprendi uma frase. A casa é linda. Gostei muito dela. |

**Como funciona:** ao soltar o mouse, o programa copia a seleção com Ctrl+Insert, devolve o que estava na área de transferência e fala com a voz pt-BR do Windows (SAPI). A tradução (`windows/traducao.py`) usa o modelo aberto do [Argos Translate](https://github.com/argosopentech/argos-translate) com CTranslate2, sem internet, só no processador e com 2 threads, e sai da memória após 5 minutos sem uso.

**Privacidade:** o texto não sai do computador. As 50 últimas leituras (80 primeiros caracteres de cada) ficam em `%APPDATA%\LeitorSelecao\registro.txt`, para conferir se está funcionando.

## Programa para Linux

A mesma ideia, para Kali, Debian, Ubuntu e derivados com X11. Selecione um texto em qualquer programa, inclusive no terminal, e a voz lê em português; se estiver em inglês, traduz antes.

![Teste no terminal do Kali: a frase em inglês foi lida traduzida e a frase em português foi lida como está](prints/linux-terminal.png)

**Instalar ou atualizar** (no terminal, sem `sudo`):

```bash
curl -fsSL https://raw.githubusercontent.com/dida0982/leitor-de-texto/main/linux/instalar.sh | bash
```

Ele baixa a voz (63 MB) e o tradutor (cerca de 66 MB) uma vez só e passa a abrir com o sistema. Se faltar algum pacote, pede a sua senha para instalar. Tudo fica em `~/.local/share/leitor-de-texto`.

| Atalho | O que faz |
|---|---|
| Esc | para a leitura |
| Ctrl+Alt+P | pausa e continua |
| Ctrl+Alt+J | liga e desliga a leitura automática |

Enquanto lê, aparece uma barra no canto da tela, com a tradução, pausa, voltar e avançar 5 segundos, velocidade (0,5x a 2x), volume e parar. Dá para arrastá-la pelo fundo.

![Barra de controles do programa para Linux, com a tradução](prints/linux-barra.png)

O ícone perto do relógio tem as mesmas opções de velocidade e volume, a tradução e a opção de abrir com o sistema.

**Como funciona:** no X11, o texto selecionado já fica disponível na "seleção primária", então o programa não copia nada nem mexe na área de transferência. A voz é a "faber", do [Piper](https://github.com/OHF-Voice/piper1-gpl), que roda no próprio computador com 2 threads. A tradução é a mesma do programa para Windows. Os dois modelos saem da memória após 5 minutos sem uso.

**Em máquina virtual:** o programa confere qual processo é o dono da seleção e ignora o texto que o VirtualBox traz do Windows. O instalador também aumenta a folga de som do PipeWire, para a voz não picotar; o programa para Windows ignora a janela do VirtualBox. Assim as duas vozes não falam juntas.

**Testado em:** Kali Linux 2026.4 (Xfce, X11), dentro do VirtualBox. Não funciona em sessões Wayland.

**Privacidade:** o texto não sai do computador. As 50 últimas leituras (80 primeiros caracteres de cada) ficam em `~/.local/share/leitor-de-texto/registro.txt`.

## Como funciona a extensão

- **Captura da seleção:** um content script (`leitor.js`) escuta o `mouseup` em todas as páginas. Se houver texto selecionado diferente do que já está sendo lido, a leitura começa.
- **Detecção do inglês:** o detector (`idioma.js`) compara cada palavra com listas de cerca de 105 mil palavras típicas de um idioma ou do outro. Palavras que existem nos dois, como "time" e "come", são decididas pelo texto em volta da seleção.
- **Tradução:** o service worker (`fundo.js`) abre uma página invisível (`tradutor.html`, Offscreen API) que usa a [Translator API](https://developer.chrome.com/docs/ai/translator-api) do Chrome. Ela se fecha após 5 minutos sem uso, para liberar memória. Se a tradução falhar, o texto original é lido e a barra avisa.
- **Avançar e voltar por tempo:** o `speechSynthesis` não permite pular por tempo, então a posição atual é estimada. Quando o evento `onboundary` informa o `charIndex`, a extensão usa esse valor. Quando não informa, calcula tempo decorrido × 14 caracteres por segundo × velocidade. Pular ±5 s soma ou subtrai `5 × 14 × velocidade` caracteres, volta ao início da palavra e recomeça a fala dali.
- **Pausar de forma confiável:** pausar guarda a posição e cancela a fala; continuar fala de novo a partir da posição guardada. No Chrome, isso funciona melhor que `speechSynthesis.pause()`.
- **Velocidade e volume durante a leitura:** como uma fala já iniciada não muda de velocidade nem de volume, a extensão recomeça do ponto atual com o novo valor.
- **Eventos antigos:** um contador de "geração" faz os `onend` e `onerror` de falas canceladas serem ignorados.
- **Uma leitura por vez:** ao começar uma leitura, a extensão grava um aviso em `chrome.storage.local`, e as outras abas e iframes param a delas.
- **Vigia:** se o Chrome perder o evento de fim de um trecho, um verificador avança para o próximo trecho.

## Arquivos

| Arquivo | Função |
|---|---|
| `manifest.json` | configuração da extensão (Manifest V3, permissões `storage` e `offscreen`) |
| `leitor.js` | content script: seleção, fala em trechos, barra de controles |
| `idioma.js` / `palavras.js` | detector de inglês e português e as listas de palavras |
| `tradutor.html` / `tradutor.js` | página invisível que traduz |
| `fundo.js` | service worker que liga as abas ao tradutor |
| `popup.html` / `popup.js` | janela de configurações e download do tradutor |
| `windows/` | programa para Windows (`leitor_selecao.py`) e a tradução dele (`traducao.py`) |
| `linux/` | programa para Linux (`leitor_selecao.py`), a voz (`voz.py`), a barra (`barra.py`) e o instalador (`instalar.sh`) |
| `ferramentas/` | gerador das listas de palavras e testes |
| `icones/` | ícones 16, 32, 48 e 128 px |
| `COMO INSTALAR.txt` | passo a passo de instalação em português |

## Testes

- `node ferramentas/testar_idioma.js`: 20 casos de detecção de idioma, com palavras soltas, ambíguas e textos misturados.
- `node ferramentas/testar_no_chrome.js . saida`: abre o Chrome num perfil temporário, traduz e lê de verdade e gera os prints deste README (Windows).
- `ferramentas/testar_linux.py`: no Linux, com o leitor aberto, seleciona frases no terminal e confere a tradução e o som.
- `ferramentas/medir_som.py` e `ferramentas/comparar_som.sh`: medem pausas do sistema e falhas de som, para quando a voz picota.

## Limitações

- Só traduz do inglês. Textos em outros idiomas são lidos como estão.
- Nos programas para Windows e Linux, palavras soltas que existem nos dois idiomas, como "time", são lidas em português. Na extensão, a página em volta desempata.
- Uma palavra solta é traduzida sem o contexto da frase: "weather" vira "tempo", mas palavras com vários sentidos podem sair com outro. Selecionar a frase inteira dá um resultado melhor.

## Privacidade

A extensão pede as permissões `storage`, para guardar as suas preferências, e `offscreen`, para traduzir em segundo plano. A detecção e a tradução acontecem no seu computador. Já as vozes "Google" e "Online (Natural)" podem ser processadas pela Google ou pela Microsoft, como em qualquer site que usa essas vozes. Para que nada saia do computador, escolha no popup uma voz local, como "Microsoft Maria".

## Projeto relacionado

[Leitor das respostas](https://github.com/dida0982/leitor-das-respostas): página que lê em voz alta respostas de texto, marcando a palavra que está sendo falada.

## Licença

MIT. Veja [LICENSE](LICENSE).

As listas em `palavras.js` foram geradas com os dados de frequência do [wordfreq](https://github.com/rspeer/wordfreq), sob CC BY-SA 4.0. O modelo de tradução dos programas para Windows e Linux deriva do [OPUS-MT](https://github.com/Helsinki-NLP/Opus-MT), de Jörg Tiedemann e Santhosh Thottingal, sob CC BY 4.0. No Linux, a voz usa o pacote [piper-tts](https://pypi.org/project/piper-tts/) (GPL-3.0), instalado à parte pelo `pip`.
