// ═══════════════════════════════════════
//  API base (same host)
// ═══════════════════════════════════════
const API = '';

// ═══════════════════════════════════════
//  Altura real do app (fix mobile)
//  position:fixed usa o LAYOUT viewport, que no iOS Safari se
//  estende por trás da barra de URL inferior e no Android pode ir
//  por baixo da barra de sistema. visualViewport.height devolve
//  apenas a área realmente visível. Fixamos --app-height nela.
//  Teclado aberto: um campo de texto com foco e a área visível bem
//  menor que a altura cheia nessa largura. A barra de endereço sozinha
//  (uns 56px) não passa do limite; o foco sem teclado também não.
// ═══════════════════════════════════════
(function () {
  var docEl = document.documentElement;
  var alturaCheia = 0, larguraDaMedida = 0, aberto = false;
  // Perdido o foco, o teclado ainda está na tela por um instante. A barra de
  // baixo voltava nesse meio tempo e empurrava o botão que o dedo ia tocar;
  // `soltar` é a conferência de depois, quando ele já teve tempo de descer.
  function setAppHeight(ev) {
    var soltar = ev === true;
    var vv = window.visualViewport;
    var h = vv ? vv.height : window.innerHeight;
    docEl.style.setProperty('--app-height', Math.round(h) + 'px');
    // No iPhone a página sobe quando o teclado abre, e o alto dela sai da vista.
    docEl.style.setProperty('--app-topo', Math.max(0, Math.round(vv ? vv.offsetTop : 0)) + 'px');
    var largura = window.innerWidth;
    if (largura !== larguraDaMedida) { larguraDaMedida = largura; alturaCheia = 0; }
    var el = document.activeElement;
    var digitando = !!el && (el.tagName === 'TEXTAREA' || el.tagName === 'INPUT' || el.isContentEditable);
    if (!digitando) alturaCheia = Math.max(alturaCheia, h);
    aberto = (digitando || (aberto && !soltar)) && alturaCheia - h > 150;
    docEl.classList.toggle('teclado-aberto', aberto);
  }
  setAppHeight();
  document.addEventListener('focusin', setAppHeight);
  document.addEventListener('focusout', function () { setTimeout(setAppHeight, 0); setTimeout(setAppHeight, 700, true); });
  if (window.visualViewport) {
    window.visualViewport.addEventListener('resize', setAppHeight);
    window.visualViewport.addEventListener('scroll', setAppHeight);
  }
  window.addEventListener('resize', setAppHeight);
  window.addEventListener('orientationchange', function () {
    setAppHeight();
    setTimeout(setAppHeight, 300, true);
  });
  window.addEventListener('load', setAppHeight);
})();


// ═══════════════════════════════════════
//  Auth token helpers
// ═══════════════════════════════════════
function getTokens() {
  return {
    access:  localStorage.getItem('rpg_access_token'),
    refresh: localStorage.getItem('rpg_refresh_token')
  };
}

function setTokens(access, refresh) {
  // Guarda só o que veio: uma resposta capenga não pode apagar o que já
  // estava aqui e transformar um tropeço em logout.
  if (access) localStorage.setItem('rpg_access_token', access);
  if (refresh) localStorage.setItem('rpg_refresh_token', refresh);
}

// ═══════════════════════════════════════════════════════════════════════
//  O que é de QUEM está logado sai do navegador; o que é do APARELHO fica
// ═══════════════════════════════════════════════════════════════════════
//
// O logout apagava só os dois tokens. Tudo o mais que o jogador tinha
// guardado ficava para o próximo que entrasse no mesmo navegador — e o item
// mais grave era a CHAVE DE API. Ela não só aparecia preenchida no campo do
// menu: `getApiKeys` a injeta em /api/session/start, então a conta nova
// gastava a cota (e a fatura) da conta anterior sem que ninguém percebesse.
//
// Também vazavam a contagem de uso, a cota do dia e as chaves
// `rpg_telas::<campanha>::…`, que carregam o NOME das campanhas do outro no
// próprio nome da chave.
//
// A lista é de EXCEÇÕES, e não de alvos, de propósito: tudo o que começa com
// `rpg_` é tratado como dado de usuário e vai embora, menos o punhado de
// preferências do aparelho listado aqui. Assim, quem acrescentar uma chave no
// futuro e esquecer deste arquivo erra para o lado seguro — a chave é apagada
// a mais, não vazada a menos.
const CHAVES_DO_APARELHO = new Set([
  'rpg_theme',
  'rpg_animacoes',
  'rpg_cenas',
  'rpg_font_master',
  'rpg_font_user',
  'rpg_font_menu',
  'rpg_barra_recolhida',
]);

function limparDadosDoUsuario() {
  let chaves = [];
  try {
    chaves = Object.keys(localStorage);
  } catch (_) {
    return;            // navegador sem armazenamento: nada a limpar
  }
  chaves.forEach(k => {
    if (CHAVES_DO_APARELHO.has(k)) return;
    // `access_token` é o nome antigo, ainda lido em game.html.
    if (!k.startsWith('rpg_') && k !== 'access_token') return;
    try { localStorage.removeItem(k); } catch (_) {}
  });
}

function clearTokens() {
  limparDadosDoUsuario();
}

// Chamado no login, ANTES de guardar os tokens novos.
//
// O logout é o caminho feliz, e não é o único: sessão que expira, aba
// fechada, ou simplesmente outra pessoa abrindo o navegador e entrando
// direto. Em qualquer um deles o localStorage do anterior continua lá. Por
// isso a troca de usuário também limpa — é a rede que pega o que o logout
// não pegou.
function entrarComoUsuario(userId) {
  let anterior = null;
  try { anterior = localStorage.getItem('rpg_user_id'); } catch (_) {}
  if (anterior && userId && anterior !== userId) limparDadosDoUsuario();
  try { if (userId) localStorage.setItem('rpg_user_id', userId); } catch (_) {}
}

function requireAuth() {
  const tokens = getTokens();
  if (!tokens.access) { 
    window.location.href = '/login.html'; 
    return false; 
  } 
  return true; 
}

// O Supabase GIRA o refresh token: cada uso invalida o anterior e devolve um
// novo. Isso faz da renovação um recurso de UMA bala. Quem gasta a bala e
// perde a resposta — a rede caiu, o computador dormiu, duas abas pediram ao
// mesmo tempo — fica com um papel velho na mão, e a próxima tentativa volta
// "Invalid Refresh Token: Already Used". O jogador cai no login no meio da
// cena, que é o pior momento possível.
//
// Três coisas guardam essa bala:
//
// 1. RENOVAR ANTES DE PRECISAR. O token diz quando vence (o exp do JWT).
//    Faltando pouco, a renovação acontece ANTES de a chamada sair, em vez de
//    gastarmos um 401 para descobrir o óbvio. É isto que conserta a tela que
//    ficou aberta uma hora: ao voltar, a sessão se renova sozinha, calada,
//    antes de o jogador escrever qualquer coisa.
// 2. UMA RENOVAÇÃO POR NAVEGADOR, NÃO POR ABA. A promessa em voo resolve as
//    chamadas simultâneas da MESMA aba; a trava do navigator.locks resolve a
//    segunda aba (e a janela do aplicativo instalado), que tem o seu próprio
//    JavaScript e o mesmo localStorage. Duas abas renovando com o mesmo papel
//    é o caminho conhecido para o Supabase matar a sessão inteira por suspeita
//    de reuso.
// 3. "O SERVIDOR DISSE NÃO" É DIFERENTE DE "NÃO DEU PARA PERGUNTAR". Só o 401
//    do /api/auth/refresh desloga. Queda de rede, 500 e 429 deixam a sessão de
//    pé: o jogador tenta de novo e segue jogando.
const MARGEM_DE_RENOVACAO = 120;   // segundos antes do vencimento

let _renovacaoEmVoo = null;

// Relógio do computador muito errado transformaria o item 1 num moedor de
// tokens: todo token nasceria vencido e cada chamada gastaria uma renovação.
// Ao primeiro sinal disso — o token recém-nascido já chega vencido — o
// proativo se desliga e o jogo volta a renovar só no 401, que funciona com
// qualquer relógio.
let _renovacaoProativa = true;

// Quantos segundos faltam para o token vencer, ou null quando não dá para
// saber (token que não é JWT, navegador sem atob, payload estranho). null
// nunca vira motivo para renovar: na dúvida, deixa o 401 decidir.
function _segundosAteVencer(token) {
  try {
    if (typeof atob !== 'function') return null;
    const partes = String(token || '').split('.');
    if (partes.length < 2) return null;
    const corpo = partes[1].replace(/-/g, '+').replace(/_/g, '/');
    const dados = JSON.parse(atob(corpo + '==='.slice((corpo.length + 3) % 4)));
    if (!dados || typeof dados.exp !== 'number') return null;
    return dados.exp - Math.floor(Date.now() / 1000);
  } catch (_) {
    return null;
  }
}

// Navegador antigo sem Web Locks faz o trabalho sem trava — volta a ser o
// comportamento de antes, que já era o melhor que dava para fazer.
//
// E a trava tem prazo: o navegador CONGELA abas paradas, e uma aba congelada
// segurando a trava deixaria as outras esperando para sempre — o jogo pendura
// em vez de renovar, que é pior do que o problema que a trava resolve. Depois
// de 5 segundos a renovação sai sem trava.
function _comTravaEntreAbas(tarefa) {
  const travas = (typeof navigator !== 'undefined') ? navigator.locks : null;
  if (!travas || !travas.request) return Promise.resolve().then(tarefa);

  let sinal = null;
  try { sinal = AbortSignal.timeout(5000); } catch (_) { sinal = null; }

  // "Começou" separa não conseguir a trava de a tarefa ter falhado: sem isso,
  // um erro DENTRO da renovação a faria acontecer duas vezes — e duas
  // renovações é exatamente o que não pode.
  let comecou = false;
  const embrulho = function () { comecou = true; return tarefa(); };
  const pedido = sinal
    ? travas.request('rpg_renovacao', { signal: sinal }, embrulho)
    : travas.request('rpg_renovacao', embrulho);

  return pedido.catch(function (e) {
    if (comecou) throw e;
    return tarefa();
  });
}

// Devolve { token, definitivo }. definitivo=true é o servidor dizendo que
// este refresh token não vale mais — só aí é hora de pedir login de novo.
function renovarSessao(tokenVencido) {
  if (_renovacaoEmVoo) return _renovacaoEmVoo;

  const emVoo = _comTravaEntreAbas(async () => {
    // Lido aqui dentro, com a trava na mão: se outra aba renovou enquanto
    // esperávamos, o trabalho já está feito e o papel não se gasta duas vezes.
    const guardado = localStorage.getItem('rpg_access_token');
    if (tokenVencido && guardado && guardado !== tokenVencido) {
      return { token: guardado, definitivo: false };
    }

    const refresh = localStorage.getItem('rpg_refresh_token');
    if (!refresh) return { token: null, definitivo: true };

    let res;
    try {
      res = await fetch(`${API}/api/auth/refresh`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ refresh_token: refresh })
      });
    } catch (_) {
      return { token: null, definitivo: false };   // não deu para perguntar
    }

    if (res.status === 401) return { token: null, definitivo: true };
    if (!res.ok) return { token: null, definitivo: false };

    let data;
    try { data = await res.json(); } catch (_) { return { token: null, definitivo: false }; }
    if (!data || !data.access_token) return { token: null, definitivo: false };

    setTokens(data.access_token, data.refresh_token);
    return { token: data.access_token, definitivo: false };
  }).catch(() => ({ token: null, definitivo: false }));

  // Quem já está esperando segue com a promessa em mãos — só as chamadas
  // FUTURAS abrem uma renovação nova.
  _renovacaoEmVoo = emVoo;
  emVoo.finally(() => { if (_renovacaoEmVoo === emVoo) _renovacaoEmVoo = null; });
  return emVoo;
}

