// ═══════════════════════════════════════
//  menu.js  —  usado em menu.html
// ═══════════════════════════════════════
let selectedCampaign = null;

// ── Init ──
document.addEventListener('DOMContentLoaded', () => {
  if (!requireAuth()) return;
  loadCampaigns();
  loadOllamaModels();

  // Vale também para a lista de reserva do HTML, caso ela venha a incluir o
  // modelo padrão um dia. Sem a chave salva, não há como saber o ID real.
  const _sel = document.getElementById('model-select');
  if (_sel) {
    const guardado = _modeloGuardado(_sel);
    if (guardado) { _sel.value = guardado; _modeloEscolhidoPeloUsuario = true; }
    else _aplicarModeloPadrao(_sel);
  }
  loadGeminiModels();
  atualizarMestre();

  document.getElementById('marca-d20').innerHTML      = Pecas.d20();
  document.getElementById('peca-nova').innerHTML      = Pecas.vazio(_ICONES.mais);
  document.getElementById('peca-importar').innerHTML  = Pecas.vazio(_ICONES.importar);
  document.getElementById('peca-rapida').innerHTML    = Pecas.vazio(_ICONES.rapida);
  _recolherAtalhos();

  const mestre = document.getElementById('mestre-overlay');
  mestre?.addEventListener('mousedown', e => { if (e.target === mestre) fecharMestre(); });
  document.addEventListener('keydown', e => {
    if (e.key !== 'Escape' || !mestre || mestre.classList.contains('hidden')) return;
    // O aviso de "Apagar a chave" abre por cima: o Esc é dele.
    if (document.getElementById('dialog-overlay')?.classList.contains('hidden')) fecharMestre();
  });

  document.getElementById('import-overlay')?.addEventListener('click', function(e) {
    if (e.target === this) closeImportModal();
  });
});

// O utils.js põe a engrenagem e o "Como jogar" soltos na tela. No menu eles
// moram na barra de cima, ao lado de "Sair". Ele os cria no mesmo
// DOMContentLoaded, por isso a espera.
function _recolherAtalhos() {
  setTimeout(() => {
    const barra = document.getElementById('topo-atalhos');
    ['settings-fixed-wrapper', 'guide-fixed-wrapper'].forEach(id => {
      const el = document.getElementById(id);
      if (barra && el) barra.prepend(el);
    });
  }, 0);
}

// ── Logout ──
async function logout() {
  const ok = await showConfirm('Sair da conta?', 'As suas campanhas ficam guardadas.', 'warning', 'Sair', { icone: 'sair', cancelar: 'Ficar' });
  if (!ok) return;
  try { await authFetch(`${API}/api/session/end`, { method: 'POST' }); } catch (_) {}
  clearTokens();
  localStorage.removeItem('rpg_session');
  window.location.href = '/login.html';
}

// ═══════════════════════════════════════
//  Campanhas: a prateleira e o palco
// ═══════════════════════════════════════
//
// Cada campanha é uma peça na prateleira; a escolhida aparece grande no palco,
// com o grupo em cima, o que aconteceu por último e o botão de continuar. A
// mais recente já vem escolhida: abrir o menu e continuar é um clique só.
let _campanhas       = [];
let _listaJaEntrou   = false;

const _ICONES = {
  rapida:  '<path d="M7 3h10M7 21h10M8 3v4l4 5-4 5v4M16 3v4l-4 5 4 5v4"/>',
  lugar:   '<path d="M12 21c-4-5-6.5-8-6.5-11.5a6.5 6.5 0 0 1 13 0C18.5 13 16 16 12 21z"/><circle cx="12" cy="9.5" r="2.5"/>',
  hora:    '<circle cx="12" cy="12" r="8"/><path d="M12 7v5l3.5 2"/>',
  capitulo:'<path d="M6 21V4h12l-3 4 3 4H6"/>',
  editar:  '<path d="M4 20l1-4.5L16 4.5l3.5 3.5L8.5 19zM14 6.5l3.5 3.5"/>',
  apagar:  '<path d="M5 7h14M10 7V4h4v3M7 7l1 13h8l1-13M10.5 11v5M13.5 11v5"/>',
  mais:    '<path d="M12 5v14M5 12h14"/>',
  importar:'<path d="M12 4v11M7.5 11l4.5 4.5L16.5 11M4 17v3h16v-3"/>',
};
const _icone = nome => `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">${_ICONES[nome]}</svg>`;

const _txt = s => String(s ?? '')
  .replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;').replace(/"/g, '&quot;');

const _GENEROS = {
  fantasia: 'Fantasia', dark_fantasy: 'Dark fantasy', romance: 'Romance', horror: 'Horror',
  misterio: 'Mistério', scifi: 'Sci-fi', faroeste: 'Faroeste',
};

function _romano(n) {
  let resto = Math.max(1, Math.floor(Number(n) || 1)), saida = '';
  [[1000, 'M'], [900, 'CM'], [500, 'D'], [400, 'CD'], [100, 'C'], [90, 'XC'], [50, 'L'], [40, 'XL'], [10, 'X'], [9, 'IX'], [5, 'V'], [4, 'IV'], [1, 'I']]
    .forEach(([v, r]) => { while (resto >= v) { saida += r; resto -= v; } });
  return saida;
}

const _ehNumero = v => Number.isFinite(v);

async function loadCampaigns() {
  const list = document.getElementById('campaign-list');
  try {
    const res  = await authFetch(`${API}/api/campaigns`);
    // O authFetch já decide sozinho se a sessão morreu (e redireciona).
    // Limpar os tokens aqui derrubava quem só tinha perdido a corrida de
    // renovação, ou quem levou um 401 do próprio endpoint.
    if (res.status === 401) return;
    const data = await res.json();
    if (!Array.isArray(data)) throw new Error(data.error || 'resposta inesperada');
    _campanhas = data;
  } catch (e) {
    _campanhas = [];
    list.innerHTML = '';
    _contarCampanhas('Sem conexão');
    document.querySelector('.tb-menu').classList.add('sem-campanhas');
    _palcoVago('Não deu para buscar as suas campanhas',
      'O servidor não respondeu. As suas histórias continuam guardadas.',
      '<button type="button" class="tb-botao cheio" onclick="loadCampaigns()">Tentar de novo</button>');
    return;
  }

  const n = _campanhas.length;
  document.querySelector('.tb-menu').classList.toggle('sem-campanhas', n === 0);
  _contarCampanhas(n === 0 ? 'Nenhuma campanha ainda' : n === 1 ? '1 campanha guardada' : `${n} campanhas guardadas`);

  // A escolha sobrevive a recarregar a lista; a que sumiu dá lugar à mais
  // recente (a lista vem da última jogada para a mais antiga).
  if (!_campanhas.some(c => c.name === selectedCampaign)) selectedCampaign = n ? _campanhas[0].name : null;

  // Na primeira carga as peças entram uma a uma (--i dá o atraso); recarregar
  // a lista depois de salvar ou apagar não repete a entrada.
  const entra = !_listaJaEntrou;
  _listaJaEntrou = true;
  list.innerHTML = _campanhas.map((c, i) => `
      <button type="button" class="campaign-item${entra ? ' campanha-entra' : ''}"${entra ? ` style="--i:${i}"` : ''}
              onclick="selectCampaign(_campanhas[${i}].name)">
        ${Pecas.svg(c.genero, _semente(c), { esp: 17, anel: true })}
        <span class="campaign-item-name">${_txt(c.name)}</span>
        <span class="campaign-item-meta">${c.rapida ? (c.rapida.fim ? 'missão terminada' : `etapa ${c.rapida.etapa} de ${c.rapida.total}`)
          : `cap. ${_romano(c.chapter)}${_ehNumero(c.dia) ? ` · dia ${c.dia}` : ''}`}</span>
      </button>`).join('');
  _marcarEscolhida();
  desenharPalco(entra);
}

function _contarCampanhas(texto) {
  const alvo = document.getElementById('menu-contagem');
  if (alvo) alvo.textContent = texto;
}

function _marcarEscolhida() {
  document.querySelectorAll('#campaign-list .campaign-item').forEach((el, i) => {
    const sim = _campanhas[i]?.name === selectedCampaign;
    el.classList.toggle('selected', sim);
    el.setAttribute('aria-pressed', String(sim));
  });
}

function _palcoVago(titulo, texto, botoes) {
  const palco = document.getElementById('palco');
  palco.classList.remove('troca');
  palco.innerHTML = `
    <div class="tb-painel tb-vago">
      ${Pecas.svg('fantasia')}
      <h2>${titulo}</h2>
      <p>${texto}</p>
      <div class="tb-acoes">${botoes}</div>
    </div>`;
}

function _cartaoDoHeroi(h, i) {
  const temVida = _ehNumero(h.vida) && h.vida_max > 0;
  const parte = temVida ? Math.min(1, h.vida / h.vida_max) : 0;
  const grau = parte <= .25 ? ' class="critica"' : parte <= .5 ? ' class="baixa"' : '';
  return `
        <div class="tb-heroi" title="${_txt(h.nome)}${h.papel ? `, ${_txt(h.papel)}` : ''}">
          <span class="tb-rosto" style="background:${Pecas.rosto(i)}">${_txt(h.nome.charAt(0).toUpperCase())}</span>
          <span class="tb-heroi-texto">
            <span class="tb-heroi-nome"><b>${_txt(h.nome)}</b>${h.papel ? ` <i>${_txt(h.papel)}</i>` : ''}</span>
            ${temVida ? `<span class="tb-vida" aria-label="Vida ${h.vida} de ${h.vida_max}"><span class="tb-vida-fundo"><i${grau} style="width:${Math.round(parte * 100)}%"></i></span>${h.vida}/${h.vida_max}</span>` : ''}
          </span>
        </div>`;
}

// A campanha escolhida, em destaque. `troca` anima a entrada.
function desenharPalco(troca = false) {
  const palco = document.getElementById('palco');
  if (!palco) return;
  const c = _campanhas.find(x => x.name === selectedCampaign);
  if (!c) {
    _palcoVago('A mesa está pronta',
      'Crie a sua primeira campanha, do zero ou com a ajuda da IA. Se a história começou em outro chat, dá para trazê-la para cá.',
      `<button type="button" class="tb-botao tb-ouro" onclick="openWizard()">Criar campanha</button>
       <button type="button" class="tb-botao" onclick="Rapida.abrir()">${_icone('rapida')}Missão rápida</button>
       <button type="button" class="tb-botao" onclick="openImportModal()">${_icone('importar')}Importar</button>`);
    atualizarMestre();
    return;
  }

  const grupo = Array.isArray(c.grupo) ? c.grupo : [];
  const dados = [
    c.location ? `<span class="tb-lugar" title="${_txt(c.location)}">${_icone('lugar')}<b>${_txt(c.location)}</b></span>` : '',
    _ehNumero(c.dia) ? `<span>${_icone('hora')}Dia ${c.dia}${_ehNumero(c.hora) ? `, ${c.hora}h${String(c.minutos || 0).padStart(2, '0')}` : ''}</span>` : '',
    `<span>${_icone('capitulo')}Capítulo ${_romano(c.chapter)}</span>`,
    `<span class="tb-genero">${_GENEROS[c.genero] || 'Fantasia'} · ${c.dnd ? 'regras de D&amp;D' : 'narrativa livre'}</span>`,
  ].join('');
  const m = c.missao;
  const r = c.rapida;       // { etapa, total, fim } na missão rápida
  const missao = m ? `
        <div class="tb-missao">
          <small>${r ? `Missão rápida, etapa ${r.etapa} de ${r.total}` : `Missão em andamento`}${m.total && !r ? `, ${m.feitos} de ${m.total} objetivos` : ''}${m.outras ? `, e mais ${m.outras}` : ''}</small>
          <b>${_txt(m.titulo)}</b>
        </div>` : '';

  palco.innerHTML = `
    <div class="tb-palco-peca">${Pecas.svg(c.genero, _semente(c), { esp: 7, grupo })}</div>
    <section class="tb-painel tb-palco-ficha" aria-label="Campanha escolhida">
      <header>
        <span class="tb-rotulo">${c === _campanhas[0] ? 'Última que você jogou' : 'Campanha escolhida'}</span>
        <h2${c.name.length > 26 ? ' class="longo"' : ''}>${_txt(c.name)}</h2>
      </header>
      <div class="tb-dados">${dados}</div>
      <p class="tb-ultimo">${_txt(c.ultimo || 'Uma história que ainda vai começar.')}</p>
      ${grupo.length || missao ? `<div class="tb-grupo${grupo.length > 3 ? ' cheio' : ''}">${grupo.map(_cartaoDoHeroi).join('')}${missao}</div>` : ''}
      <p id="nota-chave" class="tb-nota-chave hidden">O Mestre precisa de uma chave de IA para narrar. <button type="button" onclick="abrirMestre()">Colocar a chave</button></p>
      <div class="tb-acoes">
        <button type="button" id="start-btn" class="tb-botao tb-ouro" onclick="startSession()">${_rotuloDeInicio(c)}</button>
        ${r ? '' : `<button type="button" class="tb-botao" onclick="openEditCampaign(event, selectedCampaign)">${_icone('editar')}Editar</button>`}
        <button type="button" class="tb-botao perigo" onclick="deleteCampaign(event, selectedCampaign)">${_icone('apagar')}Apagar</button>
      </div>
    </section>`;
  palco.classList.remove('troca');
  if (troca) { void palco.offsetWidth; palco.classList.add('troca'); if (window.Anim) window.Anim.palco(palco); }
  atualizarMestre();
}

// A missão rápida guarda a paisagem com que apareceu na mesa.
function _semente(c) { return c.rapida?.semente || c.name; }
function _rotuloDeInicio(c) { return c && c.rapida && c.rapida.fim ? 'Ver o resultado' : c && c.has_history === false ? 'Começar' : 'Continuar'; }

function selectCampaign(name) {
  if (name === selectedCampaign) return;
  selectedCampaign = name;
  _marcarEscolhida();
  desenharPalco(true);
}

async function deleteCampaign(e, name) {
  e.stopPropagation();
  const ok = await showConfirm(
    'Apagar campanha?',
    `<strong>${_txt(name)}</strong> será apagada para sempre, com a história e as fichas.`,
    'danger', 'Apagar', { icone: 'lixeira' }
  );
  if (!ok) return;
  await authFetch(`${API}/api/campaigns/${encodeURIComponent(name)}`, { method: 'DELETE' });
  // A peça cai da mesa.
  if (window.Anim) {
    const i = _campanhas.findIndex(c => c.name === name);
    await window.Anim.tirarPeca(document.querySelectorAll('#campaign-list .campaign-item')[i]);
  }
  if (selectedCampaign === name) selectedCampaign = null;
  loadCampaigns();
}

// ═══════════════════════════════════════
//  Ajustes do Mestre: o modelo e as chaves
// ═══════════════════════════════════════
let _focoAntesDoMestre = null;

function abrirMestre() {
  _focoAntesDoMestre = document.activeElement;
  desenharModelos();
  document.getElementById('mestre-overlay').classList.remove('hidden');
  const falta = _chaveQueFalta();
  (falta ? document.getElementById(`${falta}-api-key-input`)
         : document.querySelector('#modelos input:checked'))?.focus();
  document.querySelector('#modelos input:checked')?.closest('label').scrollIntoView({ block: 'nearest' });
}

function fecharMestre() {
  document.getElementById('mestre-overlay').classList.add('hidden');
  // A chave é gravada com um atraso depois da última tecla: fechar logo em
  // seguida não pode perdê-la.
  if (typeof salvarChavesNoServidor === 'function') salvarChavesNoServidor();
  atualizarMestre();
  if (_focoAntesDoMestre && document.contains(_focoAntesDoMestre)) _focoAntesDoMestre.focus();
}

// "★ Gemini 3.1 Flash-Lite — 15 RPM / 500 RPD" → nome, cota e se é o sugerido.
function _lerModelo(op) {
  const texto = op.textContent.trim();
  const [nome, cota = ''] = texto.replace(/^★\s*/, '').split(/\s+—\s+/);
  const n = cota.match(/([\d.,]+K?)\s*RPM\s*\/\s*([\d.,]+K?)\s*RPD/i);
  const mil = v => v.replace(/([\d.,]+)K/i, (_, x) => `${x.replace('.', ',')} mil`);
  let nota = n ? `${mil(n[1])} pedidos por minuto, ${mil(n[2])} por dia` : cota;
  if (!nota && op.value.startsWith('deepseek:')) nota = 'usa a chave da DeepSeek';
  return { nome, nota, sugerido: texto.startsWith('★') };
}

// Os cartões espelham o <select>, que continua sendo quem guarda a escolha.
function desenharModelos() {
  const sel = document.getElementById('model-select');
  const alvo = document.getElementById('modelos');
  if (!sel || !alvo) return;
  const cartao = op => {
    const m = _lerModelo(op);
    return `
      <label class="tb-modelo">
        <input type="radio" name="modelo" value="${_txt(op.value)}"${op.value === sel.value ? ' checked' : ''} onchange="escolherModelo(this.value)">
        <span class="tb-modelo-texto"><b>${_txt(m.nome)}</b>${m.nota ? `<small>${_txt(m.nota)}</small>` : ''}</span>
        ${m.sugerido ? '<span class="tb-selo ouro">sugerido</span>' : ''}
      </label>`;
  };
  alvo.innerHTML = Array.from(sel.querySelectorAll('optgroup')).map(g => {
    const ops = Array.from(g.querySelectorAll('option')).filter(o => !o.disabled);
    return ops.length ? `<h3>${_txt(g.label)}</h3>${ops.map(cartao).join('')}` : '';
  }).join('');
}

function escolherModelo(valor) {
  const sel = document.getElementById('model-select');
  sel.value = valor;
  onModelChange();
  try { localStorage.setItem('rpg_modelo', valor); } catch (_) {}
  atualizarMestre();
}

// O modelo que o jogador escolheu da última vez, se ainda existe na lista. Ele
// saiu da vista (mora nos Ajustes), então não pode voltar ao padrão sozinho.
function _modeloGuardado(sel) {
  let id = null;
  try { id = localStorage.getItem('rpg_modelo'); } catch (_) {}
  return id && Array.from(sel.options).some(o => o.value === id) ? id : null;
}

// Qual chave falta para o modelo escolhido; null quando não falta, ou quando o
// servidor ainda não disse.
function _chaveQueFalta() {
  if (!window._chavesConhecidas) return null;
  const val = document.getElementById('model-select')?.value || '';
  if (val.startsWith('ollama:')) return null;
  const qual = val.startsWith('deepseek:') ? 'deepseek' : 'google';
  return window._chavesDefinidas?.[qual] ? null : qual;
}

// O botão "Mestre" no alto: quem narra ou, se faltar, o aviso da chave.
function atualizarMestre() {
  const btn = document.getElementById('mestre-btn');
  const sel = document.getElementById('model-select');
  if (!btn || !sel) return;
  const falta = _chaveQueFalta();
  const op = sel.options[sel.selectedIndex];
  btn.classList.toggle('falta', !!falta);
  document.getElementById('mestre-nome').textContent = falta
    ? 'Falta a chave do Mestre'
    : `Mestre: ${op ? _lerModelo(op).nome : 'escolher'}`;
  document.getElementById('nota-chave')?.classList.toggle('hidden', !falta);
}

// ═══════════════════════════════════════
//  Iniciar sessão → redireciona para game.html
// ═══════════════════════════════════════
// A câmera mergulha na peça da campanha, e o jogo abre dali (animacoes.js).
async function irParaOJogo() {
  if (window.Anim && animacoesLigadas()) {
    document.body.classList.add('tb-saindo');
    await window.Anim.mergulhar(document.querySelector('#palco .peca'), selectedCampaign);
  }
  window.location.href = '/game.html';
}

async function startSession() {
  if (!selectedCampaign) return;
  const btn = document.getElementById('start-btn');
  const rotulo = btn.textContent;
  btn.disabled    = true;
  btn.textContent = 'Iniciando...';

  try {
    await abrirSessao(selectedCampaign, document.getElementById('model-select').value);
    await irParaOJogo();

  } catch (e) {
    btn.disabled    = false;
    btn.textContent = rotulo;
    await showAlert('Erro ao iniciar sessão', e.message, 'danger');
  }
}

// ═══════════════════════════════════════
//  Ollama
// ═══════════════════════════════════════
async function loadOllamaModels() {
  const group  = document.getElementById('ollama-optgroup');
  const status = document.getElementById('ollama-status');
  // A UI de Ollama foi removida do menu (não há optgroup). Sem o destino
  // dos modelos, abortar evita TypeError em group.innerHTML a cada load.
  if (!group) return;
  try {
    const res  = await fetch(`${API}/api/ollama/models`);
    const data = await res.json();
    if (!data.ok || !data.models.length) {
      group.innerHTML    = '<option value="" disabled>Nenhum modelo encontrado</option>';
      status.style.color = 'var(--text-muted)';
      status.textContent = data.ok ? 'Ollama conectado, sem modelos. Use: ollama pull <modelo>' : 'Ollama não encontrado (ollama serve).';
      return;
    }
    group.innerHTML    = data.models.map(m => `<option value="ollama:${m}">${m}</option>`).join('');
    status.style.color = 'var(--green)';
    status.textContent = `${data.models.length} modelo${data.models.length>1?'s':''} disponível${data.models.length>1?'is':''} no Ollama.`;
  } catch (_) {
    group.innerHTML    = '<option value="" disabled>Erro ao consultar Ollama</option>';
    status.style.color = 'var(--text-muted)';
    status.textContent = 'Não foi possível conectar ao Ollama.';
  }
}

// ═══════════════════════════════════════
//  Modelos Google (lista ao vivo)
// ═══════════════════════════════════════
//
// O <select> do menu nasce com uma lista fixa no HTML, que serve de RESERVA.
// Assim que há uma chave Google salva, perguntamos à própria API quais
// modelos ela enxerga e remontamos as opções com esses IDs. É o que impede a
// lista de envelhecer a cada modelo novo — e evita IDs adivinhados, já que
// eles vêm do Google, não de um palpite nosso.

let _modelosCarregados = false;
let _modeloEscolhidoPeloUsuario = false;

// Modelo preferido quando o jogador ainda não escolheu nenhum. Casamos pelo
// NOME de exibição, não pelo ID: o ID varia de versão para versão
// (gemini-3.1-flash-lite-preview tem sufixo, gemini-3-flash não), e quem
// manda nele é o Google. Pelo nome, o padrão continua valendo quando o ID
// mudar.
const MODELO_PADRAO = /3\.5\s*flash[\s-]*lite/i;

function _aplicarModeloPadrao(sel) {
  const alvo = Array.from(sel.options).find(
    o => MODELO_PADRAO.test(o.textContent) || MODELO_PADRAO.test(o.value)
  );
  if (!alvo) return false;
  sel.value = alvo.value;
  return true;
}

// A escolha guardada pode não estar na lista de reserva e aparecer só na que
// vem do Google: por isso ela é lida de novo aqui, sem conferir a lista.
function _escolhaGuardada() {
  let id = null;
  try { id = localStorage.getItem('rpg_modelo'); } catch (_) {}
  if (id) _modeloEscolhidoPeloUsuario = true;
  return id;
}

async function loadGeminiModels() {
  const sel    = document.getElementById('model-select');
  const status = document.getElementById('apikeys-status');
  if (!sel) return;

  // A chave mora no SERVIDOR: o navegador só sabe se ela existe. Perguntar
  // "tenho a chave aqui?" deixou de ser possível, e é esse o ponto.
  const temChave = !!(window._chavesDefinidas && window._chavesDefinidas.google);
  if (!temChave) {
    // Sem chave não dá para consultar: fica a lista de reserva do HTML.
    if (status && !_modelosCarregados) {
      status.style.color   = 'var(--text-muted)';
      status.textContent   = 'Salve a chave do Google para carregar a lista de modelos atualizada.';
    }
    return;
  }

  try {
    const res  = await authFetch(`${API}/api/gemini/models`, {
      method:  'POST',
      headers: { 'Content-Type': 'application/json' },
      // Sem corpo: o servidor pega a chave da conta de quem está logado.
      body:    JSON.stringify({}),
    });
    const data = await res.json();

    if (!data.ok || !data.models || !data.models.length) {
      if (status) {
        status.style.color = 'var(--gold-dim)';
        status.textContent = data.error === 'chave_invalida'
          ? 'A chave Google foi recusada — a lista de modelos está usando a reserva.'
          : 'Não foi possível consultar os modelos agora — usando a lista de reserva.';
      }
      return;
    }

    // Preserva a escolha atual, se o modelo ainda existir na lista nova.
    const escolhido = _escolhaGuardada() || sel.value;

    // As opções não-Google (DeepSeek, Ollama) continuam vindo do HTML.
    Array.from(sel.querySelectorAll('optgroup')).forEach(g => {
      const primeira = g.querySelector('option');
      if (primeira && !primeira.value.includes(':')) g.remove();
    });

    const porFamilia = {};
    data.models.forEach(m => {
      (porFamilia[m.familia] = porFamilia[m.familia] || []).push(m);
    });

    const fragmento = document.createDocumentFragment();
    Object.keys(porFamilia).forEach(familia => {
      const grupo = document.createElement('optgroup');
      grupo.label = familia;
      porFamilia[familia].forEach(m => {
        const op = document.createElement('option');
        op.value = m.id;
        // A API de listagem não informa cota; mostramos RPM/RPD só nos
        // modelos que o servidor conhece (MODEL_LIMITS). Sem parênteses e sem
        // a palavra "Recomendado": assim o rótulo cabe no <select> fechado,
        // que tem ~382px úteis. A estrela marca o mesmo modelo que
        // _aplicarModeloPadrao seleciona sozinho.
        const estrela = MODELO_PADRAO.test(m.label) || MODELO_PADRAO.test(m.id) ? '★ ' : '';
        op.textContent = (m.rpm && m.rpd)
          ? `${estrela}${m.label} — ${m.rpm} RPM / ${m.rpd} RPD`
          : `${estrela}${m.label}`;
        grupo.appendChild(op);
      });
      fragmento.appendChild(grupo);
    });
    sel.insertBefore(fragmento, sel.firstChild);

    // Se o jogador já escolheu à mão, a escolha dele manda. Caso contrário
    // cai no padrão (3.5 Flash Lite) e, sem ele na conta, na primeira opção.
    const aindaExiste = escolhido
      && sel.querySelector(`option[value="${CSS.escape(escolhido)}"]`);
    if (_modeloEscolhidoPeloUsuario && aindaExiste) {
      sel.value = escolhido;
    } else if (!_aplicarModeloPadrao(sel) && aindaExiste) {
      sel.value = escolhido;
    }

    _modelosCarregados = true;
    desenharModelos();
    atualizarMestre();
    if (status) {
      status.style.color = 'var(--green)';
      status.textContent = `${data.models.length} modelos disponíveis para a sua chave.`;
    }
  } catch (_) {
    if (status) {
      status.style.color = 'var(--text-muted)';
      status.textContent = 'Não foi possível consultar os modelos — usando a lista de reserva.';
    }
  }
}

function onModelChange() {
  // Só dispara em interação de verdade (evento change) — atribuir o valor por
  // código não passa por aqui. É o que faz a escolha do jogador vencer o
  // padrão numa recarga da lista.
  _modeloEscolhidoPeloUsuario = true;

  const sel    = document.getElementById('model-select');
  const val    = sel.value;
  const status = document.getElementById('ollama-status');
  if (val.startsWith('ollama:')) {
    const name   = val.replace('ollama:','').split(':')[0];
    const good   = ['qwen2.5','llama3.2','mistral','qwen3','deepseek'].some(g => name.toLowerCase().includes(g));
    status.style.color = good ? 'var(--green)' : 'var(--gold-dim)';
    status.textContent = good ? `"${name}" tem bom suporte a tool calling.` : `Aviso: "${name}" pode ter suporte limitado.`;
  } else if (val.startsWith('deepseek:')) {
    status.textContent = '';
  } else {
    status.textContent = '';
  }
}

// ═══════════════════════════════════════
//  Modal de importação
// ═══════════════════════════════════════
let currentImportTheme = 'fantasia';

function getImportPrompt(theme) {
  // As regras são uma caixa à parte, só nos gêneros em que o D&D faz sentido
  // (a caixa trava nos outros: setImportTheme).
  const isDnd = !!document.getElementById('import-dnd')?.checked && generoTemRegras(theme);
  // O romance tem relação em dois eixos, estágio, momentos, segredos,
  // encontros e tensões entre os outros; o JSON pede tudo isso.
  const romance = theme === 'romance';
  // A fantasia e o dark fantasy têm o mundo que reage: renome, facções,
  // títulos, laços dos companheiros, lendas, bestiário e mudanças nos lugares.
  const mundo = theme === 'fantasia' || theme === 'dark_fantasy';
  const themeFocus = {
    fantasia: "focando na magia do mundo, facções e feitos heroicos",
    dark_fantasy: "focando na atmosfera sombria, nos preços que o poder cobrou, nas cicatrizes e na moral cinzenta de cada escolha",
    romance:  "focando intensamente nos sentimentos, intimidade, segredos e no estado atual dos relacionamentos",
    horror:   "focando na tensão, nos traumas adquiridos, na sanidade e nos medos",
    misterio: "focando nas pistas coletadas, suspeitos, álibis e na linha investigativa",
    scifi:    "focando na tecnologia, implantes cibernéticos, corporações e recursos",
    faroeste: "focando na reputação, alianças, recompensas e na moralidade crua",
  };

  const foco = themeFocus[theme] + (isDnd ? ', e nas mecânicas de combate, itens, magias e progressão' : '');
  let prompt = `Analise meticulosamente toda a nossa conversa até agora. Você deve agir como um Arquivista de Mundos, extraindo não apenas fatos, mas a atmosfera, as nuances psicológicas e as ramificações de cada escolha. Extraia o máximo de detalhes possível para garantir a continuidade perfeita da narrativa, ${foco}.\n\nGere um JSON com EXATAMENTE esta estrutura:\n\n{\n`;
  prompt += `  "campaign_type": "${theme}",\n`;
  prompt += `  "dnd_mode": ${isDnd},\n`;
  prompt += `  "protagonist": "<nome exato do personagem principal do jogador>",
  "chapter": <número do capítulo atual>,\n`;
  prompt += `  "current_location": "<nome exato do local onde a história está agora>",\n`;
  prompt += `  "current_scene": "<detalhamento vívido da cena atual>",\n`;
  prompt += `  "story_summary": "<resumo denso de 10 a 15 linhas>",\n`;

  if (isDnd) {
    prompt += `  "combat_state": { "is_active": false, "initiative_order": [], "current_turn_index": 0, "round": 1, "turn_resolved": false },\n`;
  }

  prompt += `  "characters": {\n    "<Nome Exato Maiusculo e Minusculo>": {\n      "name": "<Nome Exato Maiusculo e Minusculo>",\n     "description": "<descrição física minuciosa>",\n      "traits": "<análise psicológica profunda>",\n      "status": "<vivo|morto|desaparecido|preso|inconsciente|outro>",\n      "notes": "<objetivos pessoais ocultos>",\n      "atitude": <inteiro de -100 (hostil) a 100 (leal): o que ESTE personagem sente pelo grupo. 0 se indiferente ou se mal se conhecem>`;

  if (mundo) {
    prompt += `,\n      "lealdade": <só nos companheiros do grupo: inteiro de -100 (à beira de partir) a 100 (até o fim) — se ele fica quando custar caro>,\n      "objetivo": "<só nos companheiros: o que ele quer da vida>",\n      "arco": {"titulo": "<a história pessoal dele: redenção, vingança, uma dívida>", "estado": "<em curso|cumprido|falhou|abandonado>", "passos": [{"texto": "<o que já aconteceu no arco>", "cap": <capítulo>}]}`;
  }

  if (romance) {
    prompt = prompt.replace('o que ESTE personagem sente pelo grupo', 'o AFETO deste personagem pelo protagonista (-100 aversão, 100 devoção)');
    prompt += `,\n      "confianca": <inteiro de -100 (desconfia) a 100 (confia de olhos fechados): o quanto ele acredita no protagonista>,\n      "vinculo": "<interesse romântico|namoro|melhor amiga|família|ex|rival|...>",\n      "estagio": "<conhecidos|amizade|flerte|namoro|compromisso|rompimento>",\n      "estagio_antes": "<só no rompimento: até onde a relação chegou>",\n      "momentos": [\n        {"titulo": "<o momento marcante em poucas palavras>", "descricao": "<uma frase>", "cap": <capítulo>}\n      ]`;
  }

  if (isDnd) {
    prompt += `,\n      "sheet": {\n        "classe": "<classe>", "raca": "<raça>", "nivel": 1, "xp": 0, "xp_proximo": 300,\n        "forca": 10, "destreza": 10, "constituicao": 10, "inteligencia": 10, "sabedoria": 10, "carisma": 10,\n        "vida_atual": 10, "vida_max": 10, "mana_atual": 0, "mana_max": 0, "ca": 10, "proficiencia": 2, "hit_die": 8,\n        "ouro": 0, "prata": 0, "cobre": 0,\n        "equipamentos": ${JSON.stringify(equipamentosVazios())},\n        "condicoes": [],\n        "death_saves_sucessos": 0, "death_saves_falhas": 0\n      },\n      "inventario": [\n        {"nome": "<nome_item>", "qtd": 1, "descricao": "<efeito>", "custom": false}\n      ],\n      "habilidades": [\n        {"nome": "<nome_hab>", "descricao": "<efeito>", "custo_mana": 0, "dado": "1d6"}\n      ]`;
  }

  prompt += `\n    }\n  },\n  "locations": {\n    "<nome_em_lowercase>": {\n      "name": "<Nome do Local>",\n      "description": "<descrição sensorial completa>",\n      "details": "<pontos geográficos específicos>",\n      "notes": "<eventos passados ocorridos aqui>"${mundo ? `,\n      "mudancas": [{"texto": "<como o lugar mudou pelo que o grupo fez>", "causa": "<o que o grupo fez>", "cap": <capítulo>}]` : ''}\n    }\n  },\n  "events": [\n    {\n      "index": 1,\n      "summary": "<narração detalhada>",\n      "characters_involved": "<nomes separados por vírgula>",\n      "location": "<onde ocorreu>",\n      "consequence": "<consequência imediata e ramificações>"\n    }\n  ],\n  "party": [\n    {\n      "name": "<nome>",\n      "role": "<função ou classe>",\n      "notes": "<fatos marcantes>"\n    }\n  ],\n  "quest_flags": {\n    "<nome_da_flag>": "<valor detalhado>"\n  },\n  "quests": {\n    "<titulo em lowercase>": {\n      "titulo": "<Titulo da Missao>",\n      "descricao": "<o que o grupo aceitou fazer>",\n      "status": "<ativa|concluida|falhou|abandonada>",\n      "quem_deu": "<quem encomendou>",\n      "recompensa": "<o que foi combinado>",\n      "objetivos": [{"texto": "<passo>", "feito": false}]\n    }\n  },\n  "diary": [\n    {\n      "chapter": <numero>,\n      "title": "<título evocativo>",\n      "content": "<narração em terceira pessoa com estilo literário>"\n    }\n  ]`;

  if (romance) {
    prompt += `,\n  "relogio": {"dia": <dia atual da história, 1 no começo>, "hora": <hora atual, 0 a 23>},\n  "segredos": {\n    "<titulo em lowercase>": {\n      "titulo": "<o segredo em poucas palavras>",\n      "descricao": "<uma frase>",\n      "dono": "<vazio se é do protagonista; senão, o nome de quem o guarda>",\n      "escondido_de": ["<só nos do protagonista: de quem ele esconde>"],\n      "sabem": ["<quem já sabe>"],\n      "revelado": <só nos dos outros: true se o protagonista já sabe>,\n      "como": "<contou|descobriu: como o protagonista ficou sabendo>"\n    }\n  },\n  "encontros": [\n    {"com": "<nome>", "dia": <dia no relógio acima>, "hora": <0 a 23>, "onde": "<lugar>", "o_que": "<jantar, cinema...>"}\n  ],\n  "tensoes": [\n    {"a": "<nome>", "b": "<outro nome, nunca o protagonista>", "tipo": "<ciume|rivalidade|magoa|desconfianca>", "intensidade": <0 a 100>, "percebida": <false se o protagonista ainda não notou>}\n  ]`;
  }
  if (mundo) {
    prompt += `,\n  "renome": {"valor": <0 a 100: o quanto o grupo é conhecido — 0 desconhecidos, 50 famosos no reino, 100 lendários>},\n  "faccoes": [\n    {"nome": "<reino, guilda, ordem, cidade, culto...>", "tipo": "<reino|guilda|ordem|cidade|culto|casa nobre|...>", "descricao": "<uma frase>", "reputacao": <-100 inimigos declarados a 100 heróis da causa>, "conhecida": <false se o grupo ainda não sabe que ela existe>}\n  ],\n  "titulos": [\n    {"titulo": "<como o mundo passou a chamar alguém>", "quem": "<nome, ou 'o grupo'>", "motivo": "<o feito>", "efeito": "<o que o título muda>"}\n  ],\n  "lendas": [\n    {"titulo": "<a lenda, profecia ou artefato>", "tipo": "<lenda|profecia|artefato perdido|mistério|ruína>", "verdade": "<o que ela é de fato, se já se sabe ou se a história deixou claro>", "fragmentos": [{"texto": "<o que o grupo ouviu, leu ou viu>", "fonte": "<de quem ou de onde>"}], "desfecho": "<só se a história já resolveu>"}\n  ],\n  "bestiario": [\n    {"nome": "<criatura>", "tipo": "<fera|morto-vivo|dragão|...>", "descricao": "<como ela é>", "fatos": ["<o que o grupo sabe dela>"], "fraquezas": ["<fraquezas descobertas>"], "encontros": <quantas vezes a encontraram>, "derrotadas": <quantas venceram>}\n  ]`;
  }
  prompt += `\n}\n\nResponda APENAS com o JSON, sem explicações, sem blocos de código markdown.`;

  return prompt;
}

