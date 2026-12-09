# Leitor de Texto: extensão do Chrome

Extensão do Google Chrome (Manifest V3) que lê em voz alta, em português do Brasil, **qualquer texto que você selecionar em qualquer site**. Você seleciona com o mouse, solta o botão e a leitura começa. Uma barra flutuante permite pausar, voltar, avançar, mudar a velocidade e o volume.

Ela usa as vozes que já vêm no navegador (Web Speech API): não tem servidor, não pede cadastro e não envia o seu texto para lugar nenhum.

![Texto selecionado numa página de questões, com a barra de controles no canto inferior direito](prints/barra-lendo.png)

## Para que serve no dia a dia

- **Concursos e estudos:** selecione o enunciado ou o comentário de uma questão (em sites como o TEC Concursos) e ouça enquanto acompanha com os olhos. Ajuda a manter o foco em textos longos.
- **Notícias e artigos:** ouça uma matéria enquanto faz outra coisa no computador.
- **Revisar o que você escreveu:** selecione o seu próprio e-mail, relatório ou TCC. Ouvir em voz alta revela frases truncadas e erros que passam despercebidos na leitura.
- **Respostas de IA:** selecione a resposta do ChatGPT, do Claude ou do Gemini e ouça em vez de ler.
- **Acessibilidade:** ajuda pessoas com dislexia, baixa visão, TDAH ou cansaço visual.
- **Idiomas:** ouça a pronúncia de textos em português com vozes naturais.

## Recursos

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

- **Popup** (ao clicar no ícone da extensão): liga e desliga a leitura automática, ajusta velocidade e volume, escolhe a voz e tem o botão "Testar voz". Tudo fica salvo em `chrome.storage.sync` e vale na hora em todas as abas abertas.

<p align="center"><img src="prints/popup.png" alt="Popup da extensão" width="310"></p>

## Instalação

1. Baixe este repositório (botão verde **Code → Download ZIP**) e extraia, ou faça `git clone`.
2. No Chrome, abra `chrome://extensions`.
3. Ligue o **Modo do desenvolvedor**, no canto superior direito.
4. Clique em **Carregar sem compactação** e escolha a pasta da extensão (a que tem o `manifest.json`).
5. Recarregue as abas que já estavam abertas (F5).
6. Para deixar o ícone sempre visível: clique na peça de quebra-cabeça da barra do Chrome e no alfinete 📌 ao lado de "Leitor de Texto".

Para atualizar depois de mudar algum arquivo, volte em `chrome://extensions` e clique em recarregar (↻) no cartão da extensão.

> O Chrome não permite extensões nas páginas internas (`chrome://`), na Chrome Web Store e no leitor de PDF embutido.

## Como funciona

- **Captura da seleção:** um content script (`leitor.js`) escuta o `mouseup` em todas as páginas. Se houver texto selecionado diferente do que já está sendo lido, a leitura começa.
- **Avançar e voltar por tempo:** o `speechSynthesis` não permite pular por tempo, então a posição atual é estimada. Quando o evento `onboundary` informa o `charIndex`, a extensão usa esse valor. Quando não informa, calcula tempo decorrido × 14 caracteres por segundo × velocidade. Pular ±5 s soma ou subtrai `5 × 14 × velocidade` caracteres, volta ao início da palavra e recomeça a fala dali.
- **Pausar de forma confiável:** pausar guarda a posição e cancela a fala; continuar fala de novo a partir da posição guardada. No Chrome, isso funciona melhor que `speechSynthesis.pause()`.
- **Velocidade e volume durante a leitura:** como uma fala já iniciada não muda de velocidade nem de volume, a extensão recomeça do ponto atual com o novo valor.
- **Eventos antigos:** um contador de "geração" faz os `onend` e `onerror` de falas canceladas serem ignorados.
- **Uma leitura por vez:** ao começar uma leitura, a extensão grava um aviso em `chrome.storage.local`, e as outras abas e iframes param a delas.
- **Vigia:** se o Chrome perder o evento de fim de um trecho, um verificador avança para o próximo trecho.

## Arquivos

| Arquivo | Função |
|---|---|
| `manifest.json` | configuração da extensão (Manifest V3, permissão só de `storage`) |
| `leitor.js` | content script: seleção, fala em trechos, barra de controles |
| `popup.html` / `popup.js` | janela de configurações |
| `icones/` | ícones 16, 32, 48 e 128 px |
| `COMO INSTALAR.txt` | passo a passo de instalação em português |

## Privacidade

A extensão pede apenas a permissão `storage`, para guardar as suas preferências. O texto selecionado é lido pelas vozes do próprio sistema e do Chrome, sem nenhum servidor próprio. Algumas vozes "Google" e "Online (Natural)" podem ser processadas pela Google ou pela Microsoft, como acontece em qualquer site que usa essas vozes.

## Projeto relacionado

[Leitor das respostas](https://github.com/dida0982/leitor-das-respostas): página que lê em voz alta respostas de texto, marcando a palavra que está sendo falada.

## Licença

MIT. Veja [LICENSE](LICENSE).