// O token que a chamada vai levar, renovado por antecipação se estiver perto
// do fim. Nunca devolve nulo por causa de uma renovação frustrada: se não
// deu, manda o que tem e deixa o 401 decidir.
async function _tokenDaVez() {
  const atual = localStorage.getItem('rpg_access_token');
  if (!atual || !_renovacaoProativa) return atual;

  const faltam = _segundosAteVencer(atual);
  if (faltam === null || faltam > MARGEM_DE_RENOVACAO) return atual;

  const r = await renovarSessao(atual);
  if (!r.token) return atual;

  const faltamAgora = _segundosAteVencer(r.token);
  if (faltamAgora !== null && faltamAgora <= MARGEM_DE_RENOVACAO) _renovacaoProativa = false;
  return r.token;
}

function _encerrarSessao() {
  // Não redireciona se já estamos no login — senão vira laço.
  if (window.location.pathname.endsWith('/login.html')) return;
  clearTokens();
  window.location.href = '/login.html';
}

async function authFetch(url, opts = {}) {
  const headers = { 'Content-Type': 'application/json', ...(opts.headers || {}) };
  const usado = await _tokenDaVez();
  if (usado) headers['Authorization'] = `Bearer ${usado}`;

  const response = await fetch(url, { ...opts, headers });
  if (response.status !== 401) return response;

  // Outra chamada renovou enquanto esta estava no ar? Então não há o que
  // renovar: basta repetir com o token novo. Sem esta comparação, uma
  // requisição que saiu ANTES da renovação gastaria um refresh token à toa.
  let novo = localStorage.getItem('rpg_access_token');
  let definitivo = false;
  if (novo === usado) {
    const r = await renovarSessao(usado);
    novo = r.token;
    definitivo = r.definitivo;
  }

  if (!novo) {
    // Só derruba a sessão quando o servidor disse que o refresh token morreu,
    // e só se ninguém tiver renovado no meio-tempo. Rede fora não é sessão
    // morta, e deslogar aqui custaria o turno do jogador.
    if (definitivo && localStorage.getItem('rpg_access_token') === usado) _encerrarSessao();
    return response;
  }

  headers['Authorization'] = `Bearer ${novo}`;
  return fetch(url, { ...opts, headers });
}

// Voltar para a aba depois de um tempo parado é o momento clássico do token
// vencido. Renovar aqui é o que faz a hora esquecida não custar nada: quando
// o jogador volta a escrever, o token já é outro.
function _renovarAoVoltar() {
  if (!_renovacaoProativa) return;
  const atual = localStorage.getItem('rpg_access_token');
  if (!atual) return;
  const faltam = _segundosAteVencer(atual);
  if (faltam !== null && faltam <= MARGEM_DE_RENOVACAO) renovarSessao(atual);
}

if (typeof document !== 'undefined' && document.addEventListener) {
  document.addEventListener('visibilitychange', function () {
    if (!document.hidden) _renovarAoVoltar();
  });
}
if (typeof window !== 'undefined' && window.addEventListener) {
  window.addEventListener('focus', _renovarAoVoltar);
  window.addEventListener('online', _renovarAoVoltar);
}

// ═══════════════════════════════════════
//  Toast
// ═══════════════════════════════════════
// Um acontecimento (acontecimentos.js) vem com desenho e tom: ganha um selo e,
// com a pilha cheia, espera a vez em vez de empurrar o que ainda se lê.
const _recadosNaFila = [];
function showToast(msg, opcoes) {
  let pilha = document.getElementById('toasts');
  if (!pilha) {
    pilha = document.createElement('div');
    pilha.id = 'toasts';
    pilha.setAttribute('role', 'status');
    document.body.appendChild(pilha);
  }
  if (opcoes && pilha.children.length >= 3) { if (_recadosNaFila.length < 6) _recadosNaFila.push([msg, opcoes]); return; }
  const t = document.createElement('div');
  t.className = 'toast';
  t.textContent = msg;
  if (opcoes && opcoes.desenho && window.Mesa) {
    t.classList.add('toast-fato', `toast-${opcoes.tom || 'neutro'}`);
    t.insertAdjacentHTML('afterbegin', `<span class="toast-selo">${window.Mesa.icone(opcoes.desenho, 22)}</span>`);
  }
  pilha.appendChild(t);
  while (pilha.children.length > 3) pilha.firstChild.remove();
  // Frase comprida fica mais tempo: dá para ler até o fim.
  setTimeout(() => {
    t.remove();
    if (_recadosNaFila.length && pilha.children.length < 3) showToast(..._recadosNaFila.shift());
  }, Math.max(2800, String(msg || '').length * 65));
}

// ═══════════════════════════════════════
//  O bilhete de uma magia ou habilidade
// ═══════════════════════════════════════
// Aberto pelas listas de busca do wizard, do editor e da ficha do jogo. Cada
// linha da lista guarda aqui o que o "Adicionar" dela faz, e o bilhete chama
// pelo índice: um callback não cabe num atributo do HTML.
const _habInfoRegistry = [];

function showHabInfo(event, sp, regIdx, alreadyHas, limitReached) {
  event.stopPropagation();
  fecharHabInfo();

  const addFn = (typeof regIdx === 'number') ? _habInfoRegistry[regIdx] : null;
  if (alreadyHas === undefined) alreadyHas = !addFn;

  const nivel = sp.nivel_magia === 0 ? 'Truque'
              : sp.nivel_magia > 0   ? `${sp.nivel_magia}º círculo`
              : sp.nivel > 0         ? `Nível ${sp.nivel}` : '';
  const selos = [nivel, sp.escola, sp.ritual && 'Ritual', sp.concentracao && 'Concentração']
    .filter(Boolean).map(t => `<span>${escapeHtml(t)}</span>`).join('');
  const numeros = [['Dado', sp.dado], ['Mana', sp.custo_mana > 0 ? sp.custo_mana : '']]
    .filter(([, v]) => v).map(([r, v]) => `<div><small>${r}</small><b>${escapeHtml(v)}</b></div>`).join('');

  const popup = document.createElement('div');
  popup.id = 'hab-info-popup';
  popup.className = 'bilhete';
  popup.setAttribute('role', 'dialog');
  popup.setAttribute('aria-label', sp.nome || 'Detalhes');
  popup.innerHTML = `
    <button type="button" class="bilhete-x" onclick="fecharHabInfo()" aria-label="Fechar">✕</button>
    <div class="bilhete-nome">${escapeHtml(sp.nome || '')}</div>
    ${selos ? `<div class="bilhete-selos">${selos}</div>` : ''}
    ${numeros ? `<div class="bilhete-numeros">${numeros}</div>` : ''}
    ${sp.descricao ? `<div class="bilhete-texto">${escapeHtml(sp.descricao)}</div>` : ''}
    ${alreadyHas ? '<div class="bilhete-nota bilhete-tem">Já está na ficha</div>'
      : limitReached ? '<div class="bilhete-nota">Limite de truques ou magias atingido.</div>'
      : `<button type="button" class="bilhete-botao" onclick="_habInfoRegistry[${regIdx}]()">Adicionar</button>`}`;
  document.body.appendChild(popup);

  // Ao lado do clique, sem sair da janela. Aberto pelo teclado não há ponto do
  // clique (vem 0, 0): vale o lugar do item.
  const { width: l, height: a } = popup.getBoundingClientRect();
  const item = (event.currentTarget || event.target).getBoundingClientRect();
  const cx = event.clientX || item.left + 40, cy = event.clientY || item.top;
  const x = cx + 12 + l > innerWidth ? cx - 12 - l : cx + 12;
  const y = Math.min(cy + 12, innerHeight - a - 10);
  popup.style.left = `${Math.max(8, x)}px`;
  popup.style.top = `${Math.max(8, y)}px`;

  setTimeout(() => document.addEventListener('click', _cliqueForaDoBilhete), 50);
}

function _cliqueForaDoBilhete(e) {
  if (!document.getElementById('hab-info-popup')?.contains(e.target)) fecharHabInfo();
}

function fecharHabInfo() {
  document.getElementById('hab-info-popup')?.remove();
  document.removeEventListener('click', _cliqueForaDoBilhete);
}

// ═══════════════════════════════════════
//  Escape HTML
// ═══════════════════════════════════════
// Os doze espaços de equipamento da ficha, na ordem do motor (rpg/itens.py,
// SLOTS; test_espacos_de_equipamento confere que as duas listas batem). Os
// editores de ficha e a importação montam os campos daqui: antes cada um
// tinha os cinco de antes escritos à mão, e os de item mágico (anel, manto,
// botas...) não apareciam em lugar nenhum fora da Mochila.
const SLOTS_DE_EQUIPAMENTO = [
  { slot: 'armadura',        rotulo: 'Armadura',                    exemplo: 'Ex: Cota de malha' },
  { slot: 'escudo',          rotulo: 'Escudo',                      exemplo: 'Ex: Escudo' },
  { slot: 'arma_principal',  rotulo: 'Arma principal',              exemplo: 'Ex: Espada longa' },
  { slot: 'arma_secundaria', rotulo: 'Arma secundária / distância', exemplo: 'Ex: Arco curto, Besta leve' },
  { slot: 'amuleto',         rotulo: 'Amuleto (pescoço)',           exemplo: 'Ex: Amuleto de Saúde' },
  { slot: 'anel_1',          rotulo: 'Anel',                        exemplo: 'Ex: Anel de Proteção' },
  { slot: 'anel_2',          rotulo: 'Segundo anel',                exemplo: 'Ex: Anel de Resistência' },
  { slot: 'capa',            rotulo: 'Capa ou manto',               exemplo: 'Ex: Manto Élfico' },
  { slot: 'botas',           rotulo: 'Botas',                       exemplo: 'Ex: Botas Élficas' },
  { slot: 'luvas',           rotulo: 'Luvas ou braçadeiras',        exemplo: 'Ex: Manoplas de Força de Ogro' },
  { slot: 'cabeca',          rotulo: 'Cabeça',                      exemplo: 'Ex: Tiara do Intelecto' },
  { slot: 'cinto',           rotulo: 'Cinto',                       exemplo: 'Ex: Cinto de Força de Gigante' },
];
window.SLOTS_DE_EQUIPAMENTO = SLOTS_DE_EQUIPAMENTO;

// Equipamentos de uma ficha nova: os doze espaços, vazios, mais os dados.
function equipamentosVazios(ocupados) {
  const eq = {};
  SLOTS_DE_EQUIPAMENTO.forEach(s => { eq[s.slot] = null; });
  return Object.assign(eq, ocupados || {});
}
window.equipamentosVazios = equipamentosVazios;