function setImportTheme(theme) {
  currentImportTheme = theme;
  const caixa = document.getElementById('import-dnd');
  if (caixa) {
    const pode = generoTemRegras(theme);
    // Guarda a escolha ao travar e devolve ao destravar: trocar de aba para
    // ver o prompt do romance não pode desligar as regras da fantasia.
    if (!pode && !caixa.disabled) caixa.dataset.antes = caixa.checked ? '1' : '';
    if (pode && caixa.disabled) caixa.checked = caixa.dataset.antes === '1';
    if (!pode) caixa.checked = false;
    caixa.disabled = !pode;
    document.getElementById('import-regras-dica')?.classList.toggle('hidden', pode);
  }
  document.querySelectorAll('.import-tab').forEach(btn => {
    btn.setAttribute('aria-pressed', String(btn.dataset.theme === theme));
  });
  Oficina.placaDoGenero('import-disco', theme);
  document.getElementById('import-prompt-text').textContent = getImportPrompt(theme);
  // Reseta feedback de cópia
  const copyBtn = document.getElementById('copy-prompt-btn');
  if (copyBtn) { copyBtn.textContent = 'Copiar'; copyBtn.classList.remove('feito'); }
}

function openImportModal() {
  document.getElementById('import-json-input').value        = '';
  document.getElementById('import-campaign-name').value     = '';
  document.getElementById('import-json-status').textContent = '';
  importConferido(null);
  const generos = document.getElementById('import-generos');
  if (!generos.childElementCount) generos.innerHTML = Oficina.colmeia(g => `setImportTheme('${g}')`, 'import-tab');
  document.getElementById('import-confirm-btn').disabled    = true;
  document.getElementById('import-overlay').classList.remove('hidden');
  // Preenche prompt com o gênero padrão (fantasia, com a caixa de regras de
  // D&D marcada) e reseta abas. Era 'dnd', de quando D&D era uma aba de
  // gênero: nenhuma aba ficava ativa.
  setImportTheme('fantasia');
}

function closeImportModal() {
  document.getElementById('import-overlay').classList.add('hidden');
}

function copyImportPrompt() {
  const text = getImportPrompt(currentImportTheme);
  navigator.clipboard.writeText(text).then(() => {
    const btn = document.getElementById('copy-prompt-btn');
    btn.textContent = 'Copiado!';
    btn.classList.add('feito');
    window.Anim?.carimbou(document.querySelector('.of-casa[data-casa="1"] .of-numero'));
    setTimeout(() => { btn.textContent = 'Copiar'; btn.classList.remove('feito'); }, 2000);
  });
}

// O que veio no JSON, em três peças: quem, onde e o que aconteceu. Enquanto
// não há um JSON que sirva, ficam apagadas.
function importConferido(parsed) {
  const caixa = document.getElementById('import-conferido');
  const conta = v => Array.isArray(v) ? v.length : Object.keys(v || {}).length;
  const antes = caixa.classList.contains('valido');
  caixa.classList.toggle('valido', !!parsed);
  document.querySelector('.of-casa[data-casa="2"]').classList.toggle('feita', !!parsed);
  caixa.innerHTML = [['peao', 'personagens', parsed?.characters], ['alfinete', 'lugares', parsed?.locations], ['rolo', 'eventos', parsed?.events]]
    .map(([icone, nome, v]) => `<div><span class="of-medalha">${Oficina.icone(icone, 24)}</span><b>${parsed ? conta(v) : '–'}</b><small>${nome}</small></div>`).join('');
  if (parsed && !antes) window.Anim?.carimbou(document.querySelector('.of-casa[data-casa="2"] .of-numero'));
}

function onImportJsonChange() {
  const raw    = document.getElementById('import-json-input').value.trim();
  const status = document.getElementById('import-json-status');
  const btn    = document.getElementById('import-confirm-btn');
  if (!raw) { status.textContent = ''; btn.disabled = true; importConferido(null); return; }

  const cleaned = raw.replace(/^```(?:json)?\s*/i,'').replace(/\s*```$/i,'').trim();
  try {
    const parsed   = JSON.parse(cleaned);
    const required = ['characters','locations','events','story_summary'];
    const missing  = required.filter(k => !(k in parsed));
    if (missing.length) {
      status.dataset.tom = '';
      status.textContent = `Atenção: JSON válido, mas faltam campos: ${missing.join(', ')}`;
    } else {
      const chars = Object.keys(parsed.characters||{}).length;
      const locs  = Object.keys(parsed.locations||{}).length;
      const evts  = (parsed.events||[]).length;
      status.dataset.tom = 'bom';
      status.textContent = `✓ JSON válido — ${chars} personagens, ${locs} locais, ${evts} eventos`;
    }
    btn.disabled = false;
    importConferido(parsed);
    document.getElementById('import-json-input').dataset.cleaned = cleaned;
  } catch (e) {
    status.dataset.tom = 'ruim';
    status.textContent = `✕ JSON inválido: ${e.message}`;
    btn.disabled = true;
    importConferido(null);
  }
}

async function confirmImport() {
  const cleaned = document.getElementById('import-json-input').dataset.cleaned;
  const name    = document.getElementById('import-campaign-name').value.trim();
  if (!cleaned) { await showAlert('Erro','Cole o JSON antes de importar.','danger'); return; }
  if (!name)    { await showAlert('Erro','Digite um nome para a campanha.','danger'); return; }

  const btn = document.getElementById('import-confirm-btn');
  btn.textContent = 'Importando...'; btn.disabled = true;

  try {
    const parsed = JSON.parse(cleaned);
    const res    = await authFetch(`${API}/api/campaigns/import`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ name, campaign: parsed }),
    });
    const data = await res.json();
    if (!res.ok) { await showAlert('Erro ao importar', data.error||'Erro desconhecido.','danger'); btn.textContent='Importar'; btn.disabled=false; return; }
    closeImportModal();
    loadCampaigns();
    showToast(`Campanha "${data.name}" importada.`);
  } catch (e) {
    await showAlert('Erro ao importar', e.message, 'danger');
    btn.textContent = 'Importar Campanha'; btn.disabled = false;
  }
}

// ═══════════════════════════════════════════════════════════
//  WIZARD DE CRIAÇÃO DE CAMPANHA
// ═══════════════════════════════════════════════════════════

// ── Tabelas D&D ──────────────────────────────────────────
// ── Equipamentos iniciais por classe (D&D 5e) ────────────────────────────
const CLASS_EQUIPMENT_WZ = {
  bárbaro:     { arm:'armadura de peles',   arma:'machado de mão',     esc:null,              inv:[
    {nome:'Machado de Mão',    qtd:1,  descricao:'Dano: 1d6 cortante. Arma leve, versátil.'},
    {nome:'Adaga',             qtd:2,  descricao:'Dano: 1d4 perfurante. Leve, jogável (6m).'},
    {nome:'Mochila de Aventureiro', qtd:1, descricao:'Suprimentos básicos para exploração.'},
    {nome:'Poção de Cura',     qtd:1,  descricao:'Restaura 1d8+2 de vida. Ação para usar.'},
  ]},
  guerreiro:   { arm:'cota de malha',        arma:'espada longa',       esc:'escudo',          inv:[
    {nome:'Espada Longa',      qtd:1,  descricao:'Dano: 1d8 (1d10 com 2 mãos) cortante. Versátil.'},
    {nome:'Escudo',            qtd:1,  descricao:'+2 CA quando equipado.'},
    {nome:'Besta de Mão',      qtd:1,  descricao:'Dano: 1d6 perfurante. Alcance 9m.'},
    {nome:'Virotes',           qtd:20, descricao:'Munição para besta leve.'},
    {nome:'Poção de Cura',     qtd:1,  descricao:'Restaura 1d8+2 de vida.'},
  ]},
  paladino:    { arm:'cota de malha',        arma:'espada longa',       esc:'escudo sagrado',  inv:[
    {nome:'Espada Longa',      qtd:1,  descricao:'Dano: 1d8 cortante. Versátil.'},
    {nome:'Escudo Sagrado',    qtd:1,  descricao:'+2 CA. Gravado com símbolo divino.'},
    {nome:'Símbolo Sagrado',   qtd:1,  descricao:'Foco divino para conjuração.'},
    {nome:'Kit de Cura',       qtd:1,  descricao:'10 usos. Estabiliza criaturas em 0 HP.'},
    {nome:'Poção de Cura',     qtd:2,  descricao:'Restaura 1d8+2 de vida.'},
  ]},
  mago:        { arm:'robes de mago',        arma:'cajado arcano',      esc:null,              inv:[
    {nome:'Cajado Arcano',     qtd:1,  descricao:'Foco arcano e arma. Dano: 1d6 concussão.'},
    {nome:'Grimório',          qtd:1,  descricao:'Livro de magias com feitiços aprendidos.'},
    {nome:'Bolsa de Componentes', qtd:1, descricao:'Componentes materiais para magias.'},
    {nome:'Adaga',             qtd:1,  descricao:'Dano: 1d4 perfurante. Arma de emergência.'},
    {nome:'Poção de Cura',     qtd:1,  descricao:'Restaura 1d8+2 de vida.'},
  ]},
  ladino:      { arm:'armadura de couro',    arma:'adaga dupla',        esc:null,              inv:[
    {nome:'Adaga',             qtd:2,  descricao:'Dano: 1d4 perfurante. Leve, jogável (6m).'},
    {nome:'Arco Curto',        qtd:1,  descricao:'Dano: 1d6 perfurante. Alcance 24m.'},
    {nome:'Flechas',           qtd:20, descricao:'Munição para arco curto.'},
    {nome:'Ferramentas de Ladrão', qtd:1, descricao:'Para abrir fechaduras e armadilhas.'},
    {nome:'Poção de Cura',     qtd:1,  descricao:'Restaura 1d8+2 de vida.'},
  ]},
  clérigo:     { arm:'cota de malha',        arma:'maça',               esc:'escudo',          inv:[
    {nome:'Maça',              qtd:1,  descricao:'Dano: 1d6 concussão. Arma contundente.'},
    {nome:'Escudo',            qtd:1,  descricao:'+2 CA quando equipado.'},
    {nome:'Símbolo Sagrado',   qtd:1,  descricao:'Foco divino para conjuração.'},
    {nome:'Kit de Cura',       qtd:2,  descricao:'10 usos cada. Estabiliza criaturas em 0 HP.'},
    {nome:'Poção de Cura',     qtd:2,  descricao:'Restaura 1d8+2 de vida.'},
  ]},
  bardo:       { arm:'armadura de couro',    arma:'espada curta',       esc:null,              inv:[
    {nome:'Espada Curta',      qtd:1,  descricao:'Dano: 1d6 perfurante. Arma leve.'},
    {nome:'Adaga',             qtd:1,  descricao:'Dano: 1d4 perfurante. Leve.'},
    {nome:'Instrumento Musical', qtd:1, descricao:'Foco bárdico. Ex: alaúde, flauta, tambor.'},
    {nome:'Poção de Cura',     qtd:1,  descricao:'Restaura 1d8+2 de vida.'},
  ]},
  druida:      { arm:'armadura de couro',    arma:'bastão druídico',    esc:'escudo de madeira', inv:[
    {nome:'Bastão Druídico',   qtd:1,  descricao:'Foco druídico e arma. Dano: 1d6 concussão.'},
    {nome:'Escudo de Madeira', qtd:1,  descricao:'+2 CA. Símbolos naturais entalhados.'},
    {nome:'Bolsa de Componentes', qtd:1, descricao:'Ervas, pedras e componentes naturais.'},
    {nome:'Poção de Cura',     qtd:1,  descricao:'Restaura 1d8+2 de vida.'},
  ]},
  monge:       { arm:null,                   arma:'bastão',             esc:null,              inv:[
    {nome:'Bastão',            qtd:1,  descricao:'Dano: 1d6 (1d8 com 2 mãos) concussão. Versátil.'},
    {nome:'Dardos',            qtd:10, descricao:'Dano: 1d4 perfurante. Arremesso (6/18m).'},
    {nome:'Poção de Cura',     qtd:1,  descricao:'Restaura 1d8+2 de vida.'},
  ]},
  bruxo:       { arm:'armadura de couro',    arma:'foco arcano',        esc:null,              inv:[
    {nome:'Foco Arcano',       qtd:1,  descricao:'Orbe, varinha ou bastão para conjuração.'},
    {nome:'Adaga',             qtd:1,  descricao:'Dano: 1d4 perfurante. Arma de emergência.'},
    {nome:'Besta Leve',        qtd:1,  descricao:'Dano: 1d8 perfurante. Alcance 24m.'},
    {nome:'Virotes',           qtd:20, descricao:'Munição para besta leve.'},
    {nome:'Poção de Cura',     qtd:1,  descricao:'Restaura 1d8+2 de vida.'},
  ]},
  feiticeiro:  { arm:'armadura de couro',    arma:'adaga',              esc:null,              inv:[
    {nome:'Adaga',             qtd:2,  descricao:'Dano: 1d4 perfurante. Arma leve.'},
    {nome:'Bolsa de Componentes', qtd:1, descricao:'Componentes para magia inata.'},
    {nome:'Besta Leve',        qtd:1,  descricao:'Dano: 1d8 perfurante. Alcance 24m.'},
    {nome:'Virotes',           qtd:20, descricao:'Munição para besta leve.'},
    {nome:'Poção de Cura',     qtd:1,  descricao:'Restaura 1d8+2 de vida.'},
  ]},
  patrulheiro: { arm:'armadura de escamas',  arma:'espada curta dupla', esc:null,              inv:[
    {nome:'Espada Curta',      qtd:2,  descricao:'Dano: 1d6 perfurante. Arma leve.'},
    {nome:'Arco Longo',        qtd:1,  descricao:'Dano: 1d8 perfurante. Alcance 45m.'},
    {nome:'Flechas',           qtd:20, descricao:'Munição para arco longo.'},
    {nome:'Kit de Explorador', qtd:1,  descricao:'Ferramentas de rastreamento e sobrevivência.'},
    {nome:'Poção de Cura',     qtd:1,  descricao:'Restaura 1d8+2 de vida.'},
  ]},
  npc: { arm:null, arma:'arma simples', esc:null, inv:[] },
};

// ── Habilidades iniciais D&D 5e — nível 1 por classe ─────────────────────
const CLASS_ABILITIES_WZ = {
  bárbaro: [
    {nome:'Fúria', descricao:'Ação bônus: vantagem em FOR, resistência a dano físico e +2 dano. 2 usos por descanso longo.', custo_mana:0, dado:''},
    {nome:'Defesa Sem Armadura', descricao:'Passivo: sem armadura, CA = 10 + mod.DEX + mod.CON.', custo_mana:0, dado:''},
  ],
  guerreiro: [
    {nome:'Segunda Fôlego', descricao:'Ação bônus: recupera 1d10 + nível de PV. 1 uso por descanso curto.', custo_mana:0, dado:'1d10'},
    {nome:'Estilo de Combate', descricao:'Passivo: bônus baseado no estilo escolhido (Duelo, Arqueiro, Defesa, etc.).', custo_mana:0, dado:''},
  ],
  paladino: [
    {nome:'Sentido Divino', descricao:'Ação: detecta celestiais, demônios e mortos-vivos em 18m. 1+CAR usos por descanso longo.', custo_mana:0, dado:''},
    {nome:'Imposição de Mãos', descricao:'Ação: cura de um pool de PV igual a nível×5. Recupera no descanso longo.', custo_mana:0, dado:''},
    {nome:'Bênção', descricao:'Magia: até 3 criaturas em 9m adicionam 1d4 nos ataques e resistências. Concentração, 1 min.', custo_mana:4, dado:'1d4'},
    {nome:'Proteção Divina', descricao:'Reação: impõe desvantagem num ataque contra aliado adjacente (requer escudo).', custo_mana:4, dado:''},
  ],
  mago: [
    {nome:'Recuperação Arcana', descricao:'Descanso curto: recupera espaços de magia com nível ≤ metade do nível do mago. 1 uso por descanso longo.', custo_mana:0, dado:''},
    {nome:'Prestidigitação', descricao:'Cantrip: truques mágicos menores — acende chamas, cria sons, muda cores. Alcance 3m.', custo_mana:0, dado:''},
    {nome:'Raio de Gelo', descricao:'Cantrip: disparo congelante (alcance 18m). Acerto: 1d8 frio e velocidade do alvo −3m.', custo_mana:0, dado:'1d8'},
    {nome:'Míssil Mágico', descricao:'Magia nível 1: 3 dardos de força automáticos, 1d4+1 cada.', custo_mana:4, dado:'3d4'},
    {nome:'Sono', descricao:'Magia nível 1: adormece criaturas num total de 5d8 PV (menores primeiro).', custo_mana:4, dado:'5d8'},
    {nome:'Mãos Ardentes', descricao:'Magia nível 1: cone de 4,5m, 3d6 de fogo. Resistência DEX CD12 para metade.', custo_mana:4, dado:'3d6'},
  ],
  ladino: [
    {nome:'Ataque Furtivo', descricao:'Causa 1d6 extra com vantagem ou aliado adjacente ao alvo. 1× por turno.', custo_mana:0, dado:'1d6'},
    {nome:'Ação Ardilosa', descricao:'Ação bônus: Esconder ou Disparar (recuar sem ataque de oportunidade).', custo_mana:0, dado:''},
    {nome:'Linguagem dos Ladrões', descricao:'Passivo: compreende o cant dos ladrões e pode deixar mensagens ocultas.', custo_mana:0, dado:''},
    {nome:'Especialização', descricao:'Passivo: proficiência dobrada em 2 perícias escolhidas.', custo_mana:0, dado:''},
  ],
  clérigo: [
    {nome:'Luz', descricao:'Cantrip: objeto irradia luz brilhante 6m e fraca mais 6m por 1 hora.', custo_mana:0, dado:''},
    {nome:'Punho Sagrado', descricao:'Cantrip: energia divina (alcance 18m). Acerto: 1d8 radiante vs mortos-vivos.', custo_mana:0, dado:'1d8'},
    {nome:'Cura Ferimentos', descricao:'Magia nível 1: toque cura 1d8 + mod.SAB de PV.', custo_mana:4, dado:'1d8'},
    {nome:'Bênção', descricao:'Magia nível 1: até 3 criaturas somam 1d4 em ataques e resistências. Concentração.', custo_mana:4, dado:'1d4'},
    {nome:'Escudo da Fé', descricao:'Magia nível 1: uma criatura ganha +2 CA por 10 minutos. Concentração.', custo_mana:4, dado:''},
  ],
  bardo: [
    {nome:'Inspiração Bárdica', descricao:'Ação bônus: aliado em 18m ganha 1d6 para adicionar a um teste. Mod.CAR usos/descanso longo.', custo_mana:0, dado:'1d6'},
    {nome:'Insulto Afiado', descricao:'Cantrip: resistência CAR ou 1d4 psíquico e desvantagem no próximo ataque.', custo_mana:0, dado:'1d4'},
    {nome:'Cura por Palavra', descricao:'Magia nível 1: cura 1d4 + mod.CAR de PV em criatura a 18m (sem toque).', custo_mana:4, dado:'1d4'},
    {nome:'Sono', descricao:'Magia nível 1: adormece até 5d8 PV de criaturas (menores primeiro).', custo_mana:4, dado:'5d8'},
  ],
  druida: [
    {nome:'Bola de Fogo Natural', descricao:'Cantrip: projétil de chamas (alcance 36m). Acerto: 1d8 fogo.', custo_mana:0, dado:'1d8'},
    {nome:'Guia', descricao:'Cantrip: toque — criatura ganha +1d4 no próximo teste de habilidade.', custo_mana:0, dado:'1d4'},
    {nome:'Cura Ferimentos', descricao:'Magia nível 1: toque cura 1d8 + mod.SAB de PV.', custo_mana:4, dado:'1d8'},
    {nome:'Emaranhar', descricao:'Magia nível 1: plantas contêm criaturas em 6m. Resistência FOR CD13 ou contido. Concentração.', custo_mana:4, dado:''},
    {nome:'Névoa', descricao:'Magia nível 1: nevoeiro espesso em raio 6m. Fortemente obscurecido. Concentração 1h.', custo_mana:4, dado:''},
  ],
  monge: [
    {nome:'Artes Marciais', descricao:'Passivo: ataques desarmados usam DEX ou FOR, dano 1d4. Bônus: ataque desarmado extra após atacar.', custo_mana:0, dado:'1d4'},
    {nome:'Defesa Sem Armadura', descricao:'Passivo: sem armadura e escudo, CA = 10 + mod.DEX + mod.SAB.', custo_mana:0, dado:''},
    {nome:'Golpe Rápido', descricao:'Ação bônus: ataque desarmado adicional após atacar com arma monástica. Dano: 1d4 + mod.DEX.', custo_mana:0, dado:'1d4'},
  ],
  bruxo: [
    {nome:'Arcanismo das Trevas', descricao:'Cantrip: projétil do patrono (alcance 36m). Acerto: 1d10 de força.', custo_mana:0, dado:'1d10'},
    {nome:'Toque do Gélido', descricao:'Cantrip: mão espectral (alcance 36m). Acerto: 1d8 necrótico; alvo não recupera PV no próximo turno.', custo_mana:0, dado:'1d8'},
    {nome:'Armadura de Ágath', descricao:'Magia nível 1: CA = 13 + mod.DEX sem armadura. Dura até ser dispelida.', custo_mana:4, dado:''},
    {nome:'Hex', descricao:'Magia nível 1: alvo recebe +1d6 necrótico por ataque e desvantagem num atributo. Concentração 1h.', custo_mana:4, dado:'1d6'},
    {nome:'Feitiçaria do Caos', descricao:'Magia nível 1: resistência CAR CD13 ou 1d10 força e desvantagem no próximo ataque.', custo_mana:4, dado:'1d10'},
  ],
  feiticeiro: [
    {nome:'Pulso de Choque', descricao:'Cantrip: descarga elétrica (alcance 18m). Acerto: 1d8 de raio.', custo_mana:0, dado:'1d8'},
    {nome:'Chamas Sagradas', descricao:'Cantrip: fogo divino — resistência DEX CD13 ou 1d8 radiante (ignora cobertura).', custo_mana:0, dado:'1d8'},
    {nome:'Míssil Mágico', descricao:'Magia nível 1: 3 dardos de força automáticos, 1d4+1 cada.', custo_mana:4, dado:'3d4'},
    {nome:'Queimar', descricao:'Magia nível 1: alvo a 45m — resistência DEX CD13 ou 2d6 de fogo.', custo_mana:4, dado:'2d6'},
    {nome:'Metamagia — Magia Sutil', descricao:'Gasta 1 Ponto de Feitiçaria: conjura sem componentes gestuais nem verbais.', custo_mana:0, dado:''},
  ],
  patrulheiro: [
    {nome:'Inimigo Favorecido', descricao:'Passivo: vantagem em rastrear e +2 dano contra o tipo de inimigo escolhido.', custo_mana:0, dado:''},
    {nome:'Explorador Natural', descricao:'Passivo: em terreno favorecido, não se perde, dobra velocidade e vantagem em Iniciativa.', custo_mana:0, dado:''},
    {nome:'Tiro Certeiro', descricao:'Ação bônus: ataque adicional à distância usando só o bônus de proficiência (sem mod. atributo) no dano.', custo_mana:0, dado:''},
  ],
  npc: [],
};

// ── Equipamentos iniciais com escolhas — D&D 5e por classe ───────────────────
// Cada entrada tem: arm (armadura fixada), esc (escudo fixado), fixed (itens
// sempre incluídos) e choices (grupos de escolha, cada opção pode sobrescrever
// arm/esc/arma e adicionar itens ao inventário).
const CLASS_EQUIP_CHOICES_WZ = {
  bárbaro: {
    arm:'armadura de peles', esc:null,
    fixed:[
      {nome:'Javelin',       qtd:4, descricao:'Arremesso (9/36m). 1d6 perfurante.'},
      {nome:'Poção de Cura', qtd:1, descricao:'Restaura 1d8+2 de vida.'},
    ],
    choices:[
      {label:'Arma principal', options:[
        {label:'Machado Grande',    arma:'machado grande',  items:[{nome:'Machado Grande',   qtd:1, descricao:'1d12 cortante. Pesado, requer 2 mãos.'}]},
        {label:'2× Machado de Mão', arma:'machado de mão',  items:[{nome:'Machado de Mão',   qtd:2, descricao:'1d6 cortante. Leve, arremesso (6/18m).'}]},
      ]},
      {label:'Pacote', options:[
        {label:'Pacote de Explorador', items:[{nome:'Pacote de Explorador', qtd:1, descricao:'Mochila, corda, archote×10, ração×10, cantil.'}]},
        {label:'Pacote de Masmorra',   items:[{nome:'Pacote de Masmorra',   qtd:1, descricao:'Pé-de-cabra, martelo, estacas×10, archote.'}]},
      ]},
    ],
  },
  bardo: {
    arm:'armadura de couro', esc:null,
    fixed:[
      {nome:'Armadura de Couro', qtd:1, descricao:'CA 11 + mod.DEX.'},
      {nome:'Adaga',             qtd:1, descricao:'1d4 perfurante. Leve.'},
      {nome:'Poção de Cura',     qtd:1, descricao:'Restaura 1d8+2 de vida.'},
    ],
    choices:[
      {label:'Arma principal', options:[
        {label:'Rapieira',    arma:'rapieira',    items:[{nome:'Rapieira',    qtd:1, descricao:'1d8 perfurante. Finesse.'}]},
        {label:'Espada Longa', arma:'espada longa', items:[{nome:'Espada Longa', qtd:1, descricao:'1d8 (1d10 com 2 mãos) cortante. Versátil.'}]},
        {label:'Adaga extra', arma:'adaga',        items:[{nome:'Adaga',       qtd:1, descricao:'1d4 perfurante. Leve.'}]},
      ]},
      {label:'Instrumento musical', options:[
        {label:'Alaúde', items:[{nome:'Alaúde', qtd:1, descricao:'Foco bárdico. Instrumento de cordas.'}]},
        {label:'Flauta', items:[{nome:'Flauta', qtd:1, descricao:'Foco bárdico. Instrumento de sopro.'}]},
        {label:'Tambor', items:[{nome:'Tambor', qtd:1, descricao:'Foco bárdico. Instrumento de percussão.'}]},
      ]},
      {label:'Pacote', options:[
        {label:'Pacote de Diplomata', items:[{nome:'Pacote de Diplomata', qtd:1, descricao:'Roupas finas, tinta, pena, pergaminhos, malas.'}]},
        {label:'Pacote de Artista',   items:[{nome:'Pacote de Artista',   qtd:1, descricao:'Mochila, colchão, roupas fantasiosas, velas.'}]},
      ]},
    ],
  },
  clérigo: {
    arm:'cota de malha', esc:'escudo',
    fixed:[
      {nome:'Símbolo Sagrado', qtd:1, descricao:'Foco divino para conjuração.'},
      {nome:'Poção de Cura',   qtd:2, descricao:'Restaura 1d8+2 de vida.'},
    ],
    choices:[
      {label:'Arma principal', options:[
        {label:'Maça',             arma:'maça',             items:[{nome:'Maça',             qtd:1, descricao:'1d6 concussão.'}]},
        {label:'Martelo de Guerra', arma:'martelo de guerra', items:[{nome:'Martelo de Guerra', qtd:1, descricao:'1d8 (1d10 com 2 mãos) concussão. Versátil.'}]},
      ]},
      {label:'Armadura', options:[
        {label:'Cota de Malha',      arm:'cota de malha',     esc:'escudo', items:[{nome:'Escudo', qtd:1, descricao:'+2 CA.'}]},
        {label:'Armadura de Couro',  arm:'armadura de couro', esc:null,     items:[]},
        {label:'Cota de Anéis',      arm:'cota de anéis',     esc:'escudo', items:[{nome:'Escudo', qtd:1, descricao:'+2 CA.'}]},
      ]},
      {label:'Arma de apoio', options:[
        {label:'Besta Leve + Virotes', arma_sec:'besta leve', items:[{nome:'Besta Leve', qtd:1, descricao:'1d8 perfurante. 24m.'},{nome:'Virotes', qtd:20, descricao:'Munição.'}]},
        {label:'Escudo extra',                                 items:[{nome:'Escudo',     qtd:1, descricao:'+2 CA.'}]},
      ]},
    ],
  },
  druida: {
    arm:'armadura de couro', esc:'escudo de madeira',
    fixed:[
      {nome:'Armadura de Couro',    qtd:1, descricao:'CA 11 + mod.DEX.'},
      {nome:'Bolsa de Componentes', qtd:1, descricao:'Ervas, pedras e componentes naturais.'},
      {nome:'Poção de Cura',        qtd:1, descricao:'Restaura 1d8+2 de vida.'},
    ],
    choices:[
      {label:'Escudo ou arma', options:[
        {label:'Escudo de Madeira', esc:'escudo de madeira', items:[{nome:'Escudo de Madeira', qtd:1, descricao:'+2 CA. Símbolos naturais entalhados.'}]},
        {label:'Arma simples extra', esc:null,               items:[{nome:'Adaga', qtd:1, descricao:'1d4 perfurante. Leve.'}]},
      ]},
      {label:'Arma principal', options:[
        {label:'Cimitarra',      arma:'cimitarra',      items:[{nome:'Cimitarra',      qtd:1, descricao:'1d6 cortante. Finesse, leve.'}]},
        {label:'Bastão Druídico', arma:'bastão druídico', items:[{nome:'Bastão Druídico', qtd:1, descricao:'Foco druídico. 1d6 (1d8) concussão. Versátil.'}]},
      ]},
    ],
  },
  guerreiro: {
    arm:'cota de malha', esc:'escudo',
    fixed:[
      {nome:'Poção de Cura', qtd:1, descricao:'Restaura 1d8+2 de vida.'},
    ],
    choices:[
      {label:'Armadura', options:[
        {label:'Cota de Malha',       arm:'cota de malha',     esc:null, items:[{nome:'Cota de Malha',      qtd:1, descricao:'CA 16. Armadura pesada.'}]},
        {label:'Couro + Arco Curto',  arm:'armadura de couro', esc:null, arma_sec:'arco curto', items:[{nome:'Armadura de Couro', qtd:1, descricao:'CA 11 + DEX.'},{nome:'Arco Curto', qtd:1, descricao:'1d6 perfurante. 24m.'},{nome:'Flechas', qtd:20, descricao:'Munição.'}]},
      ]},
      {label:'Arma principal', options:[
        {label:'Espada Longa + Escudo', arma:'espada longa', esc:'escudo', items:[{nome:'Espada Longa', qtd:1, descricao:'1d8 cortante. Versátil.'},{nome:'Escudo', qtd:1, descricao:'+2 CA.'}]},
        {label:'2× Arma Marcial',       arma:'espada longa', esc:null,    items:[{nome:'Espada Longa', qtd:2, descricao:'1d8 cortante. Versátil.'}]},
      ]},
      {label:'Arma de distância', options:[
        {label:'Besta Leve + Virotes', arma_sec:'besta leve', items:[{nome:'Besta Leve', qtd:1, descricao:'1d8 perfurante. 24m.'},{nome:'Virotes', qtd:20, descricao:'Munição.'}]},
        {label:'2× Machadinha',                               items:[{nome:'Machadinha',  qtd:2, descricao:'1d6 cortante. Leve, arremesso.'}]},
      ]},
      {label:'Pacote', options:[
        {label:'Pacote de Masmorra',   items:[{nome:'Pacote de Masmorra',   qtd:1, descricao:'Pé-de-cabra, martelo, estacas, archote.'}]},
        {label:'Pacote de Explorador', items:[{nome:'Pacote de Explorador', qtd:1, descricao:'Mochila, corda, archote×10, ração×10.'}]},
      ]},
    ],
  },
  ladino: {
    arm:'armadura de couro', esc:null,
    fixed:[
      {nome:'Armadura de Couro',     qtd:1, descricao:'CA 11 + mod.DEX.'},
      {nome:'Adaga',                 qtd:2, descricao:'1d4 perfurante. Leve.'},
      {nome:'Ferramentas de Ladrão', qtd:1, descricao:'Para abrir fechaduras e desarmar armadilhas.'},
      {nome:'Poção de Cura',         qtd:1, descricao:'Restaura 1d8+2 de vida.'},
    ],
    choices:[
      {label:'Arma principal', options:[
        {label:'Rapieira',    arma:'rapieira',    items:[{nome:'Rapieira',    qtd:1, descricao:'1d8 perfurante. Finesse.'}]},
        {label:'Espada Curta', arma:'espada curta', items:[{nome:'Espada Curta', qtd:1, descricao:'1d6 perfurante. Leve.'}]},
      ]},
      {label:'Arma de distância', options:[
        {label:'Arco Curto + Flechas', arma_sec:'arco curto', items:[{nome:'Arco Curto', qtd:1, descricao:'1d6 perfurante. 24m.'},{nome:'Flechas', qtd:20, descricao:'Munição.'}]},
        {label:'Espada Curta extra',                          items:[{nome:'Espada Curta', qtd:1, descricao:'1d6 perfurante. Leve.'}]},
      ]},
      {label:'Pacote', options:[
        {label:'Pacote de Arrombador', items:[{nome:'Pacote de Arrombador', qtd:1, descricao:'Pé-de-cabra, archote, farinha, arame.'}]},
        {label:'Pacote de Explorador', items:[{nome:'Pacote de Explorador', qtd:1, descricao:'Mochila, corda, archote×10, ração×10.'}]},
      ]},
    ],
  },
  mago: {
    arm:'robes de mago', esc:null,
    fixed:[
      {nome:'Grimório',     qtd:1, descricao:'Livro de magias com feitiços aprendidos.'},
      {nome:'Adaga',        qtd:1, descricao:'1d4 perfurante. Arma de emergência.'},
      {nome:'Poção de Cura', qtd:1, descricao:'Restaura 1d8+2 de vida.'},
    ],
    choices:[
      {label:'Arma principal', options:[
        {label:'Cajado Arcano', arma:'cajado arcano', items:[{nome:'Cajado Arcano', qtd:1, descricao:'Foco arcano e arma. 1d6 concussão.'}]},
        {label:'Adaga extra',   arma:'adaga',         items:[{nome:'Adaga',        qtd:1, descricao:'1d4 perfurante. Leve.'}]},
      ]},
      {label:'Foco arcano', options:[
        {label:'Bolsa de Componentes', items:[{nome:'Bolsa de Componentes', qtd:1, descricao:'Componentes materiais para magias.'}]},
        {label:'Orbe Arcano',          items:[{nome:'Orbe Arcano',          qtd:1, descricao:'Foco arcano esférico.'}]},
        {label:'Varinha Arcana',       items:[{nome:'Varinha Arcana',       qtd:1, descricao:'Foco arcano em forma de varinha.'}]},
      ]},
      {label:'Pacote', options:[
        {label:'Pacote de Estudioso',  items:[{nome:'Pacote de Estudioso',  qtd:1, descricao:'Livro, tinta, pena, pergaminhos, areia secante.'}]},
        {label:'Pacote de Explorador', items:[{nome:'Pacote de Explorador', qtd:1, descricao:'Mochila, corda, archote×10, ração×10, cantil.'}]},
      ]},
    ],
  },
  monge: {
    arm:null, esc:null,
    fixed:[
      {nome:'Dardos',        qtd:10, descricao:'1d4 perfurante. Arremesso (6/18m).'},
      {nome:'Poção de Cura', qtd:1,  descricao:'Restaura 1d8+2 de vida.'},
    ],
    choices:[
      {label:'Arma principal', options:[
        {label:'Espada Curta', arma:'espada curta', items:[{nome:'Espada Curta', qtd:1, descricao:'1d6 perfurante. Leve.'}]},
        {label:'Bastão',       arma:'bastão',       items:[{nome:'Bastão',       qtd:1, descricao:'1d6 (1d8 com 2 mãos) concussão. Versátil.'}]},
      ]},
      {label:'Pacote', options:[
        {label:'Pacote de Masmorra',   items:[{nome:'Pacote de Masmorra',   qtd:1, descricao:'Pé-de-cabra, martelo, estacas, archote.'}]},
        {label:'Pacote de Explorador', items:[{nome:'Pacote de Explorador', qtd:1, descricao:'Mochila, corda, archote×10, ração×10.'}]},
      ]},
    ],
  },
  paladino: {
    arm:'cota de malha', esc:'escudo sagrado',
    fixed:[
      {nome:'Cota de Malha',   qtd:1, descricao:'CA 16. Armadura pesada.'},
      {nome:'Símbolo Sagrado', qtd:1, descricao:'Foco divino para conjuração.'},
      {nome:'Poção de Cura',   qtd:2, descricao:'Restaura 1d8+2 de vida.'},
    ],
    choices:[
      {label:'Arma principal', options:[
        {label:'Espada Longa + Escudo', arma:'espada longa', esc:'escudo sagrado', items:[{nome:'Espada Longa', qtd:1, descricao:'1d8 cortante. Versátil.'},{nome:'Escudo Sagrado', qtd:1, descricao:'+2 CA. Símbolo divino.'}]},
        {label:'2× Arma Marcial',       arma:'espada longa', esc:null,             items:[{nome:'Espada Longa', qtd:2, descricao:'1d8 cortante. Versátil.'}]},
      ]},
      {label:'Arma de distância', options:[
        {label:'5 Javelins', arma_sec:'javelin', items:[{nome:'Javelin', qtd:5, descricao:'1d6 perfurante. Arremesso (9/36m).'}]},
        {label:'Adaga',                          items:[{nome:'Adaga',   qtd:1, descricao:'1d4 perfurante. Leve.'}]},
      ]},
      {label:'Pacote', options:[
        {label:'Pacote Sacerdotal',      items:[{nome:'Pacote Sacerdotal',      qtd:1, descricao:'Cobertor, velas×10, incenso, caixa de estanho.'}]},
        {label:'Pacote de Aventureiro',  items:[{nome:'Pacote de Aventureiro',  qtd:1, descricao:'Mochila, corda, archote×10, kit de primeiros socorros.'}]},
      ]},
    ],
  },
  patrulheiro: {
    arm:'armadura de escamas', esc:null, arma_sec:'arco longo',
    fixed:[
      {nome:'Arco Longo',    qtd:1,  descricao:'1d8 perfurante. Alcance 45m.'},
      {nome:'Flechas',       qtd:20, descricao:'Munição para arco longo.'},
      {nome:'Poção de Cura', qtd:1,  descricao:'Restaura 1d8+2 de vida.'},
    ],
    choices:[
      {label:'Armadura', options:[
        {label:'Armadura de Escamas', arm:'armadura de escamas', items:[{nome:'Armadura de Escamas', qtd:1, descricao:'CA 14 + DEX (máx +2).'}]},
        {label:'Armadura de Couro',   arm:'armadura de couro',   items:[{nome:'Armadura de Couro',   qtd:1, descricao:'CA 11 + mod.DEX.'}]},
      ]},
      {label:'Arma principal', options:[
        {label:'2× Espada Curta',    arma:'espada curta dupla', items:[{nome:'Espada Curta', qtd:2, descricao:'1d6 perfurante. Leve.'}]},
        {label:'Espada Curta + Adaga', arma:'espada curta',     items:[{nome:'Espada Curta', qtd:1, descricao:'1d6 perfurante.'},{nome:'Adaga', qtd:1, descricao:'1d4 perfurante.'}]},
      ]},
      {label:'Pacote', options:[
        {label:'Pacote de Masmorra',   items:[{nome:'Pacote de Masmorra',   qtd:1, descricao:'Pé-de-cabra, martelo, estacas, archote.'}]},
        {label:'Pacote de Explorador', items:[{nome:'Pacote de Explorador', qtd:1, descricao:'Mochila, corda, archote×10, ração×10.'}]},
      ]},
    ],
  },
  bruxo: {
    arm:'armadura de couro', esc:null,
    fixed:[
      {nome:'Armadura de Couro', qtd:1, descricao:'CA 11 + mod.DEX.'},
      {nome:'Adaga',             qtd:2, descricao:'1d4 perfurante. Leve.'},
      {nome:'Poção de Cura',     qtd:1, descricao:'Restaura 1d8+2 de vida.'},
    ],
    choices:[
      {label:'Arma de distância', options:[
        {label:'Besta Leve + Virotes', arma_sec:'besta leve', items:[{nome:'Besta Leve', qtd:1, descricao:'1d8 perfurante. 24m.'},{nome:'Virotes', qtd:20, descricao:'Munição.'}]},
        {label:'Adaga extra',                                 items:[{nome:'Adaga',      qtd:1, descricao:'1d4 perfurante.'}]},
      ]},
      {label:'Foco arcano', options:[
        {label:'Bolsa de Componentes', items:[{nome:'Bolsa de Componentes', qtd:1, descricao:'Componentes materiais.'}]},
        {label:'Orbe Arcano',          items:[{nome:'Orbe Arcano',          qtd:1, descricao:'Foco arcano esférico.'}]},
        {label:'Varinha Arcana',       items:[{nome:'Varinha Arcana',       qtd:1, descricao:'Foco arcano em varinha.'}]},
      ]},
      {label:'Pacote', options:[
        {label:'Pacote de Estudioso',  items:[{nome:'Pacote de Estudioso',  qtd:1, descricao:'Livro, tinta, pena, pergaminhos.'}]},
        {label:'Pacote de Masmorra',   items:[{nome:'Pacote de Masmorra',   qtd:1, descricao:'Pé-de-cabra, martelo, estacas, archote.'}]},
      ]},
    ],
  },
  feiticeiro: {
    arm:'armadura de couro', esc:null,
    fixed:[
      {nome:'Adaga',         qtd:2, descricao:'1d4 perfurante. Leve.'},
      {nome:'Poção de Cura', qtd:1, descricao:'Restaura 1d8+2 de vida.'},
    ],
    choices:[
      {label:'Arma de distância', options:[
        {label:'Besta Leve + Virotes', arma_sec:'besta leve', items:[{nome:'Besta Leve', qtd:1, descricao:'1d8 perfurante. 24m.'},{nome:'Virotes', qtd:20, descricao:'Munição.'}]},
        {label:'Adaga extra',                                 items:[{nome:'Adaga',      qtd:1, descricao:'1d4 perfurante.'}]},
      ]},
      {label:'Foco arcano', options:[
        {label:'Bolsa de Componentes', items:[{nome:'Bolsa de Componentes', qtd:1, descricao:'Componentes materiais.'}]},
        {label:'Orbe Arcano',          items:[{nome:'Orbe Arcano',          qtd:1, descricao:'Foco arcano esférico.'}]},
      ]},
      {label:'Pacote', options:[
        {label:'Pacote de Explorador', items:[{nome:'Pacote de Explorador', qtd:1, descricao:'Mochila, corda, archote×10, ração×10.'}]},
        {label:'Pacote de Masmorra',   items:[{nome:'Pacote de Masmorra',   qtd:1, descricao:'Pé-de-cabra, martelo, estacas, archote.'}]},
      ]},
    ],
  },
  npc: {arm:null, esc:null, fixed:[], choices:[]},
};

