# Leitor de Texto — extensão do Chrome

Extensão do Google Chrome (Manifest V3) que lê em voz alta, em português do Brasil, o texto que você selecionar com o mouse em qualquer site. Ela usa a Web Speech API (`speechSynthesis`) do próprio navegador: não tem servidor e não coleta dados.

## Funcionalidades

- Leitura automática ao soltar o mouse depois de selecionar um texto (em todos os sites e iframes).
- Prioriza vozes pt-BR "Google" ou "Natural/Online"; se não houver nenhuma, usa qualquer voz pt-BR.
- Textos longos são divididos em trechos de até ~200 caracteres, cortados em pontuação ou espaço.
- Barra de controles flutuante, dentro de um Shadow DOM para o CSS do site não interferir: ⏪ 5s, ⏸/▶, 5s ⏩, velocidade de 0,5x a 2x, volume de 0% a 100% (🔉/🔊) e ✕ (a tecla Esc também para).
- Popup com liga/desliga, velocidade, volume, escolha de voz e "Testar voz". As opções ficam salvas em `chrome.storage.sync` e são aplicadas na hora.

## Instalação

1. Abra `chrome://extensions`.
2. Ligue o **Modo do desenvolvedor**.
3. Clique em **Carregar sem compactação** e escolha esta pasta.
4. Recarregue as abas que estavam abertas (F5).
5. Para fixar o ícone na barra: clique no ícone de quebra-cabeça e depois no alfinete ao lado de "Leitor de Texto".

## Como funciona o avanço e o retrocesso

O `speechSynthesis` não permite pular por tempo, então a extensão estima a posição atual. Ela usa o evento `onboundary` (`charIndex`) quando ele existe; quando não existe, calcula pelo tempo decorrido × 14 caracteres/s × velocidade. Para pular ±5 s, soma ou subtrai `5 × 14 × velocidade` caracteres, volta ao início da palavra e recomeça a fala dali. Um contador de "geração" descarta os eventos das falas canceladas.

## Arquivos

- `manifest.json`: configuração da extensão
- `leitor.js`: content script (seleção, fala, barra de controles)
- `popup.html` / `popup.js`: janela de configurações
- `icones/`: ícones