function escapeHtml(s) {
  if (s == null) return '';
  return String(s).replace(/&/g,'&amp;').replace(/</g,'&lt;').replace(/>/g,'&gt;').replace(/"/g,'&quot;');
}

// ═══════════════════════════════════════
//  Dialog system (replaces alert/confirm)
// ═══════════════════════════════════════
let _dlgResolve = null;

let _dlgFoco = null;

// O desenho do selo de cada aviso. O tipo escolhe um; quem chama pode pedir
// outro ({ icone: 'bandeira' }).
const ICONES_DO_AVISO = {
  info:     '<path d="M6 4h11a2 2 0 0 1 2 2v12a2 2 0 0 1-2 2H8M6 4a2 2 0 0 0-2 2v2h4V6a2 2 0 0 0-2-2zM8 20a2 2 0 0 1-2-2v-1h4v1a2 2 0 0 1-2 2zM10 9h6M10 13h6"/>',
  warning:  '<path d="M12 3.500L21.500 20h-19z"/><path d="M12 10v4.500M12 17.300v.1"/>',
  danger:   '<path d="M12 3c-4.500 0-7.500 3-7.500 7 0 2.500 1.200 4.200 3 5.200V19h9v-3.800c1.800-1 3-2.700 3-5.200 0-4-3-7-7.500-7zM10 19v-2.500M14 19v-2.500"/><circle cx="9.200" cy="10.500" r="1.400"/><circle cx="14.800" cy="10.500" r="1.400"/>',
  success:  '<path d="M5 12.500l4.500 4.500L19 7.500"/>',
  bandeira: '<path d="M6 21V3.500M6 4.500c4-2 7 2 12 0v9c-5 2-8-2-12 0"/>',
  sair:     '<path d="M4 21V5a2 2 0 0 1 2-2h7a2 2 0 0 1 2 2v3M15 16v5M2.500 21H17M11 12h10M18 9l3 3-3 3"/>',
  lixeira:  '<path d="M4 7h16M9 7V4.500h6V7M6.500 7l1 13h9l1-13M10 11v5.500M14 11v5.500"/>',
  chave:    '<circle cx="8" cy="15" r="4.500"/><path d="M11.200 11.800L20 3M16 7l3 3M13.500 9.500l2 2"/>',
  desatar:  '<path d="M9 15l-2 2a3.500 3.500 0 0 1-5-5l3-3a3.500 3.500 0 0 1 5 0M15 9l2-2a3.500 3.500 0 0 1 5 5l-3 3a3.500 3.500 0 0 1-5 0M8 4v2M4 6h2M16 20v-2M20 18h-2"/>',
};

function desenhoDoAviso(id) {
  return `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">${ICONES_DO_AVISO[id] || ICONES_DO_AVISO.info}</svg>`;
}

// ═══════════════════════════════════════
//  Revelar campo secreto (chave de API, senha)
// ═══════════════════════════════════════
// Vive aqui porque o login e o menu usam o mesmo botão. O ícone (olho /
// olho cortado) é trocado pelo CSS a partir do aria-pressed — aqui só se
// mexe no estado, então não há como o ícone divergir dele.
//
// A revelação se desfaz sozinha: a intenção do botão é CONFERIR o que foi
// colado, não deixar a credencial parada na tela. Um clique manual cancela
// o timer.
const SEGUNDOS_CAMPO_VISIVEL = 20;
const _timersDeRevelacao = new WeakMap();

function alternarCampoSecreto(btn) {
  const campo = document.getElementById(btn.getAttribute('aria-controls'));
  if (!campo) return;
  _definirVisibilidade(btn, campo, campo.type === 'text');
}

function _definirVisibilidade(btn, campo, escondendo) {
  clearTimeout(_timersDeRevelacao.get(btn));
  const rotulo = btn.getAttribute('aria-label') || '';

  if (escondendo) {
    campo.type = 'password';
    btn.setAttribute('aria-pressed', 'false');
    btn.title = 'Mostrar';
    btn.setAttribute('aria-label', rotulo.replace('Esconder', 'Mostrar'));
    return;
  }

  campo.type = 'text';
  btn.setAttribute('aria-pressed', 'true');
  btn.title = `Esconder (some sozinho em ${SEGUNDOS_CAMPO_VISIVEL}s)`;
  btn.setAttribute('aria-label', rotulo.replace('Mostrar', 'Esconder'));
  _timersDeRevelacao.set(btn, setTimeout(
    () => _definirVisibilidade(btn, campo, true), SEGUNDOS_CAMPO_VISIVEL * 1000));
}

// Nomes usados pelo onclick inline de cada página.
// Precisa ser propriedade de `window`: um `const` no topo do script cria uma
// ligação léxica que NÃO entra no objeto global, e o onclick inline resolve
// identificadores pela cadeia elemento → document → window — ou seja, não
// enxergaria a função. (Antes era `function alternarChaveVisivel`, que vira
// propriedade de window; ao mover para cá, isso se perdeu.)
window.alternarCampoSecreto = alternarCampoSecreto;

// O nome de uma tela no gênero da campanha ("Tramas" no romance, "Casos" no
// mistério), da configuração que o servidor manda em /api/memory. Sem ela,
// o nome de sempre.
function nomeDaTela(chave, padrao) {
  const telas = (window._campaignConfig && window._campaignConfig.telas) || {};
  return telas[chave] || padrao;
}
window.nomeDaTela = nomeDaTela;

// Uma frase da tela no gênero da campanha. No romance não há "grupo": "O que
// o grupo sabe" vira "O que você sabe". Sem frase própria, a de sempre.
function frase(chave, padrao) {
  const frases = (window._campaignConfig && window._campaignConfig.frases) || {};
  return frases[chave] || padrao;
}
window.frase = frase;

// O estágio da relação (romance): o nome do degrau e uma barra em cinco
// segmentos, cheia até onde a relação está. No rompimento a barra fica
// apagada até onde ela chegou e o nome diz "rompimento". Vem pronto de
// rpg/relacoes.py; aqui é só desenho.
// Com `chave`, os segmentos entram em animarNumeros: o degrau novo acende.
function escadaDaRelacao(e, chave) {
  if (!e || !e.escada) return '';
  const esc = window.escapeHtml;
  const rompeu = e.atual === 'rompimento';
  const ate = e.escada.indexOf(rompeu ? e.chegou_a : e.atual);
  const segmentos = e.escada.map((d, i) =>
    `<span class="rel-segmento${i <= ate ? ' rel-segmento-cheio' : ''}${i === ate ? ' rel-segmento-atual' : ''}" title="${esc(d)}"></span>`).join('');
  const nome = rompeu
    ? `rompimento${e.chegou_a ? `<small> (chegaram a ${esc(e.chegou_a)})</small>` : ''}`
    : esc(e.atual);
  return `
    <div class="rel-escada${rompeu ? ' rel-escada-rompida' : ''}">
      <div class="rel-medidor-topo">
        <span class="rel-eixo">Estágio</span>
        <span class="rel-estagio">${nome}</span>
      </div>
      <div class="rel-segmentos" role="img" aria-label="Estágio da relação: ${esc(e.atual)}"${
        chave ? ` data-num="${esc(chave)}" data-valor="${rompeu ? -1 : ate}"` : ''}>${segmentos}</div>
    </div>`;
}
window.escadaDaRelacao = escadaDaRelacao;

// Os momentos marcantes, do mais recente para trás. Os que marcam uma
// mudança de estágio ("Começaram a namorar") têm um destaque próprio.
// Com `dono`, cada momento leva data-novo (marcarNovos): o que acabou de
// acontecer ganha destaque.
function linhaDoTempo(momentos, limite, dono) {
  const esc = window.escapeHtml;
  const lista = (momentos || []).slice(0, limite || undefined);
  if (!lista.length) return '';
  return `<ol class="rel-momentos">${lista.map(m => `
    <li class="rel-momento${m.tipo === 'estagio' ? ' rel-momento-estagio' : ''}${m.tipo === 'segredo' ? ' rel-momento-segredo' : ''}${m.tipo === 'encontro' ? ' rel-momento-encontro' : ''}"${
      dono ? ` data-novo="${esc(`mom:${dono}:${m.titulo}:${m.capitulo || ''}`)}"` : ''}>
      <span class="rel-momento-titulo">${esc(m.titulo)}</span>
      ${m.capitulo ? `<small class="rel-momento-cap">cap. ${esc(m.capitulo)}</small>` : ''}
      ${m.descricao ? `<span class="rel-momento-desc">${esc(m.descricao)}</span>` : ''}
    </li>`).join('')}</ol>`;
}
window.linhaDoTempo = linhaDoTempo;

// Os segredos que tocam uma pessoa, como o protagonista os vê: o que ele
// esconde dela, o que ela já sabe dele e o que ele sabe dela.
// Com `dono`, cada linha leva data-novo: o segredo que acabou de ser
// revelado quebra um selo de cera (marcarNovos).
function segredosDaPessoa(s, dono) {
  const esc = window.escapeHtml;
  if (!s) return '';
  const novo = (tipo, t) => dono ? ` data-novo="${esc(`seg:${dono}:${tipo}:${t}`)}"` : '';
  const itens = [
    ...(s.voce_esconde || []).map(t => `<li class="rel-seg rel-seg-esconde"${novo('esconde', t)}><span>Você esconde</span> ${esc(t)}</li>`),
    ...(s.sabe_dos_seus || []).map(t => `<li class="rel-seg rel-seg-revelado"${novo('sabe', t)}><span>Sabe do seu</span> ${esc(t)}</li>`),
    ...(s.voce_sabe_dele || []).map(x => `<li class="rel-seg rel-seg-sabe rel-seg-revelado"${novo('dele', x.titulo)}><span>Você sabe</span> ${esc(x.titulo)}${
      x.dono_sabe ? '' : ' <em>(não sabe que você sabe)</em>'}</li>`),
  ];
  return itens.length ? `<ul class="rel-segs">${itens.join('')}</ul>` : '';
}
window.segredosDaPessoa = segredosDaPessoa;

// Os encontros marcados com uma pessoa (romance), com quanto falta.
function encontrosDaPessoa(lista) {
  const esc = window.escapeHtml;
  if (!(lista || []).length) return '';
  return `<ul class="rel-encontros">${lista.map(e => `
    <li class="rel-encontro${e.em_breve || e.atrasado ? ' rel-encontro-alerta' : ''}">
      <span>Encontro</span> ${esc(e.o_que)} — ${esc(e.quando)}${e.onde ? `, ${esc(e.onde)}` : ''}
      <strong>(${esc(e.falta)})</strong></li>`).join('')}</ul>`;
}
window.encontrosDaPessoa = encontrosDaPessoa;

// As tensões de uma pessoa com outras (romance), só as já percebidas.
function tensoesDaPessoa(lista) {
  const esc = window.escapeHtml;
  if (!(lista || []).length) return '';
  return `<ul class="rel-tensoes">${lista.map(t => `
    <li class="rel-tensao-linha${t.intensidade >= 50 ? ' rel-tensao-forte' : ''}">
      <span>Tensão com ${esc(t.com)}</span> ${esc(t.tipo)}, ${esc(t.faixa)}</li>`).join('')}</ul>`;
}
window.tensoesDaPessoa = tensoesDaPessoa;
window.alternarChaveVisivel = alternarCampoSecreto;
window.alternarSenhaVisivel = alternarCampoSecreto;

// Abre a partida no servidor e guarda o que o game.html vai ler. Quem chama
// decide como ir para lá (o menu mergulha na peça; a missão rápida recarrega).
async function abrirSessao(campanha, modelo) {
  const res = await authFetch(`${API}/api/session/start`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ campaign: campanha, model: modelo, campaign_type: 'fantasia', is_new: false, story_mode: 'existing', story_input: '', genre: '' }),
  });
  const d = await res.json();
  if (!d.ok) throw new Error(d.error || 'Erro ao iniciar sessão');
  localStorage.setItem('rpg_session', JSON.stringify({
    campaign: d.campaign, model: d.model_label, model_id: d.model_id,
    campaign_type: d.campaign_type || 'fantasia', dnd_mode: !!d.dnd_mode,
    has_history: d.has_history, opening: d.opening,
    campaign_config: d.campaign_config || null, model_limits: d.model_limits,
    conversation_history: d.conversation_history || [],
    // Sem isto a conversa antiga (antes das últimas 200 falas) não tinha como
    // ser pedida: o botão dela nunca aparecia.
    historico_comeca_em: d.historico_comeca_em || 0,
    // A primeira carga do jogo manda a abertura; as outras só retomam (game.js).
    recem_aberta: true,
  }));
  return d;
}

function showAlert(title, msg, type = 'info') {
  return new Promise(r => { _dlgResolve = r; _openDlg(title, msg, type, [{label:'OK', primary:true, value:true}]); });
}
// opcoes: { icone (de ICONES_DO_AVISO), extra (HTML entre a mensagem e os
// botões), cancelar (o texto do botão de desistir) }
function showConfirm(title, msg, type = 'warning', confirmLabel = 'Confirmar', opcoes = {}) {
  return new Promise(r => {
    _dlgResolve = r;
    _openDlg(title, msg, type, [
      { label: opcoes.cancelar || 'Cancelar', primary: false, value: false },
      { label: confirmLabel, primary: true, value: true },
    ], opcoes);
  });
}