// Resolve equipamento final com base nas escolhas do personagem
function wzGetResolvedEquip(char) {
  const def      = CLASS_EQUIP_CHOICES_WZ[char.classe] || CLASS_EQUIP_CHOICES_WZ['npc'];
  const choices  = char._equipChoices || {};
  let arm      = def.arm;
  let esc      = def.esc;
  let arma     = '';
  let arma_sec = def.arma_sec || '';   // arma de distância fixa da classe (ex: arco longo do patrulheiro)
  const inv    = (def.fixed || []).map(it => ({...it}));

  (def.choices || []).forEach((group, g) => {
    const oIdx   = choices[g] ?? 0;
    const option = group.options[Math.min(oIdx, group.options.length - 1)];
    if (!option) return;
    if (option.arm      !== undefined) arm      = option.arm;
    if (option.esc      !== undefined) esc      = option.esc;
    if (option.arma     !== undefined) arma     = option.arma;
    if (option.arma_sec !== undefined) arma_sec = option.arma_sec;
    (option.items || []).forEach(it => inv.push({...it}));
  });

  // fallback arma principal: primeiro choice com arma definida
  if (!arma) {
    for (const [g, group] of (def.choices || []).entries()) {
      const oIdx = choices[g] ?? 0;
      const opt  = group.options[Math.min(oIdx, group.options.length - 1)];
      if (opt?.arma) { arma = opt.arma; break; }
    }
  }
  return { arm, arma, arma_sec, esc, inv };
}

// Renderiza o painel de escolha de equipamentos para o wizard
function wzRenderEquipChoices(i) {
  const char = wzChars[i];
  if (!char) return '';
  const def     = CLASS_EQUIP_CHOICES_WZ[char.classe] || CLASS_EQUIP_CHOICES_WZ['npc'];
  const choices = char._equipChoices || {};
  if (!(def.choices || []).length) return '';
  const grupos = def.choices.map((group, g) => `
    <div class="of-escolha" role="group" aria-label="${escHtml(group.label)}"><span class="cwc-label">${escHtml(group.label)}</span>
      <div class="of-opcoes">${group.options.map((opt, o) =>
        `<button type="button" aria-pressed="${(choices[g] ?? 0) === o}" onclick="wzSetEquipChoice(${i},${g},${o})">${escHtml(opt.label)}</button>`).join('')}</div>
    </div>`).join('');
  const fixos = (def.fixed || []).map(it => escHtml(`${it.nome}${it.qtd > 1 ? ` ×${it.qtd}` : ''}`)).join(', ');
  return Oficina.painel('mochila', 'Equipamento inicial', grupos + (fixos ? Oficina.nota(`Também leva: ${fixos}.`) : ''));
}

// Atualiza escolha de um grupo de equipamento e re-renderiza só esse painel
function wzSetEquipChoice(i, g, o) {
  const char = wzChars[i];
  if (!char) return;
  if (!char._equipChoices) char._equipChoices = {};
  char._equipChoices[g] = o;
  const el = document.getElementById(`wz-equip-choices-${i}`);
  if (el) el.innerHTML = wzRenderEquipChoices(i);
}

/**
 * CA baseada no tipo de armadura (D&D 5e).
 * Leve: base + DEX. Média: base + DEX (máx +2). Pesada: fixo.
 *
 * Esta tabela é o ESPELHO de ARMOR_TABLE em rpg/tools_dnd.py, e as duas
 * precisam concordar: aqui é o número que o jogador vê no wizard, lá é o
 * número que ele recebe em jogo. Quando divergiam, o wizard prometia CA 12
 * de couro tachado e o motor entregava 10, porque o nome não existia lá.
 * tests/test_loja_e_peso.py compara os dois arquivos e falha se separarem.
 *
 * A busca ignora acento porque o motor também ignora — 'cota de aneis'
 * digitado sem acento precisa dar a mesma CA nos dois lados.
 */
function wzArmorCA(armorName, dexMod) {
  const light = {
    'robes de mago': 10,
    'armadura acolchoada': 11, 'acolchoada': 11,
    'armadura de couro': 11, 'roupa de couro': 11,
    'armadura de couro batido': 12, 'couro batido': 12,
    'armadura de couro tachado': 12,
  };
  const medium = {
    'armadura de peles': 12, 'gibao de peles': 12,
    'camisao de malha': 13, 'camisa de malha': 13,
    'corselete': 13, 'armadura de osso': 13,
    'brunea': 14, 'armadura de escamas': 14, 'peitoral': 14,
    'meia armadura': 15, 'meia-armadura': 15,
  };
  const heavy = {
    'cota de aneis': 14, 'armadura de aros': 14,
    'cota de malha': 16, 'armadura de cota de malha': 16,
    'armadura de talas': 17, 'talas': 17,
    'armadura de placas': 18, 'armadura completa': 18, 'cota de placas': 18,
  };
  const n = (armorName || '').toLowerCase().trim()
    .normalize('NFD').replace(/[̀-ͯ]/g, '');
  if (n in light)  return light[n]  + dexMod;
  if (n in medium) return medium[n] + Math.min(dexMod, 2);
  if (n in heavy)  return heavy[n];
  return 10 + dexMod;
}

// ── Bônus de atributo por raça (D&D 5e SRD) — usado no wizard ───────────────
// Fallback offline; Open5e é consultado no backend ao criar a ficha final.
const RACE_BONUSES_WZ = {
  'humano':    { forca:1, destreza:1, constituicao:1, inteligencia:1, sabedoria:1, carisma:1 },
  'elfo':      { destreza:2 },
  'anão':      { constituicao:2 },
  'halfling':  { destreza:2 },
  'draconato': { forca:2, carisma:1 },
  'gnomo':     { inteligencia:2 },
  'meio-elfo': { carisma:2 },   // +1 em dois outros à escolha do jogador — simplificado
  'meio-orc':  { forca:2, constituicao:1 },
  'tiferino':  { inteligencia:1, carisma:2 },
};

// Raças de monstros/NPCs: não usam o sistema de bônus de raça de PC.
// Os atributos são aplicados diretamente como template de stats.
const MONSTER_RACES_WZ = {
  'goblin':    { label:'Goblin',    stats:{ forca:8,  destreza:14, constituicao:10, inteligencia:10, sabedoria:8,  carisma:8  } },
  'orc':       { label:'Orc',       stats:{ forca:16, destreza:12, constituicao:16, inteligencia:7,  sabedoria:11, carisma:10 } },
  'gnoll':     { label:'Gnoll',     stats:{ forca:14, destreza:12, constituicao:11, inteligencia:6,  sabedoria:10, carisma:7  } },
  'kobold':    { label:'Kobold',    stats:{ forca:7,  destreza:15, constituicao:9,  inteligencia:8,  sabedoria:7,  carisma:8  } },
  'esqueleto': { label:'Esqueleto', stats:{ forca:10, destreza:14, constituicao:15, inteligencia:6,  sabedoria:8,  carisma:5  } },
  'zumbi':     { label:'Zumbi',     stats:{ forca:13, destreza:6,  constituicao:16, inteligencia:3,  sabedoria:6,  carisma:5  } },
  'lobo':      { label:'Lobo',      stats:{ forca:12, destreza:15, constituicao:12, inteligencia:3,  sabedoria:12, carisma:6  } },
  'ogro':      { label:'Ogro',      stats:{ forca:19, destreza:8,  constituicao:16, inteligencia:5,  sabedoria:7,  carisma:7  } },
  'troll':     { label:'Troll',     stats:{ forca:18, destreza:13, constituicao:20, inteligencia:7,  sabedoria:9,  carisma:7  } },
  'dragão':    { label:'Dragão',    stats:{ forca:19, destreza:10, constituicao:17, inteligencia:12, sabedoria:11, carisma:15 } },
  'vampiro':   { label:'Vampiro',   stats:{ forca:18, destreza:18, constituicao:18, inteligencia:17, sabedoria:15, carisma:18 } },
  'demônio':   { label:'Demônio',   stats:{ forca:16, destreza:13, constituicao:18, inteligencia:11, sabedoria:12, carisma:14 } },
  'humanoide': { label:'Humanoide', stats:{ forca:10, destreza:10, constituicao:10, inteligencia:10, sabedoria:10, carisma:10 } },
};

// ── Antecedentes D&D 5e SRD — lista para o wizard ────────────────────────────
const BACKGROUND_LIST_WZ = {
  'acólito':          { skills: ['Perspicácia','Religião'],          items: ['Símbolo sagrado','Livro de orações'] },
  'charlatão':        { skills: ['Enganação','Prestidigitação'],      items: ['Roupas finas','Kit de disfarce'] },
  'criminoso':        { skills: ['Enganação','Furtividade'],          items: ['Pé-de-cabra','Roupas escuras'] },
  'artista':          { skills: ['Acrobacia','Atuação'],              items: ['Instrumento musical','Fantasia'] },
  'artesão de guilda':{ skills: ['Perspicácia','Persuasão'],          items: ['Ferramentas de artesão','Carta de apresentação'] },
  'eremita':          { skills: ['Medicina','Religião'],              items: ['Estojo de pergaminhos','Cobertor'] },
  'herói do povo':    { skills: ['Adestramento de Animais','Sobrevivência'], items: ['Pá','Panela de ferro'] },
  'forasteiro':       { skills: ['Atletismo','Sobrevivência'],        items: ['Cajado','Armadilha de caça'] },
  'nobre':            { skills: ['História','Persuasão'],             items: ['Roupas finas','Anel de sinete'] },
  'sábio':            { skills: ['Arcanismo','História'],             items: ['Tinta e pena','Canivete pequeno'] },
  'marinheiro':       { skills: ['Atletismo','Percepção'],            items: ['Corda de seda 15m','Amuleto da sorte'] },
  'soldado':          { skills: ['Atletismo','Intimidação'],          items: ['Insígnia de patente','Troféu de batalha'] },
  'pivete':           { skills: ['Prestidigitação','Furtividade'],    items: ['Canivete pequeno','Mapa da cidade'] },
};

// Retorna string de info do antecedente para exibir no card
function wzBgInfo(bg) {
  const d = BACKGROUND_LIST_WZ[bg];
  if (!d) return '';
  const skills = d.skills ? `Perícias: ${d.skills.join(', ')}` : '';
  const items  = d.items  ? `Itens: ${d.items.join(', ')}`     : '';
  return [skills, items].filter(Boolean).join(' · ');
}

// Chamado quando o usuário troca o antecedente no select
function wzOnBackgroundChange(i, bg) {
  const char = wzChars[i];
  if (!char) return;
  char.background = bg || '';
  // Atualiza o info box sem re-renderizar o card todo
  const infoEl = document.getElementById(`wz-bg-info-${i}`);
  if (infoEl) {
    infoEl.textContent = bg ? wzBgInfo(bg) : '';
  } else if (bg) {
    // Re-renderiza o card para mostrar o info box pela primeira vez
    const list = document.getElementById('wz-chars-list');
    if (list) list.innerHTML = wzChars.map((c, idx) => wzRenderCharCard(c, idx)).join('');
  }
}


// ── Magias iniciais por classe (kit sugerido do wizard) ──
// Cada magia traz o círculo (nivel_magia) e o custo da tabela de mana do
// motor (1º círculo = 2). Antes o círculo era deduzido por custo ÷ 4 e o
// custo era o homebrew antigo (4); test_regras_e_editores confere os dois.
// Nomes em inglês para coincidir com os nomes retornados pela API Open5e,
// evitando duplicatas ao buscar magias.
const INITIAL_SPELLS_WZ = {
  mago: [
    // 3 cantrips
    {nome:'Prestidigitation', descricao:'[Truque] Efeitos mágicos menores: acender velas, limpar objetos, sons.',  custo_mana:0, dado:'', nivel_magia:0},
    {nome:'Light',            descricao:'[Truque] Objeto tocado emite luz como tocha por 1 hora.',                 custo_mana:0, dado:'', nivel_magia:0},
    {nome:'Ray of Frost',     descricao:'[Truque] Ataque mágico à distância: 1d8 dano de frio + velocidade -3m.', custo_mana:0, dado:'1d8', nivel_magia:0},
    // 6 magias no Livro de Magias (nível 1)
    {nome:'Magic Missile',    descricao:'[Evocação] 3 dardos de força, 1d4+1 dano cada. Automático.',             custo_mana:2, dado:'1d4', nivel_magia:1},
    {nome:'Burning Hands',    descricao:'[Evocação] Cone de 4,5m, 3d6 dano de fogo. DEX salva metade.',           custo_mana:2, dado:'3d6', nivel_magia:1},
    {nome:'Sleep',            descricao:'[Encantamento] Afeta 5d8 PV de criaturas, começando pelas mais fracas.',  custo_mana:2, dado:'5d8', nivel_magia:1},
    {nome:'Shield',           descricao:'[Abjuração] Reação: +5 CA e imune a Magic Missile até o próximo turno.', custo_mana:2, dado:'', nivel_magia:1},
    {nome:'Mage Armor',       descricao:'[Abjuração] CA base = 13 + Mod. Destreza enquanto não usar armadura.',   custo_mana:2, dado:'', nivel_magia:1},
    {nome:'Identify',         descricao:'[Adivinhação] Ritual: revela propriedades mágicas de um item ou magia.', custo_mana:2, dado:'', nivel_magia:1},
  ],
  feiticeiro: [
    // 4 cantrips
    {nome:'Sacred Flame',     descricao:'[Truque] Ataque de magia: 1d8 dano radiante (DEX não conta para CA).',   custo_mana:0, dado:'1d8', nivel_magia:0},
    {nome:'Light',            descricao:'[Truque] Objeto emite luz como tocha por 1 hora.',                        custo_mana:0, dado:'', nivel_magia:0},
    {nome:'Ray of Frost',     descricao:'[Truque] Ataque mágico à distância: 1d8 dano de frio.',                  custo_mana:0, dado:'1d8', nivel_magia:0},
    {nome:'Prestidigitation', descricao:'[Truque] Efeitos mágicos menores: criar sons, luzes ou odores sutis.',   custo_mana:0, dado:'', nivel_magia:0},
    // 2 magias conhecidas (nível 1)
    {nome:'Magic Missile',    descricao:'[Evocação] 3 dardos de força, 1d4+1 dano cada. Automático.',             custo_mana:2, dado:'1d4', nivel_magia:1},
    {nome:'Burning Hands',    descricao:'[Evocação] Cone de 4,5m, 3d6 dano de fogo. DEX salva metade.',           custo_mana:2, dado:'3d6', nivel_magia:1},
  ],
  bruxo: [
    // 2 cantrips
    {nome:'Eldritch Blast',   descricao:'[Truque] Ataque mágico à distância: 1d10 dano de força.',                custo_mana:0, dado:'1d10', nivel_magia:0},
    {nome:'Minor Illusion',   descricao:'[Truque] Cria som ou imagem ilusória por 1 minuto.',                     custo_mana:0, dado:'', nivel_magia:0},
    // 2 magias conhecidas (nível 1)
    {nome:'Hex',              descricao:'[Encantamento] Amaldiçoa alvo: +1d6 dano necrótico nos ataques. Concentração.', custo_mana:2, dado:'1d6', nivel_magia:1},
    {nome:'Armor of Agathys', descricao:'[Abjuração] Ganha 5 PV temporários; atacante leva 5 dano de frio.',     custo_mana:2, dado:'', nivel_magia:1},
  ],
  clérigo: [
    // 3 cantrips
    {nome:'Sacred Flame',  descricao:'[Truque] Ataque de magia: 1d8 dano radiante (DEX não conta para CA).',               custo_mana:0, dado:'1d8', nivel_magia:0},
    {nome:'Guidance',      descricao:'[Truque] Toque: criatura ganha +1d4 em um teste de atributo.',                       custo_mana:0, dado:'1d4', nivel_magia:0},
    {nome:'Thaumaturgy',   descricao:'[Truque] Manifesta um prodígio sobrenatural menor: vozes, luzes, tremores.',          custo_mana:0, dado:'', nivel_magia:0},
    // Magias preparadas (SAB mod + nível do clérigo)
    {nome:'Cure Wounds',   descricao:'[Evocação] Cura 1d8 + modificador de SAB de PV.',                                    custo_mana:2, dado:'1d8', nivel_magia:1},
    {nome:'Bless',         descricao:'[Encantamento] Até 3 criaturas ganham +1d4 em ataques e salvaguardas. Concentração.', custo_mana:2, dado:'1d4', nivel_magia:1},
    {nome:'Guiding Bolt',  descricao:'[Evocação] Ataque mágico à distância: 4d6 dano radiante. Vantagem contra alvos.',    custo_mana:2, dado:'4d6', nivel_magia:1},
  ],
  druida: [
    // 2 cantrips
    {nome:'Produce Flame', descricao:'[Truque] Chama na mão: ilumina 3m ou ataca à distância, 1d8 dano de fogo.', custo_mana:0, dado:'1d8', nivel_magia:0},
    {nome:'Guidance',      descricao:'[Truque] Toque: criatura ganha +1d4 em um teste de atributo.',               custo_mana:0, dado:'1d4', nivel_magia:0},
    // Magias preparadas (SAB mod + nível do druida)
    {nome:'Entangle',      descricao:'[Conjuração] Área de 6m quadrada emaranha criaturas. Concentração 1 min.',   custo_mana:2, dado:'', nivel_magia:1},
    {nome:'Cure Wounds',   descricao:'[Evocação] Cura 1d8 + modificador de SAB de PV.',                            custo_mana:2, dado:'1d8', nivel_magia:1},
    {nome:'Fog Cloud',     descricao:'[Conjuração] Nuvem de névoa 6m de raio, bloqueia visão. Concentração.',      custo_mana:2, dado:'', nivel_magia:1},
  ],
  bardo: [
    // 2 cantrips
    {nome:'Vicious Mockery', descricao:'[Truque] Ataque psíquico verbal: 1d4 dano psíquico + desvantagem no próximo ataque.', custo_mana:0, dado:'1d4', nivel_magia:0},
    {nome:'Light',           descricao:'[Truque] Objeto emite luz como tocha por 1 hora.',                                    custo_mana:0, dado:'', nivel_magia:0},
    // 4 magias conhecidas (nível 1)
    {nome:'Healing Word',    descricao:'[Evocação] Ação bônus: cura 1d4 + modificador de CAR de PV.',                         custo_mana:2, dado:'1d4', nivel_magia:1},
    {nome:'Charm Person',    descricao:'[Encantamento] Enfeitiça uma criatura humanóide por 1 hora. Concentração.',            custo_mana:2, dado:'', nivel_magia:1},
    {nome:'Sleep',           descricao:'[Encantamento] Afeta 5d8 PV de criaturas, começando pelas mais fracas.',              custo_mana:2, dado:'5d8', nivel_magia:1},
    {nome:'Thunderwave',     descricao:'[Evocação] Cubo de 4,5m: 2d8 dano trovejante + empurra 3m. CON salva metade.',       custo_mana:2, dado:'2d8', nivel_magia:1},
  ],
  // Paladino e Patrulheiro: magias começam no nível 2. Sem magias iniciais no nível 1.
  // O painel de magias ainda aparece para que o jogador possa adicionar manualmente.
  paladino:    [],
  patrulheiro: [],
};

// Classes que têm painel de magias no wizard
const CASTER_CLASSES_WZ = new Set(Object.keys(INITIAL_SPELLS_WZ));

// ── Wizard: busca de magias Open5e (mesma barra do editor de campanha) ───────
// Modo livre: sem filtro de classe e até nível 9 (qualquer magia).
// Modo normal: filtra pela classe; o nível de magia acompanha o nível do PJ.
const wzSpellTimers = {};
function wzSpellQueryParams(char) {
  const freeMode = !!char.freeMode;
  return {
    classe:   freeMode ? '' : (char.classe || 'mago'),
    maxLevel: freeMode ? 9  : edMaxSpellLevel(char.nivel || 1, char.classe),
  };
}
function wzTriggerSpellSearch(i) {
  clearTimeout(wzSpellTimers[i]);
  wzSpellTimers[i] = setTimeout(() => wzDoSpellSearch(i), 420);
}
async function wzDoSpellSearch(i) {
  const char = wzChars[i];
  if (!char) return;
  char._spellLoading = true;
  wzRefreshSpellPanel(i);
  try {
    const { classe, maxLevel } = wzSpellQueryParams(char);
    const params = new URLSearchParams({ max_level: maxLevel });
    if (classe) params.set('class', classe);
    const q = (char._spellQuery || '').trim();
    if (q) params.set('q', q);
    // Filtro de nível exato (sobrepõe max_level na API)
    const lvlF = char._spellLevelFilter;
    if (lvlF !== null && lvlF !== undefined) params.set('spell_level', lvlF);
    const res  = await authFetch(`${API}/api/dnd/class-spells?${params}`);
    const data = await res.json();
    char._spellResults = data.spells || [];
  } catch (_) {
    char._spellResults = [];
  }
  char._spellLoading = false;
  wzRefreshSpellPanel(i);
}
function wzRefreshSpellPanel(i) {
  const el = document.getElementById(`wz-spell-panel-${i}`);
  if (el) el.innerHTML = wzBuildSpellPanel(i);
}
function wzBuildSpellPanel(i) {
  const char = wzChars[i];
  if (!char) return '';
  const escolhidas = char._selectedSpells || [];
  const nivel = char._spellLevelFilter;
  const { classe, maxLevel } = wzSpellQueryParams(char);
  const limite  = char.freeMode ? null : getSpellLimit(char.classe, char.nivel);
  const truques = escolhidas.filter(s => s.nivel_magia === 0).length;
  const magias  = escolhidas.filter(s => s.nivel_magia > 0).length;
  const linha = (sp) => {
    const ja = escolhidas.some(s => s.nome.toLowerCase() === sp.nome.toLowerCase());
    const noLimite = !ja && limite && (sp.nivel_magia === 0 ? truques >= limite.maxCantrips : magias >= limite.maxSpells);
    _habInfoRegistry.push(ja || noLimite ? null : () => { wzAddSpell(i, sp); fecharHabInfo(); });
    return Oficina.linhaDeMagia(sp, { ja, limite: noLimite, ver: _habInfoRegistry.length - 1 });
  };
  return Oficina.buscaDeMagias({
    escopo: classe ? `Magias de ${escHtml(classe)} até o ${maxLevel}º círculo` : `Qualquer magia até o ${maxLevel}º círculo`,
    cota: Oficina.cota(limite, truques, magias),
    filtros: Oficina.filtrosDeCirculo(nivel, maxLevel, v => `wzChars[${i}]._spellLevelFilter=${v};wzChars[${i}]._spellResults=[];wzDoSpellSearch(${i})`),
    id: `wz-spell-q-${i}`, consulta: char._spellQuery,
    digitar: `wzChars[${i}]._spellQuery=this.value;wzTriggerSpellSearch(${i})`, buscar: `wzDoSpellSearch(${i})`,
    lista: Oficina.listaDeMagias(char._spellResults || [], linha,
      { carregando: char._spellLoading, agrupar: !(char._spellQuery || '').trim() && nivel === null }),
    depois: Oficina.escolhidas(escolhidas, nome => `wzRemoveSpell(${i},${nome})`),
  });
}
function wzAddSpell(i, spell) {
  const char = wzChars[i];
  if (!char) return;
  char._selectedSpells = char._selectedSpells || [];
  if (!char._selectedSpells.some(s => s.nome.toLowerCase() === spell.nome.toLowerCase())) {
    char._selectedSpells.push({
      nome:       spell.nome,
      descricao:  [
        spell.escola ? `[${spell.escola}${spell.ritual?' (ritual)':''}${spell.concentracao?' (conc.)':''}]` : '',
        spell.descricao || '',
      ].filter(Boolean).join(' '),
      custo_mana:  spell.custo_mana ?? 0,
      dado:        spell.dado || '',
      nivel_magia: spell.nivel_magia ?? 0,
      // Vem do Open5e ("Self", "Self (15-foot cone)", "60 feet"…). O engine
      // deriva target_mode a partir disso — sem listas hardcoded por nome.
      alcance:     spell.alcance || '',
    });
  }
  // Atualiza o painel de magias (chips de selecionadas + marcador ✓) e o contador da aba
  wzRefreshSpellPanel(i);
  const tabEl = document.getElementById(`wz-hab-tab-spells-${i}`);
  if (tabEl) tabEl.textContent = `Magias (${char._selectedSpells.length})`;
}
function wzRemoveSpell(i, nome) {
  const char = wzChars[i];
  if (!char) return;
  char._selectedSpells = (char._selectedSpells || []).filter(s => s.nome.toLowerCase() !== nome.toLowerCase());
  wzRefreshSpellPanel(i);
  const tabEl = document.getElementById(`wz-hab-tab-spells-${i}`);
  if (tabEl) tabEl.textContent = char._selectedSpells.length
    ? `Magias (${char._selectedSpells.length})` : 'Magias';
}

// Só os rótulos das classes. Dado de vida, mana e limites vêm de Regras
// (/api/dnd/regras), que é o motor.
const CLASS_DATA_WZ = {
  bárbaro:     { label: 'Bárbaro' },
  guerreiro:   { label: 'Guerreiro' },
  paladino:    { label: 'Paladino' },
  patrulheiro: { label: 'Patrulheiro' },
  bardo:       { label: 'Bardo' },
  clérigo:     { label: 'Clérigo' },
  druida:      { label: 'Druida' },
  monge:       { label: 'Monge' },
  ladino:      { label: 'Ladino' },
  mago:        { label: 'Mago' },
  feiticeiro:  { label: 'Feiticeiro' },
  bruxo:       { label: 'Bruxo' },
  npc:         { label: 'NPC' },
};

