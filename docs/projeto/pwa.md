[Documentação](../README.md)

# PWA e instalação

O app é um **Progressive Web App**: pode ser instalado na tela inicial
(Android e iOS) e aberto em tela cheia, como um aplicativo nativo, sem
passar por nenhuma loja.

## Arquivos

- **`static/manifest.webmanifest`**, nome, ícones, `display: standalone`,
  `theme_color`, `start_url: /menu.html`. Servido em `/manifest.webmanifest`
  (a extensão `.webmanifest` evita o `*.json` do `.gitignore`).
- **`static/sw.js`**, o service worker. Servido da **raiz** (`/sw.js`) para
  o escopo cobrir `/menu.html` e `/game.html`.
- **`static/offline.html`**, a tela "Acordando o servidor…".
- **`static/icons/`**, o ícone do app: quem viaja, de capuz e mochila, olhando
  o vale com o castelo ao longe. São três desenhos em SVG, que são a fonte, e
  os PNG tirados deles: `icone.svg` com a moldura da mesa (192/512),
  `icone-cheio.svg` sem moldura e com a figura no centro, para o recorte do
  Android e do iPhone (`maskable` e `apple-touch-icon` de 180px), e
  `icone-pequeno.svg` com menos detalhe, para a aba (`favicon-32`). Ao trocar
  um PNG, suba o `?v=` dele no manifest: é o endereço novo que faz o app já
  instalado buscar o ícone.
- Meta tags PWA (`manifest`, `theme-color`, `apple-mobile-web-app-*`) e o
  registro do service worker estão no `<head>` de `login/menu/game.html`.

## Service worker, conservador por design

`sw.js` é deliberadamente cauteloso para **nunca** interferir em
autenticação nem no streaming SSE do `/api/chat`:

- **Navegações** (`mode === "navigate"`), *network-first com timeout* de
  ~4,5s. Servidor quente → página fresca (respeita o `no-store` do menu);
  servidor frio/sem rede → serve a tela de despertar.
- **Assets `/static/*`**, *stale-while-revalidate* (resposta instantânea do
  cache + atualização em segundo plano).
- **Tudo o mais** (`/api/*`, `/healthz`, terceiros, métodos não-GET), passa
  direto para a rede, sem cache.

## Cold start do Render (free tier)

Quando o serviço está adormecido, a primeira requisição demoraria 30–60s.
Em vez de a navegação ficar pendurada (e, no iOS standalone, possivelmente
estourar o timeout com erro), o service worker mostra `offline.html`, que:

1. abre **instantaneamente** do cache, com a marca do app;
2. faz polling em `/healthz` a cada ~3s (uma verificação por vez, sem
   acúmulo) — esse próprio ping é o que acorda o Render;
3. recarrega a URL original assim que o servidor responde 200, já com o
   backend quente.

O wakeup do Render **não é alterado**; a melhoria é puramente de UX no
cliente. O primeiro acesso de sempre (antes do SW instalar) ainda pega o
cold start "cru"; a partir daí a tela amigável entra em ação.

## Instalar como aplicativo

A seção **"Instalar como aplicativo"** no guia de ajuda ("Como Jogar",
em `utils.js`) é adaptativa:

- **Android (Chrome/Edge)**, capta o evento `beforeinstallprompt` e mostra
  um botão **"Instalar agora"** que dispara o instalador nativo.
- **iPhone/iPad (Safari)**, como o iOS não expõe essa API, mostra o passo a
  passo (Compartilhar → "Adicionar à Tela de Início").
- **Já instalado** (`display-mode: standalone`), esconde tudo e confirma que
  o app já está rodando instalado.