function _openDlg(title, msg, type, buttons, opcoes = {}) {
  const tipo = ['info', 'warning', 'danger', 'success'].includes(type) ? type : 'info';
  document.getElementById('dialog-box').className = `dialog-box aviso aviso-${tipo}`;
  document.getElementById('dialog-icon').innerHTML = desenhoDoAviso(opcoes.icone || tipo);
  document.getElementById('dialog-title').textContent = title;
  document.getElementById('dialog-message').innerHTML = `<div>${msg}</div>${opcoes.extra || ''}`;

  const btnsEl = document.getElementById('dialog-buttons');
  btnsEl.innerHTML = '';
  buttons.forEach(btn => {
    const el = document.createElement('button');
    el.type = 'button';
    el.textContent = btn.label;
    el.className = !btn.primary ? 'btn-ghost' : (tipo === 'danger' && buttons.length > 1) ? 'btn-danger' : 'btn-save';
    el.addEventListener('click', () => _closeDlg(btn.value));
    btnsEl.appendChild(el);
  });

  _dlgFoco = document.activeElement;
  document.getElementById('dialog-overlay').classList.remove('hidden');
  // Trava scroll do body (evita que overlay fixed fique desalinhado no mobile)
  if (!document.body.classList.contains('game-page')) {
    document.body.style.overflow = 'hidden';
  }
  // No que não tem volta, o Enter distraído cai em "Cancelar".
  setTimeout(() => btnsEl.querySelector(tipo === 'danger' ? 'button' : 'button:last-child')?.focus(), 50);
}

function _closeDlg(val) {
  document.getElementById('dialog-overlay').classList.add('hidden');
  // Restaura scroll do body
  if (!document.body.classList.contains('game-page')) {
    document.body.style.overflow = '';
  }
  // O teclado volta para onde estava antes do aviso.
  if (_dlgFoco && _dlgFoco.isConnected && _dlgFoco !== document.body) _dlgFoco.focus({ preventScroll: true });
  _dlgFoco = null;
  if (_dlgResolve) { _dlgResolve(val); _dlgResolve = null; }
}

document.addEventListener('DOMContentLoaded', () => {
  document.getElementById('dialog-overlay')?.addEventListener('click', function(e) {
    if (e.target === this) _closeDlg(false);
  });
  document.addEventListener('keydown', e => {
    if (e.key === 'Escape' && !document.getElementById('dialog-overlay')?.classList.contains('hidden'))
      _closeDlg(false);
  });
});

// ═══════════════════════════════════════
//  Sistema de Temas
// ═══════════════════════════════════════
// Cada tema é uma mesa diferente (moldura, tampo, cantos, letra dos títulos e
// o que se move em volta): static/css/temas.css, gerado por
// scripts/gerar_temas.py. O primeiro é o padrão, que mora em tabuleiro.css. Os
// ids antigos ficaram, para quem já tinha escolhido um não perder a escolha.
const THEMES = [
  { id: 'pergaminho',    label: 'Tabuleiro',               desc: 'Claro, moldura azul e filete de ouro' },
  { id: 'taverna',       label: 'Mesa da Taverna',         desc: 'Tábuas de carvalho à luz da lareira' },
  { id: 'floresta',      label: 'Clareira Antiga',         desc: 'Galhos, folhas e vaga-lumes' },
  { id: 'cerejeiras',    label: 'Festival das Cerejeiras', desc: 'Laca vermelha e pétalas caindo' },
  { id: 'oceano',        label: 'Carta Náutica',           desc: 'Moldura de corda e rosa dos ventos' },
  { id: 'poeira-ouro',   label: 'Caravana do Deserto',     desc: 'Azulejos, sóis e dunas' },
  { id: 'ardosia',       label: 'Reino do Gelo',           desc: 'Prata, cristais e neve' },
  { id: 'noite-tinta',   label: 'Observatório',            desc: 'Escuro: constelações e latão' },
  { id: 'sangue-dragao', label: 'Covil do Dragão',         desc: 'Escuro: escamas, garras e brasas' },
  { id: 'vitral',        label: 'Vitral da Catedral',      desc: 'Escuro: vidro colorido e chumbo' },
  { id: 'orbita',        label: 'Estação Orbital',         desc: 'Escuro: casco, painéis e sinais' },
];

function applyTheme(id) {
  document.documentElement.setAttribute('data-theme', id);
  localStorage.setItem('rpg_theme', id);
  document.querySelectorAll('.settings-theme-option').forEach(el => {
    const ativo = el.dataset.theme === id;
    el.classList.toggle('active', ativo);
    el.setAttribute('aria-pressed', String(ativo));
  });
  _pintarBarraDoAparelho();
}

// Quem clica num tema vê a mesa nova chegar por cima da velha (animacoes.js).
function trocarTema(id, de) {
  if (window.Anim) window.Anim.trocarTema(id, de); else applyTheme(id);
}

function loadTheme() {
  const salvo = localStorage.getItem('rpg_theme');
  const id = THEMES.some(t => t.id === salvo) ? salvo : 'pergaminho';
  document.documentElement.setAttribute('data-theme', id);
  _pintarBarraDoAparelho();
}

// A barra de cima do celular (e da janela instalada) na cor da moldura.
function _pintarBarraDoAparelho() {
  const meta = document.querySelector('meta[name="theme-color"]');
  const cor = getComputedStyle(document.documentElement).getPropertyValue('--tb-aro').trim();
  if (meta && cor) meta.content = cor;
}

// Neve, pétalas, brasas, vaga-lumes: os pontinhos que cada tema veste do seu
// jeito (temas.css). Só enfeite, por baixo das placas e fora do leitor de tela.
function montarAmbiente() {
  document.querySelectorAll('.tome, .tb-mesa').forEach(mesa => {
    if (mesa.querySelector(':scope > .tb-ambiente')) return;
    const camada = document.createElement('div');
    camada.className = 'tb-ambiente';
    camada.setAttribute('aria-hidden', 'true');
    camada.innerHTML = '<i></i>'.repeat(16);
    mesa.appendChild(camada);
  });
}

// ═══════════════════════════════════════
//  Animações
// ═══════════════════════════════════════
// Três escolhas. "Seguir o sistema" (o padrão) liga, a menos que o aparelho
// peça menos movimento (prefers-reduced-motion). O CSS desliga as animações e
// transições pelo atributo data-animacoes; o que é comandado pelo JS
// (animacoes.js, contar um número) pergunta a animacoesLigadas() antes.
const ANIMACOES = [
  { id: 'sistema',    label: 'Seguir o sistema', desc: 'Ligadas, a menos que o aparelho peça menos movimento' },
  { id: 'ligadas',    label: 'Ligadas',          desc: 'Peças caindo, dados rolando, golpes e magias' },
  { id: 'desligadas', label: 'Desligadas',       desc: 'Tudo troca na hora' },
];

function preferenciaDeAnimacoes() {
  try {
    const v = localStorage.getItem('rpg_animacoes');
    return ANIMACOES.some(a => a.id === v) ? v : 'sistema';
  } catch (_) { return 'sistema'; }
}

// html.anim-on liga as animações de animacoes.css. Encurtar a duração não basta para elas: no quadro em que a tela
// aparece, a animação ainda está no começo, e a tela seria vista fora do
// lugar. Sem animações, elas simplesmente não existem.
function _marcarAnimacoes() {
  document.documentElement.classList.toggle('anim-on', animacoesLigadas());
}

function loadAnimacoes() {
  document.documentElement.dataset.animacoes = preferenciaDeAnimacoes();
  _marcarAnimacoes();
}

function applyAnimacoes(id) {
  try { localStorage.setItem('rpg_animacoes', id); } catch (_) {}
  document.documentElement.dataset.animacoes = id;
  _marcarAnimacoes();
  document.querySelectorAll('.settings-anim-option').forEach(el =>
    el.classList.toggle('active', el.dataset.anim === id));
}
// O aparelho pode mudar de ideia com a página aberta.
try {
  window.matchMedia('(prefers-reduced-motion: reduce)').addEventListener('change', _marcarAnimacoes);
} catch (_) {}

function animacoesLigadas() {
  const v = document.documentElement.dataset.animacoes || preferenciaDeAnimacoes();
  if (v === 'desligadas') return false;
  if (v === 'ligadas') return true;
  return !(window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches);
}
window.animacoesLigadas = animacoesLigadas;

// Números e barras que mudam entre dois desenhos de uma tela. As telas
// redesenham tudo a cada ação, então a mudança só aparece comparando com o
// desenho anterior: marcados com data-num="chave" (o número é o texto do
// elemento, ou data-valor quando o elemento não é só o número) e
// data-barra="chave" (a largura). O número conta até o novo e pulsa
// (num-subiu, num-desceu); a barra desliza do valor antigo. A chave leva o
// dono (o nome do personagem): trocar de personagem não conta de um para o
// outro. Sem animações, só guarda os valores.
const _valoresAntes = new Map();

function _contar(el, de, ate, ms = 650) {
  const final = el.textContent;
  const casas = (String(ate).split('.')[1] || '').length;
  // "+35" (afeto, reputação) conta com o sinal: "+12", "+20"...
  const mais = final.trim().startsWith('+');
  const texto = (v) => `${mais && v > 0 ? '+' : ''}${v.toFixed(casas)}`;
  const inicio = performance.now();
  const passo = (agora) => {
    // O quadro pode ter nascido antes do `inicio`: sem o piso, a conta andava
    // um instante para trás.
    const k = Math.max(0, Math.min(1, (agora - inicio) / ms));
    const suave = 1 - Math.pow(1 - k, 3);
    if (!el.isConnected) return;
    el.textContent = k < 1 ? texto(de + (ate - de) * suave) : final;
    if (k < 1) requestAnimationFrame(passo);
  };
  requestAnimationFrame(passo);
}

function animarNumeros(raiz) {
  if (!raiz) return;
  const ligado = animacoesLigadas();
  raiz.querySelectorAll('[data-num]').forEach(el => {
    const soValor = el.dataset.valor !== undefined;
    const valor = Number(soValor ? el.dataset.valor : el.textContent.replace(',', '.').replace(/[^\d.-]/g, ''));
    if (!Number.isFinite(valor)) return;
    const chave = `num:${el.dataset.num}`;
    const antes = _valoresAntes.get(chave);
    _valoresAntes.set(chave, valor);
    if (!ligado || antes === undefined || antes === valor) return;
    if (!soValor) _contar(el, antes, valor);
    el.classList.remove('num-subiu', 'num-desceu');
    void el.offsetWidth;
    el.classList.add(valor > antes ? 'num-subiu' : 'num-desceu');
    if (window.Anim) window.Anim.mudou(el, valor - antes);
  });
  // A barra desliza na largura; com data-prop="left", é a marca que anda
  // (afeto, confiança, reputação: a posição num eixo de -100 a 100).
  raiz.querySelectorAll('[data-barra]').forEach(el => {
    const prop = el.dataset.prop === 'left' ? 'left' : 'width';
    const chave = `barra:${el.dataset.barra}`;
    // Redesenho no meio do deslize: o destino é o que já estava marcado.
    const alvo = el._alvo || el.style[prop];
    const antes = _valoresAntes.get(chave);
    _valoresAntes.set(chave, alvo);
    if (!ligado || antes === undefined || antes === alvo) return;
    el.style[prop] = antes;
    el._alvo = alvo;
    requestAnimationFrame(() => requestAnimationFrame(() => { el.style[prop] = alvo; el._alvo = ''; }));
  });
}
window.animarNumeros = animarNumeros;

// O que chegou numa lista desde o último desenho dela (um segredo revelado,
// um título, um fragmento de lenda, um momento): cada peça tem
// data-novo="chave" e ganha item-novo se a chave não estava lá. O primeiro
// desenho de um grupo só guarda, mesmo vazio: o que já existia ao abrir a
// tela não é novidade. Sem animações, também só guarda.
const _vistos = new Map();

function marcarNovos(raiz, grupo) {
  if (!raiz) return;
  const antes = _vistos.get(grupo);
  const agora = new Set(antes || []);
  const ligado = animacoesLigadas();
  raiz.querySelectorAll('[data-novo]').forEach(el => {
    const chave = el.dataset.novo;
    if (antes && ligado && !antes.has(chave)) el.classList.add('item-novo');
    agora.add(chave);
  });
  _vistos.set(grupo, agora);
}
window.marcarNovos = marcarNovos;