// Atributos padrão por classe usando o array padrão D&D 5e [15,14,13,12,10,8]
// alocado nas prioridades típicas de cada classe.
const CLASS_DEFAULT_STATS = {
  bárbaro:     { forca:15, constituicao:14, destreza:13, sabedoria:12, carisma:10, inteligencia:8 },
  guerreiro:   { forca:15, constituicao:14, destreza:13, sabedoria:12, carisma:10, inteligencia:8 },
  paladino:    { forca:15, carisma:14,      constituicao:13, sabedoria:12, destreza:10, inteligencia:8 },
  patrulheiro: { destreza:15, sabedoria:14, constituicao:13, forca:12,  inteligencia:10, carisma:8 },
  monge:       { destreza:15, sabedoria:14, constituicao:13, forca:12,  inteligencia:10, carisma:8 },
  ladino:      { destreza:15, inteligencia:14, constituicao:13, sabedoria:12, carisma:10, forca:8 },
  mago:        { inteligencia:15, destreza:14, constituicao:13, sabedoria:12, carisma:10, forca:8 },
  feiticeiro:  { carisma:15, destreza:14,   constituicao:13, inteligencia:12, sabedoria:10, forca:8 },
  bruxo:       { carisma:15, destreza:14,   constituicao:13, inteligencia:12, sabedoria:10, forca:8 },
  bardo:       { carisma:15, destreza:14,   constituicao:13, inteligencia:12, sabedoria:10, forca:8 },
  clérigo:     { sabedoria:15, constituicao:14, forca:13,    carisma:12, destreza:10, inteligencia:8 },
  druida:      { sabedoria:15, constituicao:14, destreza:13, inteligencia:12, carisma:10, forca:8 },
  npc:         { forca:10, destreza:10, constituicao:10, inteligencia:10, sabedoria:10, carisma:10 },
};

// Aplica atributos padrão + magias iniciais a um objeto wzChar.
// Chamado ao criar chars via IA ou ao trocar de classe/raça.
function wzApplyClassDefaults(char) {
  if (char.classe === 'npc') {
    // NPCs/inimigos: stats vêm do template de raça de monstro, não do array padrão de PC
    const monsterRace = MONSTER_RACES_WZ[char.raca];
    char.stats = monsterRace ? { ...monsterRace.stats } : { forca:10, destreza:10, constituicao:10, inteligencia:10, sabedoria:10, carisma:10 };
  } else {
    // Personagens jogáveis: array padrão D&D 5e alocado por classe
    const defStats = CLASS_DEFAULT_STATS[char.classe] || CLASS_DEFAULT_STATS['npc'];
    char.stats = { ...defStats };
    // Aplica bônus de raça PC (somente para personagens jogáveis).
    // O contador de Point Buy subtrai esses bônus antes de calcular o custo,
    // portanto o PB exibirá 27/27 corretamente mesmo com os stats finais aqui.
    const raceBon = RACE_BONUSES_WZ[char.raca] || {};
    Object.entries(raceBon).forEach(([stat, bon]) => {
      char.stats[stat] = (char.stats[stat] || 10) + bon;
    });
  }
  // Magias iniciais (apenas se ainda não inicializadas)
  if (!char._spellsInitialized) {
    char._selectedSpells = (INITIAL_SPELLS_WZ[char.classe] || []).map(s => ({
      ...s,
      nivel_magia: s.nivel_magia ?? Regras.nivelPorCusto(s.custo_mana),
    }));
    char._spellsInitialized = true;
  }
  // Aba padrão: magias para casters, habilidades para os outros
  char._habTab = CASTER_CLASSES_WZ.has(char.classe) ? 'spells' : 'feats';
}

// Point Buy costs: stat value → point cost
const PB_COST = { 8:0, 9:1, 10:2, 11:3, 12:4, 13:5, 14:7, 15:9 };
const PB_BUDGET = 27;
const STATS_WZ = ['forca','destreza','constituicao','inteligencia','sabedoria','carisma'];
const STAT_ABBR = { forca:'FOR', destreza:'DES', constituicao:'CON', inteligencia:'INT', sabedoria:'SAB', carisma:'CAR' };
const STAT_LABEL = { forca:'Força', destreza:'Destreza', constituicao:'Constituição', inteligencia:'Inteligência', sabedoria:'Sabedoria', carisma:'Carisma' };

// ── Estado do wizard ──────────────────────────────────────
let wzStep = 1;
let wzChars = [];    // [{name,desc,traits,status,notes,role,isParty,isDnd,freeMode,classe,raca,stats:{...}}]
let wzLocs  = [];    // [{name,description,details,notes}]
let wzEvts  = [];    // [{summary,location,consequence}]
// O que a IA preparou para o mundo do gênero, fora dos personagens: segredos
// e tensões no romance; renome, facções e lendas na fantasia. Não tem campo no
// wizard, no passo 3 (atrás de um aviso: boa parte é do mestre), e segue
// para a campanha criada. No formato do passo do mundo do editor.
let wzMundo = {};
let wzMundoAberto = false;
let wzSelectedModel = '';

// ── Abrir / fechar ─────────────────────────────────────────
function openWizard() {
  // As tabelas de regra vêm do motor; a primeira ficha só é desenhada no
  // passo 2, e wzRenderChars espera por elas se ainda não chegaram.
  Regras.carregar();
  wzStep = 1;
  wzChars = [];
  wzLocs  = [];
  wzEvts  = [];
  wzMundo = edMundoDaCampanha({});
  wzMundoAberto = false;
  ['wz-name','wz-summary','wz-scene','wz-location','wz-ai-prompt'].forEach(id => {
    const el = document.getElementById(id);
    if (el) el.value = '';
  });
  document.getElementById('wz-type').value = 'fantasia';
  document.getElementById('wz-regras').value = 'dnd';
  ajustarRegrasAoGenero('wz-type', 'wz-regras', 'wz-regras-dica');
  document.getElementById('wz-ai-status').textContent = '';
  const dado = document.getElementById('wz-oraculo-dado');
  if (!dado.childElementCount) dado.innerHTML = Pecas.d20();
  wzRenderLocs();
  wzRenderEvts();
  wzRenderStep();
  document.getElementById('wizard-overlay').classList.remove('hidden');
  Oficina.trilha(document.querySelector('#wizard-box .wz-steps'));
  document.getElementById('wizard-scroll').scrollTop = 0;
}

function closeWizard() {
  document.getElementById('wizard-overlay').classList.add('hidden');
}

// ═══════════════════════════════════════════════════════════════════
//  O que a Nova campanha e o Editar campanha têm em comum
// ═══════════════════════════════════════════════════════════════════
// São a mesma mesa com dados diferentes: `wz` guarda em wzChars, wzLocs e
// wzEvts; `ed`, em edChars, edLocs e edEvts. Os desenhos que se repetem são
// do oficina.js.
const RACAS_DE_JOGADOR = ['humano','elfo','anão','halfling','draconato','gnomo','meio-elfo','meio-orc','tiferino'];
const ESTADOS_DO_PERSONAGEM = ['vivo','morto','desaparecido','preso','inconsciente','inimigo'];
const maiuscula = (t) => String(t || '').charAt(0).toUpperCase() + String(t || '').slice(1);
const opcoesDeClasse = (atual) => Object.entries(CLASS_DATA_WZ)
  .map(([k, v]) => `<option value="${k}" ${atual === k ? 'selected' : ''}>${v.label}</option>`).join('');
const opcoesDeAntecedente = (atual) => Object.keys(BACKGROUND_LIST_WZ)
  .map(b => `<option value="${b}" ${atual === b ? 'selected' : ''}>${maiuscula(b)}</option>`).join('');
const medalha = (rotulo, valor, id = '') => `<div class="of-numero-medalha"><b${id ? ` id="${id}"` : ''}>${valor}</b><small>${rotulo}</small></div>`;
const pontosGastos = (rotulo, usados, total) =>
  `${rotulo} <b class="${usados > total ? 'passou' : usados === total ? 'completo' : ''}">${usados}/${total}</b>`;

function passosRender(ctx, passos, atual) {
  passos.forEach(n => {
    const dot = document.getElementById(`${ctx}-dot-${n}`);
    if (!dot) return;
    dot.classList.toggle('active', n === atual);
    dot.classList.toggle('done', n < atual);
    if (n === atual) dot.setAttribute('aria-current', 'step'); else dot.removeAttribute('aria-current');
  });
  Oficina.trilha(document.getElementById(`${ctx}-dot-1`).parentElement);
}

// ── O elenco e a ficha ─────────────────────────────────────────────
// À esquerda uma peça por personagem; à direita a ficha de um. As outras
// fichas ficam montadas e escondidas: trocar de pessoa não perde nada.
const FICHA_CTX = {
  wz: { lista: 'wzChars', todos: () => wzChars, genero: () => wzGenero(), tema: () => wzTema(), dnd: () => wzIsDnd(),
        cartao: 'cwc-', corpo: 'cwc-body-', marcar: 'wzMarcarProtagonista', tirar: 'removeWzChar', novo: 'addWzChar()',
        classeDe: p => p.classe, nivelDe: p => p.nivel, atual: null,
        dndHtml: i => `<div id="wz-dnd-${i}" class="of-dnd">${wzBuildDndSectionHtml(i)}</div>`,
        generoHtml: (i, p) => wzRenderCampos(i, THEME_CHAR_FIELDS[wzTema()], p.extras, 'extras') },
  ed: { lista: 'edChars', todos: () => edChars, genero: () => edGenero(), tema: () => edTema(), dnd: () => edIsDnd(),
        cartao: 'ed-cc-', corpo: 'ed-cb-', marcar: 'edMarcarProtagonista', tirar: 'removeEditChar', novo: 'addEditChar()',
        classeDe: p => p.sheet?.classe, nivelDe: p => p.sheet?.nivel, atual: null,
        dndHtml: i => `<div id="ed-dnd-sections-${i}" class="of-dnd">${edBuildDndSections(i)}</div>`,
        generoHtml: () => '' },
};

// Uma linha sobre a pessoa: a classe e o nível, com D&D; sem, o que ela é.
function fichaSobre(c, p) {
  if (c.dnd()) {
    const classe = c.classeDe(p);
    if (!classe) return p.role || '';
    const nome = CLASS_DATA_WZ[classe]?.label || maiuscula(classe);
    return classe === 'npc' ? (p.role || nome) : `${nome}, nível ${c.nivelDe(p) || 1}`;
  }
  return p.role || p.extras?.[THEME_CHAR_FIELDS[c.tema()]?.primary] || '';
}

function fichasRender(ctx) {
  const c = FICHA_CTX[ctx], todos = c.todos();
  c.atual = Oficina.umAberto(todos, c.atual);
  document.getElementById(`${ctx}-chars-list`).innerHTML = todos.map((p, i) => fichaHtml(ctx, p, i)).join('');
  const vazio = document.getElementById(`${ctx}-chars-empty`);
  vazio.classList.toggle('hidden', todos.length > 0);
  if (!todos.length && !vazio.childElementCount) {
    vazio.innerHTML = Oficina.vaga('peao', 'A primeira peça da mesa', 'Comece por quem você vai jogar', c.novo);
  }
  elencoRender(ctx);
}

function elencoRender(ctx) {
  const c = FICHA_CTX[ctx], todos = c.todos(), meta = partyMeta(c.tema());
  document.getElementById(`${ctx}-elenco`).innerHTML = Oficina.elenco(todos.map(p => ({
    nome: p.name, sobre: fichaSobre(c, p), voce: p.protagonista,
    selo: p.protagonista ? 'você' : p.isParty ? meta.badge.toLowerCase() : '',
  })), todos.indexOf(c.atual), i => `fichaEscolher('${ctx}',${i})`);
}

function fichaEscolher(ctx, i) {
  const c = FICHA_CTX[ctx], todos = c.todos();
  if (!todos[i]) return;
  const antes = todos.indexOf(c.atual);
  todos.forEach((p, j) => {
    p._open = j === i;
    document.getElementById(c.cartao + j).classList.toggle('hidden', j !== i);
  });
  c.atual = todos[i];
  elencoRender(ctx);
  if (antes !== i) window.Anim?.fichaChega(document.getElementById(c.cartao + i), i > antes ? 1 : -1);
}

// Alguém novo na mesa: a peça cai no elenco, a ficha abre ao lado e o nome já
// pode ser escrito.
function fichaNovaChegou(ctx) {
  const c = FICHA_CTX[ctx], i = c.todos().indexOf(c.atual);
  const peca = document.querySelector(`#${ctx}-elenco .of-quem[data-i="${i}"]`);
  peca?.scrollIntoView({ block: 'nearest', inline: 'center' });
  window.Anim?.pecaNova(peca);
  window.Anim?.fichaChega(document.getElementById(c.cartao + i), 1);
  document.querySelector(`#${c.corpo}${i} input`)?.focus({ preventScroll: true });
}

function fichaNome(ctx, i, nome) {
  const c = FICHA_CTX[ctx];
  c.todos()[i].name = nome;
  const cabeca = document.querySelector(`#${c.cartao}${i} .cwc-header`);
  cabeca.querySelector('.cwc-nome').textContent = nome || `Personagem ${i + 1}`;
  cabeca.querySelector('.ms-rosto').outerHTML = Mesa.rosto(nome || '?');
  elencoRender(ctx);
}

function fichaHtml(ctx, p, i) {
  const c = FICHA_CTX[ctx], campo = Oficina.campo, meta = partyMeta(c.tema()), genero = c.genero();
  const eu = `${c.lista}[${i}]`, sobre = fichaSobre(c, p);
  const texto = (rotulo, id, dica, extra = '') => campo(rotulo,
    `<textarea ${extra} rows="3" onchange="${eu}.${id}=this.value" placeholder="${dica}">${escHtml(p[id] || '')}</textarea>`, 'inteiro');
  const identidade = `<div class="of-campos">
    ${campo('Nome', `<input value="${escHtml(p.name)}" placeholder="Nome do personagem" onchange="fichaNome('${ctx}',${i},this.value)">`, 'inteiro')}
    ${campo(meta.role, `<input value="${escHtml(p.role)}" onchange="${eu}.role=this.value;elencoRender('${ctx}')" placeholder="${meta.hint}">`)}
    ${campo('Estado', `<select onchange="${eu}.status=this.value">${ESTADOS_DO_PERSONAGEM.map(s => `<option ${p.status === s ? 'selected' : ''}>${s}</option>`).join('')}</select>`)}
    ${campo('Onde está', `<input class="${ctx}-onde-esta" value="${escHtml(p.local || '')}" list="${ctx}-lugares" onchange="${eu}.local=this.value"
      placeholder="${p.isParty ? fraseDoMenu(genero, 'fica_no_local', 'o grupo fica no Local Atual') : 'Ex: Forja de Cliviate'}">`, 'inteiro')}
    <label class="of-caixa"><input type="radio" name="${ctx}-protagonista" class="${ctx}-protagonista" ${p.protagonista ? 'checked' : ''} onchange="${c.marcar}(${i})">
      <span>É você (protagonista)</span></label>
    <label class="of-caixa"><input type="checkbox" class="${ctx}-no-grupo" ${p.isParty ? 'checked' : ''} ${p.protagonista ? 'disabled' : ''}
      onchange="${eu}.isParty=this.checked;fichasRender('${ctx}')"><span>${meta.member}</span></label>
  </div>`;
  return `
    <article class="cwc of-ficha${p._open ? '' : ' hidden'}" id="${c.cartao}${i}">
      <header class="cwc-header">
        ${Mesa.rosto(p.name || '?')}
        <div><h3 class="cwc-nome"${ctx === 'ed' ? ` id="ed-cname-${i}"` : ''}>${escHtml(p.name) || `Personagem ${i + 1}`}</h3>
          <p>${p.protagonista ? '<span class="cwc-selo cwc-voce">VOCÊ</span>' : (p.isParty ? `<span class="cwc-selo">${meta.badge}</span>` : '')}
             ${sobre ? `<span class="cwc-classe">${escHtml(sobre)}</span>` : ''}</p></div>
        <button type="button" class="of-tirar" onclick="${c.tirar}(${i})">Tirar da mesa</button>
      </header>
      <div class="cwc-body of-ficha-corpo" id="${c.corpo}${i}">
        <div class="of-fileira">
          ${Oficina.painel('peao', 'Identidade', identidade)}
          ${Oficina.painel('fala', 'Aparência e jeito', `<div class="of-campos">
            ${texto('Como é', 'description', 'Aparência física, voz, forma de se vestir...')}
            ${texto('Traços de personalidade', 'traits', 'Motivações, medos, manias...')}</div>`)}
          ${Oficina.painel('rolo', 'O que se sabe', `<div class="of-campos">
            ${texto(`${fraseDoMenu(genero, 'sabe', 'O que o grupo sabe')} <small>(um fato por linha; aparece na ficha do personagem)</small>`, 'conhecido', 'Ex: Perdeu o filho para os bandidos da estrada', `class="${ctx}-conhecido"`)}
            ${texto('Notas do mestre <small>(segredos; não aparecem na ficha)</small>', 'notes', 'Planos, segredos, o que ainda não se descobriu...', `class="${ctx}-notas"`)}</div>`)}
          ${c.generoHtml(i, p)}
          ${wzRenderCampos(i, wzMecanicasDoChar(p, genero), p.mec, 'mec', c.lista)}
        </div>
        ${c.dnd() ? c.dndHtml(i) : ''}
      </div>
    </article>`;
}

// ── Lugares e acontecimentos ───────────────────────────────────────
const LISTA_CTX = {
  wz: { locs: 'wzLocs', evts: 'wzEvts', tirarLoc: 'removeWzLocation', tirarEvt: 'removeWzEvent', novoLoc: 'addWzLocation()', novoEvt: 'addWzEvent()', sugestoes: 'wzAtualizarLugares()' },
  ed: { locs: 'edLocs', evts: 'edEvts', tirarLoc: 'removeEditLoc', tirarEvt: 'removeEditEvt', novoLoc: 'addEditLoc()', novoEvt: 'addEditEvt()', sugestoes: 'edAtualizarLugares()' },
};

function lugaresRender(ctx, locs, id) {
  const c = LISTA_CTX[ctx], campo = Oficina.campo;
  document.getElementById(id).innerHTML = locs.length ? locs.map((loc, i) => {
    const eu = `${c.locs}[${i}]`;
    return `<article class="wz-loc-card">
      ${Oficina.seloDoLugar(loc.name)}
      <input class="of-titulo" value="${escHtml(loc.name)}" placeholder="Nome do local" aria-label="Nome do local"
             oninput="Oficina.lugarMudou(this)" onchange="${eu}.name=this.value;${c.sugestoes}">
      ${Oficina.xis(`${c.tirarLoc}(${i})`, 'Tirar o local')}
      <div class="of-campos">
        ${campo('Fica dentro de', `<input class="${ctx}-dentro-de" value="${escHtml(loc.dentro_de || '')}" list="${ctx}-lugares" onchange="${eu}.dentro_de=this.value" placeholder="Outro local, se houver">`, 'inteiro')}
        ${campo('Detalhes', `<textarea rows="1" onchange="${eu}.details=this.value" placeholder="Portões, trilhas...">${escHtml(loc.details)}</textarea>`, 'inteiro')}
        ${campo('Notas do mestre', `<textarea rows="1" class="${ctx}-loc-notas" onchange="${eu}.notes=this.value" placeholder="Segredos, história do lugar">${escHtml(loc.notes || '')}</textarea>`, 'inteiro')}
        ${campo('Como é', `<textarea rows="2" onchange="${eu}.description=this.value" placeholder="O que se vê, ouve e cheira...">${escHtml(loc.description)}</textarea>`, 'inteiro')}
      </div></article>`;
  }).join('') : Oficina.vaga('alfinete', 'Nenhum lugar ainda', 'Ponha o primeiro no mapa', c.novoLoc);
}

function eventosRender(ctx, evts, id) {
  const c = LISTA_CTX[ctx], campo = Oficina.campo;
  document.getElementById(id).innerHTML = evts.length ? evts.map((ev, i) => {
    const eu = `${c.evts}[${i}]`;
    return `<article class="wz-evt-card"><span class="of-numero" aria-hidden="true">${i + 1}</span>
      ${Oficina.xis(`${c.tirarEvt}(${i})`, 'Tirar o evento')}
      <div class="of-campos">
        ${campo('O que aconteceu', `<textarea rows="2" onchange="${eu}.summary=this.value" placeholder="Em uma ou duas frases">${escHtml(ev.summary)}</textarea>`, 'inteiro')}
        ${campo('Onde', `<input value="${escHtml(ev.location)}" list="${ctx}-lugares" onchange="${eu}.location=this.value" placeholder="O lugar">`, 'inteiro')}
        ${campo('Quem estava', `<textarea rows="1" class="${ctx}-evt-envolvidos" onchange="${eu}.characters_involved=this.value" placeholder="${ctx === 'wz' ? 'Vazio: o grupo' : 'Os envolvidos'}">${escHtml(ev.characters_involved || '')}</textarea>`, 'inteiro')}
        ${campo('O que mudou', `<textarea rows="1" onchange="${eu}.consequence=this.value" placeholder="A consequência">${escHtml(ev.consequence)}</textarea>`, 'inteiro')}
      </div></article>`;
  }).join('') : Oficina.vaga('rolo', 'Nenhum acontecimento ainda', 'Conte o que veio antes', c.novoEvt);
}

// O cartão que acabou de entrar chega na mesa e vem para a vista.
function cartaoNovoChegou(id) {
  const novo = document.getElementById(id).lastElementChild;
  novo?.scrollIntoView({ block: 'nearest' });
  window.Anim?.pecaNova(novo);
  novo?.querySelector('input, textarea')?.focus({ preventScroll: true });
}

function edMostrarRelogio() {
  Oficina.relogio(document.getElementById('ed-relogio-dia').value, document.getElementById('ed-relogio-hora').value);
}

// ── Navegação ─────────────────────────────────────────────
// Mudar de passo desliza: para a frente ou para trás (animacoes.js).
function wzPassoVirando(novo) {
  const antes = wzStep;
  const aplicar = () => { wzStep = novo; wzRenderStep(); };
  if (novo === antes || !window.Anim) { aplicar(); return; }
  window.Anim.deslizar(document.getElementById('wizard-scroll'), novo > antes ? 1 : -1, aplicar);
}

function wizardGoTo(step) {
  if (step > 1 && wzStep === 1) { if (!wzValidateStep1()) return; }
  wzPassoVirando(step);
}

// O passo 3 (o mundo do gênero) só existe no romance e na fantasia.
function wzUltimoPasso() { return ED_MUNDO[wzGenero()] ? 3 : 2; }

function wizardNext() {
  if (wzStep === 1 && !wzValidateStep1()) return;
  if (wzStep < wzUltimoPasso()) wzPassoVirando(wzStep + 1);
}

function wizardBack() {
  if (wzStep > 1) wzPassoVirando(wzStep - 1);
}

function wzRenderStep() {
  const ultimo = wzUltimoPasso();
  // Trocar para um gênero sem o passo 3 estando nele volta ao 2.
  if (wzStep > ultimo) wzStep = ultimo;
  const mundo = ED_MUNDO[wzGenero()];
  document.getElementById('wz-dot-3')?.classList.toggle('hidden', !mundo);
  document.getElementById('wz-line-3')?.classList.toggle('hidden', !mundo);
  const nome = document.getElementById('wz-dot-3-nome');
  if (nome && mundo) nome.textContent = mundo.titulo;
  [1, 2, 3].forEach(n => document.getElementById(`wz-panel-${n}`)?.classList.toggle('hidden', wzStep !== n));
  document.getElementById('wz-back-btn').classList.toggle('hidden', wzStep === 1);
  document.getElementById('wz-next-btn').classList.toggle('hidden', wzStep === ultimo);
  document.getElementById('wz-create-btn').classList.toggle('hidden', wzStep !== ultimo);
  document.getElementById('wz-err').textContent = '';
  document.getElementById('wz-sub').textContent = document.getElementById('wz-name').value.trim() || 'Monte o mundo antes de sentar à mesa';
  if (wzStep === 3) wzRenderMundo();
  passosRender('wz', [1, 2, 3], wzStep);

  if (wzStep === 2) {
    document.getElementById('wz-char-mode-hint').textContent = wzIsDnd()
      ? 'Modo D&D: cada um tem ficha completa.' : 'Modo narrativo: cada um tem uma história, sem números.';
    wzRenderChars();
  }
  document.getElementById('wizard-scroll').scrollTop = 0;
}

function wzValidateStep1() {
  const name = document.getElementById('wz-name').value.trim();
  if (!name) { document.getElementById('wz-err').textContent = 'Nome da campanha é obrigatório.'; return false; }
  document.getElementById('wz-err').textContent = '';
  return true;
}

function wizardValidate() { wzValidateStep1(); }

// ── IA: gerar lore ─────────────────────────────────────────

// O que a IA preencheu aparece um campo depois do outro (animacoes.css,
// campoPreenchido; --i dá o atraso).
function wzCamposChegam(ids) {
  if (typeof animacoesLigadas === 'function' && !animacoesLigadas()) return;
  ids.forEach((id, i) => {
    const el = document.getElementById(id);
    if (!el) return;
    el.classList.remove('campo-preenchido');
    void el.offsetWidth;
    el.style.setProperty('--i', i);
    el.classList.add('campo-preenchido');
    el.addEventListener('animationend', function tirar(e) {
      if (e.target !== el) return;
      el.classList.remove('campo-preenchido');
      el.removeEventListener('animationend', tirar);
    });
  });
}

async function generateLore() {
  const prompt = document.getElementById('wz-ai-prompt').value.trim();
  if (!prompt) { document.getElementById('wz-ai-status').textContent = 'Escreva uma ideia antes.'; return; }
  const btn = document.getElementById('wz-ai-btn');
  const status = document.getElementById('wz-ai-status');
  btn.disabled = true;
  btn.closest('.of-oraculo').classList.add('pensando');
  // O dado gira enquanto a IA pensa.
  btn.innerHTML = `<span class="dado-gerando">${Pecas.d20()}Gerando…</span>`;
  // A caixa "usar um modelo melhor": pode levar até um minuto, e um botão
  // escrevendo em silêncio esse tempo todo parece travado.
  const modeloMelhor = !!document.getElementById('wz-ai-melhor')?.checked;
  status.dataset.tom = '';
  status.textContent = modeloMelhor
    ? 'Criando com o modelo melhor; pode levar até cerca de um minuto.'
    : '';
  try {
    // Sem modelo escolhido, o padrão do jogo. (Antes era o gemini-2.0-flash,
    // que o Google desligou em junho de 2026.)
    const model = document.getElementById('model-select')?.value || 'gemini-3.5-flash-lite';
    const campaignType = wzGenero();
    const res = await authFetch(`${API}/api/campaigns/generate-lore`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        prompt,
        model,
        campaign_type:    campaignType,
        dnd_mode:         wzIsDnd(),
        // Os campos do gênero que o wizard mostra, para a IA preencher.
        campos:           wzIsDnd() ? [] : (THEME_CHAR_FIELDS[campaignType]?.fields || []),
        modelo_melhor:    modeloMelhor,
      }),
    });
    const data = await res.json();
    if (!res.ok || !data.ok) throw new Error(data.error || 'Erro desconhecido');
    const lore = data.lore;
    const preenchidos = [];
    if (lore.story_summary)    { document.getElementById('wz-summary').value  = lore.story_summary;    preenchidos.push('wz-summary'); }
    if (lore.current_scene)    { document.getElementById('wz-scene').value    = lore.current_scene;    preenchidos.push('wz-scene'); }
    if (lore.current_location) { document.getElementById('wz-location').value = lore.current_location; preenchidos.push('wz-location'); }
    if (Array.isArray(lore.locations)) {
      wzLocs = lore.locations.map(l => ({
        name: l.name || '', dentro_de: l.dentro_de || '',
        description: l.description || '', details: l.details || '', notes: l.notes || '',
      }));
      wzRenderLocs();
      preenchidos.push('wz-locations-list');
    }
    if (Array.isArray(lore.events) && lore.events.length) {
      wzEvts = lore.events.map(e => ({
        summary:     e.summary     || '',
        location:    e.location    || '',
        // Quem a IA disse que estava lá. Antes era descartado, e a criação
        // gravava o grupo inteiro em todos os eventos.
        characters_involved: e.characters_involved || '',
        consequence: e.consequence || '',
      }));
      wzRenderEvts();
      preenchidos.push('wz-events-list');
    }
    wzCamposChegam(preenchidos);
    // O mundo do gênero (segredos, facções...): só o do gênero de agora.
    const mundoDaIa = wzMundoDaIa(lore, campaignType);
    wzMundo = edMundoDaCampanha(mundoDaIa);
    wzMundoAberto = false;           // conteúdo novo: o aviso volta
    // Pré-popula personagens gerados pela IA na etapa 2
    if (Array.isArray(lore.characters) && lore.characters.length) {
      const regras = wzIsDnd();
      wzChars = lore.characters.map((c, idx) => {
        const tipo    = (c.tipo || 'jogador').toLowerCase().trim();
        const isPC    = tipo === 'jogador';   // apenas jogadores têm classe PC
        // Com D&D, o grupo são os jogadores. Sem, quem a IA disse que está com
        // o protagonista: no romance são as pessoas próximas, que vêm como
        // "aliado" e antes ficavam fora do grupo (e das Relações).
        const isParty = c.protagonista === true || (regras || c.grupo === undefined ? isPC : c.grupo === true);
        // Inimigos e aliados usam 'npc'; jogadores usam a classe gerada (ou guerreiro por padrão)
        const classeRaw = isPC ? (c.classe || 'guerreiro') : 'npc';
        const classe  = classeRaw.toLowerCase().trim();
        // Para PCs: usa raça de PC se válida, senão 'humano'.
        // Para NPCs: aceita QUALQUER slug não-vazio (o prompt pede slugs SRD
        // do Open5e — treant, bandit-captain, fire-elemental, etc.). O
        // auto-fetch abaixo resolve no Open5e; se a IA mandar lixo, o
        // fallback final é 'humanoide'. NÃO filtramos por MONSTER_RACES_WZ
        // aqui — essa tabela é só um template offline para 13 raças clássicas.
        const racaRaw = (c.raca || '').toLowerCase().trim();
        const racaPC_validas = ['humano','elfo','anão','halfling','draconato','gnomo','meio-elfo','meio-orc','tiferino'];
        const _racaGenerica = ['', 'humanoide', 'monstro', 'outro', 'npc'];
        const raca = isPC
          ? (racaPC_validas.includes(racaRaw) ? racaRaw : 'humano')
          : (_racaGenerica.includes(racaRaw) ? 'humanoide' : racaRaw);
        const char = {
          name:        c.name        || '',
          // O nome com que a IA escreveu o resto do mundo (resumo, cena,
          // eventos). Se o jogador trocar, o servidor troca nos textos também
          // — senão o diário nasce contando a história de outra pessoa.
          _nomeDaIa:   c.name        || '',
          description: c.description || '',
          traits:      c.traits      || '',
          status:      'vivo',
          notes:       c.notes       || '',
          role:        c.role        || '',
          local:       isParty ? '' : (c.local || ''),
          isParty,
          classe,
          raca,
          freeMode:    false,
          nivel:       1,
          background:  '',
          stats:       { forca:10, destreza:10, constituicao:10, inteligencia:10, sabedoria:10, carisma:10 },
          protagonista: c.protagonista === true,
          extras:      regras ? {} : wzCamposDaIa(c.extras, THEME_CHAR_FIELDS[campaignType]?.fields),
          mec:         wzCamposDaIa(c, MECANICAS_DO_PERSONAGEM[campaignType]?.fields),
          _asiBonus: {}, _habTab: 'feats',
          _spellLevelFilter: null, _spellQuery: '', _spellResults: [], _spellLoading: false,
          _classFeatures: [], _featLoading: false,
          _selectedSpells: [], _selectedFeats: [],
          _spellsInitialized: false,
          _equipChoices: {},
          _monsterQuery: '', _monsterResults: [], _monsterLoading: false,
          _open: idx === 0,
        };
        // Aplica atributos padrão e magias iniciais (para classes PC)
        wzApplyClassDefaults(char);
        return char;
      });
      wzUmProtagonista();

      // Auto-fetch Open5e para NPCs: busca o monstro pelo nome da raça gerada
      // e aplica CR, HP e CA reais sem precisar de interação do usuário.
      const npcChars = wzChars.filter(c => c.classe === 'npc' && c.raca && c.raca !== 'humanoide');
      if (npcChars.length) {
        await Promise.all(npcChars.map(async c => {
          try {
            const res  = await authFetch(`${API}/api/dnd/monsters/search?q=${encodeURIComponent(c.raca)}`);
            const data = await res.json();
            if (data.ok && data.monsters?.length) {
              const qLower = c.raca.toLowerCase();
              // Prefere match exato de nome, depois começa com, depois qualquer
              const m = data.monsters.find(x => x.nome.toLowerCase() === qLower)
                     || data.monsters.find(x => x.nome.toLowerCase().startsWith(qLower))
                     || data.monsters[0];
              c.stats           = { forca: m.forca, destreza: m.destreza, constituicao: m.constituicao, inteligencia: m.inteligencia, sabedoria: m.sabedoria, carisma: m.carisma };
              c.raca            = m.nome.toLowerCase();
              c._cr             = m.cr;
              c._monsterHp      = m.vida;
              c._monsterCa      = m.ca;
              c._monsterTipo    = m.tipo;
              c._monsterArma    = m.arma_principal  || '';
              c._monsterArmaSec = m.arma_secundaria || '';
            }
          } catch { /* silencia erros de rede; mantém os dados do template local */ }
        }));
      }

      const n = wzChars.length;
      status.dataset.tom = 'bom';
      status.textContent = `✓ Lore gerado com ${n} ${n > 1 ? 'personagens' : 'personagem'}! Revise os campos.`;
    } else {
      status.dataset.tom = 'bom';
      status.textContent = '✓ Lore gerado! Revise os campos.';
    }
    // Só a contagem: um segredo que o protagonista não sabe e a verdade das
    // lendas são do mestre, e o wizard não é lugar de estragar a surpresa.
    const preparado = wzResumoDoMundo(mundoDaIa);
    if (preparado) status.textContent += ` Também preparou ${preparado}.`;
    // O modelo melhor não gerou e o mundo veio do de sempre: o jogador marcou
    // a caixa e precisa saber que não foi ela que valeu.
    if (data.aviso) status.textContent += ` ${data.aviso}`;
  } catch (e) {
    status.dataset.tom = 'ruim';
    status.textContent = `✕ ${e.message}`;
  } finally {
    btn.disabled = false;
    btn.closest('.of-oraculo').classList.remove('pensando');
    btn.textContent = 'Gerar com IA';
  }
}

// ── O que a IA manda além do básico ────────────────────────
// As chaves do mundo de cada gênero: as do passo do mundo (ED_MUNDO, que o
// passo 3 do wizard mostra), que o servidor normaliza na criação
// (_payload_de_campanha). O prompt pede parte delas; o resto se põe à mão.
const MUNDO_DO_GENERO = {
  romance:      ['segredos', 'tensoes', 'encontros'],
  fantasia:     ['renome', 'faccoes', 'titulos', 'lendas', 'bestiario'],
  dark_fantasy: ['renome', 'faccoes', 'titulos', 'lendas', 'bestiario'],
};

const wzNorm = s => String(s ?? '').normalize('NFD').replace(/[̀-ͯ]/g, '').toLowerCase().trim();

// Valores de campos do wizard vindos da IA: opção de lista só se for uma das
// opções (sem ligar para acento e maiúscula), número dentro da faixa, texto
// aparado. O resto fica de fora, como se a IA não tivesse mandado.
function wzCamposDaIa(origem, campos) {
  const saida = {};
  if (!origem || typeof origem !== 'object' || !Array.isArray(campos)) return saida;
  for (const f of campos) {
    let v = origem[f.id];
    if (v && typeof v === 'object' && typeof v.titulo === 'string') v = v.titulo;   // arco como no JSON de importação
    if (v === undefined || v === null || v === '' || typeof v === 'object') continue;
    if (f.type === 'select') {
      const opcao = f.options.find(o => wzNorm(o) === wzNorm(v));
      if (opcao) saida[f.id] = opcao;
    } else if (f.type === 'number') {
      const n = Number(v);
      if (Number.isFinite(n)) saida[f.id] = Math.round(Math.min(f.max ?? Infinity, Math.max(f.min ?? -Infinity, n)));
    } else if (String(v).trim()) {
      saida[f.id] = String(v).trim();
    }
  }
  return saida;
}

function wzMundoDaIa(lore, genero) {
  const saida = {};
  for (const k of MUNDO_DO_GENERO[genero] || []) {
    const v = lore[k];
    const tem = k === 'renome'
      ? typeof v === 'number' || (v && typeof v === 'object')
      : (Array.isArray(v) ? v.length > 0 : !!v && typeof v === 'object' && Object.keys(v).length > 0);
    if (tem) saida[k] = v;
  }
  return saida;
}

function wzResumoDoMundo(mundo) {
  const nomes = { segredos: ['segredo', 'segredos'], tensoes: ['tensão', 'tensões'],
                  faccoes: ['facção', 'facções'], lendas: ['lenda', 'lendas'] };
  const conta = k => !mundo[k] ? 0 : Array.isArray(mundo[k]) ? mundo[k].length : Object.keys(mundo[k]).length;
  const partes = Object.entries(nomes).filter(([k]) => conta(k) > 0)
    .map(([k, [um, varios]]) => `${conta(k)} ${conta(k) > 1 ? varios : um}`);
  return partes.length > 1 ? `${partes.slice(0, -1).join(', ')} e ${partes.at(-1)}` : (partes[0] || '');
}

// Um protagonista só: o primeiro marcado. Sem nenhum, o primeiro do grupo
// (com D&D, o primeiro jogador). No romance ele é o "Protagonista" da
// dinâmica, se ninguém disse outra coisa.
function wzUmProtagonista() {
  let achou = false;
  wzChars.forEach(c => { if (c.protagonista && !achou) achou = true; else c.protagonista = false; });
  if (!achou) { const p = wzChars.find(c => c.isParty); if (p) p.protagonista = true; }
  const prot = wzChars.find(c => c.protagonista);
  if (!prot) return;
  prot.isParty = true;
  prot.local = '';
  const cfg = THEME_CHAR_FIELDS[wzTema()];
  const campo = cfg?.fields.find(f => f.id === cfg.primary);
  if (campo?.options?.includes('Protagonista') && !prot.extras?.[campo.id]) {
    prot.extras = { ...(prot.extras || {}), [campo.id]: 'Protagonista' };
  }
}

// ── Passo 3: o mundo do gênero ─────────────────────────────
// Os mesmos campos do passo 4 do editor (mundoRender). O que a IA preparou
// tem parte que é do mestre, e quem quer descobrir jogando não pode dar de
// cara com isso: fica atrás de um aviso. Criado à mão, não há surpresa.
const WZ_AVISO_DO_MUNDO = {
  romance: 'Parte disso é do mestre: segredos das outras pessoas que você ainda não sabe, '
         + 'tensões que você ainda não percebeu. Se quiser descobrir jogando, crie sem abrir.',
  fantasia: 'Parte disso é do mestre: a verdade das lendas, facções que o grupo ainda não '
          + 'conhece. Se quiser descobrir jogando, crie sem abrir.',
};
WZ_AVISO_DO_MUNDO.dark_fantasy = WZ_AVISO_DO_MUNDO.fantasia;

function wzMundoTemAlgo() {
  return Object.entries(wzMundo).some(([k, v]) => Array.isArray(v) ? v.length > 0 : k === 'renome' && !!v?.valor);
}

function wzRenderMundo() {
  const genero = wzGenero();
  const mostrar = wzMundoAberto || !wzMundoTemAlgo();
  document.getElementById('wz-mundo-aviso')?.classList.toggle('hidden', mostrar);
  document.getElementById('wz-mundo')?.classList.toggle('hidden', !mostrar);
  const texto = document.getElementById('wz-mundo-aviso-texto');
  if (texto) {
    const preparado = wzResumoDoMundo(wzMundo);
    texto.textContent = `A IA preparou ${preparado || 'o mundo desta campanha'}. ${WZ_AVISO_DO_MUNDO[genero] || ''}`;
  }
  if (mostrar) {
    // Uma vez à mostra, fica: quem abriu vazio e acrescentou um segredo não
    // pode dar de novo com o aviso.
    wzMundoAberto = true;
    mundoRender('wz');
  }
}

function wzMostrarMundo() {
  wzMundoAberto = true;
  wzRenderMundo();
}

// Marca quem é você no cartão do wizard (é um só: os outros desmarcam).
function wzMarcarProtagonista(i) {
  const cfg = THEME_CHAR_FIELDS[wzTema()];
  wzChars.forEach((c, j) => {
    c.protagonista = j === i;
    // Quem deixou de ser você não continua "Protagonista" na dinâmica.
    if (j !== i && cfg && c.extras?.[cfg.primary] === 'Protagonista') delete c.extras[cfg.primary];
  });
  wzUmProtagonista();
  wzRenderChars();
}

// ── Locais ─────────────────────────────────────────────────
function addWzLocation() {
  wzLocs.push({ name:'', dentro_de:'', description:'', details:'', notes:'' });
  wzRenderLocs();
  cartaoNovoChegou('wz-locations-list');
}
function removeWzLocation(i) {
  wzLocs.splice(i, 1);
  wzRenderLocs();
}
// Sugestões de lugar do wizard: os locais digitados até agora. Servem ao
// "Local Atual", ao "Fica dentro de" e ao "Onde está".
function wzAtualizarLugares() {
  const dl = document.getElementById('wz-lugares');
  if (!dl) return;
  const nomes = wzLocs.map(l => (l.name || '').trim())
    .filter((n, i, todos) => n && todos.findIndex(o => o.toLowerCase() === n.toLowerCase()) === i);
  dl.innerHTML = nomes.map(n => `<option value="${escHtml(n)}"></option>`).join('');
}
function wzRenderLocs() {
  wzAtualizarLugares();
  lugaresRender('wz', wzLocs, 'wz-locations-list');
}

// ── Eventos ────────────────────────────────────────────────
function addWzEvent() {
  wzEvts.push({ summary:'', location:'', characters_involved:'', consequence:'' });
  wzRenderEvts();
  cartaoNovoChegou('wz-events-list');
}
function removeWzEvent(i) {
  wzEvts.splice(i, 1);
  wzRenderEvts();
}
function wzRenderEvts() { eventosRender('wz', wzEvts, 'wz-events-list'); }

// ── Personagens ────────────────────────────────────────────
// Gênero e regras são dois seletores. O que muda os CAMPOS de um personagem
// é a regra: com D&D ele tem ficha; sem, os campos do gênero. wzTema() é essa
// chave única, que as funções de campo já usavam quando "dnd" era gênero.
// As regras de D&D só nos gêneros em que elas fazem sentido (o mesmo
// memory.GENEROS_COM_REGRAS do servidor, que é quem decide de fato). Nos
// outros, o seletor fica travado em "Narrativa livre" e uma dica diz por quê.
const GENEROS_COM_REGRAS = ['fantasia', 'dark_fantasy', 'horror', 'misterio'];
const generoTemRegras = (g) => GENEROS_COM_REGRAS.includes(g);

function ajustarRegrasAoGenero(idGenero, idRegras, idDica) {
  const sel = document.getElementById(idRegras);
  if (!sel) return;
  const pode = generoTemRegras(document.getElementById(idGenero)?.value || 'fantasia');
  if (!pode) sel.value = 'livre';
  sel.disabled = !pode;
  document.getElementById(idDica)?.classList.toggle('hidden', pode);
  Oficina.mostrarEscolhas(idGenero.split('-')[0]);
}

function wzGenero() { return document.getElementById('wz-type')?.value || 'fantasia'; }
function wzIsDnd()  { return generoTemRegras(wzGenero()) && document.getElementById('wz-regras')?.value === 'dnd'; }
function wzTema()   { return wzIsDnd() ? 'dnd' : wzGenero(); }

function onWizardTypeChange() {
  ajustarRegrasAoGenero('wz-type', 'wz-regras', 'wz-regras-dica');
  // Redesenha os passos (o 3 aparece ou some com o gênero) sem perder a
  // rolagem de quem só trocou o seletor.
  const antes = wzStep;
  const rolagem = document.getElementById('wizard-scroll').scrollTop;
  wzRenderStep();
  if (wzStep === antes) document.getElementById('wizard-scroll').scrollTop = rolagem;
}

function addWzChar() {
  wzChars.push({
    name:'', description:'', traits:'', status:'vivo', notes:'', role:'',
    isParty: true,
    // O primeiro personagem é você; dá para trocar no cartão.
    protagonista: !wzChars.some(c => c.protagonista),
    mec: {},
    classe: 'guerreiro', raca: 'humano', freeMode: false, background: '',
    nivel: 1,
    stats: { forca:10, destreza:10, constituicao:10, inteligencia:10, sabedoria:10, carisma:10 },
    extras: {},
    // search panel state (not persisted)
    _asiBonus: {},
    _habTab: 'feats',              // aba ativa: 'feats' | 'spells'
    _spellLevelFilter: null,       // null = todos; 0–9 = nível exato
    _spellQuery: '', _spellResults: [], _spellLoading: false,
    _classFeatures: [], _featLoading: false,
    _selectedSpells: [], _selectedFeats: [],
    _equipChoices: {},
    _monsterQuery: '', _monsterResults: [], _monsterLoading: false,
    _open: true,
  });
  wzRenderChars();
  fichaNovaChegou('wz');
}

function removeWzChar(i) {
  wzChars.splice(i, 1);
  wzUmProtagonista();
  wzRenderChars();
}


function wzStatMod(v) {
  const m = Math.floor((parseInt(v) - 10) / 2);
  return (m >= 0 ? '+' : '') + m;
}

function wzPointsUsed(stats) {
  return STATS_WZ.reduce((s, k) => {
    const v = Math.max(8, Math.min(15, parseInt(stats[k]) || 8));
    return s + (PB_COST[v] || 0);
  }, 0);
}

// Pool de mana: o do motor (_max_mana_for), lido de Regras.
function wzMaxMana(classe, nivel) {
  return Regras.mana(classe, nivel);
}

function wzCalcSheet(char) {
  const isDnd = wzIsDnd();
  if (!isDnd) return null;
  const hitDie = Regras.dadoDeVida(char.classe) || Regras.dadoDeVida('guerreiro') || 8;
  const stats  = char.stats;
  const nivel  = Math.max(1, parseInt(char.nivel) || 1);
  const conMod = Math.floor((parseInt(stats.constituicao) - 10) / 2);
  const dexMod = Math.floor((parseInt(stats.destreza) - 10) / 2);
  // HP: nível 1 = hit_die + CON; cada nível seguinte = avg(die) + CON
  const avgDie = Math.floor(hitDie / 2) + 1;
  const hp     = Math.max(nivel, (hitDie + conMod) + (nivel - 1) * Math.max(1, avgDie + conMod));
  const ca     = 10 + dexMod;
  const mana   = wzMaxMana(char.classe, nivel);
  return { hp, ca, mana, hit_die: hitDie };
}

// ── Troca de raça no wizard ───────────────────────────────────────────────────
// Remove os bônus da raça anterior, aplica os da nova raça,
// re-renderiza o grid de atributos e recalcula HP/CA/Mana.
function wzOnRaceChange(i, newRace) {
  const char = wzChars[i];
  if (!char) return;

  if (char.classe === 'npc') {
    // NPCs: substitui todos os stats pelo template da nova raça de monstro
    const monsterRace = MONSTER_RACES_WZ[newRace];
    if (monsterRace) char.stats = { ...monsterRace.stats };
  } else {
    // PCs: remove bônus da raça antiga e aplica o da nova
    const oldBonuses = RACE_BONUSES_WZ[char.raca] || {};
    const newBonuses = RACE_BONUSES_WZ[newRace]   || {};
    Object.keys({ ...oldBonuses, ...newBonuses }).forEach(stat => {
      const rem = oldBonuses[stat] || 0;
      const add = newBonuses[stat] || 0;
      char.stats[stat] = Math.max(1, (char.stats[stat] || 8) - rem + add);
      const modEl = document.getElementById(`wz-mod-${i}-${stat}`);
      if (modEl) modEl.textContent = wzStatMod(char.stats[stat]);
    });
  }

  char.raca = newRace;

  // Re-renderiza o grid para refletir os novos valores
  const gridEl = document.getElementById(`wz-stat-grid-${i}`);
  if (gridEl) gridEl.innerHTML = wzRenderStatGrid(i);

  // Recalcula HP, CA, Mana
  const calc = wzCalcSheet(char);
  if (calc) {
    const hp = document.getElementById(`wz-hp-${i}`);
    const ca = document.getElementById(`wz-ca-${i}`);
    const mn = document.getElementById(`wz-mn-${i}`);
    if (hp) hp.textContent = calc.hp;
    if (ca) ca.textContent = calc.ca;
    if (mn) mn.textContent = calc.mana;
  }
}


// ── Busca de monstros Open5e para NPCs ───────────────────────────────────────
const _wzMonsterTimers = {};
function wzSearchMonster(i, query) {
  const char = wzChars[i];
  if (!char) return;
  char._monsterQuery = query;
  clearTimeout(_wzMonsterTimers[i]);
  if (!query || query.length < 2) {
    char._monsterResults = [];
    wzRefreshMonsterSearch(i);
    return;
  }
  char._monsterLoading = true;
  wzRefreshMonsterSearch(i);
  _wzMonsterTimers[i] = setTimeout(async () => {
    try {
      const res  = await authFetch(`${API}/api/dnd/monsters/search?q=${encodeURIComponent(query)}`);
      const data = await res.json();
      char._monsterResults = data.ok ? (data.monsters || []) : [];
    } catch { char._monsterResults = []; }
    char._monsterLoading = false;
    wzRefreshMonsterSearch(i);
  }, 400);
}

function wzRefreshMonsterSearch(i) {
  const el = document.getElementById(`wz-monster-results-${i}`);
  if (el) el.innerHTML = Oficina.monstros(wzChars[i], m => `wzApplyMonster(${i}, ${m})`);
}

function wzApplyMonster(i, monster) {
  const char = wzChars[i];
  if (!char) return;
  // Atributos do bloco do monstro
  char.stats = {
    forca:        monster.forca,
    destreza:     monster.destreza,
    constituicao: monster.constituicao,
    inteligencia: monster.inteligencia,
    sabedoria:    monster.sabedoria,
    carisma:      monster.carisma,
  };
  // Metadados do monstro
  char.raca             = monster.nome.toLowerCase();
  char._cr              = monster.cr;
  char._monsterHp       = monster.vida;
  char._monsterCa       = monster.ca;
  char._monsterTipo     = monster.tipo;
  char._monsterArma     = monster.arma_principal  || '';
  char._monsterArmaSec  = monster.arma_secundaria || '';
  // Limpa busca
  char._monsterQuery   = '';
  char._monsterResults = [];
  // Re-renderiza o card completo
  wzRefreshDndSection(i);
}

// ── Busca de monstros Open5e para NPCs no modal de edição de campanha ────────
const _edMonsterTimers = {};
function edSearchMonster(i, query) {
  const ch = edChars[i];
  if (!ch) return;
  ch._monsterQuery   = query;
  ch._monsterResults = ch._monsterResults || [];
  clearTimeout(_edMonsterTimers[i]);
  if (!query || query.length < 2) {
    ch._monsterResults = [];
    edRefreshMonsterSearch(i);
    return;
  }
  ch._monsterLoading = true;
  edRefreshMonsterSearch(i);
  _edMonsterTimers[i] = setTimeout(async () => {
    try {
      const res  = await authFetch(`${API}/api/dnd/monsters/search?q=${encodeURIComponent(query)}`);
      const data = await res.json();
      ch._monsterResults = data.ok ? (data.monsters || []) : [];
    } catch { ch._monsterResults = []; }
    ch._monsterLoading = false;
    edRefreshMonsterSearch(i);
  }, 400);
}

function edRefreshMonsterSearch(i) {
  const el = document.getElementById(`ed-monster-results-${i}`);
  if (el) el.innerHTML = Oficina.monstros(edChars[i], m => `edApplyMonster(${i}, ${m})`);
}

function edApplyMonster(i, monster) {
  const ch = edChars[i];
  if (!ch) return;
  // Aplica stats do bloco do monstro na ficha
  ch.sheet.forca        = monster.forca;
  ch.sheet.destreza     = monster.destreza;
  ch.sheet.constituicao = monster.constituicao;
  ch.sheet.inteligencia = monster.inteligencia;
  ch.sheet.sabedoria    = monster.sabedoria;
  ch.sheet.carisma      = monster.carisma;
  ch.sheet.vida_atual   = monster.vida;
  ch.sheet.vida_max     = monster.vida;
  ch.sheet.ca           = monster.ca;
  ch.sheet.cr           = monster.cr;
  ch.sheet.raca         = monster.nome.toLowerCase();
  if (!ch.sheet.equipamentos) ch.sheet.equipamentos = {};
  ch.sheet.equipamentos.arma_principal  = monster.arma_principal  || '';
  ch.sheet.equipamentos.arma_secundaria = monster.arma_secundaria || null;
  // Limpa busca e re-renderiza seção D&D
  ch._monsterQuery   = '';
  ch._monsterResults = [];
  ch._monsterLoading = false;
  edRefreshDndSections(i);
}

function wzOnStatChange(i, stat, val) {
  const char = wzChars[i];
  if (!char) return;
  const num = parseInt(val);
  // Modo livre: sem limites (qualquer inteiro positivo).
  // Modo normal (Point Buy): limites incluem o bônus de raça (base 8–15 + race).
  const raceBon = char.freeMode ? 0 : wzRaceBonusFor(char, stat);
  const clamped = char.freeMode
    ? (isNaN(num) ? 1 : Math.max(1, num))
    : Math.max(8 + raceBon, Math.min(15 + raceBon, isNaN(num) ? 8 + raceBon : num));
  char.stats[stat] = clamped;
  // Em modo livre, reflete o clamped no input (garante pelo menos 1)
  if (char.freeMode) {
    const inp = document.getElementById(`wz-stat-${i}-${stat}`);
    if (inp && inp.tagName === 'INPUT' && parseInt(inp.value) !== clamped) inp.value = clamped;
  }
  // Atualiza modificador
  const modEl = document.getElementById(`wz-mod-${i}-${stat}`);
  if (modEl) modEl.textContent = wzStatMod(char.stats[stat]);
  if (!char.freeMode) wzRefreshPbDisplay(i);
  // Recalc derived stats
  const calc = wzCalcSheet(char);
  if (calc) {
    const hpEl = document.getElementById(`wz-hp-${i}`);
    const caEl = document.getElementById(`wz-ca-${i}`);
    const mnEl = document.getElementById(`wz-mn-${i}`);
    if (hpEl) hpEl.textContent = calc.hp;
    if (caEl) caEl.textContent = calc.ca;
    if (mnEl) mnEl.textContent = calc.mana;
  }
}

function wzOnClassChange(i, val) {
  wzChars[i].classe = val;
  // Reseta estado de magia/habilidade e aplica defaults da nova classe
  wzChars[i]._selectedFeats    = [];
  wzChars[i]._spellResults     = [];
  wzChars[i]._classFeatures    = [];
  wzChars[i]._spellLevelFilter = null;
  wzChars[i]._selectedSpells   = [];
  wzChars[i]._spellsInitialized = false;
  wzApplyClassDefaults(wzChars[i]);  // atributos + magias da nova classe
  wzOnStatChange(i, 'forca', wzChars[i].stats.forca);
  wzRefreshDndSection(i);
  elencoRender('wz');
}

function wzOnFreeMode(i, checked) {
  wzChars[i].freeMode = checked;
  if (!checked) {
    // ao voltar para Point Buy, clampamos e resetamos bônus ASI
    STATS_WZ.forEach(stat => {
      wzChars[i].stats[stat] = Math.max(8, Math.min(15, wzChars[i].stats[stat] || 8));
    });
    wzChars[i]._asiBonus = {};
  }
  // O escopo da busca de magias muda com o modo livre — refaz se aba de magias ativa.
  wzChars[i]._spellResults     = [];
  wzChars[i]._spellLevelFilter = null;
  // Modo livre dá acesso a magias para qualquer classe; ajusta aba padrão
  if (checked) wzChars[i]._habTab = 'spells';
  else wzChars[i]._habTab = CASTER_CLASSES_WZ.has(wzChars[i].classe) ? 'spells' : 'feats';
  wzRefreshDndSection(i);
  if (wzChars[i]._habTab === 'spells') wzDoSpellSearch(i);
}

function wzApplyStdArray(i) {
  const char = wzChars[i];
  const vals = [15,14,13,12,10,8];
  char._asiBonus = {};
  STATS_WZ.forEach((stat, j) => {
    // Array padrão + bônus de raça já aplicado
    const raceBon = wzRaceBonusFor(char, stat);
    const finalVal = vals[j] + raceBon;
    char.stats[stat] = finalVal;
    wzOnStatChange(i, stat, finalVal);
  });
  const gridEl = document.getElementById(`wz-stat-grid-${i}`);
  if (gridEl) gridEl.innerHTML = wzRenderStatGrid(i);
  wzRefreshPbDisplay(i);
}
// ── Stepper de atributo no modo Point Buy ─────────────────────────────────
// Incrementa ou decrementa 1 ponto. Respeita os limites 8–15 e o budget.
function wzStatStep(i, stat, delta) {
  const char = wzChars[i];
  if (!char || char.freeMode) return;
  const next = Math.max(8, Math.min(15, (char.stats[stat] || 8) + delta));
  char.stats[stat] = next;
  wzOnStatChange(i, stat, next);
  // Re-renderiza o grid para atualizar os botões disabled
  const gridEl = document.getElementById(`wz-stat-grid-${i}`);
  if (gridEl) gridEl.innerHTML = wzRenderStatGrid(i);
}

// ── Wizard: PB+ASI budget (espelha lógica do editor) ─────────────────────────
// Retorna o bônus de raça de um stat para um char PC (0 para NPC).
function wzRaceBonusFor(char, stat) {
  if (!char || char.classe === 'npc') return 0;
  return (RACE_BONUSES_WZ[char.raca] || {})[stat] || 0;
}

function wzInitAsiBonus(char) {
  if (char._asiBonus && Object.keys(char._asiBonus).length) return;
  char._asiBonus = {};
  for (const stat of STATS_WZ) {
    const val     = parseInt(char.stats?.[stat]) || 8;
    const raceBon = wzRaceBonusFor(char, stat);
    // ASI bonus = tudo acima de 15 EXCLUINDO o bônus de raça
    char._asiBonus[stat] = Math.max(0, val - raceBon - 15);
  }
}

function wzStatBudgetFull(i) {
  const char = wzChars[i];
  if (!char) return { pbBudget:27, pbUsed:0, asiTotal:0, asiUsed:0, pbRemain:27, asiRemain:0 };
  wzInitAsiBonus(char);
  const nivel    = Math.max(1, parseInt(char.nivel) || 1);
  const asiTotal = edAsiCount(nivel, char.classe) * Regras.pontosPorIncremento();
  const bonus    = char._asiBonus;
  let pbUsed = 0;
  for (const stat of STATS_WZ) {
    const val     = parseInt(char.stats[stat]) || 8;
    const raceBon = wzRaceBonusFor(char, stat);
    // Base PB = stat final − bônus ASI − bônus de raça
    const base = Math.max(8, val - (bonus[stat] || 0) - raceBon);
    pbUsed += PB_COST[Math.min(base, 15)] ?? 9;
  }
  const asiUsed = Object.values(bonus).reduce((a, b) => a + b, 0);
  return { pbBudget: PB_BUDGET, pbUsed, asiTotal, asiUsed,
           pbRemain: PB_BUDGET - pbUsed, asiRemain: asiTotal - asiUsed };
}

function wzStatStepFull(i, stat, delta) {
  const char = wzChars[i];
  if (!char || char.freeMode) return;
  wzInitAsiBonus(char);
  const raceBon = wzRaceBonusFor(char, stat);
  const cur  = parseInt(char.stats[stat]) || 8;
  const next = cur + delta;
  // Limite mínimo = 8 + bônus de raça (base mínima 8); máximo = 20 + bônus de raça
  if (next < 8 + raceBon || next > 20 + raceBon) return;
  if (delta > 0) {
    const bud     = wzStatBudgetFull(i);
    // Base para cálculo de PB = stat final − ASI − bônus de raça
    const base    = Math.max(8, cur - (char._asiBonus[stat] || 0) - raceBon);
    const pbDelta = (PB_COST[Math.min(base+1,15)]??9) - (PB_COST[Math.min(base,15)]??9);
    // Pode usar PB se: sem ASI neste stat, base ainda < 15, e há orçamento
    const canUsePb = (char._asiBonus[stat]||0) === 0 && base < 15 && bud.pbRemain >= pbDelta;
    if (canUsePb) { /* usa PB — sem incremento em _asiBonus */ }
    else if (bud.asiRemain > 0) { char._asiBonus[stat] = (char._asiBonus[stat]||0) + 1; }
    else return;
  } else {
    if ((char._asiBonus[stat]||0) > 0) char._asiBonus[stat]--;
  }
  char.stats[stat] = next;
  wzOnStatChange(i, stat, next);
  const gridEl = document.getElementById(`wz-stat-grid-${i}`);
  if (gridEl) gridEl.innerHTML = wzRenderStatGrid(i);
  wzRefreshPbDisplay(i);
}

function wzRefreshPbDisplay(i) {
  const char = wzChars[i];
  if (!char || char.freeMode) return;
  const bud   = wzStatBudgetFull(i);
  const pbEl  = document.getElementById(`wz-pb-${i}`);
  const asiEl = document.getElementById(`wz-asi-${i}`);
  if (pbEl)  pbEl.innerHTML  = pontosGastos('Pontos de compra', bud.pbUsed, bud.pbBudget);
  if (asiEl) asiEl.innerHTML = pontosGastos('Incrementos', bud.asiUsed, bud.asiTotal);
}

function wzOnLevelChange(i, val) {
  const char = wzChars[i];
  if (!char) return;
  char.nivel = Math.min(20, Math.max(1, parseInt(val) || 1));
  const profEl = document.getElementById(`wz-prof-${i}`);
  if (profEl) profEl.textContent = `+${edProfForLevel(char.nivel)}`;
  elencoRender('wz');
  wzRefreshPbDisplay(i);
  const gridEl = document.getElementById(`wz-stat-grid-${i}`);
  if (gridEl) gridEl.innerHTML = wzRenderStatGrid(i);
  // recalc derived stats
  wzOnStatChange(i, 'forca', char.stats.forca);
  // O nível de magia e as habilidades de classe mudam com o nível — refaz.
  char._spellResults  = [];
  char._classFeatures = [];   // recarrega habilidades pelo novo nível
  if (char._habTab === 'spells') {
    wzDoSpellSearch(i);
  } else if (char._habTab === 'feats') {
    char._featLoading = true;
    wzRefreshFeatPanel(i);    // mostra "Carregando..." imediatamente
    wzLoadClassFeatures(i);
  }
}

function wzRefreshDndSection(i) {
  const el = document.getElementById(`wz-dnd-${i}`);
  if (el) el.innerHTML = wzBuildDndSectionHtml(i);
}
// Troca de aba e auto-carrega conteúdo se ainda não foi carregado
function wzSetHabTab(i, tab) {
  const char = wzChars[i];
  if (!char) return;
  char._habTab = tab;
  if (tab === 'feats' && !char._classFeatures?.length && !char._featLoading) {
    char._featLoading = true;
    wzLoadClassFeatures(i);   // async; wzRefreshFeatPanel será chamado quando terminar
  }
  if (tab === 'spells' && !char._spellResults?.length && !char._spellLoading) {
    wzDoSpellSearch(i);       // async; wzRefreshSpellPanel será chamado quando terminar
  }
  wzRefreshDndSection(i);
}

// ── Wizard: class feature search ──────────────────────────────────────────────
async function wzLoadClassFeatures(i) {
  const char = wzChars[i];
  if (!char) return;
  char._featLoading = true;
  wzRefreshFeatPanel(i);
  try {
    const url = `${API}/api/dnd/class-features?class=${encodeURIComponent(char.classe||'guerreiro')}&level=${char.nivel||1}`;
    const res  = await authFetch(url);
    const data = await res.json();
    char._classFeatures = data.features || [];
  } catch { char._classFeatures = []; }
  char._featLoading = false;
  wzRefreshFeatPanel(i);
}
function wzRefreshFeatPanel(i) {
  const el = document.getElementById(`wz-feat-panel-${i}`);
  if (el) el.innerHTML = wzBuildFeatPanel(i);
}
function wzBuildFeatPanel(i) {
  const char = wzChars[i];
  if (!char) return '';
  if (char._featLoading) return Oficina.nota('Carregando habilidades de classe...');
  const escolhidas = char._selectedFeats || [];
  const linha = (f) => {
    const ja = escolhidas.some(x => x.nome.toLowerCase() === f.nome.toLowerCase());
    _habInfoRegistry.push(ja ? null : () => { wzAddClassFeature(i, f); fecharHabInfo(); });
    return Oficina.linhaDeHabilidade(f, { ja, ver: _habInfoRegistry.length - 1 });
  };
  const lista = char._classFeatures || [];
  return `<p class="of-escopo">Habilidades de ${escHtml(char.classe || '')} até o nível ${char.nivel || 1}</p>
    <div class="ed-search-results-list">${lista.length ? lista.map(linha).join('')
      : Oficina.nota(`Nenhuma habilidade encontrada para ${escHtml(char.classe || 'esta classe')} no nível ${char.nivel || 1}.`)}</div>
    ${Oficina.escolhidas(escolhidas, nome => `wzRemoveFeat(${i},${nome})`)}`;
}
function wzAddClassFeature(i, feat) {
  const char = wzChars[i];
  if (!char) return;
  char._selectedFeats = char._selectedFeats || [];
  if (!char._selectedFeats.some(f => f.nome.toLowerCase() === feat.nome.toLowerCase()))
    char._selectedFeats.push(feat);
  wzRefreshFeatPanel(i);   // atualiza a lista dentro do painel (chips de selecionadas)
  // Atualiza o contador na aba sem re-renderizar o painel inteiro
  const tabEl = document.getElementById(`wz-hab-tab-feats-${i}`);
  if (tabEl) tabEl.textContent = `Habilidades (${char._selectedFeats.length})`;
}
function wzRemoveFeat(i, nome) {
  const char = wzChars[i];
  if (!char) return;
  char._selectedFeats = (char._selectedFeats||[]).filter(f => f.nome !== nome);
  wzRefreshFeatPanel(i);
  const tabEl = document.getElementById(`wz-hab-tab-feats-${i}`);
  if (tabEl) tabEl.textContent = char._selectedFeats.length
    ? `Habilidades (${char._selectedFeats.length})` : 'Habilidades';
}

// ── Wizard: seção D&D completa (refrescável parcialmente) ────────────────────
function wzBuildDndSectionHtml(i) {
  const char = wzChars[i];
  if (!wzIsDnd() || !char) return '';
  const campo  = Oficina.campo;
  const npc    = char.classe === 'npc';
  const nivel  = Math.max(1, parseInt(char.nivel) || 1);
  const calc   = wzCalcSheet(char);
  const bud    = char.freeMode ? null : wzStatBudgetFull(i);
  const classes = campo('Classe', `<select onchange="wzOnClassChange(${i},this.value)">${opcoesDeClasse(char.classe)}</select>`);

  const origem = npc ? `
    ${classes}
    <div class="of-campo inteiro"><span class="cwc-label">Criatura do bestiário${char.raca ? `: <b>${escHtml(maiuscula(char.raca))}</b>` : ''}</span>
      <input type="text" placeholder="Buscar (em inglês: goblin, zombie...)" value="${escHtml(char._monsterQuery || '')}" aria-label="Buscar criatura"
             oninput="wzSearchMonster(${i},this.value)">
      <div id="wz-monster-results-${i}" class="ed-search-results-list"></div>
      ${char._cr == null ? Oficina.nota('Busque uma criatura para trazer os números dela.') : ''}</div>` : `
    ${classes}
    ${campo('Raça', `<select onchange="wzOnRaceChange(${i},this.value)">${RACAS_DE_JOGADOR.map(r => {
      const bonus = Object.entries(RACE_BONUSES_WZ[r] || {}).map(([k, v]) => `${k.slice(0, 3).toUpperCase()} +${v}`).join(', ');
      return `<option value="${r}" ${char.raca === r ? 'selected' : ''}>${maiuscula(r)}${bonus ? ` (${bonus})` : ''}</option>`;
    }).join('')}</select>`)}
    ${campo('Antecedente <small>(opcional)</small>', `<select onchange="wzOnBackgroundChange(${i},this.value)">
      <option value="" ${!char.background ? 'selected' : ''}>Nenhum</option>${opcoesDeAntecedente(char.background)}</select>
      ${char.background ? `<small class="of-dica">${wzBgInfo(char.background)}</small>` : ''}`)}
    ${campo('Nível inicial', `<input type="number" min="1" max="20" value="${nivel}" onchange="wzOnLevelChange(${i},this.value)">`)}`;

  const atributos = `
    ${npc ? Oficina.nota('Do bloco da criatura. Dá para mudar.') : `<div class="of-pontos">
      ${char.freeMode ? '<span>Sem limite de pontos</span>' : `<span id="wz-pb-${i}">${pontosGastos('Pontos de compra', bud.pbUsed, bud.pbBudget)}</span>
        ${bud.asiTotal > 0 ? `<span id="wz-asi-${i}">${pontosGastos('Incrementos', bud.asiUsed, bud.asiTotal)}</span>` : ''}`}
      <button type="button" class="of-mais" onclick="wzApplyStdArray(${i})" title="15, 14, 13, 12, 10 e 8">Valores padrão</button>
      <label class="of-caixa"><input type="checkbox" ${char.freeMode ? 'checked' : ''} onchange="wzOnFreeMode(${i},this.checked)"><span>Modo livre</span></label>
    </div>`}
    <div class="stat-grid" id="wz-stat-grid-${i}">${wzRenderStatGrid(i)}</div>
    ${calc ? `<div class="of-medalhas">
      ${medalha('Vida', char._monsterHp ?? calc.hp, `wz-hp-${i}`)}
      ${medalha('Defesa', char._monsterCa ?? calc.ca, `wz-ca-${i}`)}
      ${calc.mana > 0 ? medalha('Mana', calc.mana, `wz-mn-${i}`) : ''}
      ${medalha('Dado de vida', `d${calc.hit_die}`)}
      ${npc ? medalha('Desafio', char._cr != null ? escHtml(char._cr) : '?') : medalha('Proficiência', `+${edProfForLevel(nivel)}`, `wz-prof-${i}`)}
    </div>` : ''}`;

  // ── Habilidades e magias, em abas ──────────────────────────────────────
  const conjura = CASTER_CLASSES_WZ.has(char.classe);
  // O kit inicial entra nas escolhidas na primeira vez. O círculo da magia não
  // está em INITIAL_SPELLS_WZ: sai do custo (0 é truque, 4 é 1º círculo...).
  if (conjura && !char._spellsInitialized) {
    char._selectedSpells = (INITIAL_SPELLS_WZ[char.classe] || []).map(s => ({
      ...s, nivel_magia: s.nivel_magia ?? Regras.nivelPorCusto(s.custo_mana),
    }));
    char._spellsInitialized = true;
  }
  const feats = char._selectedFeats || [], magias = char._selectedSpells || [];
  const temFeats = !char.freeMode, temMagias = char.freeMode || conjura;
  let aba = char._habTab || 'feats';
  if (aba === 'feats'  && !temFeats)  aba = 'spells';
  if (aba === 'spells' && !temMagias) aba = 'feats';
  if (aba === 'feats' && !char._classFeatures?.length && !char._featLoading) {
    char._featLoading = true;
    setTimeout(() => wzLoadClassFeatures(i), 20);
  }
  if (aba === 'spells' && !char._spellResults?.length && !char._spellLoading) {
    char._spellLoading = true;
    setTimeout(() => wzDoSpellSearch(i), 20);
  }
  const habilidades = Oficina.abas([
      temFeats  && ['feats',  feats.length  ? `Habilidades (${feats.length})` : 'Habilidades', `wzSetHabTab(${i},'feats')`,  `wz-hab-tab-feats-${i}`],
      temMagias && ['spells', magias.length ? `Magias (${magias.length})`     : 'Magias',      `wzSetHabTab(${i},'spells')`, `wz-hab-tab-spells-${i}`],
    ].filter(Boolean), aba)
    + (aba === 'feats' ? `<div id="wz-feat-panel-${i}">${wzBuildFeatPanel(i)}</div>` : `<div id="wz-spell-panel-${i}">${wzBuildSpellPanel(i)}</div>`)
    + (!feats.length && !magias.length ? Oficina.nota('Sem escolher nenhuma, vale o kit inicial da classe.') : '');

  return `<div class="of-col">
      ${Oficina.painel(npc ? 'pata' : 'escudo', npc ? 'A criatura' : 'Classe e origem', `<div class="of-campos">${origem}</div>`)}
      ${Oficina.painel('manobra', 'Atributos', atributos)}
    </div><div class="of-col">
      <div id="wz-equip-choices-${i}">${wzRenderEquipChoices(i)}</div>
      ${Oficina.painel('varinha', 'Habilidades e magias', habilidades)}
    </div>`;
}