// Um destaque de uma vez (brilho, pulso): a classe sai quando a animação
// acaba, para poder voltar na próxima.
function destacar(el, classe) {
  if (!el || !animacoesLigadas()) return;
  el.classList.remove(classe);
  void el.offsetWidth;
  el.classList.add(classe);
  el.addEventListener('animationend', function tirar(e) {
    if (e.target !== el) return;
    el.classList.remove(classe);
    el.removeEventListener('animationend', tirar);
  });
}
window.destacar = destacar;

// ═══════════════════════════════════════
//  Sistema de Fontes
// ═══════════════════════════════════════
const FONT_CATEGORIES = [
  {
    id: 'master', label: 'Mestre', cssVar: '--font-master',
    storageKey: 'rpg_font_master', default: 'Literata',
    options: [
      { id: 'Literata',          label: 'Literata',          desc: 'Padrão — serifa de livro',  stack: "'Literata', serif" },
      { id: 'Lora',              label: 'Lora',              desc: 'Serifa clássica',           stack: "'Lora', serif" },
      { id: 'Crimson Text',      label: 'Crimson Text',      desc: 'Serifa elegante',           stack: "'Crimson Text', serif" },
      { id: 'EB Garamond',       label: 'EB Garamond',       desc: 'Serifa histórica',          stack: "'EB Garamond', serif" },
      { id: 'Libre Baskerville', label: 'Libre Baskerville', desc: 'Serifa legível',            stack: "'Libre Baskerville', serif" },
      { id: 'Merriweather',      label: 'Merriweather',      desc: 'Serifa moderna',            stack: "'Merriweather', serif" },
    ],
  },
  {
    id: 'user', label: 'Jogador', cssVar: '--font-user',
    storageKey: 'rpg_font_user', default: 'Caveat',
    options: [
      { id: 'Caveat',          label: 'Caveat',          desc: 'Caligrafia cursiva',        stack: "'Caveat', cursive" },
      { id: 'Kalam',           label: 'Kalam',           desc: 'Escrita à mão limpa',       stack: "'Kalam', cursive" },
      { id: 'Patrick Hand',    label: 'Patrick Hand',    desc: 'Manuscrito casual',          stack: "'Patrick Hand', cursive" },
      { id: 'Dancing Script',  label: 'Dancing Script',  desc: 'Cursiva elegante',           stack: "'Dancing Script', cursive" },
      { id: 'Lora',            label: 'Lora',            desc: 'Serifa — estilo do Mestre',  stack: "'Lora', serif" },
      { id: 'Crimson Text',    label: 'Crimson Text',    desc: 'Serifa elegante formal',     stack: "'Crimson Text', serif" },
      { id: 'EB Garamond',     label: 'EB Garamond',     desc: 'Serifa histórica formal',    stack: "'EB Garamond', serif" },
      { id: 'Raleway',         label: 'Raleway',         desc: 'Sem serifa moderno',         stack: "'Raleway', sans-serif" },
    ],
  },
  {
    id: 'menu', label: 'Títulos', cssVar: '--font-menu',
    storageKey: 'rpg_font_menu', default: 'tema',
    options: [
      { id: 'tema',               label: 'A letra do tema',    desc: 'Padrão: muda com a aparência', stack: 'var(--tb-titulo)' },
      { id: 'Cinzel',             label: 'Cinzel',             desc: 'Romano clássico',          stack: "'Cinzel', serif" },
      { id: 'Playfair Display',   label: 'Playfair Display',   desc: 'Display serifa',           stack: "'Playfair Display', serif" },
      { id: 'Cormorant Garamond', label: 'Cormorant Garamond', desc: 'Display elegante',         stack: "'Cormorant Garamond', serif" },
      { id: 'IM Fell English SC', label: 'IM Fell English',    desc: 'Estilo antigo manuscrito', stack: "'IM Fell English SC', serif" },
    ],
  },
];

// A letra dos títulos é do tema, a menos que o jogador escolha uma: a escolha
// vai em --titulo-escolhido, que os temas leem antes da deles.
function _vestirFonte(cat, opt) {
  const raiz = document.documentElement.style;
  raiz.setProperty(cat.cssVar, opt.stack);
  if (cat.id !== 'menu') return;
  if (opt.id === 'tema') raiz.removeProperty('--titulo-escolhido');
  else raiz.setProperty('--titulo-escolhido', opt.stack);
}

function applyFont(catId, fontId) {
  const cat = FONT_CATEGORIES.find(c => c.id === catId);
  if (!cat) return;
  const opt = cat.options.find(o => o.id === fontId) || cat.options[0];
  _vestirFonte(cat, opt);
  localStorage.setItem(cat.storageKey, fontId);
  document.querySelectorAll(`.settings-font-option[data-cat="${catId}"]`).forEach(el => {
    el.classList.toggle('active', el.dataset.font === fontId);
  });
}

function loadFonts() {
  const link = document.createElement('link');
  link.rel = 'stylesheet';
  link.href = 'https://fonts.googleapis.com/css2?family=Kalam:wght@400;700&family=Patrick+Hand&family=Dancing+Script:wght@400;600&family=Raleway:wght@400;500;600&family=Crimson+Text:ital,wght@0,400;0,600;1,400&family=EB+Garamond:ital,wght@0,400;0,500;1,400&family=Libre+Baskerville:ital,wght@0,400;1,400&family=Merriweather:ital,wght@0,400;0,700;1,400&family=Cinzel:wght@400;600&family=Cormorant+Garamond:ital,wght@0,400;0,600;1,400&family=IM+Fell+English+SC&family=Marcellus+SC&family=Philosopher:wght@400;700&family=Almendra:wght@400;700&family=Metamorphous&family=El+Messiri:wght@400;700&family=Kaisei+Decol:wght@400;700&family=Chakra+Petch:wght@400;700&family=Cinzel+Decorative:wght@400;700&family=Fondamento&display=swap';
  document.head.appendChild(link);
  FONT_CATEGORIES.forEach(cat => {
    const savedId = localStorage.getItem(cat.storageKey) || cat.default;
    const opt = cat.options.find(o => o.id === savedId) || cat.options[0];
    _vestirFonte(cat, opt);
  });
}

// ═══════════════════════════════════════
//  Painel de Configurações Unificado
// ═══════════════════════════════════════
const _GEAR = `<svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="12" r="3"/><path d="M19.4 15a1.65 1.65 0 0 0 .33 1.82l.06.06a2 2 0 0 1-2.83 2.83l-.06-.06a1.65 1.65 0 0 0-1.82-.33 1.65 1.65 0 0 0-1 1.51V21a2 2 0 0 1-4 0v-.09A1.65 1.65 0 0 0 9 19.4a1.65 1.65 0 0 0-1.82.33l-.06.06a2 2 0 0 1-2.83-2.83l-.06-.06A1.65 1.65 0 0 0 4.68 15a1.65 1.65 0 0 0-1.51-1H3a2 2 0 0 1 0-4h.09A1.65 1.65 0 0 0 4.6 9a1.65 1.65 0 0 0-.33-1.82l-.06-.06a2 2 0 0 1 2.83-2.83l.06.06A1.65 1.65 0 0 0 9 4.68a1.65 1.65 0 0 0 1-1.51V3a2 2 0 0 1 4 0v.09a1.65 1.65 0 0 0 1 1.51 1.65 1.65 0 0 0 1.82-.33l.06-.06a2 2 0 0 1 2.83 2.83l-.06.06A1.65 1.65 0 0 0 19.4 9a1.65 1.65 0 0 0 1.51 1H21a2 2 0 0 1 0 4h-.09a1.65 1.65 0 0 0-1.51 1z"/></svg>`;

function toggleSettingsPanel() {
  const panel    = document.getElementById('settings-panel');
  const backdrop = document.getElementById('settings-backdrop');
  if (!panel) return;

  if (panel.classList.contains('open')) {
    // Fechar: remove classe, espera a transição e então esconde via display:none
    panel.classList.remove('open');
    backdrop.classList.remove('open');
    setTimeout(() => {
      panel.style.display    = 'none';
      backdrop.style.display = 'none';
    }, 290);
  } else {
    // Abrir: torna visível primeiro, depois anima na próxima frame
    panel.style.display    = 'flex';
    backdrop.style.display = 'block';
    requestAnimationFrame(() => requestAnimationFrame(() => {
      panel.classList.add('open');
      backdrop.classList.add('open');
    }));
  }
}

function switchSettingsFontTab(catId) {
  document.querySelectorAll('.settings-font-tab').forEach(el =>
    el.classList.toggle('active', el.dataset.cat === catId));
  document.querySelectorAll('.settings-font-list').forEach(el =>
    el.classList.toggle('active', el.dataset.cat === catId));
}

function _injectSettingsPanel() {
  if (document.getElementById('settings-panel')) return;

  const savedTheme = document.documentElement.getAttribute('data-theme') || 'pergaminho';

  const themesHtml = `<div class="settings-temas">${THEMES.map(t => `
    <button class="settings-theme-option${t.id === savedTheme ? ' active' : ''}" type="button"
            data-theme="${t.id}" aria-pressed="${t.id === savedTheme}" onclick="trocarTema('${t.id}', this)">
      <span class="tema-mesa" aria-hidden="true"><span class="tema-placa">Aventura</span></span>
      <span class="settings-theme-label">${t.label}</span>
      <span class="settings-theme-desc">${t.desc}</span>
      <span class="settings-theme-check" aria-hidden="true"><svg viewBox="0 0 16 16" fill="none" stroke="currentColor" stroke-width="2.6" stroke-linecap="round" stroke-linejoin="round"><path d="M3 8.5l3.5 3.5L13 4.5"/></svg></span>
    </button>`).join('')}</div>`;

  const fontTabsHtml = FONT_CATEGORIES.map((cat, i) =>
    `<button class="settings-font-tab${i === 0 ? ' active' : ''}" data-cat="${cat.id}" onclick="switchSettingsFontTab('${cat.id}')">${cat.label}</button>`
  ).join('');

  const fontListsHtml = FONT_CATEGORIES.map((cat, i) => {
    const savedId = localStorage.getItem(cat.storageKey) || cat.default;
    const optsHtml = cat.options.map(opt => `
      <button class="settings-font-option${opt.id === savedId ? ' active' : ''}"
              data-cat="${cat.id}" data-font="${opt.id}"
              onclick="applyFont('${cat.id}','${opt.id}')" title="${opt.desc}">
        <span class="settings-font-name" style="font-family:${opt.stack}">${opt.label}</span>
        <span class="settings-font-desc">${opt.desc}</span>
      </button>`).join('');
    return `<div class="settings-font-list${i === 0 ? ' active' : ''}" data-cat="${cat.id}">${optsHtml}</div>`;
  }).join('');

  // Backdrop
  const backdrop = document.createElement('div');
  backdrop.id = 'settings-backdrop';
  backdrop.addEventListener('click', toggleSettingsPanel);
  document.body.appendChild(backdrop);

  // Painel
  const panel = document.createElement('div');
  panel.id = 'settings-panel';
  panel.innerHTML = `
    <div class="settings-panel-header">
      <span class="settings-panel-title">Configurações</span>
      <button class="settings-close-btn" onclick="toggleSettingsPanel()" aria-label="Fechar">✕</button>
    </div>
    <div class="settings-body">
      <div class="settings-section">
        <div class="settings-section-title">Aparência</div>
        ${themesHtml}
      </div>
      <div class="settings-section">
        <div class="settings-section-title">Animações</div>
        ${ANIMACOES.map(a => `
          <button class="settings-font-option settings-anim-option${a.id === preferenciaDeAnimacoes() ? ' active' : ''}"
                  data-anim="${a.id}" onclick="applyAnimacoes('${a.id}')">
            <span class="settings-font-name">${a.label}</span>
            <span class="settings-font-desc">${a.desc}</span>
          </button>`).join('')}
      </div>
      ${window.Cenas ? `<div class="settings-section">
        <div class="settings-section-title">Cenas de luta</div>
        ${window.Cenas.ESCOLHAS.map(a => `
          <button class="settings-font-option settings-cena-option${a.id === window.Cenas.escolha() ? ' active' : ''}"
                  data-cena="${a.id}" onclick="Cenas.guardar('${a.id}')">
            <span class="settings-font-name">${a.label}</span>
            <span class="settings-font-desc">${a.desc}</span>
          </button>`).join('')}
      </div>` : ''}
      <div class="settings-section">
        <div class="settings-section-title">Tipografia</div>
        <div class="settings-font-tabs">${fontTabsHtml}</div>
        ${fontListsHtml}
      </div>
    </div>`;
  document.body.appendChild(panel);

  // Botão desktop: fixed no topo-direito, visível apenas em telas largas
  // (não é adicionado ao #chat-area para não interferir no scroll)
  if (document.getElementById('chat-area')) {
    const wrapper = document.createElement('div');
    wrapper.id = 'settings-desktop-wrapper';
    const btn = document.createElement('button');
    btn.className = 'settings-trigger-btn settings-desktop-btn';
    btn.setAttribute('aria-label', 'Configurações');
    btn.innerHTML = _GEAR;
    btn.addEventListener('click', toggleSettingsPanel);
    wrapper.appendChild(btn);
    document.body.appendChild(wrapper);
  }

  // Botão fixo para páginas sem mobile-header (menu, login)
  if (!document.getElementById('mobile-header')) {
    const wrapper = document.createElement('div');
    wrapper.id = 'settings-fixed-wrapper';
    const btn = document.createElement('button');
    btn.className = 'settings-trigger-btn settings-fixed-btn';
    btn.setAttribute('aria-label', 'Configurações');
    btn.innerHTML = _GEAR;
    btn.addEventListener('click', toggleSettingsPanel);
    wrapper.appendChild(btn);
    document.body.appendChild(wrapper);
  }

  document.addEventListener('keydown', e => {
    if (e.key === 'Escape' && document.getElementById('settings-panel')?.classList.contains('open'))
      toggleSettingsPanel();
  });
}

// ═══════════════════════════════════════
//  Guia "Como Jogar" (injetado em game e menu)
// ═══════════════════════════════════════
const _HELP_ICON = `<svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="12" r="10"/><path d="M9.09 9a3 3 0 0 1 5.83 1c0 2-3 3-3 3"/><line x1="12" y1="17" x2="12.01" y2="17"/></svg>`;

const _GUIDE_HTML = `
  <div class="guide-box of-mesa" role="dialog" aria-modal="true" aria-labelledby="guide-titulo">
    <header class="of-topo">
      <div class="of-placa"><span class="of-disco redondo" id="guide-disco" aria-hidden="true"></span>
        <div><h2 id="guide-titulo">Como jogar</h2><p>Guia do aventureiro</p></div></div>
      <button type="button" class="of-voltar" onclick="closeGuide()" aria-label="Fechar o guia"><span>Fechar o guia</span></button>
    </header>

    <nav class="guide-indice" id="guide-indice" aria-label="Assuntos do guia"></nav>
    <div class="guide-body of-corpo">
      <div id="guide-mode-banner" class="guide-banner"></div>
      <details class="guide-sec" data-icone="fala" open>
        <summary>Conversando com o Mestre</summary>
        <div class="guide-sec-body">
          <p class="guide-intro">
            Aqui <b>você é o protagonista</b>. A inteligência artificial é o seu
            <b>Mestre</b>: ela narra o mundo, dá voz aos personagens, controla os
            inimigos e reage a tudo o que você decidir. Para jogar, basta
            <b>escrever o que o seu personagem faz ou diz</b>, em linguagem
            natural — como se contasse uma história junto com um amigo.
          </p>
          <p>Não existe forma "certa" de escrever. Diga o que quiser fazer:</p>
          <ul>
            <li>«Pergunto ao taberneiro sobre os rumores na estrada.»</li>
            <li>«Examino a porta com cuidado antes de a abrir.»</li>
            <li>«Tento convencer o guarda a me deixar passar.»</li>
          </ul>
          <p>
            O Mestre responde narrando o que acontece. Use <b>Enter</b> para
            enviar e <b>Shift+Enter</b> para pular uma linha.
          </p>
          <p class="guide-tip">
            Diferente de um chatbot comum, este Mestre <b>não esquece</b>: tudo
            o que importa (quem você conheceu, onde esteve, o que aconteceu)
            fica guardado numa memória à parte e volta sempre, mesmo depois de
            muitas horas de jogo.
          </p>
        </div>
      </details>

      <details class="guide-sec" data-icone="ferramenta">
        <summary>Você manda na história — corrigindo o Mestre</summary>
        <div class="guide-sec-body">
          <p>
            Esta é talvez a parte mais importante: <b>se você não gostar de
            como uma cena foi narrada, é só dizer</b>. O Mestre aceita
            correções e reescreve. Você é coautor, não um espectador.
          </p>
          <ul>
            <li>«Na verdade, meu personagem nunca concordaria com isso. Refaça a cena.»</li>
            <li>«Espera — eu nunca disse que larguei a espada.»</li>
            <li>«Prefiro que o NPC reaja com medo, não com raiva.»</li>
            <li>«Você trocou o nome do ferreiro; ele se chama Doran.»</li>
          </ul>
          <p>Também dá para ajustar o <b>tom e o ritmo</b> a qualquer momento:</p>
          <ul>
            <li>«Deixa a atmosfera mais sombria.»</li>
            <li>«Menos descrição, mais ação.»</li>
            <li>«Vá mais devagar, quero explorar este lugar.»</li>
          </ul>
          <p class="guide-tip">
            Se o Mestre inventar um detalhe errado (um item que você não tem,
            um lugar onde você nunca esteve), basta apontar e ele corrige.
          </p>
        </div>
      </details>

      <details class="guide-sec" data-icone="bifurca">
        <summary>A barra lateral e as telas</summary>
        <div class="guide-sec-body">
          <p>
            A barra lateral mostra a aventura de relance: onde o grupo está, o
            capítulo e a hora; uma linha por herói com a vida e o que pede
            atenção (condição, nível para subir, carga pesada); e a missão
            principal com o progresso. Tudo é clicável.
          </p>
          <p>
            Logo abaixo ficam os atalhos para as telas: <b>Grupo</b>,
            <b>Missões</b>, <b>Mapa</b>, <b>Diário</b>, <b>Personagens</b> e
            <b>Mochila</b>. No computador a barra pode ser recolhida numa coluna
            de ícones (as setas no alto). No celular, a faixa sob o título mostra
            o local, a hora e a vida do grupo, e a barra de baixo tem Grupo,
            Missões, Mapa, Diário e <b>Mais</b>, que abre o painel inteiro.
          </p>
          <p>
            O resumo da história é a primeira página do Diário ("Até aqui"), que
            também exporta o diário como arquivo <b>.md</b>. O uso do modelo, o
            modo de combate, voltar ao menu e sair ficam na engrenagem.
          </p>
        </div>
      </details>

      <details class="guide-sec" data-icone="livro">
        <summary>Os conceitos do jogo</summary>
        <div class="guide-sec-body">
          <p>Tudo o que o Mestre "lembra" é organizado nestes registros:</p>
          <dl class="guide-dl">
            <dt>Personagens</dt>
            <dd>As pessoas que você encontra (NPCs) e os companheiros do seu
              grupo. Cada um tem nome, descrição e um <i>status</i> (vivo,
              ferido, aliado, morto…).</dd>

            <dt>Locais</dt>
            <dd>Os lugares que você visita ou ouve falar. Ajudam o Mestre a
              manter o mapa do mundo coerente.</dd>

            <dt>Eventos</dt>
            <dd>Os marcos importantes da história — aquilo que aconteceu e que
              vale a pena lembrar mais tarde.</dd>

            <dt>Resumo</dt>
            <dd>Uma recapitulação curta de tudo até agora. Fica na página
              "Até aqui" do Diário, com o botão para editá-la.</dd>

            <dt>Observações (Flags)</dt>
            <dd>
              Uma <b>flag</b> é uma anotação que o mundo guarda: uma
              <b>decisão, um segredo ou um estado</b> que tem consequências
              mais tarde. Por exemplo: <code>portão_norte = aberto</code>,
              <code>rei_confia_em_você = sim</code>,
              <code>veneno_no_vinho = verdadeiro</code>. Servem para a
              história ser <b>coerente no longo prazo</b>: se você abriu um
              portão no capítulo 1, ele continua aberto no capítulo 5; se um
              NPC desconfia de você, isso pesa nas próximas conversas. As
              observações ficam no editor da campanha, no menu.
            </dd>

            <dt>Diário</dt>
            <dd>A narrativa escrita da aventura, dividida por capítulos.</dd>

            <dt>Validação</dt>
            <dd>Avisos automáticos (não são erros) que aparecem quando algo
              parece inconsistente — por exemplo, um personagem dado como
              morto sendo narrado como ativo. Você pode limpá-los quando
              quiser.</dd>
          </dl>
        </div>
      </details>

      <details class="guide-sec" data-icone="raio">
        <summary>Atalhos pelo chat — comandos /</summary>
        <div class="guide-sec-body">
          <p>
            Dentro do jogo, digite <b>/</b> no campo de mensagem para abrir o
            menu de comandos. Use as setas e <b>Enter</b> (ou <b>Tab</b>) para
            escolher; depois do comando, o menu sugere os nomes. Nomes podem
            ir sem acento e pela metade: <code>/ficha hel</code> abre a Helena.
            <code>/ajuda</code> mostra os comandos da campanha aberta.
          </p>
          <p><b>Em qualquer campanha:</b></p>
          <ul class="guide-cmds">
            <li><code>/ficha [nome]</code> — a ficha de alguém (sem nome, a sua)</li>
            <li><code>/personagens</code> — todos os personagens, com busca</li>
            <li><code>/grupo</code> — o grupo lado a lado</li>
            <li><code>/missoes [título]</code> — o livro de missões</li>
            <li><code>/mapa [lugar]</code> — os lugares e quem está em cada um</li>
            <li><code>/diario [capítulo]</code> — a história, capítulo a capítulo</li>
            <li><code>/resumo</code> — o resumo da história e onde você está</li>
            <li><code>/recapitular</code> — o Mestre narra o que aconteceu até aqui</li>
            <li><code>/lembrar &lt;texto&gt;</code> — pede ao Mestre para guardar algo</li>
            <li><code>/exportar</code> — baixa o diário em .md</li>
          </ul>
          <p>
            <b>Cada gênero fala a própria língua.</b> No romance o grupo é
            <code>/proximos</code> (ou <code>/relacoes</code>), as missões são
            <code>/tramas</code> e o mapa é <code>/lugares</code>, e há ainda
            <code>/segredos</code>, <code>/tensoes</code> e <code>/encontro</code>.
            No horror, <code>/sobreviventes</code> e <code>/objetivos</code>; no
            mistério, <code>/aliados</code> e <code>/casos</code>; na ficção
            científica, <code>/tripulacao</code> e <code>/contratos</code>; no
            faroeste, <code>/comparsas</code> e <code>/servicos</code>. Os nomes
            de sempre continuam valendo em todos.
          </p>
          <p class="guide-tip">
            O Mestre registra pessoas, lugares e acontecimentos sozinho. Se ele
            esquecer algo importante, use <code>/lembrar</code> ou simplesmente
            peça: «Registre o ferreiro Doran como personagem».
          </p>
        </div>
      </details>

      <details class="guide-sec" data-icone="rolo">
        <summary>Editando e corrigindo à mão</summary>
        <div class="guide-sec-body">
          <p>
            Durante o jogo, dá para ajustar à mão o que o Mestre errou ou
            esqueceu:
          </p>
          <ul>
            <li>Nas fichas, <b>Editar local</b> e <b>Corrigir ficha</b> abrem o
              editor; no Diário, <b>Editar</b> em cada entrada.</li>
            <li><b>Novo personagem</b> e <b>Novo membro do grupo</b> ficam no
              índice de Personagens; <b>Nova entrada</b>, no Diário.</li>
            <li>Dentro do editor, <b>Deletar Registro</b> remove o item.</li>
            <li><b>Limpar Todas</b> apaga os avisos de Validação.</li>
          </ul>
        </div>
      </details>

      <details id="guide-dnd-sec" class="guide-sec guide-dnd-block" data-icone="escudo">
        <summary>Modo D&amp;D — regras de verdade</summary>
        <div class="guide-sec-body">
          <p class="guide-dnd-note">
            <b>Atenção:</b> esta seção só vale para campanhas de
            <b>Regras D&amp;D</b>. Nos modos puramente narrativos (Fantasia,
            Romance, Horror…) nada disto aparece — lá a história é livre, sem
            fichas nem combate por turnos.
          </p>
          <p>
            No modo D&amp;D, além da narrativa, valem as <b>regras de D&amp;D
            5e</b>. A grande diferença: <b>os números são decididos por
            dados, não pela vontade do Mestre</b>. Ele não pode "decidir" que
            você acertou um golpe — ele <b>rola</b> e narra o resultado.
          </p>

          <dl class="guide-dl">
            <dt>A Ficha</dt>
            <dd>Cada personagem tem atributos (Força, Destreza, Constituição,
              Inteligência, Sabedoria, Carisma), Vida (HP), Mana (MP) para
              magias, Classe de Armadura (CA), nível, classe e raça.</dd>

            <dt>O botão de dados</dt>
            <dd>Quando o jogo pede um teste, você rola o seu próprio dado (d20
              e companhia) pelo botão de dado ao lado do campo de mensagem. O
              resultado <b>real</b> que você tirou é o que conta.</dd>

            <dt>Inventário e moedas</dt>
            <dd>Itens, equipamentos e moedas (ouro, prata, cobre). Equipar uma
              armadura ou escudo muda a sua CA automaticamente.</dd>

            <dt>Habilidades e magias</dt>
            <dd>Poderes e feitiços que normalmente custam Mana para usar.</dd>

            <dt>Condições</dt>
            <dd>Estados como Envenenado, Cego ou Atordoado, com efeitos
              mecânicos reais durante o combate.</dd>

            <dt>XP e subir de nível</dt>
            <dd>Você ganha experiência ao vencer desafios e sobe de nível
              automaticamente, ganhando vida, perícias e poderes.</dd>

            <dt>Descansos</dt>
            <dd>Descanso curto e descanso longo recuperam Vida, Mana e
              recursos.</dd>
          </dl>

          <p><b>Comandos exclusivos do D&amp;D:</b></p>
          <ul class="guide-cmds">
            <li><code>/status</code> — vida, mana, CA e condições do grupo</li>
            <li><code>/mochila [nome]</code> — itens, moedas e carga</li>
            <li><code>/magias [nome]</code> — magias e habilidades, com o que cada uma faz</li>
            <li><code>/combate</code> — volta à luta em andamento</li>
            <li><code>/rolar [fórmula]</code> — rola só para você: <code>/rolar</code>
              (um d20), <code>/rolar 2d6+3</code>, <code>/rolar 1d8+1d6</code>,
              <code>/rolar d20 vantagem</code></li>
          </ul>

          <h4 class="guide-h4">O combate: a tela tática</h4>
          <p>
            O combate acontece por <b>turnos</b>, seguindo uma ordem de
            iniciativa, numa tela dedicada (o "Pergaminho Épico") com cards de
            Vida/Mana e os botões <b>Atacar, Habilidade, Item, Mover,
            Manobras</b> e <b>Encerrar Turno</b>. Quem rola o dado, conta o
            dano, gasta a munição e cobra o alcance é o motor; os inimigos agem
            sozinhos. No fim da luta, o Mestre narra a batalha inteira de uma
            vez. O comando <code>/combate</code> reabre a tela.
          </p>

          <h4 class="guide-h4">Onde cada um está</h4>
          <p>
            A luta acontece num mapa: lugares ligados por caminhos pontilhados.
            Toque num lugar para ver a regra dele.
          </p>
          <ul>
            <li><b>Corpo a corpo só no mesmo lugar.</b> Para alcançar quem está
              longe, use <b>Mover</b> primeiro.</li>
            <li><b>Tiro de longe sai com desvantagem</b> — e atirar com um
              inimigo colado em você também.</li>
            <li><b>Sair de onde há inimigo dá a ele um ataque livre.</b> O
              seletor de movimento avisa quem está esperando no destino.</li>
            <li><b>O lugar conta.</b> Do alto se atira com vantagem; sair de
              terreno difícil custa mais; numa passagem estreita, o inimigo
              fecha o caminho; quem começa escondido ataca com vantagem.</li>
          </ul>
          <p class="guide-tip">
            Mover e buscar cobertura gastam o <b>Movimento</b>, não a Ação. A
            Disparada (dois passos de uma vez) custa a <b>Ação</b>.
          </p>

          <h4 class="guide-h4">Chefes</h4>
          <p>
            Criaturas lendárias agem <b>fora do próprio turno</b>: entre uma
            vez e outra, o chefe emenda um golpe. E poderes de <b>recarga</b>
            (o sopro do dragão) voltam quando um dado favorece — não é uma vez
            por luta, é um relógio que ninguém controla. Fique de olho no
            Diário de Combate: é lá que essas ações aparecem.
          </p>
          <p class="guide-tip">
            Na tela tática você pode fechar a tela no meio da luta (botão ✕) e
            <b>retomar depois</b> de onde parou — o combate fica pausado e
            salvo.
          </p>
        </div>
      </details>

      <details class="guide-sec" data-icone="sol">
        <summary>O mundo entre as aventuras</summary>
        <div class="guide-sec-body">
          <h4 class="guide-h4">O tempo passa</h4>
          <p>
            Viagem, vigília, espera pelo anoitecer: tudo consome horas, e o
            relance da barra lateral mostra o <b>dia e a hora</b> quando a sua campanha
            usa o relógio. Isso existe por um motivo concreto: o
            <b>descanso longo vale uma vez a cada 24 horas</b> e consome 8
            delas. Dormir depois de cada luta deixou de ser de graça.
          </p>
          <p>
            Se o grupo empurrar sem dormir, o preço é a <b>exaustão</b>: no
            nível 1 já atrapalha os testes, no 3 os ataques, no 4 corta o seu
            máximo de Vida pela metade. Um descanso longo devolve um nível —
            só um.
          </p>

          <h4 class="guide-h4">Missões</h4>
          <p>
            Quando você aceita uma tarefa, ela vira uma <b>missão</b> na barra
            lateral, com os objetivos e o progresso de cada um. Não precisa
            mais lembrar de cabeça o que foi combinado nem com quem — está
            escrito, junto com a recompensa prometida.
          </p>

          <h4 class="guide-h4">O que os NPCs lembram</h4>
          <p>
            Cada personagem guarda uma <b>atitude</b> em relação ao grupo, de
            hostil a leal, que sobe e desce conforme o que vocês fazem. E ela
            pesa: <b>convencer quem lhe deve a vida é mais fácil que convencer
            quem você roubou</b> — a dificuldade dos testes sociais muda de
            verdade.
          </p>

          <h4 class="guide-h4">Peso e dinheiro</h4>
          <p>
            O que você carrega tem peso. Passando da metade do que aguenta,
            você fica <b>sobrecarregado</b>: desvantagem em ataques e em
            esforço físico. Saquear tudo passou a ser uma escolha, não um
            reflexo. Nas lojas, o Mestre abre um estoque com preços, e a
            compra desconta da bolsa trocando ouro, prata e cobre sozinha —
            quem vende recebe metade da tabela.
          </p>
        </div>
      </details>

      <details class="guide-sec" data-icone="certo">
        <summary>Dicas rápidas</summary>
        <div class="guide-sec-body">
          <ul>
            <li>Seja específico: quanto mais detalhe na sua ação, melhor a narração.</li>
            <li>Não gostou de uma cena? <b>Corrija</b> — você é coautor.</li>
            <li>Confira o relance da barra lateral: quem está ferido, onde o grupo está, a missão da vez.</li>
            <li>Se o Mestre esquecer algo importante, salve à mão ou peça para ele salvar.</li>
            <li>Sua jornada é <b>salva automaticamente</b> quando você volta ao menu.</li>
          </ul>
        </div>
      </details>

      <details class="guide-sec guide-install-block" data-icone="bau" id="guide-install-sec">
        <summary>Instalar como aplicativo</summary>
        <div class="guide-sec-body">
          <p id="guide-install-status" class="guide-tip" style="display:none;"></p>
          <p>
            Dá para instalar o RPG Agent como um <b>aplicativo de verdade</b>:
            ele ganha um ícone na tela inicial e abre em <b>tela cheia</b>, sem
            a barra do navegador — igual a um app baixado de loja, mas sem
            ocupar espaço nem passar por loja nenhuma.
          </p>
          <button type="button" id="guide-install-btn" class="guide-install-btn btn-main" style="display:none;">
            Instalar agora
          </button>
          <div id="guide-install-android">
            <h4 class="guide-h4">Android (Chrome)</h4>
            <ul>
              <li>Toque no menu <b>⋮</b> no canto superior direito.</li>
              <li>Escolha <b>«Instalar aplicativo»</b> (ou «Adicionar à tela inicial»).</li>
              <li>Confirme — o ícone do RPG Agent aparece na sua tela inicial.</li>
            </ul>
          </div>
          <div id="guide-install-ios">
            <h4 class="guide-h4">iPhone / iPad (Safari)</h4>
            <ul>
              <li>Abra o site no <b>Safari</b> (só funciona pelo Safari).</li>
              <li>Toque no botão <b>Compartilhar</b> (o quadrado com a seta ↑).</li>
              <li>Role a lista e escolha <b>«Adicionar à Tela de Início»</b>.</li>
              <li>Toque em <b>Adicionar</b> — o ícone do RPG Agent aparece na tela inicial.</li>
            </ul>
          </div>
          <p class="guide-tip">
            Na primeira vez após um tempo parado, o app pode levar até cerca de
            1 minuto para acordar. É normal — ele entra sozinho assim que o
            servidor estiver pronto.
          </p>
        </div>
      </details>
    </div>
  </div>`;