// ── Renderiza o grid de atributos de um personagem ────────────────────────
// Modo normal: stepper −/+ com PB+ASI. Modo livre: input numérico sem limites.
function wzRenderStatGrid(i) {
  const char = wzChars[i];
  if (!char) return '';
  return STATS_WZ.map(stat => {
    const val  = char.stats[stat] || 8;
    const mod  = wzStatMod(val);
    const name = STAT_ABBR[stat] || stat.slice(0,3).toUpperCase();
    if (char.freeMode) {
      return `<div class="stat-cell">
        <span class="stat-cell-name">${name}</span>
        <input type="number" id="wz-stat-${i}-${stat}" value="${val}" min="1"
          oninput="wzOnStatChange(${i},'${stat}',this.value)">
        <span class="stat-cell-mod" id="wz-mod-${i}-${stat}">${mod}</span>
      </div>`;
    } else {
      wzInitAsiBonus(char);
      const bud      = wzStatBudgetFull(i);
      const asiBonus = char._asiBonus?.[stat] || 0;
      const raceBon  = wzRaceBonusFor(char, stat);
      // Base PB = stat final − ASI − bônus de raça
      const base     = Math.max(8, val - asiBonus - raceBon);
      const pbDelta  = (PB_COST[Math.min(base+1,15)]??9) - (PB_COST[Math.min(base,15)]??9);
      // canUsePb: sem ASI neste stat, base ainda < 15, orçamento disponível
      const canUsePb = asiBonus === 0 && base < 15 && bud.pbRemain >= pbDelta;
      // Mínimo exibido = 8 + bônus de raça
      const atMin    = val <= 8 + raceBon;
      const canUp    = (val - raceBon) >= 20 ? false : canUsePb ? true : bud.asiRemain > 0;
      return `<div class="stat-cell">
        <span class="stat-cell-name">${name}</span>
        <div class="stat-stepper">
          <button class="stat-btn" onclick="wzStatStepFull(${i},'${stat}',-1)" ${atMin?'disabled':''}>−</button>
          <span class="stat-val" id="wz-stat-${i}-${stat}">${val}</span>
          <button class="stat-btn" onclick="wzStatStepFull(${i},'${stat}',+1)" ${canUp?'':'disabled'}>+</button>
        </div>
        <span class="stat-cell-mod" id="wz-mod-${i}-${stat}">${mod}</span>
      </div>`;
    }
  }).join('');
}




// ── Campos específicos por tema narrativo ────────────────────────────────
const THEME_CHAR_FIELDS = {
  fantasia: {
    label: 'Arquétipo e poderes', icone: 'espada',
    primary: 'arquetipo',
    fields: [
      {id:'arquetipo', label:'Arquétipo Heroico', type:'select', options:['Guerreiro','Mago','Ladino','Arqueiro','Curandeiro','Bardo','Patrulheiro','Nobre','Paladino','Druida','Outro']},
      {id:'raca', label:'Raça / Origem', type:'select', options:['Humano','Elfo','Anão','Halfling','Draconato','Gnomo','Meio-Elfo','Meio-Orc','Tiferino','Outra']},
      {id:'habilidade', label:'Habilidade Especial', type:'text', hint:'Ex: Invocar tempestades, Falar com animais'},
      {id:'vinculo', label:'Vínculo com o Grupo', type:'textarea', hint:'Como e por que se juntou ao grupo?'},
    ],
  },
  romance: {
    label: 'Emoções e segredos', icone: 'amuleto',
    primary: 'papel',
    fields: [
      {id:'papel', label:'Papel na Dinâmica', type:'select', options:['Protagonista','Interesse Romântico','Melhor Amigo/a','Rival Amoroso','Ex-parceiro/a','Mentor/a','Obstáculo','Apoio Emocional']},
      {id:'estado_emocional', label:'Estado Emocional Atual', type:'select', options:['Apaixonado','Magoado','Esperançoso','Desconfiado','Indiferente','Ciumento','Confuso','Resignado','Reprimido']},
      {id:'segredo', label:'Segredo Guardado', type:'text', hint:'O que esconde, e de quem?'},
      {id:'desejo', label:'Desejo Não Confessado', type:'text', hint:'O que quer mas não admite nem a si mesmo?'},
      {id:'historico', label:'Histórico Afetivo', type:'textarea', hint:'Relacionamentos passados que ainda ecoam. Traumas amorosos.'},
    ],
  },
  horror: {
    label: 'Mente e sobrevivência', icone: 'caveira',
    primary: 'tipo',
    fields: [
      {id:'tipo', label:'Papel na História', type:'select', options:['Sobrevivente','Investigador','Cético','Crente','Vítima Designada','Entidade','Protetor','Sacrifício']},
      {id:'sanidade', label:'Sanidade Atual (0–10)', type:'number', min:0, max:10, hint:'10 = íntegro · 0 = completamente partido'},
      {id:'medo', label:'Maior Medo Específico', type:'text', hint:'Ex: O que vive dentro dos espelhos. Ser esquecido por todos.'},
      {id:'trauma', label:'Trauma Anterior', type:'textarea', hint:'O que o quebrou antes desta história começar?'},
      {id:'ancora', label:'Âncora de Sanidade', type:'text', hint:'O que ainda o mantém conectado à realidade?'},
    ],
  },
  misterio: {
    label: 'Posição e informações', icone: 'lupa',
    primary: 'papel',
    fields: [
      {id:'papel', label:'Papel na Investigação', type:'select', options:['Detetive','Suspeito Principal','Suspeito Secundário','Testemunha Chave','Informante','Vítima','Cúmplice','Inocente Inconveniente']},
      {id:'alibi', label:'Álibi Declarado', type:'text', hint:'Onde afirma estar no momento do crime?'},
      {id:'motivo', label:'Motivo Oculto', type:'text', hint:'O que tem a ganhar — ou perder — com o desfecho?'},
      {id:'sabe_mas_cala', label:'Informação Ocultada', type:'textarea', hint:'O que sabe mas não revelou ainda, e por quê?'},
    ],
  },
  scifi: {
    label: 'Especialidade e facção', icone: 'nave',
    primary: 'especialidade',
    fields: [
      {id:'especialidade', label:'Especialidade', type:'select', options:['Hacker','Soldado','Piloto','Engenheiro','Médico de Campo','Político','Mercenário','Agente Infiltrado','IA Sintética','Contrabandista','Cientista']},
      {id:'faccao', label:'Facção / Corporação', type:'text', hint:'A quem serve — ou a quem deveria servir?'},
      {id:'implantes', label:'Implantes & Modificações', type:'text', hint:'Ex: Olho cibernético grau 3, exoesqueleto neural parcial'},
      {id:'creditos', label:'Créditos Iniciais', type:'number', min:0, hint:'Recursos financeiros disponíveis'},
      {id:'segredo_tecno', label:'Segredo Tecnológico', type:'textarea', hint:'Acesso ilegal, identidade falsa, experimento não registrado?'},
    ],
  },
  faroeste: {
    label: 'Reputação e lei', icone: 'alfinete',
    primary: 'arquetipo',
    fields: [
      {id:'arquetipo', label:'Arquétipo', type:'select', options:['Pistoleiro','Xerife','Foragido','Pistoleiro de Aluguel','Comerciante','Curandeiro','Pastor','Nativo','Estrangeiro','Mineiro','Ladrão de Bancos']},
      {id:'lado_lei', label:'Relação com a Lei', type:'select', options:['Dentro da lei','Fora da lei — com recompensa pública','Fora da lei — identidade desconhecida','Agente secreto','Neutro / acima da lei']},
      {id:'reputacao', label:'Reputação na Região', type:'text', hint:'O que dizem quando o nome é mencionado no saloon?'},
      {id:'recompensa', label:'Valor da Recompensa ($)', type:'number', min:0, hint:'0 se não é procurado'},
      {id:'codigo', label:'Linha que Não Cruza', type:'text', hint:'O que nunca faria, mesmo pela sobrevivência?'},
    ],
  },
};

// Rótulos do "grupo" por estilo de campanha. Espelha CAMPAIGN_CONFIGS
// (agent.py) para que o wizard e o editor não usem termos de aventura/D&D
// ("Membro do Grupo", "GRUPO") em campanhas narrativas como romance.
// O dark fantasy tem os mesmos campos de personagem do fantasia, com outro
// nome: o que muda é o tom, e o tom é do mestre.
THEME_CHAR_FIELDS.dark_fantasy = {
  ...THEME_CHAR_FIELDS.fantasia,
  label: 'Arquétipo e juramento', icone: 'caveira',
};

// As mecânicas do gênero que nascem em cada personagem. No romance, a relação
// de cada pessoa com você (os campos do jogo: atitude, confianca, estagio); na
// fantasia, o laço de cada companheiro (lealdade, objetivo, arco). A IA
// preenche; quem cria à mão também. Ficam em char.mec, fora dos "extras", que
// viram texto nas notas.
const MECANICAS_DO_PERSONAGEM = {
  romance: {
    label: 'Relação com você', icone: 'amuleto',
    fields: [
      {id:'afeto', label:'Afeto (-100 a 100)', type:'number', min:-100, max:100, semPadrao:true, hint:'0 se mal se conhecem'},
      {id:'confianca', label:'Confiança (-100 a 100)', type:'number', min:-100, max:100, semPadrao:true, hint:'0 se mal se conhecem'},
      {id:'estagio', label:'Estágio da Relação', type:'select', options:['Conhecidos','Amizade','Flerte','Namoro','Compromisso','Rompimento']},
    ],
  },
  fantasia: {
    label: 'Laço com o grupo', icone: 'passos',
    fields: [
      {id:'lealdade', label:'Lealdade (-100 a 100)', type:'number', min:-100, max:100, semPadrao:true, hint:'Fica quando custar caro?'},
      {id:'objetivo', label:'Objetivo', type:'text', hint:'O que quer da vida'},
      {id:'arco', label:'Arco Pessoal', type:'text', hint:'Ex: Redimir a ordem que traiu'},
    ],
  },
};
MECANICAS_DO_PERSONAGEM.dark_fantasy = MECANICAS_DO_PERSONAGEM.fantasia;

// Quem tem as mecânicas: no romance, quem não é você; na fantasia, os
// companheiros (do grupo e não você). O gênero vale com ou sem D&D.
function wzMecanicasDoChar(char, genero) {
  const cfg = MECANICAS_DO_PERSONAGEM[genero];
  if (!cfg || char.protagonista) return null;
  if (genero !== 'romance' && !char.isParty) return null;
  return cfg;
}

// As mecânicas do cartão nos campos que o jogo lê (relacoes.py, lacos.py). O
// wizard e o editor usam a mesma: `antes` é o personagem já gravado (editor),
// de onde o arco guarda o estado e os passos — o cartão só edita o título.
// Campo vazio não vai: o servidor mantém o que estava gravado.
function wzMecanicasNoPersonagem(charObj, char, genero, antes = {}) {
  if (!wzMecanicasDoChar(char, genero)) return;
  const mec = char.mec || {};
  const numero = v => (v === undefined || v === '' || !Number.isFinite(Number(v)))
    ? undefined : Math.max(-100, Math.min(100, Math.round(Number(v))));
  if (genero === 'romance') {
    if (numero(mec.afeto) !== undefined)     charObj.atitude   = numero(mec.afeto);
    if (numero(mec.confianca) !== undefined) charObj.confianca = numero(mec.confianca);
    if (mec.estagio) charObj.estagio = mec.estagio.toLowerCase();
  } else {
    if (numero(mec.lealdade) !== undefined) charObj.lealdade = numero(mec.lealdade);
    if ((mec.objetivo || '').trim()) charObj.objetivo = mec.objetivo.trim();
    if ((mec.arco || '').trim()) {
      const arco = antes.arco && typeof antes.arco === 'object' ? antes.arco : {};
      charObj.arco = { estado: 'em curso', passos: [], ...arco, titulo: mec.arco.trim() };
    }
  }
}

// O que o gravado já tem de mecânica, no formato dos campos do cartão.
function wzMecanicasDoGravado(ch, genero) {
  const cfg = MECANICAS_DO_PERSONAGEM[genero];
  if (!cfg) return {};
  const arco = ch.arco && typeof ch.arco === 'object' ? ch.arco.titulo : ch.arco;
  return wzCamposDaIa({ afeto: ch.atitude, confianca: ch.confianca, estagio: ch.estagio,
                        lealdade: ch.lealdade, objetivo: ch.objetivo, arco }, cfg.fields);
}

// Frases do menu que mudam com o gênero. No romance não há "grupo" (as telas
// do jogo já falam assim: CAMPAIGN_CONFIGS["romance"]["frases"]).
const FRASES_DO_MENU = {
  romance: { sabe: 'O que você sabe', fica_no_local: 'fica com você no Local Atual' },
};
function fraseDoMenu(genero, chave, padrao) { return FRASES_DO_MENU[genero]?.[chave] || padrao; }

const THEME_PARTY_META = {
  fantasia: { member: 'Membro do Grupo',  badge: 'GRUPO',      role: 'Classe / Função',       hint: 'Ex: Guerreira, Mago, Ladino...' },
  dark_fantasy: { member: 'Membro da Companhia', badge: 'COMPANHIA', role: 'Ofício / Juramento', hint: 'Ex: Mercenária, Caçador de bruxas, Clérigo renegado...' },
  romance:  { member: 'Pessoa Próxima',   badge: 'PRÓXIMO',    role: 'Relacionamento',        hint: 'Ex: Interesse romântico, Melhor amigo, Rival...' },
  horror:   { member: 'Sobrevivente',     badge: 'GRUPO',      role: 'Papel no Grupo',        hint: 'Ex: Líder, Cético, Especialista...' },
  misterio: { member: 'Aliado',           badge: 'ALIADO',     role: 'Papel na Investigação', hint: 'Ex: Detetive, Informante, Testemunha...' },
  scifi:    { member: 'Tripulante',       badge: 'TRIPULAÇÃO', role: 'Especialização',        hint: 'Ex: Hacker, Piloto, Médico...' },
  faroeste: { member: 'Comparsa',         badge: 'COMPARSA',   role: 'Papel na Gangue',       hint: 'Ex: Pistoleiro, Xerife, Foragido...' },
  dnd:      { member: 'Membro do Grupo',  badge: 'GRUPO',      role: 'Função no Grupo',       hint: 'Ex: Líder, Tanque, Suporte...' },
};
function partyMeta(theme) { return THEME_PARTY_META[theme] || THEME_PARTY_META.fantasia; }



// Os campos de um grupo (os do gênero em "extras", as mecânicas em "mec"),
// com o valor de char[bolsa]. Lista sem valor mostra "—": antes mostrava a
// primeira opção, que não era gravada (o "Protagonista" aparecia em todo mundo).
// `lista` é o array global dos cartões: wzChars no wizard, edChars no editor.
function wzRenderCampos(i, cfg, valores, bolsa, lista = 'wzChars') {
  if (!cfg) return '';
  const extras = valores || {};
  const campos = cfg.fields.map(f => {
    const val = extras[f.id];
    const onChange = `${lista}[${i}].${bolsa}=${lista}[${i}].${bolsa}||{};${lista}[${i}].${bolsa}['${f.id}']=this.${f.type === 'number' ? 'valueAsNumber||0' : 'value'}`;
    const dica = escHtml(f.hint || '');
    let campo;
    if (f.type === 'select') {
      campo = `<select onchange="${onChange}"><option value=""${val ? '' : ' selected'}>—</option>${
        f.options.map(opt => `<option${val === opt ? ' selected' : ''}>${escHtml(opt)}</option>`).join('')}</select>`;
    } else if (f.type === 'textarea') {
      campo = `<textarea rows="2" placeholder="${dica}" onchange="${onChange}">${escHtml(val || '')}</textarea>`;
    } else if (f.type === 'number') {
      campo = `<input type="number" min="${f.min || 0}"${f.max !== undefined ? ` max="${f.max}"` : ''}
        value="${val !== undefined ? val : (f.semPadrao ? '' : (f.min || 0))}" placeholder="${dica}" onchange="${onChange}">`;
    } else {
      campo = `<input type="text" value="${escHtml(val || '')}" placeholder="${dica}" onchange="${onChange}">`;
    }
    return `<label class="of-campo${['textarea', 'text'].includes(f.type) ? ' inteiro' : ''}" data-campo="${f.id}"><span class="cwc-label">${f.label}</span>${campo}</label>`;
  }).join('');
  return Oficina.painel(cfg.icone, cfg.label, `<div class="of-campos">${campos}</div>`, { classe: `wz-campos-${bolsa}` });
}

function wzRenderChars() {
  if (!Regras.pronto()) {
    Regras.carregar().then(() => { if (Regras.pronto()) wzRenderChars(); });
  }
  fichasRender('wz');
}

function escHtml(s) {
  if (!s) return '';
  return String(s).replace(/&/g,'&amp;').replace(/</g,'&lt;').replace(/>/g,'&gt;').replace(/"/g,'&quot;').replace(/'/g,'&#39;');
}

// ── Tabelas de limites de magias D&D 5e ──────────────────────────────────────
// Limite de truques e magias conhecidas: o do motor (_limite_de_magias).
function getSpellLimit(classe, nivel) {
  return Regras.limiteDeMagias(classe, nivel);
}

// ── Montar payload e criar campanha ────────────────────────
async function createCampaignFromWizard() {
  if (!wzValidateStep1()) { document.getElementById('wz-err').textContent = 'Verifique o nome da campanha.'; return; }

  const name         = document.getElementById('wz-name').value.trim();
  const campaign_type = wzGenero();
  const isDnd        = wzIsDnd();

  // Monta characters dict e party array
  const characters = {};
  const party      = [];

  for (const char of wzChars) {
    if (!char.name.trim()) continue;
    const key = char.name.toLowerCase().trim().replace(/_/g, ' ');

    const charObj = {
      name:        char.name,
      description: char.description,
      traits:      char.traits,
      status:      char.status || 'vivo',
      notes:       char.notes,
      local:       (char.local || '').trim(),
      sheet:       null,
      inventario:  [],
      habilidades: [],
    };

    // Processa campos específicos do tema e mescla nos campos padrão
    const ext = char.extras || {};
    const theme = wzTema();
    if (theme !== 'dnd') {
      // role: usa o campo primário do tema (arquetipo, papel, especialidade, tipo)
      const THEME_PRIMARY = {fantasia:'arquetipo',dark_fantasy:'arquetipo',romance:'papel',horror:'tipo',misterio:'papel',scifi:'especialidade',faroeste:'arquetipo'};
      const primary = ext[THEME_PRIMARY[theme]];
      if (primary && !charObj.role) charObj.role = primary;

      // traits: prepende dados psicológicos/estado do tema
      const traitPrefixes = [];
      if (theme === 'horror' && ext.sanidade !== undefined) traitPrefixes.push(`Sanidade: ${ext.sanidade}/10.`);
      if (theme === 'horror' && ext.medo) traitPrefixes.push(`Maior medo: ${ext.medo}.`);
      if (theme === 'romance' && ext.estado_emocional) traitPrefixes.push(`Estado emocional: ${ext.estado_emocional}.`);
      if (theme === 'faroeste' && ext.lado_lei) traitPrefixes.push(`Lei: ${ext.lado_lei}.`);
      if (theme === 'faroeste' && ext.codigo) traitPrefixes.push(`Linha que não cruza: ${ext.codigo}.`);
      if (traitPrefixes.length) charObj.traits = traitPrefixes.join(' ') + (charObj.traits ? ' ' + charObj.traits : '');

      // notes: agrega segredos, motivações, informações ocultas
      const noteParts = [];
      if (ext.segredo) noteParts.push(`Segredo: ${ext.segredo}`);
      if (ext.desejo) noteParts.push(`Desejo não confessado: ${ext.desejo}`);
      if (ext.historico) noteParts.push(`Histórico afetivo: ${ext.historico}`);
      if (ext.trauma) noteParts.push(`Trauma: ${ext.trauma}`);
      if (ext.ancora) noteParts.push(`Âncora de sanidade: ${ext.ancora}`);
      if (ext.alibi) noteParts.push(`Álibi: ${ext.alibi}`);
      if (ext.motivo) noteParts.push(`Motivo oculto: ${ext.motivo}`);
      if (ext.sabe_mas_cala) noteParts.push(`Sabe mas cala: ${ext.sabe_mas_cala}`);
      if (ext.faccao) noteParts.push(`Facção: ${ext.faccao}`);
      if (ext.segredo_tecno) noteParts.push(`Segredo: ${ext.segredo_tecno}`);
      if (ext.reputacao) noteParts.push(`Reputação: ${ext.reputacao}`);
      if (ext.vinculo) noteParts.push(`Vínculo com o grupo: ${ext.vinculo}`);
      if (charObj.notes) noteParts.push(charObj.notes);
      charObj.notes = noteParts.join(' | ');

      // inventario: itens físicos específicos do tema
      if ((theme === 'fantasia' || theme === 'dark_fantasy') && ext.habilidade) {
        charObj.habilidades = [{nome: ext.habilidade, descricao: 'Habilidade especial do personagem.', custo_mana: 0, dado: ''}];
      }
      if (theme === 'scifi' && ext.implantes) {
        charObj.inventario.push({nome: ext.implantes, qtd: 1, descricao: 'Modificação cibernética ou implante neural.'});
      }
      if (theme === 'scifi' && ext.creditos && ext.creditos > 0) {
        charObj.inventario.push({nome: 'Créditos', qtd: ext.creditos, descricao: 'Moeda corrente do cenário.'});
      }
      if (theme === 'faroeste' && ext.recompensa && ext.recompensa > 0) {
        charObj.inventario.push({nome: 'Ficha de Procurado', qtd: 1, descricao: `Recompensa: $${ext.recompensa}. ${ext.lado_lei || ''}`});
      }
      if ((theme === 'fantasia' || theme === 'dark_fantasy') && ext.raca) {
        charObj.description = `[${ext.raca}] ` + (charObj.description || '');
      }
    }

    if (isDnd) {
      const hitDie  = Regras.dadoDeVida(char.classe) || Regras.dadoDeVida('guerreiro') || 8;
      const stats   = char.stats;
      const isNpc   = char.classe === 'npc';
      const nivel   = isNpc ? 1 : Math.max(1, parseInt(char.nivel) || 1);
      const conMod  = Math.floor((parseInt(stats.constituicao) - 10) / 2);
      const dexMod  = Math.floor((parseInt(stats.destreza) - 10) / 2);
      // HP: monstros usam o HP real do bloco; PCs usam fórmula por nível
      const avgDie  = Math.floor(hitDie / 2) + 1;
      const hp_max  = isNpc && char._monsterHp
        ? char._monsterHp
        : Math.max(nivel, (hitDie + conMod) + (nivel - 1) * Math.max(1, avgDie + conMod));
      const mana_max = isNpc ? 0 : wzMaxMana(char.classe, nivel);

      // Equipamentos: NPCs usam armas extraídas do bloco do monstro (Open5e)
      const startEquip  = isNpc
        ? { arm:'', esc:false, arma: char._monsterArma || '', arma_sec: char._monsterArmaSec || '', inv:[] }
        : wzGetResolvedEquip(char);
      const armorDexMod = Math.floor((parseInt(stats.destreza) - 10) / 2);
      // CA: monstros usam CA real do bloco; PCs calculam pela armadura
      const caFinal     = isNpc && char._monsterCa ? char._monsterCa : wzArmorCA(startEquip.arm, armorDexMod);

      charObj.sheet = {
        classe:      char.classe,
        raca:        char.raca,
        nivel,
        cr:          isNpc ? (char._cr ?? null) : null,
        xp:          0,
        xp_proximo:  edXpForNextLevel(nivel),
        forca:       parseInt(stats.forca)        || 10,
        destreza:    parseInt(stats.destreza)     || 10,
        constituicao:parseInt(stats.constituicao) || 10,
        inteligencia:parseInt(stats.inteligencia) || 10,
        sabedoria:   parseInt(stats.sabedoria)    || 10,
        carisma:     parseInt(stats.carisma)      || 10,
        vida_atual:  hp_max,
        vida_max:    hp_max,
        mana_atual:  mana_max,
        mana_max:    mana_max,
        ca:          caFinal,
        proficiencia: edProfForLevel(nivel),
        hit_die:     hitDie,
        ouro:        10, prata: 5, cobre: 0,
        equipamentos: equipamentosVazios({
          armadura:        startEquip.arm,
          escudo:          startEquip.esc,
          arma_principal:  startEquip.arma,
          arma_secundaria: startEquip.arma_sec || null,
        }),
        condicoes:   [],
        death_saves_sucessos: 0,
        death_saves_falhas:   0,
      };
      // Inventário montado a partir das escolhas + itens fixos
      charObj.inventario = startEquip.inv;

      // Habilidades: feats e magias vêm das seleções Open5e do wizard.
      const selFeats  = char._selectedFeats  || [];
      const selSpells = char._selectedSpells || [];

      // Magias aplicadas: o que o usuário escolheu; se nada foi escolhido,
      // a lista curada padrão da classe (kit inicial sensato).
      let spellList = selSpells;
      if (CASTER_CLASSES_WZ.has(char.classe) && spellList.length === 0) {
        spellList = INITIAL_SPELLS_WZ[char.classe] || [];
      }

      const hasSelections = !char.freeMode && (selFeats.length || selSpells.length);

      // Helper: converte magia para objeto de habilidade, preservando nivel_magia
      const spellToHab = s => ({
        nome:        s.nome,
        descricao:   s.descricao || '',
        custo_mana:  s.custo_mana  || 0,
        dado:        s.dado        || '',
        nivel_magia: s.nivel_magia ?? Regras.nivelPorCusto(s.custo_mana),
      });

      if (hasSelections) {
        charObj.habilidades = [
          ...selFeats.map(f => ({ nome: f.nome, descricao: f.descricao || '', custo_mana: 0, dado: '' })),
          ...spellList.map(spellToHab),
        ];
      } else {
        // Sem seleção manual: usa habilidades padrão da classe + magias curadas
        charObj.habilidades = (CLASS_ABILITIES_WZ[char.classe] || []).map(h => ({...h}));

        if (CASTER_CLASSES_WZ.has(char.classe)) {
          const existingNames = new Set(charObj.habilidades.map(h => h.nome.toLowerCase()));
          spellList.forEach(s => {
            const lc = s.nome.toLowerCase();
            if (!existingNames.has(lc)) {
              charObj.habilidades.push(spellToHab(s));
              existingNames.add(lc);
            }
          });
        }
      }

      // Aplica antecedente: proficiências como habilidades + itens no inventário
      if (char.background && BACKGROUND_LIST_WZ[char.background]) {
        const bg = BACKGROUND_LIST_WZ[char.background];
        // Adiciona proficiências de perícia como habilidades passivas
        (bg.skills || []).forEach(skill => {
          charObj.habilidades.push({
            nome:       `Proficiência: ${skill}`,
            descricao:  `Proficiência de perícia concedida pelo antecedente ${char.background}.`,
            custo_mana: 0,
            dado:       '',
          });
        });
        // Adiciona itens do antecedente ao inventário
        (bg.items || []).forEach(itemName => {
          charObj.inventario.push({ nome: itemName, qtd: 1, descricao: `(Antecedente: ${char.background})` });
        });
      }
    }

    wzMecanicasNoPersonagem(charObj, char, campaign_type);
    // O que você sabe da pessoa (aparece na ficha), um fato por linha.
    const conhecido = String(char.conhecido || '').split('\n').map(s => s.trim()).filter(Boolean);
    if (conhecido.length) charObj.conhecido = conhecido;

    characters[key] = charObj;

    if (char.isParty) {
      party.push({ name: char.name, role: char.role || '', notes: char.notes || '' });
    }
  }

  // Monta locations dict
  const locations = {};
  for (const loc of wzLocs) {
    if (!loc.name.trim()) continue;
    // Mesma chave que save_location usa (nome em minúsculas, com espaço).
    const key = loc.name.toLowerCase().trim();
    locations[key] = { name: loc.name.trim(), dentro_de: (loc.dentro_de || '').trim(),
                       description: loc.description, details: loc.details, notes: loc.notes };
  }

  // Monta events array
  const events = wzEvts.filter(e => e.summary.trim()).map((e, i) => ({
    index:                i + 1,
    summary:              e.summary,
    // Quem foi informado (pela IA ou à mão); vazio continua sendo o grupo.
    characters_involved:  (e.characters_involved || '').trim() || party.map(p => p.name).join(', '),
    location:             e.location,
    consequence:          e.consequence,
  }));

  // Quem é "você". Antes o wizard não gravava: a campanha nascia sem
  // protagonista, e ele aparecia nas próprias Relações e em "Com você".
  const protagonista = wzChars.find(c => c.protagonista && c.name.trim())
                    || wzChars.find(c => c.isParty && c.name.trim());

  // O mundo do gênero que a IA preparou; o de outro gênero (trocado depois de
  // gerar) fica de fora.
  const mundoDoGenero = Object.fromEntries((MUNDO_DO_GENERO[campaign_type] || [])
    .filter(k => wzMundo[k] !== undefined).map(k => [k, wzMundo[k]]));

  const campaignPayload = {
    campaign_type,
    dnd_mode:         isDnd,
    protagonist:      protagonista ? protagonista.name.trim() : '',
    ...mundoDoGenero,
    story_summary:    document.getElementById('wz-summary').value.trim(),
    current_scene:    document.getElementById('wz-scene').value.trim(),
    current_location: document.getElementById('wz-location').value.trim(),
    characters,
    party,
    locations,
    events,
    quest_flags:      {},
    diary:            [],
  };

  const btn = document.getElementById('wz-create-btn');
  btn.disabled = true;
  btn.textContent = 'Criando...';
  document.getElementById('wz-err').textContent = '';

  try {
    // Os nomes que o jogador trocou depois de a IA gerar o mundo. O servidor
    // usa isto para acertar os textos que já falavam dos nomes antigos
    // (resumo, cena, eventos, descrições) — ver rpg/renomear.py.
    const renomes = wzChars
      .filter(c => c._nomeDaIa && c.name.trim() && c._nomeDaIa !== c.name.trim())
      .map(c => [c._nomeDaIa, c.name.trim()]);

    // 1. Cria a campanha no banco
    const createRes = await authFetch(`${API}/api/campaigns`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ name, campaign: campaignPayload, renomes }),
    });
    const createData = await createRes.json();
    if (!createRes.ok) throw new Error(createData.error || 'Erro ao criar campanha');

    // 2. Fecha wizard e inicia sessão diretamente
    closeWizard();
    selectedCampaign = name;

    // Inicia sessão com o modelo selecionado
    const sessionPayload = {
      campaign:      name,
      model:         document.getElementById('model-select').value,
      campaign_type,
      is_new:        false,
      story_mode:    'existing',
      story_input:   '',
      genre:         '',
    };
    btn.textContent = 'Iniciando...';
    // A chave não viaja mais daqui: o servidor a lê da conta (rpg/chaves.py).

    const sesRes  = await authFetch(`${API}/api/session/start`, {
      method:  'POST',
      headers: { 'Content-Type': 'application/json' },
      body:    JSON.stringify(sessionPayload),
    });
    const sesData = await sesRes.json();
    if (!sesData.ok) throw new Error(sesData.error || 'Erro ao iniciar sessão');

    localStorage.setItem('rpg_session', JSON.stringify({
      campaign:        sesData.campaign,
      model:           sesData.model_label,
      campaign_type,
      has_history:     sesData.has_history,
      opening:         sesData.opening,
      campaign_config: sesData.campaign_config || null,
      model_limits:    sesData.model_limits,
      conversation_history: sesData.conversation_history || [],
    }));
    await irParaOJogo();

  } catch (e) {
    document.getElementById('wz-err').textContent = e.message;
    btn.disabled = false;
    btn.textContent = 'Criar e Iniciar';
  }
}

// ═══════════════════════════════════════════════════════════════════
//  EDITAR CAMPANHA
// ═══════════════════════════════════════════════════════════════════
let edStep = 1;
let edOriginalName = '';
let edChars = [];
let edLocs  = [];
let edLojasNomes = [];
let edEvts  = [];
let edFlags = [];
// O protagonista como estava gravado: vale se nenhum cartão tiver o nome (a
// campanha antiga podia ter um protagonista sem personagem).
let edProtagonistaGravado = '';

function edIsDnd()  { return generoTemRegras(edGenero()) && document.getElementById('ed-regras')?.value === 'dnd'; }
function edGenero() { return document.getElementById('ed-type')?.value || 'fantasia'; }
function edTema()   { return edIsDnd() ? 'dnd' : edGenero(); }

function edBlankSheet() {
  return {
    classe:'guerreiro', raca:'humano', background:'', nivel:1, xp:0, xp_proximo:300,
    forca:10, destreza:10, constituicao:10, inteligencia:10, sabedoria:10, carisma:10,
    vida_atual:10, vida_max:10, mana_atual:0, mana_max:0, ca:10, proficiencia:2, hit_die:8,
    ouro:0, prata:0, cobre:0,
    equipamentos: equipamentosVazios(),
    condicoes:[],
    death_saves_sucessos:0, death_saves_falhas:0,
  };
}

// ── D&D: Point Buy + ASI budget helpers ──────────────────────────────────────
const ED_PB_COST  = { 8:0, 9:1, 10:2, 11:3, 12:4, 13:5, 14:7, 15:9 };
const ED_PB_MAX   = 27;
const ED_STATS    = ['forca','destreza','constituicao','inteligencia','sabedoria','carisma'];
const ED_STAT_ABBR = { forca:'FOR', destreza:'DES', constituicao:'CON', inteligencia:'INT', sabedoria:'SAB', carisma:'CAR' };

// Incrementos de atributo até o nível — por CLASSE: o guerreiro também
// ganha no 6 e no 14, o ladino no 10. A tabela fixa 4/8/12/16/19 tirava
// esses pontos de quem era criado nesses níveis.
function edAsiCount(nivel, classe) {
  return Regras.incrementos(classe, nivel);
}

// Garante que ch._asiBonus existe com valores iniciais razoáveis
function edInitAsiBonus(ch) {
  if (ch._asiBonus) return;
  ch._asiBonus = {};
  for (const stat of ED_STATS) {
    // assume que qualquer valor acima de 15 veio de ASI
    const val = parseInt(ch.sheet?.[stat]) || 8;
    ch._asiBonus[stat] = Math.max(0, val - 15);
  }
}