function openGuide() {
  const ov = document.getElementById('guide-overlay');
  if (!ov) return;
  // No jogo, fecha a sidebar no mobile para não sobrepor
  if (typeof toggleSidebar === 'function') toggleSidebar(true);

  const mem = (typeof window !== 'undefined') ? window._lastMem : null;
  const banner = document.getElementById('guide-mode-banner');
  const STYLE_LABELS = {
    fantasia: 'Fantasia', dark_fantasy: 'Dark Fantasy', romance: 'Romance',
    horror: 'Horror', misterio: 'Mistério', scifi: 'Ficção Científica',
    faroeste: 'Faroeste'
  };

  if (banner) {
    if (!mem) {
      // Fora de uma campanha (ex.: menu): guia genérico, sem aviso de modo
      banner.className = 'guide-banner';
      banner.style.display = 'none';
    } else {
      banner.style.display = '';
      const isDnd = mem.dnd_mode === true || mem.campaign_type === 'dnd';
      const genero = STYLE_LABELS[mem.campaign_type] || 'Fantasia';
      const label = isDnd ? `${genero} com regras de D&D` : genero;
      if (isDnd) {
        banner.className = 'guide-banner is-dnd';
        banner.innerHTML = `Esta é uma campanha de <b>${label}</b>. Tudo abaixo se aplica, <b>incluindo a seção do Modo D&D</b> (fichas, dados e combate por turnos).`;
      } else {
        banner.className = 'guide-banner is-narrative';
        banner.innerHTML = `Esta é uma campanha <b>narrativa (${label})</b>. A história é livre e com memória — a seção <b>«Modo D&D»</b> no fim <b>não se aplica</b> a esta campanha.`;
      }
    }
  }

  _refreshInstallSection();

  _montarIndice(ov);
  guiaAbrir(0, false);
  ov.classList.remove('hidden');
}