function edStatBudget(i) {
  const ch       = edChars[i];
  const s        = ch?.sheet || {};
  const nivel    = parseInt(s.nivel) || 1;
  const asiTotal = edAsiCount(nivel, s.classe) * Regras.pontosPorIncremento();
  edInitAsiBonus(ch);
  const bonus = ch._asiBonus;

  // PB usa apenas o valor "base" (sem bônus de ASI), cap em 15
  let pbUsed = 0;
  for (const stat of ED_STATS) {
    const val  = parseInt(s[stat]) || 8;
    const base = Math.max(8, val - (bonus[stat] || 0));
    pbUsed += ED_PB_COST[Math.min(base, 15)] ?? 9;
  }
  // ASI usado = soma de todos os bônus (1 ponto ASI por +1, flat)
  const asiUsed = Object.values(bonus).reduce((a, b) => a + b, 0);

  return { pbBudget: ED_PB_MAX, pbUsed, asiTotal, asiUsed,
           pbRemain: ED_PB_MAX - pbUsed, asiRemain: asiTotal - asiUsed };
}

function edStatStep(i, stat, delta) {
  const ch = edChars[i];
  if (!ch?.sheet) return;
  edInitAsiBonus(ch);
  const cur   = parseInt(ch.sheet[stat]) || 8;
  const next  = cur + delta;
  if (next < 8 || next > 20) return;

  if (delta > 0) {
    const bud   = edStatBudget(i);
    const base  = Math.max(8, cur - (ch._asiBonus[stat] || 0));
    const pbDelta = (ED_PB_COST[Math.min(base + 1, 15)] ?? 9) - (ED_PB_COST[Math.min(base, 15)] ?? 9);
    const canUsePb = (ch._asiBonus[stat] || 0) === 0 && next <= 15 && bud.pbRemain >= pbDelta;

    if (canUsePb) {
      // aumenta via PB — nenhum bônus ASI alterado
    } else if (bud.asiRemain > 0) {
      // aumenta via ASI: sempre 1 ponto flat, independente do custo PB
      ch._asiBonus[stat] = (ch._asiBonus[stat] || 0) + 1;
    } else {
      return; // sem orçamento
    }
  } else {
    // ao diminuir: devolve ASI primeiro, depois PB
    if ((ch._asiBonus[stat] || 0) > 0) {
      ch._asiBonus[stat]--;
    }
    // se bonus === 0, a redução devolve PB automaticamente (base diminui)
  }

  ch.sheet[stat] = next;
  edRefreshDndSections(i);
}

// Círculo máximo de magia: por tipo de conjurador, como no motor. "Metade
// do nível" para toda classe dava 2º círculo a paladino de nível 3.
function edMaxSpellLevel(nivel, classe) {
  return Regras.circuloMaximo(classe, nivel);
}
function edXpForNextLevel(nivel) {
  return Regras.xpProximo(nivel);
}

// Bônus de proficiência padrão D&D 5e por nível
function edProfForLevel(nivel) {
  return Regras.proficiencia(nivel);
}

// ── D&D: spell / item search state (per-character) ───────────────────────────
const edSpellTimer = {};
const edItemTimer  = {};

function edTriggerSpellSearch(i) {
  clearTimeout(edSpellTimer[i]);
  edSpellTimer[i] = setTimeout(() => edDoSpellSearch(i), 420);
}
function edTriggerItemSearch(i) {
  clearTimeout(edItemTimer[i]);
  edItemTimer[i] = setTimeout(() => edDoItemSearch(i), 420);
}

async function edDoSpellSearch(i) {
  const ch       = edChars[i];
  if (!ch) return;
  const freeMode = ch.freeMode === true;
  const classe   = ch.sheet?.classe || 'mago';
  const nivel    = ch.sheet?.nivel  || 1;
  const maxLevel = freeMode ? 9 : edMaxSpellLevel(nivel, classe);
  const q        = (ch._spellQuery || '').trim();
  ch._spellLoading = true;
  edRefreshSpellPanel(i);
  try {
    const params = new URLSearchParams({ max_level: maxLevel });
    if (!freeMode) params.set('class', classe);
    if (q) params.set('q', q);
    // Filtro de nível exato
    const lvlF = ch._spellLevelFilter;
    if (lvlF !== null && lvlF !== undefined) params.set('spell_level', lvlF);
    const res  = await authFetch(`${API}/api/dnd/class-spells?${params}`);
    const data = await res.json();
    ch._spellResults  = data.spells || [];
    ch._spellLoading  = false;
  } catch(_) {
    ch._spellResults = [];
    ch._spellLoading = false;
  }
  edRefreshSpellPanel(i);
}

async function edDoItemSearch(i) {
  const ch = edChars[i];
  if (!ch) return;
  const q = (ch._itemQuery || '').trim();
  if (q.length < 2) { ch._itemResults = []; edRefreshItemPanel(i); return; }
  ch._itemLoading = true;
  edRefreshItemPanel(i);
  try {
    const res  = await authFetch(`${API}/api/dnd/items/search?q=${encodeURIComponent(q)}`);
    const data = await res.json();
    ch._itemResults = data.items || [];
    ch._itemLoading = false;
  } catch(_) {
    ch._itemResults = [];
    ch._itemLoading = false;
  }
  edRefreshItemPanel(i);
}

// ── Cache global de FEATURE_VARIANTS (1 fetch por sessão) ───────────────────
// O endpoint /api/dnd/feature_variants devolve o dict de features com
// subescolha (Estilo de Combate → Arquearia/Defesa/...). Cache aqui evita
// um round-trip por card de habilidade no render.
window._FEATURE_VARIANTS = window._FEATURE_VARIANTS || null;
async function loadFeatureVariants() {
  if (window._FEATURE_VARIANTS) return window._FEATURE_VARIANTS;
  try {
    const r = await authFetch(`${API}/api/dnd/feature_variants`);
    const data = await r.json();
    window._FEATURE_VARIANTS = data.variants || {};
    window._PERICIAS_DA_CLASSE = data.pericias_da_classe || {};
  } catch { window._FEATURE_VARIANTS = {}; }
  return window._FEATURE_VARIANTS;
}

// Renderiza o picker de variante para uma habilidade SE ela estiver na
// tabela FEATURE_VARIANTS. Retorna '' caso contrário (não polui cards).
function edRenderVariantPicker(i, j, ctxKey) {
  const variants = window._FEATURE_VARIANTS || {};
  // ctxKey = 'edChars' (editor) ou 'wzChars' (wizard) — para gerar callbacks
  // que referenciem a variável global certa via string no onchange.
  const list = (ctxKey === 'wzChars' ? wzChars : edChars);
  const ch = list[i];
  if (!ch || !ch.habilidades || !ch.habilidades[j]) return '';
  const h = ch.habilidades[j];
  const meta = variants[h.nome];
  const entries = Object.entries(meta?.options || {});
  if (!entries.length) return '';

  const sheet  = ch.sheet || (ch.sheet = {});
  const fc     = sheet.feature_choices || (sheet.feature_choices = {});
  // As Invocações crescem com o nível (2, e 3 no 5º… 8 no 18º).
  const nivelPick = parseInt(sheet.nivel, 10) || 1;
  const pick   = Math.max(parseInt(meta.pick, 10) || 1, ...Object.entries(meta.pick_at_level || {})
    .filter(([n]) => Number(n) <= nivelPick).map(([, q]) => Number(q)));
  const cur    = fc[h.nome];
  const label  = escHtml(meta.pick_label || 'opção');

  if (pick === 1) {
    const selected = (typeof cur === 'string') ? cur : '';
    const desc = selected && meta.options[selected] ? escHtml(meta.options[selected].descricao || '') : '';
    return `<div class="of-variante">${Oficina.campo(`Escolha: ${label}`, `<select onchange="onFeatureChoiceChange('${ctxKey}',${i},${j},this.value)">
      <option value="">Ainda sem escolha</option>${entries.map(([key]) => `<option value="${escHtml(key)}"${selected === key ? ' selected' : ''}>${escHtml(key)}</option>`).join('')}</select>`)}
      ${desc ? Oficina.nota(desc) : ''}</div>`;
  }

  // Especialização dobra o que ele já sabe: a perícia sem proficiência fica
  // travada (o motor também não a conta).
  const daClasse = (window._PERICIAS_DA_CLASSE || {})[String(sheet.classe || '').toLowerCase().trim()] || [];
  const sabe = key => daClasse.includes(key.toLowerCase())
    || Object.entries(fc).some(([f, v]) => !(variants[f] || {}).so_proficiente && [].concat(v || []).includes(key));

  // Várias escolhas (Metamagia, Invocações): caixas, até o limite.
  const curArr = Array.isArray(cur) ? cur.slice() : [];
  const cheio = curArr.length >= pick;
  return `<div class="of-variante"><span class="cwc-label">Escolha ${pick}: ${label} (${curArr.length}/${pick})</span>
    <div class="of-variante-opcoes">${entries.map(([key, val]) => {
      const marcada = curArr.includes(key);
      const semBase = !!meta.so_proficiente && !sabe(key);
      return `<label class="of-caixa"><input type="checkbox" ${marcada ? 'checked' : ''} ${!marcada && (cheio || semBase) ? 'disabled' : ''}
        onchange="onFeatureChoiceMultiToggle('${ctxKey}',${i},${j},'${key.replace(/'/g,"\\'")}',this.checked)">
        <span><b>${escHtml(key)}</b><small>${semBase ? 'sem proficiência nesta perícia: não há o que dobrar' : escHtml(val.descricao || '')}</small></span></label>`;
    }).join('')}</div></div>`;
}

function onFeatureChoiceChange(ctxKey, i, j, value) {
  const list = (ctxKey === 'wzChars' ? wzChars : edChars);
  const ch = list[i];
  if (!ch || !ch.habilidades || !ch.habilidades[j]) return;
  const h = ch.habilidades[j];
  const sheet = ch.sheet || (ch.sheet = {});
  const fc    = sheet.feature_choices || (sheet.feature_choices = {});
  if (value) fc[h.nome] = value;
  else delete fc[h.nome];
  // Re-renderiza só o card pra mostrar a descrição da nova escolha.
  if (ctxKey === 'wzChars') {
    if (typeof wzRefreshDndSection === 'function') wzRefreshDndSection(i);
  } else {
    if (typeof edRefreshDndSections === 'function') edRefreshDndSections(i);
  }
}

function onFeatureChoiceMultiToggle(ctxKey, i, j, optionName, checked) {
  const list = (ctxKey === 'wzChars' ? wzChars : edChars);
  const ch = list[i];
  if (!ch || !ch.habilidades || !ch.habilidades[j]) return;
  const h = ch.habilidades[j];
  const sheet = ch.sheet || (ch.sheet = {});
  const fc    = sheet.feature_choices || (sheet.feature_choices = {});
  const cur   = Array.isArray(fc[h.nome]) ? fc[h.nome].slice() : [];
  const idx   = cur.indexOf(optionName);
  if (checked && idx < 0) cur.push(optionName);
  else if (!checked && idx >= 0) cur.splice(idx, 1);
  fc[h.nome] = cur;
  if (ctxKey === 'wzChars') {
    if (typeof wzRefreshDndSection === 'function') wzRefreshDndSection(i);
  } else {
    if (typeof edRefreshDndSections === 'function') edRefreshDndSections(i);
  }
}


async function edLoadClassFeatures(i) {
  const ch = edChars[i];
  if (!ch) return;
  const classe = ch.sheet?.classe || 'guerreiro';
  const nivel  = ch.sheet?.nivel  || 1;
  try {
    const res  = await authFetch(`${API}/api/dnd/class-features?class=${encodeURIComponent(classe)}&level=${nivel}`);
    const data = await res.json();
    ch._classFeatures  = data.features || [];
    ch._featLoading    = false;
  } catch(_) {
    ch._classFeatures = [];
  }
  edRefreshHabilidadesPanel(i);
}

function edAddSpell(i, spell) {
  const ch = edChars[i];
  if (!ch) return;
  const alreadyHas = ch.habilidades.some(h => h.nome.toLowerCase() === spell.nome.toLowerCase());
  if (!alreadyHas) {
    ch.habilidades.push({
      nome:        spell.nome,
      descricao:   [
        spell.escola ? `[${spell.escola}${spell.ritual?' (ritual)':''}${spell.concentracao?' (conc.)':''}]` : '',
        spell.descricao || '',
      ].filter(Boolean).join(' '),
      custo_mana:  spell.custo_mana ?? 0,
      dado:        spell.dado || '',
      nivel_magia: spell.nivel_magia ?? 0,
      // Vem do Open5e ("Self", "Self (15-foot cone)", "60 feet"…). O engine
      // deriva target_mode a partir disso — sem listas hardcoded por nome.
      alcance:     spell.alcance || '',
    });
  }
  // Mantém a aba de magias aberta; re-renderiza seção (atualiza ✓ na lista + habilidades abaixo)
  edRefreshDndSections(i);
}

function edAddClassFeature(i, feat) {
  const ch = edChars[i];
  if (!ch) return;
  if (!ch.habilidades.some(h => h.nome.toLowerCase() === feat.nome.toLowerCase())) {
    ch.habilidades.push({ nome:feat.nome, descricao:feat.descricao, custo_mana:feat.custo_mana||0, dado:feat.dado||'' });
  }
  // Mantém a aba aberta; atualiza ✓ nos resultados + lista de habilidades abaixo
  edRefreshHabilidadesPanel(i);
  edRefreshDndSections(i);
}

function edAddItem(i, item) {
  const ch = edChars[i];
  if (!ch) return;
  ch.inventario.push({ nome:item.nome, qtd:item.qtd||1, descricao:item.descricao||'' });
  ch._showItemSearch = false;
  edRefreshDndSections(i);
}

function edRefreshSpellPanel(i) {
  const el = document.getElementById(`ed-spell-panel-${i}`);
  if (el) el.innerHTML = edBuildSpellPanel(i);
}
function edRefreshItemPanel(i) {
  const el = document.getElementById(`ed-item-panel-${i}`);
  if (el) el.innerHTML = edBuildItemPanel(i);
}
function edRefreshHabilidadesPanel(i) {
  const el = document.getElementById(`ed-feat-panel-${i}`);
  if (el) el.innerHTML = edBuildFeatPanel(i);
}

// ── Abrir overlay ──────────────────────────────────────────────────
async function openEditCampaign(e, name) {
  e.stopPropagation();
  edOriginalName = name;
  edStep = 1;

  const overlay = document.getElementById('edit-overlay');
  overlay.classList.remove('hidden');

  ['ed-name','ed-summary','ed-scene','ed-location','ed-relogio-dia','ed-relogio-hora'].forEach(id => {
    const el = document.getElementById(id);
    if (el) el.value = '';
  });
  document.getElementById('ed-err').textContent = '';
  edMundo = {};
  document.getElementById('ed-chars-list').innerHTML = Oficina.nota('Carregando...');
  document.getElementById('ed-elenco').innerHTML = '';
  document.getElementById('ed-chars-empty').classList.add('hidden');
  edMostrarRelogio();
  document.getElementById('ed-locs-list').innerHTML = '';
  document.getElementById('ed-evts-list').innerHTML = '';
  edFlags = [];
  edRenderFlags();
  edRenderStep();

  try {
    await Regras.carregar();
    const res  = await authFetch(`${API}/api/campaigns/${encodeURIComponent(name)}`);
    const data = await res.json();
    if (!res.ok || !data.ok) throw new Error(data.error || 'Erro ao carregar campanha');

    const c = data.campaign;
    document.getElementById('ed-name').value        = c.name             || name;
    // "dnd" era gênero em campanha antiga: vira fantasia com as regras.
    const antigaDnd = c.campaign_type === 'dnd';
    document.getElementById('ed-type').value        = antigaDnd ? 'fantasia' : (c.campaign_type || 'fantasia');
    document.getElementById('ed-regras').value      = (antigaDnd || c.dnd_mode) ? 'dnd' : 'livre';
    document.getElementById('ed-summary').value     = c.story_summary    || '';
    document.getElementById('ed-scene').value       = c.current_scene    || '';
    document.getElementById('ed-location').value    = c.current_location || '';
    // Relógio do mundo: vazio se nunca andou (a hora 0 é meia-noite, não vazio).
    const rel = c.relogio || {};
    document.getElementById('ed-relogio-dia').value  = rel.dia  ?? '';
    document.getElementById('ed-relogio-hora').value = rel.hora ?? '';
    edMostrarRelogio();
    // Quem é você: marcado no cartão (edChars[].protagonista), como no wizard.
    // Era um campo de texto livre, que aceitava um nome que não existe.
    edProtagonistaGravado = c.protagonist || '';

    // Personagens — carrega todos os campos incluindo ficha D&D
    const genero = document.getElementById('ed-type').value;
    const protagonista = (c.protagonist || '').toLowerCase().trim();
    edChars = Object.entries(c.characters || {}).map(([key, ch]) => ({
      key,
      name:        ch.name        || key,
      description: ch.description || '',
      traits:      ch.traits      || '',
      status:      ch.status      || 'vivo',
      notes:       ch.notes       || '',
      // No romance, o "Relacionamento" do cartão é o vínculo que as Relações
      // mostram (o mestre o grava em "vinculo"; "role" é o de antes).
      role:        (genero === 'romance' && ch.vinculo) || ch.role || '',
      local:       ch.local       || '',
      conhecido:   Array.isArray(ch.conhecido) ? ch.conhecido.join('\n') : '',
      protagonista: !!protagonista && (ch.name || key).toLowerCase().trim() === protagonista,
      // Do grupo: na lista party ou recrutado no jogo (party_member). Antes só
      // a lista contava, e quem foi recrutado aparecia fora do grupo.
      isParty:     (c.party||[]).some(p => p.name?.toLowerCase() === (ch.name||key).toLowerCase())
                   || !!ch.party_member
                   || (!!protagonista && (ch.name || key).toLowerCase().trim() === protagonista),
      mec:         wzMecanicasDoGravado(ch, genero),
      _gravado:    ch,
      sheet:       ch.sheet ? Object.assign(edBlankSheet(), ch.sheet) : edBlankSheet(),
      inventario:  Array.isArray(ch.inventario)  ? ch.inventario.map(it => ({...it}))  : [],
      habilidades: Array.isArray(ch.habilidades) ? ch.habilidades.map(h  => ({...h})) : [],
      // Já existe na campanha: o que as telas controlam fica só para leitura.
      _salvo:      true,
      _open:       false,
      _monsterQuery: '', _monsterResults: [], _monsterLoading: false,
    }));
    edRenderChars();

    // Locais
    edLocs = Object.entries(c.locations || {}).map(([key, loc]) => ({
      key,
      name:        loc.name        || key,
      dentro_de:   loc.dentro_de   || '',
      description: loc.description || '',
      details:     loc.details     || '',
      notes:       loc.notes       || '',
    }));
    // Lojas também são lugares: dá para pôr alguém "na Forja de Cliviate".
    edLojasNomes = Object.values(c.lojas || {}).map(l => l && l.nome).filter(Boolean);
    edRenderLocs();

    // Eventos. O capítulo não aparece no editor, mas vai e volta: sem ele o
    // salvar apagava o capítulo de cada evento, e o diário os jogava em
    // "Sem capítulo".
    edEvts = (c.events || []).map(ev => ({
      summary:             ev.summary             || '',
      characters_involved: ev.characters_involved || '',
      location:            ev.location            || '',
      consequence:         ev.consequence         || '',
      chapter:             ev.chapter,
    }));
    edRenderEvts();

    // Observações do mestre (quest_flags).
    edFlags = Object.entries(c.quest_flags || {}).map(([chave, valor]) => ({ chave, valor: String(valor ?? '') }));
    edRenderFlags();

    // O mundo do gênero (passo 4). Cópia: cada item guarda o que o editor
    // não mostra (histórico, capítulo) e volta inteiro ao salvar.
    edMundo = edMundoDaCampanha(c);
    edRenderStep();

  } catch (err) {
    await showAlert('Erro', err.message, 'danger');
    closeEditOverlay();
  }
}

// ── Fechar overlay ─────────────────────────────────────────────────
function closeEditOverlay() {
  document.getElementById('edit-overlay').classList.add('hidden');
}

// ── Navegação entre passos ─────────────────────────────────────────
function edPassoVirando(novo) {
  const antes = edStep;
  const aplicar = () => { edStep = novo; edRenderStep(); };
  if (novo === antes || !window.Anim) { aplicar(); return; }
  window.Anim.deslizar(document.getElementById('edit-scroll'), novo > antes ? 1 : -1, aplicar);
}

function editGoTo(step) {
  if (step > edStep && edStep === 1 && !edValidateStep1()) return;
  edPassoVirando(step);
}

// O passo 4 (o mundo do gênero) só existe no romance e na fantasia.
function edUltimoPasso() { return ED_MUNDO[edGenero()] ? 4 : 3; }

function editNext() {
  if (edStep === 1 && !edValidateStep1()) return;
  if (edStep < edUltimoPasso()) edPassoVirando(edStep + 1);
}

function editBack() {
  if (edStep > 1) edPassoVirando(edStep - 1);
}

function edRenderStep() {
  const ultimo = edUltimoPasso();
  // Trocar para um gênero sem o passo 4 estando nele volta ao 3.
  if (edStep > ultimo) edStep = ultimo;
  const mundo = ED_MUNDO[edGenero()];
  document.getElementById('ed-dot-4')?.classList.toggle('hidden', !mundo);
  document.getElementById('ed-line-4')?.classList.toggle('hidden', !mundo);
  const nome = document.getElementById('ed-dot-4-nome');
  if (nome && mundo) nome.textContent = mundo.titulo;
  [1,2,3,4].forEach(n => document.getElementById(`ed-panel-${n}`)?.classList.toggle('hidden', edStep !== n));
  if (edStep === 4) edRenderMundo();
  document.getElementById('ed-back-btn').classList.toggle('hidden', edStep === 1);
  document.getElementById('ed-next-btn').classList.toggle('hidden', edStep === ultimo);
  document.getElementById('ed-save-btn').classList.toggle('hidden', edStep !== ultimo);
  document.getElementById('ed-err').textContent = '';
  document.getElementById('ed-sub').textContent = document.getElementById('ed-name').value.trim() || edOriginalName || '';
  passosRender('ed', [1, 2, 3, 4], edStep);
  document.getElementById('edit-scroll').scrollTop = 0;
}

function edValidateStep1() {
  const name = document.getElementById('ed-name').value.trim();
  if (!name) { document.getElementById('ed-err').textContent = 'Nome da campanha é obrigatório.'; return false; }
  return true;
}

// ── Personagens ────────────────────────────────────────────────────
function addEditChar() {
  const isDnd = edIsDnd();
  edChars.push({
    key:'', name:'', description:'', traits:'', status:'vivo',
    notes:'', role:'', isParty:true,
    // Numa campanha sem ninguém marcado, o primeiro personagem é você.
    protagonista: !edChars.some(c => c.protagonista) && !edProtagonistaGravado,
    mec: {},
    sheet: isDnd ? edBlankSheet() : null,
    inventario: [], habilidades: [],
    _open: true,
  });
  edRenderChars();
  fichaNovaChegou('ed');
}

function removeEditChar(i) { edChars.splice(i, 1); edRenderChars(); }

// Marca quem é você no cartão do editor (um só). Você é sempre do grupo.
function edMarcarProtagonista(i) {
  edChars.forEach((c, j) => { c.protagonista = j === i; });
  edChars[i].isParty = true;
  edRenderChars();
}


// ── D&D: atributos ─────────────────────────────────────────────────
function edSheetChange(i, field, value) {
  if (!edChars[i]) return;
  if (!edChars[i].sheet) edChars[i].sheet = edBlankSheet();
  const num = ['nivel','xp','xp_proximo','forca','destreza','constituicao','inteligencia','sabedoria','carisma',
                'vida_atual','vida_max','mana_atual','mana_max','ca','proficiencia','hit_die',
                'ouro','prata','cobre','death_saves_sucessos','death_saves_falhas'];
  edChars[i].sheet[field] = num.includes(field) ? (parseInt(value)||0) : value;
}

function edEquipChange(i, slot, value) {
  if (!edChars[i]?.sheet) return;
  if (!edChars[i].sheet.equipamentos) edChars[i].sheet.equipamentos = {};
  edChars[i].sheet.equipamentos[slot] = value;
}

// ── D&D: inventário ────────────────────────────────────────────────
function addEdItem(i) {
  edChars[i].inventario.push({ nome:'', qtd:1, descricao:'' });
  edRefreshDndSections(i);
}
function removeEdItem(i, j) {
  edChars[i].inventario.splice(j, 1);
  edRefreshDndSections(i);
}
function edItemChange(i, j, field, value) {
  if (!edChars[i]?.inventario[j]) return;
  edChars[i].inventario[j][field] = field === 'qtd' ? (parseInt(value)||1) : value;
}

// ── D&D: habilidades ───────────────────────────────────────────────
function addEdAbility(i) {
  edChars[i].habilidades.push({ nome:'', descricao:'', custo_mana:0, dado:'' });
  edRefreshDndSections(i);
}
function removeEdAbility(i, j) {
  edChars[i].habilidades.splice(j, 1);
  edRefreshDndSections(i);
}
function edAbilityChange(i, j, field, value) {
  if (!edChars[i]?.habilidades[j]) return;
  edChars[i].habilidades[j][field] = field === 'custo_mana' ? (parseInt(value)||0) : value;
}

// Atualiza só as seções D&D de um card sem re-renderizar tudo
function edRefreshDndSections(i) {
  const el = document.getElementById(`ed-dnd-sections-${i}`);
  if (el) el.innerHTML = edBuildDndSections(i);
}
// Troca de aba e auto-carrega conteúdo se necessário
function edSetHabTab(i, tab) {
  const ch = edChars[i];
  if (!ch) return;
  ch._habTab = tab;
  if (tab === 'feats' && !ch._classFeatures?.length && !ch._featLoading) {
    ch._featLoading = true;
    edLoadClassFeatures(i);
  }
  if (tab === 'spells' && !ch._spellResults?.length && !ch._spellLoading) {
    edDoSpellSearch(i);
  }
  edRefreshDndSections(i);
}

// ═══════════════════════════════════════════════════════════════════
//  Painéis de busca (spell / item / feat) — renderizados inline
// ═══════════════════════════════════════════════════════════════════
function edBuildSpellPanel(i) {
  const ch = edChars[i];
  if (!ch) return '';
  const livre  = ch.freeMode === true;
  const nv     = ch.sheet?.nivel || 1;
  const classe = ch.sheet?.classe || '';
  const maximo = livre ? 9 : edMaxSpellLevel(nv, classe);
  const nivel  = ch._spellLevelFilter ?? null;
  const limite = livre ? null : getSpellLimit(classe, nv);
  const conta  = (f) => ch.habilidades.filter(h => typeof h.nivel_magia === 'number' && f(h.nivel_magia)).length;
  const truques = conta(n => n === 0), magias = conta(n => n > 0);
  const linha = (sp) => {
    const ja = ch.habilidades.some(h => h.nome.toLowerCase() === sp.nome.toLowerCase());
    const noLimite = !ja && limite && (sp.nivel_magia === 0 ? truques >= limite.maxCantrips : magias >= limite.maxSpells);
    _habInfoRegistry.push(ja || noLimite ? null : () => { edAddSpell(i, sp); fecharHabInfo(); });
    return Oficina.linhaDeMagia(sp, { ja, limite: noLimite, ver: _habInfoRegistry.length - 1 });
  };
  return Oficina.buscaDeMagias({
    escopo: livre ? `Qualquer magia até o ${maximo}º círculo` : `Magias de ${escHtml(classe)} até o ${maximo}º círculo`,
    cota: Oficina.cota(limite, truques, magias),
    filtros: Oficina.filtrosDeCirculo(nivel, maximo, v => `edChars[${i}]._spellLevelFilter=${v};edChars[${i}]._spellResults=[];edDoSpellSearch(${i})`),
    id: `ed-spell-q-${i}`, consulta: ch._spellQuery, idLista: `ed-spell-results-${i}`,
    digitar: `edChars[${i}]._spellQuery=this.value;edTriggerSpellSearch(${i})`, buscar: `edDoSpellSearch(${i})`,
    lista: Oficina.listaDeMagias(ch._spellResults || [], linha,
      { carregando: ch._spellLoading, agrupar: !(ch._spellQuery || '').trim() && nivel === null }),
  });
}

function edBuildFeatPanel(i) {
  const ch = edChars[i];
  if (!ch) return '';
  if (ch._featLoading) return Oficina.nota('Carregando habilidades de classe...');
  const linha = (f) => {
    const ja = ch.habilidades.some(h => h.nome.toLowerCase() === f.nome.toLowerCase());
    _habInfoRegistry.push(ja ? null : () => { edAddClassFeature(i, f); fecharHabInfo(); });
    return Oficina.linhaDeHabilidade(f, { ja, ver: _habInfoRegistry.length - 1 });
  };
  const lista = ch._classFeatures || [], nv = ch.sheet?.nivel || 1, classe = escHtml(ch.sheet?.classe || 'esta classe');
  return `<p class="of-escopo">Habilidades de ${classe} até o nível ${nv}</p>
    <div class="ed-search-results-list">${lista.length ? lista.map(linha).join('')
      : Oficina.nota(`Nenhuma habilidade de classe encontrada para ${classe} no nível ${nv}.`)}</div>`;
}

function edBuildItemPanel(i) {
  const ch = edChars[i];
  if (!ch) return '';
  const achados = ch._itemResults || [];
  const lista = ch._itemLoading ? Oficina.nota('Procurando...')
    : achados.length ? achados.map(it => `
        <button type="button" class="ed-search-result of-achado" onclick="edAddItem(${i},${JSON.stringify(it).replace(/&/g,'&amp;').replace(/"/g,'&quot;')})">
          <span class="of-nivel">${Oficina.icone(Mesa.doItem(it.nome, it.tipo), 18)}</span><span class="of-achado-texto"><span class="of-achado-nome"><b>${escHtml(it.nome)}</b>${it.tipo ? Oficina.marca(escHtml(it.tipo)) : ''}</span>
          ${it.descricao ? `<small>${escHtml(it.descricao.slice(0, 160))}</small>` : ''}</span></button>`).join('')
    : Oficina.nota((ch._itemQuery || '').trim().length >= 2 ? 'Nenhum item encontrado.' : 'Digite pelo menos 2 letras, em inglês ou em português.');
  return `<div class="of-busca">
      <input type="search" id="ed-item-q-${i}" value="${escHtml(ch._itemQuery || '')}" placeholder="Buscar um item" aria-label="Buscar um item"
             oninput="edChars[${i}]._itemQuery=this.value;edTriggerItemSearch(${i})">
      ${Oficina.xis(`edChars[${i}]._showItemSearch=false;edRefreshDndSections(${i})`, 'Fechar a busca')}
    </div><div class="ed-search-results-list">${lista}</div>`;
}

// ── Gera HTML das seções D&D de um personagem ─────────────────────
// Ficha de personagem que já está em jogo, fora do Modo de correção: os campos
// que definem o personagem (nível, atributos, CA, equipamento, magias,
// escolhas de classe) ficam só para leitura. Na sessão quem os muda são as
// telas — de nível, Grimório, Mochila — pelas ferramentas do motor; um editor
// que os gravasse livremente contornaria todas elas. O servidor aplica a
// mesma regra ao salvar (normalize_edited_character).
function edTravado(ch) {
  return !!(ch && ch._salvo && !ch.freeMode && ch.sheet && ch.sheet.classe !== 'npc');
}

// Envolve um trecho num <fieldset disabled>: desabilita todos os campos e
// botões de dentro de uma vez, sem mexer em cada template.
function edTrava(ch, html) {
  return edTravado(ch) ? `<fieldset class="ed-trava" disabled>${html}</fieldset>` : html;
}