// O índice sai das próprias seções. Na tela larga só uma aparece por vez, ao
// lado dele; no celular o índice some e as seções são uma sanfona.
function _montarIndice(ov) {
  const indice = document.getElementById('guide-indice');
  if (indice.childElementCount) return;
  document.getElementById('guide-disco').innerHTML = Mesa.icone('livro', 32);
  indice.innerHTML = [...ov.querySelectorAll('.guide-sec')].map((sec, i) => {
    const resumo = sec.querySelector('summary'), medalha = `<span class="of-medalha">${Mesa.icone(sec.dataset.icone, 21)}</span>`;
    const titulo = resumo.textContent.split(' — ')[0];
    resumo.innerHTML = `${medalha}<span>${resumo.innerHTML}</span>`;
    sec.addEventListener('toggle', () => { if (sec.open) guiaAbrir(i, false); });
    return `<button type="button" class="guide-casa" onclick="guiaAbrir(${i})">${medalha}<span>${escapeHtml(titulo)}</span></button>`;
  }).join('');
}

let _guiaAtual = 0;
function guiaAbrir(i, virar = true) {
  const ov = document.getElementById('guide-overlay');
  const secoes = [...ov.querySelectorAll('.guide-sec')];
  const mudou = secoes[i] !== secoes[_guiaAtual];
  secoes.forEach((s, j) => { if (s.open !== (j === i)) s.open = j === i; });
  ov.querySelectorAll('.guide-casa').forEach((b, j) => {
    if (j === i) b.setAttribute('aria-current', 'true'); else b.removeAttribute('aria-current');
  });
  if (virar) {
    ov.querySelector('.guide-body').scrollTop = 0;
    if (mudou && window.Anim) window.Anim.virarPagina(secoes[i], i > _guiaAtual ? 1 : -1);
  } else if (mudou && ov.querySelector('.guide-indice').getClientRects().length === 0) {
    secoes[i].scrollIntoView({ block: 'nearest' });
  }
  _guiaAtual = i;
}

function closeGuide() {
  const ov = document.getElementById('guide-overlay');
  if (ov) ov.classList.add('hidden');
}

function _makeHelpBtn(extraClass) {
  const btn = document.createElement('button');
  btn.className = 'help-trigger-btn' + (extraClass ? ' ' + extraClass : '');
  btn.setAttribute('aria-label', 'Como Jogar');
  btn.setAttribute('title', 'Como Jogar');
  btn.innerHTML = _HELP_ICON;
  btn.addEventListener('click', openGuide);
  return btn;
}

function _injectGuide() {
  // Só nas páginas de jogo e menu (não no login)
  const isGame = !!document.getElementById('chat-area');
  const isMenu = !!document.getElementById('campaign-list');
  if (!isGame && !isMenu) return;
  if (document.getElementById('guide-overlay')) return;

  // Overlay
  const ov = document.createElement('div');
  ov.id = 'guide-overlay';
  ov.className = 'of-tela hidden';
  ov.innerHTML = _GUIDE_HTML;
  document.body.appendChild(ov);

  // Botão no header mobile do jogo (antes da engrenagem)
  const mh = document.getElementById('mobile-header');
  if (mh) {
    const gear = mh.querySelector('.settings-trigger-btn');
    const btn = _makeHelpBtn();
    if (gear) mh.insertBefore(btn, gear); else mh.appendChild(btn);
  }

  // Botão flutuante de desktop (jogo), à esquerda da engrenagem
  if (isGame) {
    const wrapper = document.createElement('div');
    wrapper.id = 'guide-desktop-wrapper';
    wrapper.appendChild(_makeHelpBtn('help-desktop-btn'));
    document.body.appendChild(wrapper);
  }

  // Botão fixo para páginas sem header mobile (menu), à esquerda da engrenagem
  if (!mh) {
    const wrapper = document.createElement('div');
    wrapper.id = 'guide-fixed-wrapper';
    wrapper.appendChild(_makeHelpBtn('help-fixed-btn'));
    document.body.appendChild(wrapper);
  }
}

document.addEventListener('keydown', e => {
  if (e.key === 'Escape') closeGuide();
});

// ═══════════════════════════════════════
//  PWA: seção "Instalar como aplicativo" do guia
// ═══════════════════════════════════════
// Guarda o evento do Chrome/Android para acionar o instalador nativo a partir
// do nosso botão (em vez de depender do mini-banner padrão do navegador).
let _deferredInstallPrompt = null;

window.addEventListener('beforeinstallprompt', (e) => {
  e.preventDefault();
  _deferredInstallPrompt = e;
  _refreshInstallSection();
});

window.addEventListener('appinstalled', () => {
  _deferredInstallPrompt = null;
  _refreshInstallSection();
});

// true se já está rodando como app instalado (tela cheia, sem navegador).
function _isStandalone() {
  return window.matchMedia('(display-mode: standalone)').matches ||
         window.navigator.standalone === true;
}

// iPhone/iPad (inclui iPad recente que se identifica como "MacIntel").
function _isIOSDevice() {
  const ua = navigator.userAgent || '';
  return /iphone|ipad|ipod/i.test(ua) ||
         (navigator.platform === 'MacIntel' && navigator.maxTouchPoints > 1);
}

// Adapta a seção de instalação ao aparelho/estado atual.
function _refreshInstallSection() {
  const status = document.getElementById('guide-install-status');
  if (!status) return;  // guia ainda não injetado nesta página
  const btn     = document.getElementById('guide-install-btn');
  const android = document.getElementById('guide-install-android');
  const ios     = document.getElementById('guide-install-ios');

  // Já instalado: mostra confirmação e esconde instruções/botão.
  if (_isStandalone()) {
    status.style.display = '';
    status.textContent = 'Você já está usando o RPG Agent instalado como aplicativo.';
    if (btn) btn.style.display = 'none';
    if (android) android.style.display = 'none';
    if (ios) ios.style.display = 'none';
    return;
  }
  status.style.display = 'none';

  // Botão nativo: só aparece quando o navegador disponibiliza o prompt
  // (Chrome/Edge no Android e no desktop). iOS/Safari não expõe essa API.
  if (btn) {
    if (_deferredInstallPrompt) {
      btn.style.display = '';
      btn.onclick = async () => {
        const ev = _deferredInstallPrompt;
        if (!ev) return;
        _deferredInstallPrompt = null;
        btn.style.display = 'none';
        ev.prompt();
        try { await ev.userChoice; } catch (_) {}
        _refreshInstallSection();
      };
    } else {
      btn.style.display = 'none';
    }
  }

  // Mostra apenas as instruções relevantes ao aparelho.
  const isIOS = _isIOSDevice();
  if (android) android.style.display = isIOS ? 'none' : '';
  if (ios)     ios.style.display     = isIOS ? '' : 'none';
}

loadAnimacoes();
document.addEventListener('DOMContentLoaded', () => {
  loadTheme();
  loadAnimacoes();
  loadFonts();
  montarAmbiente();
  _injectSettingsPanel();
  _injectGuide();
});

// ═══════════════════════════════════════
//  Regras do motor
// ═══════════════════════════════════════
// O wizard e os editores tinham tabelas de regra próprias (limite de magias,
// círculo máximo, incrementos de atributo, mana, XP, proficiência, dado de
// vida), copiadas do motor à mão — e as cópias já discordavam dele. Agora elas
// vêm de /api/dnd/regras, geradas pelas mesmas funções que o jogo usa, e o
// navegador só lê.
//
// As páginas chamam Regras.carregar() antes de abrir o wizard ou um editor;
// os leitores são síncronos, para caber nos templates. Sem as regras
// carregadas, devolvem valores neutros em vez de inventar uma tabela.
const Regras = (() => {
  let dados = null;
  let carregando = null;
  const semAcento = (s) => String(s || '').toLowerCase().trim()
    .normalize('NFD').replace(/[̀-ͯ]/g, '');
  const nv = (n) => Math.min(20, Math.max(1, parseInt(n) || 1));
  let porNome = {};

  function carregar() {
    if (dados) return Promise.resolve(dados);
    if (!carregando) {
      carregando = authFetch(`${API}/api/dnd/regras`)
        .then(r => (r.ok ? r.json() : null))
        .then(d => {
          if (d && d.classes) {
            dados = d;
            porNome = {};
            Object.entries(d.classes).forEach(([k, v]) => { porNome[semAcento(k)] = v; });
          } else {
            carregando = null;
          }
          return dados;
        })
        .catch(() => { carregando = null; return null; });
    }
    return carregando;
  }

  const classe = (c) => porNome[semAcento(c)] || null;
  const noNivel = (lista, n, padrao) => {
    const v = lista ? lista[nv(n) - 1] : undefined;
    return v === undefined || v === null ? padrao : v;
  };
  const tabelaDeCusto = () => (dados && dados.custo_mana_por_nivel) || {};

  return {
    carregar,
    pronto: () => !!dados,
    /** {maxCantrips, maxSpells} da classe no nível, ou null se não conjura. */
    limiteDeMagias(c, n) {
      const k = classe(c);
      if (!k || !k.magias) return null;
      return { maxCantrips: noNivel(k.truques, n, 0), maxSpells: noNivel(k.magias, n, 0) };
    },
    circuloMaximo(c, n) {
      const k = classe(c);
      return k ? noNivel(k.nivel_max_magia, n, 0) : 0;
    },
    /** Quantos incrementos de atributo a classe já ganhou até o nível. */
    incrementos(c, n) {
      const k = classe(c);
      return ((k && k.niveis_asi) || []).filter(x => x <= nv(n)).length;
    },
    pontosPorIncremento: () => (dados ? dados.pontos_por_asi : 0),
    mana(c, n) {
      const k = classe(c);
      return k ? noNivel(k.mana, n, 0) : 0;
    },
    dadoDeVida(c) {
      const k = classe(c);
      return k ? k.hit_die : null;
    },
    xpProximo: (n) => (dados ? dados.xp_por_nivel[Math.min(nv(n), 19)] : null),
    proficiencia: (n) => (dados ? dados.proficiencia_por_nivel[nv(n) - 1] : null),
    /** Nível de uma magia pelo custo em mana; custo desconhecido é 1º círculo. */
    nivelPorCusto(custo) {
      const c = parseInt(custo) || 0;
      if (c === 0) return 0;
      const achado = Object.entries(tabelaDeCusto()).find(([, v]) => v === c);
      return achado ? parseInt(achado[0]) : 1;
    },
    custoPorNivel(nivel) {
      const v = tabelaDeCusto()[String(nivel)];
      return v === undefined ? 0 : v;
    },
  };
})();
window.Regras = Regras;

// ── O botão que espera o servidor ──────────────────────────────────
// Gravar leva um ou dois segundos, e a tela parada parecia clique perdido. O
// dado gira no botão até a resposta chegar; a função devolvida o restaura.
window.guardando = function (botao, texto) {
  if (!botao) return () => {};
  const antes = botao.innerHTML;
  botao.disabled = true;
  botao.classList.add('guardando');
  botao.setAttribute('aria-busy', 'true');
  botao.innerHTML = `<span class="dado-gerando">${window.Pecas ? window.Pecas.d20() : ''}<span>${window.escapeHtml(texto)}</span></span>`;
  return () => {
    botao.disabled = false;
    botao.classList.remove('guardando');
    botao.removeAttribute('aria-busy');
    botao.innerHTML = antes;
  };
};

// ── O que uma condição faz ─────────────────────────────────────────
// "Envenenado (10t)" não dizia o que muda nem quando passa. Recebe o que o
// servidor manda ({nome, duracao, faz, prazo}) e devolve uma frase.
window.condicaoCurta = function (c) {   // onde só cabe o nome e quando passa
  const nome = String((c && c.nome) || c || '');
  const quando = c && c.duracao && c.prazo ? ` (${c.prazo.replace(/^mais /, '')})` : '';
  return nome.charAt(0).toUpperCase() + nome.slice(1) + quando;
};
window.explicarCondicao = function (c) {
  const nome = String((c && c.nome) || c || '');
  const partes = [c && c.faz, c && c.prazo && (c.duracao ? `passa em ${c.prazo.replace(/^mais /, '')}` : c.prazo)].filter(Boolean);
  return nome.charAt(0).toUpperCase() + nome.slice(1) + (partes.length ? `: ${partes.join('; ')}` : '');
};