function edBuildDndSections(i) {
  const ch = edChars[i];
  if (!ch || !ch.sheet) return '';
  const campo    = Oficina.campo;
  const s        = ch.sheet;
  const eq       = s.equipamentos || {};
  const livre    = ch.freeMode === true;
  const travado  = edTravado(ch);
  const npc      = s.classe === 'npc';
  const nivel    = parseInt(s.nivel) || 1;
  const statMod  = v => { const m = Math.floor((parseInt(v)-10)/2); return (m>=0?'+':'')+m; };
  const numero   = (rotulo, id, padrao, min, max) => campo(rotulo,
    `<input type="number" min="${min}"${max ? ` max="${max}"` : ''} value="${s[id] ?? padrao}" onchange="edSheetChange(${i},'${id}',this.value)">`);

  // ─── O aviso e o Modo de correção ────────────────────────────────
  const topo = `<div class="of-correcao${ch._salvo && livre && !npc ? ' ligada' : ''}">
    <label class="of-caixa ed-correcao-toggle">
      <input type="checkbox" class="ed-correcao" ${livre ? 'checked' : ''} onchange="edChars[${i}].freeMode=this.checked;edRefreshDndSections(${i})">
      <span>Modo de correção (passa por cima das regras)</span>
    </label>
    ${travado ? `<p class="ed-aviso-regras">
      <b>Ficha em jogo.</b> Nível, atributos, CA, equipamento, magias e escolhas de
      classe mudam pelas telas da sessão: a de nível, o Grimório e a Mochila.
      Aqui ficam só para leitura; para corrigir um erro, ative o Modo de correção.
    </p>` : ''}
    ${ch._salvo && livre && !npc ? `<p class="ed-aviso-regras ed-aviso-correcao">
      <b>Modo de correção.</b> O que você mudar aqui é gravado como está, sem passar
      pelas regras. Vida e mana atuais continuam limitadas ao máximo, e a reserva
      de dados de vida ao nível.
    </p>` : ''}</div>`;

  // ─── Classe e origem ─────────────────────────────────────────────
  const aoTrocarClasse = `edSheetChange(${i},'classe',this.value);edChars[${i}]._classFeatures=[];edChars[${i}]._spellResults=[];edChars[${i}]._spellLevelFilter=null;edChars[${i}]._habTab=CASTER_CLASSES_WZ.has(this.value)?'spells':'feats';if(!edChars[${i}].freeMode){edChars[${i}]._featLoading=true;edLoadClassFeatures(${i});}edRefreshDndSections(${i});elencoRender('ed')`;
  const aoTrocarNivel = `const _nv=parseInt(this.value)||1;edChars[${i}].sheet.nivel=_nv;edChars[${i}].sheet.xp_proximo=edXpForNextLevel(_nv);edChars[${i}].sheet.proficiencia=edProfForLevel(_nv);edChars[${i}]._spellResults=[];edChars[${i}]._classFeatures=[];edRefreshDndSections(${i});elencoRender('ed')`;
  const classe = campo('Classe', `<select onchange="${aoTrocarClasse}">${opcoesDeClasse(s.classe)}</select>`);
  const origem = npc ? `
    ${classe}
    ${campo('Nível de desafio', `<input type="text" value="${escHtml((s.cr ?? '').toString())}" placeholder="1/4, 1/2, 1, 5..." onchange="edSheetChange(${i},'cr',this.value.trim()||null)">`)}
    <div class="of-campo inteiro"><span class="cwc-label">Criatura do bestiário${s.raca ? `: <b>${escHtml(maiuscula(s.raca))}</b>` : ''}</span>
      <input type="text" value="${escHtml(ch._monsterQuery || '')}" placeholder="Buscar (em inglês: goblin, zombie...)" aria-label="Buscar criatura"
             oninput="edSearchMonster(${i},this.value)">
      <div id="ed-monster-results-${i}" class="ed-search-results-list"></div></div>` : `
    ${classe}
    ${campo('Raça', `<select onchange="edSheetChange(${i},'raca',this.value)">${RACAS_DE_JOGADOR.map(r =>
      `<option value="${r}" ${s.raca === r ? 'selected' : ''}>${maiuscula(r)}</option>`).join('')}</select>`)}
    ${campo('Antecedente', `<select onchange="edSheetChange(${i},'background',this.value)">
      <option value="" ${!s.background ? 'selected' : ''}>Nenhum</option>${opcoesDeAntecedente(s.background)}</select>`)}
    ${campo('Nível', `<input type="number" min="1" max="20" value="${nivel}" onchange="${aoTrocarNivel}">`)}
    ${numero('Experiência', 'xp', 0, 0)}
    ${numero('Para o próximo nível', 'xp_proximo', 300, 0)}
    ${numero('Proficiência', 'proficiencia', edProfForLevel(nivel), 2, 6)}`;

  // ─── Atributos ───────────────────────────────────────────────────
  let atributos;
  if (travado || livre) {
    const incrementos = edAsiCount(nivel, s.classe);
    atributos = (travado ? `<p class="ed-aviso-inline">${incrementos
        ? `${incrementos} incremento${incrementos !== 1 ? 's' : ''} de atributo até o nível ${nivel}, escolhidos na tela de nível.`
        : `Nenhum incremento de atributo até o nível ${nivel}; quando vier, é escolhido na tela de nível.`}</p>` : '')
      + `<div class="stat-grid">${ED_STATS.map(stat => `
        <div class="stat-cell"><span class="stat-cell-name">${ED_STAT_ABBR[stat]}</span>
          ${travado ? `<span class="stat-val">${s[stat] || 10}</span>` : `<input type="number" min="1" max="30" value="${s[stat] || 10}" aria-label="${ED_STAT_ABBR[stat]}"
            oninput="const v=parseInt(this.value)||8;edChars[${i}].sheet['${stat}']=v;const m=Math.floor((v-10)/2);document.getElementById('ed-mod-${i}-${stat}').textContent=(m>=0?'+':'')+m"
            onchange="edSheetChange(${i},'${stat}',this.value)">`}
          <span class="stat-cell-mod" id="ed-mod-${i}-${stat}">${statMod(s[stat] || 10)}</span></div>`).join('')}</div>`;
  } else {
    // Pontos de compra (8 a 15) e incrementos (qualquer atributo, até 20)
    const bud = edStatBudget(i);
    atributos = `<div class="of-pontos"><span>${pontosGastos('Pontos de compra', bud.pbUsed, bud.pbBudget)}</span>
        <span>${pontosGastos('Incrementos', bud.asiUsed, bud.asiTotal)}</span></div>
      <div class="stat-grid" id="ed-stat-grid-${i}">${edRenderStatGridEdit(i)}</div>`;
  }

  // ─── Combate e recursos ──────────────────────────────────────────
  const combate = `<div class="of-campos tres">
      ${numero('Vida atual', 'vida_atual', 10, 0)}${numero('Mana atual', 'mana_atual', 0, 0)}
    </div>
    ${edTrava(ch, `<div class="of-campos tres">
      ${numero('Vida máxima', 'vida_max', 10, 1)}${numero('Mana máxima', 'mana_max', 0, 0)}${numero('CA (defesa)', 'ca', 10, 1)}
      ${numero('Dado de vida', 'hit_die', 8, 4, 12)}</div>`)}
    <div class="of-campos">${numero('Testes contra a morte: sucessos', 'death_saves_sucessos', 0, 0, 3)}${numero('Testes contra a morte: falhas', 'death_saves_falhas', 0, 0, 3)}</div>`;

  // ─── Riqueza e equipamento ───────────────────────────────────────
  const equipamento = `<div class="of-campos tres">${numero('Ouro', 'ouro', 0, 0)}${numero('Prata', 'prata', 0, 0)}${numero('Cobre', 'cobre', 0, 0)}</div>
    ${travado ? '<p class="ed-aviso-inline">Equipamento se veste e se tira na Mochila, durante a sessão.</p>' : ''}
    ${edTrava(ch, `<div class="of-campos ed-equip-slots">${SLOTS_DE_EQUIPAMENTO.map(e => campo(e.rotulo,
      `<input data-slot="${e.slot}" value="${escHtml(eq[e.slot] || '')}" onchange="edEquipChange(${i},'${e.slot}',this.value)" placeholder="${escHtml(e.exemplo)}">`)).join('')}</div>`)}`;

  // ─── Inventário ──────────────────────────────────────────────────
  const botoesInv = `<span class="of-acoes">${livre ? '' : `<button type="button" class="of-mais" onclick="edChars[${i}]._showItemSearch=!edChars[${i}]._showItemSearch;edRefreshDndSections(${i})">Buscar item</button>`}
    <button type="button" class="of-mais" onclick="addEdItem(${i})">+ Item</button></span>`;
  const inventario = `${!livre && ch._showItemSearch ? `<div id="ed-item-panel-${i}" class="of-gaveta">${edBuildItemPanel(i)}</div>` : ''}
    ${ch.inventario.length ? ch.inventario.map((it, j) => `
      <div class="of-linha-item"><span class="of-medalha">${Oficina.icone(Mesa.doItem(it.nome, it.tipo), 18)}</span>
        <input value="${escHtml(it.nome || '')}" onchange="edItemChange(${i},${j},'nome',this.value)" placeholder="Nome do item" aria-label="Nome do item">
        <input type="number" min="0" value="${it.qtd ?? 1}" onchange="edItemChange(${i},${j},'qtd',this.value)" aria-label="Quantidade" title="Quantidade">
        <input class="of-item-descricao" value="${escHtml(it.descricao || '')}" onchange="edItemChange(${i},${j},'descricao',this.value)" placeholder="Efeito ou detalhe" aria-label="Efeito ou detalhe">
        ${Oficina.xis(`removeEdItem(${i},${j})`, 'Tirar o item')}</div>`).join('') : Oficina.nota('A mochila está vazia.')}`;

  // ─── Habilidades e magias, em abas ───────────────────────────────
  const conjura   = CASTER_CLASSES_WZ.has(s.classe);
  const temFeats  = !livre, temMagias = livre || conjura;
  let aba = ch._habTab || (conjura ? 'spells' : 'feats');
  if (aba === 'feats'  && !temFeats)  aba = 'spells';
  if (aba === 'spells' && !temMagias) aba = 'feats';
  if (aba === 'feats' && !ch._classFeatures?.length && !ch._featLoading) {
    ch._featLoading = true;
    setTimeout(() => edLoadClassFeatures(i), 20);
  }
  if (aba === 'spells' && !ch._spellResults?.length && !ch._spellLoading) {
    ch._spellLoading = true;
    setTimeout(() => edDoSpellSearch(i), 20);
  }
  const busca = Oficina.abas([
      temFeats  && ['feats', 'Habilidades', `edSetHabTab(${i},'feats')`, `ed-hab-tab-feats-${i}`],
      temMagias && ['spells', 'Magias', `edSetHabTab(${i},'spells')`, `ed-hab-tab-spells-${i}`],
    ].filter(Boolean), aba)
    + (aba === 'feats' ? `<div id="ed-feat-panel-${i}">${edBuildFeatPanel(i)}</div>` : `<div id="ed-spell-panel-${i}">${edBuildSpellPanel(i)}</div>`);
  const naFicha = ch.habilidades.length ? ch.habilidades.map((h, j) => `
    <div class="of-habilidade">
      <div class="of-habilidade-topo">
        ${campo('Nome', `<input value="${escHtml(h.nome || '')}" onchange="edAbilityChange(${i},${j},'nome',this.value)" placeholder="Nome">`)}
        ${campo('Dado', `<input value="${escHtml(h.dado || '')}" onchange="edAbilityChange(${i},${j},'dado',this.value)" placeholder="1d6">`)}
        ${campo('Mana', `<input type="number" min="0" value="${h.custo_mana ?? 0}" onchange="edAbilityChange(${i},${j},'custo_mana',this.value)">`)}
        ${Oficina.xis(`removeEdAbility(${i},${j})`, 'Tirar a habilidade')}
      </div>
      ${edRenderVariantPicker(i, j, 'edChars')}
      ${campo('O que faz', `<textarea rows="2" onchange="edAbilityChange(${i},${j},'descricao',this.value)" placeholder="Efeito, alcance, duração...">${escHtml(h.descricao || '')}</textarea>`)}
    </div>`).join('') : Oficina.nota('Nenhuma habilidade na ficha.');
  const habilidades = `${travado
      ? '<p class="ed-aviso-inline">Magias se aprendem no Grimório; estilo, arquétipo e incremento, na tela de nível.</p>' : busca}
    ${edTrava(ch, `<h4 class="of-sub">Na ficha</h4>${naFicha}`)}`;

  // Ficha e atributos travam inteiros; combate, equipamento e habilidades
  // travam por dentro (vida e mana atuais, moedas e inventário seguem livres).
  return `${topo}<div class="of-col">
      ${edTrava(ch, Oficina.painel(npc ? 'pata' : 'escudo', npc ? 'A criatura' : 'Classe e origem', `<div class="of-campos">${origem}</div>`))}
      ${edTrava(ch, Oficina.painel('manobra', 'Atributos', atributos))}
      ${Oficina.painel('espada', 'Combate', combate)}
    </div><div class="of-col">
      ${Oficina.painel('joia', 'Riqueza e equipamento', equipamento)}
      ${Oficina.painel('mochila', 'Mochila', inventario, { extra: botoesInv })}
      ${Oficina.painel('varinha', 'Habilidades e magias', habilidades, travado ? {} : { extra: `<button type="button" class="of-mais" onclick="addEdAbility(${i})">+ Habilidade</button>` })}
    </div>`;
}

// ── Stat grid para modo estruturado do editor ──────────────────────
function edRenderStatGridEdit(i) {
  const ch  = edChars[i];
  const s   = ch?.sheet || {};
  const bud = edStatBudget(i);

  return ED_STATS.map(stat => {
    const val   = parseInt(s[stat]) || 8;
    const m     = Math.floor((val - 10) / 2);
    const mod   = (m >= 0 ? '+' : '') + m;
    const atMin    = val <= 8;
    const asiBonus = (ch._asiBonus?.[stat] || 0);
    const base     = Math.max(8, val - asiBonus);
    const pbDelta  = (ED_PB_COST[Math.min(base+1,15)]??9) - (ED_PB_COST[Math.min(base,15)]??9);
    const canUsePb = asiBonus === 0 && val < 15 && bud.pbRemain >= pbDelta;
    const canUp = val >= 20 ? false
                : canUsePb  ? true
                : /* usa ASI */ bud.asiRemain > 0;
    return `<div class="stat-cell">
      <span class="stat-cell-name">${ED_STAT_ABBR[stat]}</span>
      <div class="stat-stepper">
        <button class="stat-btn" onclick="edStatStep(${i},'${stat}',-1)" ${atMin?'disabled':''}>−</button>
        <span class="stat-val" id="ed-stat-${i}-${stat}">${val}</span>
        <button class="stat-btn" onclick="edStatStep(${i},'${stat}',+1)" ${canUp?'':'disabled'}>+</button>
      </div>
      <span class="stat-cell-mod" id="ed-mod-${i}-${stat}">${mod}</span>
    </div>`;
  }).join('');
}

// ── Renderiza lista de personagens ────────────────────────────────
function edRenderChars() {
  ajustarRegrasAoGenero('ed-type', 'ed-regras', 'ed-regras-dica');
  // Garante que o cache de FEATURE_VARIANTS esteja populado — disparo
  // assíncrono que re-renderiza ao chegar. Não bloqueia o render inicial.
  if (!window._FEATURE_VARIANTS) {
    loadFeatureVariants().then(() => edRenderChars());
  }
  fichasRender('ed');
}

// ── Locais ─────────────────────────────────────────────────────────
function addEditLoc() {
  edLocs.push({ key:'', name:'', dentro_de:'', description:'', details:'', notes:'' });
  edRenderLocs();
  cartaoNovoChegou('ed-locs-list');
}
function removeEditLoc(i) { edLocs.splice(i,1); edRenderLocs(); }

// Sugestões de lugar (datalist compartilhado): os locais do passo 3, com o
// nome como está digitado agora, e as lojas da campanha.
function edAtualizarLugares() {
  const dl = document.getElementById('ed-lugares');
  if (!dl) return;
  const nomes = [...edLocs.map(l => (l.name || '').trim()), ...edLojasNomes]
    .filter((n, i, todos) => n && todos.findIndex(o => o.toLowerCase() === n.toLowerCase()) === i);
  dl.innerHTML = nomes.map(n => `<option value="${escHtml(n)}"></option>`).join('');
}

function edRenderLocs() {
  edAtualizarLugares();
  lugaresRender('ed', edLocs, 'ed-locs-list');
}

// ── Eventos ────────────────────────────────────────────────────────
// ── Observações do mestre ──────────────────────────────────────────
function addEditFlag() {
  edFlags.push({ chave: '', valor: '' });
  edRenderFlags();
  const campos = document.querySelectorAll('#ed-flags-list .ed-flag-chave');
  if (campos.length) campos[campos.length - 1].focus();
}
function removeEditFlag(i) { edFlags.splice(i, 1); edRenderFlags(); }

function edRenderFlags() {
  const container = document.getElementById('ed-flags-list');
  if (!container) return;
  container.innerHTML = edFlags.length ? edFlags.map((f, i) => `
    <div class="ed-flag" data-indice="${i}">
      <input class="ed-flag-chave" value="${escHtml(f.chave)}" placeholder="nome (ex.: ponte_caiu)"
             aria-label="Nome da observação" onchange="edFlags[${i}].chave=this.value">
      <input class="ed-flag-valor" value="${escHtml(f.valor)}" placeholder="valor"
             aria-label="Valor da observação" onchange="edFlags[${i}].valor=this.value">
      ${Oficina.xis(`removeEditFlag(${i})`, 'Remover observação', 'ed-flag-remover')}
    </div>`).join('') : '<p class="of-nota ed-flags-vazio">Nenhuma observação.</p>';
}

function addEditEvt() {
  edEvts.push({ summary:'', characters_involved:'', location:'', consequence:'' });
  edRenderEvts();
  cartaoNovoChegou('ed-evts-list');
}
function removeEditEvt(i) { edEvts.splice(i,1); edRenderEvts(); }

function edRenderEvts() { eventosRender('ed', edEvts, 'ed-evts-list'); }

// ── O mundo do gênero (passo 4) ────────────────────────────────────
// O que é da campanha inteira, e não de um personagem: no romance, segredos,
// tensões entre os outros e encontros marcados; na fantasia e no dark
// fantasy, renome, facções, títulos, lendas e bestiário. Antes só o jogo
// (pelo mestre) mexia nisso. O servidor normaliza com as mesmas funções da
// importação (_mundo_editado).
const ED_MUNDO = {
  romance:  { titulo: 'Relações', colecoes: ['segredos', 'tensoes', 'encontros'] },
  fantasia: { titulo: 'Mundo',    colecoes: ['renome', 'faccoes', 'titulos', 'lendas', 'bestiario'] },
};
ED_MUNDO.dark_fantasy = ED_MUNDO.fantasia;

// Tipos de campo: text, textarea, number, select, check, pessoa (nome, com
// sugestões dos personagens), lugar, nomes (lista separada por vírgula),
// notas (uma por linha, bestiário) e fragmentos (uma por linha, "texto | fonte").
// `inteiro` ocupa a linha toda.
const ED_COLECOES = {
  segredos: {
    icone: 'livro', rotulo: 'Segredos', novo: '+ Segredo', nada: 'Nenhum segredo.',
    dica: 'Sem dono, o segredo é seu: você o esconde de alguém. Com dono, é de outra pessoa, e você só o conhece se souber como.',
    vazio: () => ({ titulo: '', descricao: '', dono: '', escondido_de: [], sabem: [], revelado: false, como: '' }),
    campos: [
      { id: 'titulo', label: 'O segredo', type: 'text', inteiro: true, hint: 'Ex: A bolsa em Lisboa' },
      { id: 'descricao', label: 'Descrição', type: 'textarea', inteiro: true },
      { id: 'dono', label: 'De quem é', type: 'pessoa', hint: 'vazio: é seu' },
      { id: 'sabem', label: 'Quem já sabe', type: 'nomes', hint: 'nomes separados por vírgula' },
      { id: 'escondido_de', label: 'Você esconde de (só nos seus)', type: 'nomes', hint: 'nomes separados por vírgula' },
      { id: 'como', label: 'Você sabe (só nos dos outros)', type: 'select',
        options: [['', 'Ainda não'], ['contou', 'Contaram a você'], ['descobriu', 'Você descobriu']] },
    ],
  },
  tensoes: {
    icone: 'raio', rotulo: 'Tensões entre os outros', novo: '+ Tensão', nada: 'Nenhuma tensão.',
    dica: 'Entre duas pessoas que não são você: ciúme, rivalidade, mágoa, desconfiança.',
    vazio: () => ({ a: '', b: '', tipo: 'ciume', intensidade: 30, percebida: true }),
    campos: [
      { id: 'a', label: 'Entre', type: 'pessoa' },
      { id: 'b', label: 'E', type: 'pessoa' },
      { id: 'tipo', label: 'Tipo', type: 'select',
        options: [['ciume', 'Ciúme'], ['rivalidade', 'Rivalidade'], ['magoa', 'Mágoa'], ['desconfianca', 'Desconfiança']] },
      { id: 'intensidade', label: 'Intensidade (0 a 100)', type: 'number', min: 0, max: 100 },
      { id: 'percebida', label: 'Você já percebeu', type: 'check' },
    ],
  },
  encontros: {
    icone: 'alfinete', rotulo: 'Encontros marcados', novo: '+ Encontro', nada: 'Nenhum encontro marcado.',
    dica: 'Dia e hora no relógio do mundo. A barra avisa quando está perto.',
    vazio: () => ({ com: '', o_que: '', dia: 1, hora: 20, onde: '', estado: 'marcado' }),
    campos: [
      { id: 'com', label: 'Com', type: 'pessoa' },
      { id: 'o_que', label: 'O quê', type: 'text', hint: 'Ex: jantar' },
      { id: 'dia', label: 'Dia', type: 'number', min: 1 },
      { id: 'hora', label: 'Hora (0 a 23)', type: 'number', min: 0, max: 23 },
      { id: 'onde', label: 'Onde', type: 'lugar' },
      { id: 'estado', label: 'Estado', type: 'select',
        options: [['marcado', 'Marcado'], ['aconteceu', 'Aconteceu'], ['faltou', 'Você faltou'], ['cancelado', 'Cancelado']] },
    ],
  },
  renome: {
    icone: 'joia', rotulo: 'Renome do grupo', unico: true,
    campos: [{ id: 'valor', label: '0 desconhecidos, 50 famosos no reino, 100 lendários',
               type: 'number', min: 0, max: 100 }],
  },
  faccoes: {
    icone: 'escudo', rotulo: 'Facções', novo: '+ Facção', nada: 'Nenhuma facção.',
    vazio: () => ({ nome: '', tipo: '', descricao: '', reputacao: 0, conhecida: true }),
    campos: [
      { id: 'nome', label: 'Nome', type: 'text', hint: 'Ex: Guarda de Cliviate' },
      { id: 'tipo', label: 'Tipo', type: 'text', hint: 'reino, guilda, ordem, culto...' },
      { id: 'descricao', label: 'Descrição', type: 'textarea', inteiro: true },
      { id: 'reputacao', label: 'Reputação do grupo (-100 a 100)', type: 'number', min: -100, max: 100 },
      { id: 'conhecida', label: 'O grupo sabe que ela existe', type: 'check' },
    ],
  },
  titulos: {
    icone: 'amuleto', rotulo: 'Títulos', novo: '+ Título', nada: 'Nenhum título.',
    vazio: () => ({ titulo: '', quem: '', motivo: '', efeito: '' }),
    campos: [
      { id: 'titulo', label: 'Título', type: 'text', hint: 'Ex: Matadores do Lobo Branco' },
      { id: 'quem', label: 'De quem', type: 'pessoa', hint: 'vazio: o grupo' },
      { id: 'motivo', label: 'Por quê', type: 'text' },
      { id: 'efeito', label: 'O que muda', type: 'text' },
    ],
  },
  lendas: {
    icone: 'rolo', rotulo: 'Lendas', novo: '+ Lenda', nada: 'Nenhuma lenda.',
    vazio: () => ({ titulo: '', tipo: 'lenda', verdade: '', fragmentos: [], conhecida: true, desfecho: '' }),
    campos: [
      { id: 'titulo', label: 'Lenda', type: 'text', hint: 'Ex: O Lobo Branco' },
      { id: 'tipo', label: 'Tipo', type: 'select',
        options: [['lenda', 'Lenda'], ['profecia', 'Profecia'], ['artefato perdido', 'Artefato perdido'], ['mistério', 'Mistério'], ['ruína', 'Ruína']] },
      { id: 'verdade', label: 'A verdade (só o mestre vê)', type: 'textarea', inteiro: true },
      { id: 'fragmentos', label: 'O que o grupo já ouviu (um por linha; a fonte depois de |)', type: 'fragmentos', inteiro: true,
        hint: 'Dizem que ele caça na lua nova | o ferreiro' },
      { id: 'desfecho', label: 'Desfecho (se a história já resolveu)', type: 'text', inteiro: true },
      { id: 'conhecida', label: 'O grupo já ouviu falar dela', type: 'check' },
    ],
  },
  bestiario: {
    icone: 'pata', rotulo: 'Bestiário', novo: '+ Criatura', nada: 'Nenhuma criatura.',
    vazio: () => ({ nome: '', tipo: '', descricao: '', fatos: [], fraquezas: [], encontros: 0, derrotadas: 0 }),
    campos: [
      { id: 'nome', label: 'Criatura', type: 'text' },
      { id: 'tipo', label: 'Tipo', type: 'text', hint: 'fera, morto-vivo, dragão...' },
      { id: 'descricao', label: 'Como ela é', type: 'textarea', inteiro: true },
      { id: 'fatos', label: 'O que o grupo sabe (um por linha)', type: 'notas', inteiro: true },
      { id: 'fraquezas', label: 'Fraquezas descobertas (uma por linha)', type: 'notas', inteiro: true },
      { id: 'encontros', label: 'Vezes encontrada', type: 'number', min: 0 },
      { id: 'derrotadas', label: 'Vezes derrotada', type: 'number', min: 0 },
    ],
  },
};

let edMundo = {};

// O passo do mundo existe no editor (passo 4) e no wizard (passo 3), com os
// mesmos campos: o contexto diz de onde vêm os dados e onde desenhar.
const MUNDO_CTX = {
  ed: { dados: () => edMundo, genero: () => edGenero(), caixa: 'ed-mundo', pessoas: 'ed-pessoas',
        nomes: () => edChars.map(c => c.name), lugares: () => edAtualizarLugares() },
  wz: { dados: () => wzMundo, genero: () => wzGenero(), caixa: 'wz-mundo', pessoas: 'wz-pessoas',
        nomes: () => wzChars.map(c => c.name), lugares: () => wzAtualizarLugares() },
};

function edMundoDaCampanha(c) {
  const copia = v => JSON.parse(JSON.stringify(v ?? null));
  const lista = v => Array.isArray(v) ? copia(v) : Object.values(copia(v) || {});
  const segredos = lista(c.segredos);
  // "Você sabe" é um campo só: revelado sem "como" é que contaram.
  segredos.forEach(s => { if (s.revelado && !s.como) s.como = 'contou'; if (!s.revelado) s.como = ''; });
  return {
    segredos, tensoes: lista(c.tensoes), encontros: lista(c.encontros),
    renome: typeof c.renome === 'number' ? { valor: c.renome } : { valor: 0, ...(copia(c.renome) || {}) },
    faccoes: lista(c.faccoes), titulos: lista(c.titulos), lendas: lista(c.lendas), bestiario: lista(c.bestiario),
  };
}

// O relógio só vai se tiver dia: vazio fica como estava (o jogo o põe em
// Dia 1, 8h na primeira vez que o tempo anda). Hora vazia é 8h.
function edRelogioParaSalvar() {
  const dia  = document.getElementById('ed-relogio-dia')?.value.trim() ?? '';
  const hora = document.getElementById('ed-relogio-hora')?.value.trim() ?? '';
  if (dia === '' || !Number.isFinite(Number(dia))) return {};
  const h = hora === '' || !Number.isFinite(Number(hora)) ? 8 : Math.round(Number(hora));
  return { relogio: { dia: Math.max(1, Math.round(Number(dia))), hora: Math.max(0, Math.min(23, h)) } };
}

function edMundoParaSalvar() {
  const cfg = ED_MUNDO[edGenero()];
  if (!cfg || !Object.keys(edMundo).length) return {};
  return Object.fromEntries(cfg.colecoes.map(k => [k, edMundo[k]]));
}

function edMundoValor(item, f) {
  const v = item[f.id];
  if (f.type === 'nomes') return (v || []).join(', ');
  if (f.type === 'notas') return (v || []).map(n => n.texto).join('\n');
  if (f.type === 'fragmentos') return (v || []).map(x => x.fonte ? `${x.texto} | ${x.fonte}` : x.texto).join('\n');
  return v ?? '';
}

function edMundoCampo(ctx, col, i, f, item) {
  const on = `mundoMudar('${ctx}', '${col}', ${i}, '${f.id}', this)`;
  const hint = escHtml(f.hint || '');
  const v = edMundoValor(item, f);
  let campo;
  if (f.type === 'check') {
    return `<label class="of-caixa ed-mundo-check${f.inteiro ? ' inteiro' : ''}" data-campo="${f.id}">
      <input type="checkbox" ${v ? 'checked' : ''} onchange="${on}"><span>${escHtml(f.label)}</span></label>`;
  } else if (f.type === 'select') {
    campo = `<select onchange="${on}">${f.options.map(([val, rot]) =>
      `<option value="${escHtml(val)}"${val === v ? ' selected' : ''}>${escHtml(rot)}</option>`).join('')}</select>`;
  } else if (['textarea', 'notas', 'fragmentos'].includes(f.type)) {
    campo = `<textarea rows="2" placeholder="${hint}" onchange="${on}">${escHtml(v)}</textarea>`;
  } else if (f.type === 'number') {
    campo = `<input type="number"${f.min !== undefined ? ` min="${f.min}"` : ''}${f.max !== undefined ? ` max="${f.max}"` : ''}
      value="${escHtml(v)}" placeholder="${hint}" onchange="${on}">`;
  } else {
    // As sugestões são as da tela aberta: o wizard usava as do editor, vazias.
    const lista = f.type === 'pessoa' ? ` list="${ctx}-pessoas"` : f.type === 'lugar' ? ` list="${ctx}-lugares"` : '';
    campo = `<input type="text"${lista} value="${escHtml(v)}" placeholder="${hint}" onchange="${on}">`;
  }
  return `<label class="of-campo${f.inteiro ? ' inteiro' : ''}" data-campo="${f.id}"><span class="cwc-label">${escHtml(f.label)}</span>${campo}</label>`;
}

function edRenderMundo() { mundoRender('ed'); }

function mundoRender(ctx) {
  const c = MUNDO_CTX[ctx];
  const dados = c.dados();
  const box = document.getElementById(c.caixa);
  const cfg = ED_MUNDO[c.genero()];
  if (!box) return;
  if (!cfg) { box.innerHTML = ''; return; }
  const dl = document.getElementById(c.pessoas);
  if (dl) dl.innerHTML = c.nomes().map(n => (n || '').trim()).filter(Boolean)
    .map(n => `<option value="${escHtml(n)}"></option>`).join('');
  c.lugares();
  box.innerHTML = cfg.colecoes.map(col => {
    const def = ED_COLECOES[col];
    const itens = dados[col] || [];
    const corpo = def.unico
      ? `<div class="ed-mundo-campos">${def.campos.map(f => edMundoCampo(ctx, col, -1, f, dados[col] || {})).join('')}</div>`
      : `${def.dica ? Oficina.nota(escHtml(def.dica)) : ''}${itens.length ? itens.map((item, i) => `
          <div class="ed-mundo-item">${Oficina.xis(`mundoRemover('${ctx}', '${col}', ${i})`)}
            <div class="ed-mundo-campos">${def.campos.map(f => edMundoCampo(ctx, col, i, f, item)).join('')}</div>
          </div>`).join('') : `<p class="of-nota ed-flags-vazio">${escHtml(def.nada)}</p>`}`;
    return Oficina.painel(def.icone, escHtml(def.rotulo), corpo, { classe: 'ed-mundo-colecao', dados: `data-colecao="${col}"`,
      extra: def.unico ? '' : `<button type="button" class="of-mais" onclick="mundoNovo('${ctx}', '${col}')">${def.novo}</button>` });
  }).join('');
}

function mundoNovo(ctx, col) {
  const dados = MUNDO_CTX[ctx].dados();
  dados[col] = dados[col] || [];
  dados[col].push(ED_COLECOES[col].vazio());
  mundoRender(ctx);
  const itens = document.querySelectorAll(`#${MUNDO_CTX[ctx].caixa} .ed-mundo-colecao[data-colecao="${col}"] .ed-mundo-item`);
  const novo = itens[itens.length - 1];
  window.Anim?.pecaNova(novo);
  novo?.querySelector('input, textarea')?.focus();
}

function mundoRemover(ctx, col, i) {
  MUNDO_CTX[ctx].dados()[col].splice(i, 1);
  mundoRender(ctx);
}

function mundoMudar(ctx, col, i, id, el) {
  const dados = MUNDO_CTX[ctx].dados();
  const f = ED_COLECOES[col].campos.find(c => c.id === id);
  const item = i < 0 ? (dados[col] = dados[col] || {}) : dados[col][i];
  const linhas = () => el.value.split('\n').map(s => s.trim()).filter(Boolean);
  let v;
  if (f.type === 'check') v = el.checked;
  else if (f.type === 'number') {
    // Vazio ou inválido não apaga: o servidor descartaria o encontro sem dia.
    if (el.value === '' || !Number.isFinite(Number(el.value))) { el.value = item[id] ?? ''; return; }
    v = Number(el.value);
    if (f.min !== undefined) v = Math.max(f.min, v);
    if (f.max !== undefined) v = Math.min(f.max, v);
    el.value = v;
  }
  else if (f.type === 'nomes') v = el.value.split(',').map(s => s.trim()).filter(Boolean);
  else if (f.type === 'notas') {
    const antes = item[id] || [];
    v = linhas().map(t => antes.find(n => n.texto === t) || { texto: t, cap: 1 });
  }
  else if (f.type === 'fragmentos') {
    const antes = item[id] || [];
    v = linhas().map(l => {
      const [t, ...resto] = l.split('|');
      const texto = t.trim(), fonte = resto.join('|').trim();
      return antes.find(x => x.texto === texto && (x.fonte || '') === fonte) || { texto, fonte, cap: 1 };
    }).filter(x => x.texto);
  }
  else v = el.value;
  item[id] = v;
  // "Você sabe" de um segredo dos outros é o revelado do jogo.
  if (col === 'segredos' && id === 'como') item.revelado = !!v;
}

// ── Salvar ─────────────────────────────────────────────────────────
async function saveEditedCampaign() {
  if (!edValidateStep1()) { edStep = 1; edRenderStep(); return; }

  const btn = document.getElementById('ed-save-btn');
  btn.disabled = true;
  btn.textContent = 'Salvando...';

  const newName = document.getElementById('ed-name').value.trim();
  const isDnd   = edIsDnd();
  const genero  = edGenero();

  // Reconstrói characters dict
  const characters = {};
  const party      = [];
  for (const ch of edChars) {
    if (!ch.name.trim()) continue;
    const key = ch.name.toLowerCase().trim().replace(/_/g, ' ');
    const charObj = {
      name:        ch.name,
      description: ch.description,
      traits:      ch.traits,
      status:      ch.status || 'vivo',
      notes:       ch.notes,
      role:        ch.role,
      // Vazio apaga o paradeiro; o servidor grava com o nome do lugar salvo.
      local:       (ch.local || '').trim(),
      conhecido:   String(ch.conhecido || '').split('\n').map(s => s.trim()).filter(Boolean),
      // Sem isto o servidor mantém nível, atributos, CA, equipamento e
      // magias como estavam (ver edTravado).
      correcao_manual: !!ch.freeMode,
    };
    // Ficha, mochila e habilidades só vão com as regras, que é quando o
    // editor as mostra. Sem as regras iam vazias e apagavam o que havia: os
    // créditos e implantes do sci-fi, a habilidade especial da fantasia, o
    // que o mestre deu no jogo. Sem a chave, o servidor mantém o gravado.
    if (isDnd) {
      charObj.sheet       = ch.sheet || null;
      charObj.inventario  = ch.inventario || [];
      charObj.habilidades = ch.habilidades || [];
    }
    // No romance o "Relacionamento" é o vínculo das Relações.
    if (genero === 'romance' && (ch._gravado?.vinculo || '') !== '') charObj.vinculo = ch.role;
    wzMecanicasNoPersonagem(charObj, ch, genero, ch._gravado || {});
    characters[key] = charObj;
    if (ch.isParty) party.push({ name: ch.name, role: ch.role||'', notes: ch.notes||'' });
  }

  // Reconstrói locations dict
  const locations = {};
  for (const loc of edLocs) {
    if (!loc.name.trim()) continue;
    // Mesma chave que save_location usa (nome em minúsculas, com espaço). Com
    // sublinhado, o mestre depois criava o mesmo lugar de novo ao lado.
    const key = loc.name.toLowerCase().trim();
    locations[key] = { name:loc.name.trim(), dentro_de:(loc.dentro_de || '').trim(),
                       description:loc.description, details:loc.details, notes:loc.notes };
  }

  // Eventos com índice
  const events = edEvts
    .filter(ev => ev.summary.trim())
    .map((ev, idx) => ({
      index:               idx,
      summary:             ev.summary,
      characters_involved: ev.characters_involved,
      location:            ev.location,
      consequence:         ev.consequence,
      ...(ev.chapter !== undefined && ev.chapter !== null ? { chapter: ev.chapter } : {}),
    }));

  // Observações: chave sem espaço nas pontas; linha sem nome é descartada.
  const quest_flags = {};
  for (const f of edFlags) {
    const chave = (f.chave || '').trim();
    if (chave) quest_flags[chave] = (f.valor || '').trim();
  }

  const payload = {
    campaign: {
      name:             newName,
      campaign_type:    edGenero(),
      dnd_mode:         isDnd,
      story_summary:    document.getElementById('ed-summary').value,
      current_scene:    document.getElementById('ed-scene').value,
      current_location: document.getElementById('ed-location').value,
      // O marcado no cartão; sem ninguém marcado, o que estava gravado.
      protagonist:      (edChars.find(c => c.protagonista && c.name.trim())?.name.trim()) || edProtagonistaGravado,
      // Só as coleções do gênero de agora; as de outro ficam como estavam.
      ...edMundoParaSalvar(),
      ...edRelogioParaSalvar(),
      characters,
      locations,
      events,
      party,
      quest_flags,
    }
  };

  try {
    const res  = await authFetch(`${API}/api/campaigns/${encodeURIComponent(edOriginalName)}`, {
      method:  'PUT',
      headers: { 'Content-Type': 'application/json' },
      body:    JSON.stringify(payload),
    });
    const data = await res.json();
    if (!res.ok || !data.ok) throw new Error(data.error || 'Erro ao salvar campanha');

    closeEditOverlay();
    await loadCampaigns();
    if (selectedCampaign === edOriginalName && data.name !== edOriginalName) {
      selectedCampaign = data.name;
    }
    // O servidor diz o que manteve como estava gravado: um cliente antigo em
    // cache ainda poderia mandar esses campos, e o jogador precisa saber.
    const mantidos = Object.entries(data.mantidos || {});
    const nota = mantidos.length
      ? `<br><br>Mantido como estava (use o Modo de correção para mudar): `
        + mantidos.map(([nome, campos]) => `<b>${escHtml(nome)}</b>: ${campos.map(escHtml).join(', ')}`).join('; ')
      : '';
    await showAlert('Campanha atualizada', `"${escHtml(data.name)}" foi salva com sucesso.${nota}`, 'success');
  } catch (err) {
    document.getElementById('ed-err').textContent = err.message;
  } finally {
    btn.disabled = false;
    btn.textContent = 'Salvar Alterações';
  }
}
