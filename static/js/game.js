// ═══════════════════════════════════════
//  game.js  —  usado em game.html
// ═══════════════════════════════════════
let waiting = false;
let maxRPD = parseInt(localStorage.getItem('rpg_max_rpd') || '500');

// Reseta contadores se o dia mudou (meia-noite no timezone do usuário)
(function resetQuotaIfNewDay() {
  const today = new Date().toLocaleDateString('sv'); // "YYYY-MM-DD" sem depender de locale
  const stored = localStorage.getItem('rpg_quota_date');
  if (stored !== today) {
    localStorage.setItem('rpg_quota_date', today);
    localStorage.setItem('rpg_daily_reqs', '0');
    localStorage.setItem('rpg_total_tokens', '0');
  }
})();

let sessionRequests = parseInt(localStorage.getItem('rpg_daily_reqs') || '0');
let sessionTokens = parseInt(localStorage.getItem('rpg_total_tokens') || '0');

// ── D&D: ferramentas que envolvem dados — tratadas de forma especial ──
const DICE_TOOL_NAMES = new Set([
  'roll_dice', 'attack_roll', 'make_skill_check', 'use_ability',
  'roll_death_save', 'grant_xp', 'short_rest', 'long_rest',
  'modify_hp', 'modify_mana',
]);

const STATE_TOOLS = new Set([
  'modify_hp', 'modify_mana', 'attack_roll', 'use_ability',
  'next_turn', 'roll_initiative', 'end_combat',
  'apply_condition', 'remove_condition', 'short_rest', 'long_rest',
  'roll_death_save', 'equip_item', 'unequip_item', 'set_stat',
  'modify_currency', 'grant_xp',
  // Faltavam: mudam turno/HP/status mas não atualizavam a barra/sidebar
  'execute_npc_turn', 'responder_reacao', 'spawn_monster', 'recruit_character',
  'resolve_saving_throw',
  // offer_rest abre a tela de descanso; use_hit_die mexe na vida e na reserva.
  'offer_rest', 'use_hit_die',
  // learn_spell muda as vagas do grimório e a lista de habilidades.
  'learn_spell',
  // Mochila: o que entra, sai ou é conferido aparece com ela aberta.
  'add_item', 'remove_item', 'identify_item', 'buy_item', 'sell_item',
  'attune_item', 'end_attunement', 'use_magic_item', 'give_item',
  // Fechamento do turno: a relação mudou, e a ficha aberta tem de mostrar.
  'relacao',
]);

function _condInfo(cd) {
  if (typeof cd === 'object' && cd !== null) return { nome: cd.nome || '?', dur: cd.duracao };
  return { nome: String(cd), dur: undefined };
}

let _pendingDiceTools = [];
let _diceTrayOpen = false;

document.addEventListener('DOMContentLoaded', async () => {
  if (!requireAuth()) return;

  const raw = localStorage.getItem('rpg_session');
  if (!raw) { window.location.href = '/menu.html'; return; }

  let session;
  try { session = JSON.parse(raw); } catch (_) { window.location.href = '/menu.html'; return; }

  // Recarregou a página no meio da história: a abertura já foi, e mandá-la de
  // novo fazia o Mestre começar outra vez. Quem sabe onde a partida está é o
  // servidor; se ele não a tem mais (reiniciou), ela é aberta de novo.
  let emTurno = false;
  if (session.recem_aberta) {
    localStorage.setItem('rpg_session', JSON.stringify({ ...session, recem_aberta: false }));
  } else {
    ({ session, emTurno } = await retomarSessao(session));
  }

  // Uso do modelo, modo de combate, Menu principal e Sair moram na
  // engrenagem agora (barra.js). A seção precisa existir antes de preencher.
  if (window.Barra) window.Barra.montarConfiguracoes();
  document.getElementById('sb-campaign').textContent = session.campaign || '—';
  const modeloEl = document.getElementById('sb-model');
  if (modeloEl) modeloEl.textContent = session.model || '—';
  document.getElementById('mobile-title').textContent = session.campaign || '—';

  if (session.campaign_config) applyCampaignConfig(session.campaign_config);

  if (session.model_limits) {
    maxRPD = session.model_limits.rpd;
    localStorage.setItem('rpg_max_rpd', maxRPD);
  }
  updateQuotaUI();

  if (session.has_history && session.conversation_history?.length) {
    renderHistory(session.conversation_history);
    appendSystem('<p>Sessão retomada — a recordar os eventos anteriores...</p>');
  } else {
    appendSystem('<p>Nova sessão iniciada.</p>');
  }
  // O que ficou atrás da janela de 200 mensagens.
  _histComecaEm = session.historico_comeca_em || 0;
  _histCampanha = session.campaign || '';
  atualizarBarraDeHistorico();

  document.getElementById('sidebar-overlay').addEventListener('click', () => toggleSidebar(true));
  document.getElementById('edit-overlay').addEventListener('click', function (e) { if (e.target === this && this.classList.contains('of-pequena')) closeEditModal(); });
  document.addEventListener('click', e => {
    if (!e.target.closest('#cmd-menu') && !e.target.closest('#chat-input')) closeCmdMenu();
  });

  refreshMemory();
  enviarNoPrimeiroToque();
  focarNoCampo();

  if (emTurno) await esperarOMestre(session);
  else if (session.opening) await sendToAgent(session.opening, false);
  else marcarUltimaFala(session.conversation_history);
});

// Onde a partida está agora, para quem recarregou: { session, emTurno }.
async function retomarSessao(session) {
  try {
    const atual = await perguntarDaSessao(session.campaign);
    if (!atual.aberta) {
      const nova = await abrirSessao(session.campaign, session.model_id || session.model);
      session = JSON.parse(localStorage.getItem('rpg_session'));
      localStorage.setItem('rpg_session', JSON.stringify({ ...session, recem_aberta: false }));
      return { session: { ...session, opening: nova.opening }, emTurno: false };
    }
    const historia = atual.conversation_history || [];
    return {
      session: {
        ...session, has_history: historia.length > 0, conversation_history: historia,
        historico_comeca_em: atual.historico_comeca_em || 0,
        // A abertura que falhou (o limite do modelo, a rede) ainda está por ir.
        opening: atual.abriu || atual.em_turno ? '' : session.opening,
      },
      emTurno: atual.em_turno,
    };
  } catch (_) {
    // Sem resposta, não se arrisca outra abertura: a conversa guardada fica na
    // tela, e a próxima mensagem diz o que houve.
    return { session: { ...session, opening: '' }, emTurno: false };
  }
}

async function perguntarDaSessao(campanha) {
  const r = await authFetch(`${API}/api/session/atual?campanha=${encodeURIComponent(campanha || '')}`);
  if (!r.ok) throw new Error('sem resposta');
  return r.json();
}

// O Mestre estava respondendo quando a página recarregou. O turno segue no
// servidor; aqui se espera por ele e se põe a resposta na conversa.
async function esperarOMestre(session) {
  waiting = true;
  setInputDisabled(true);
  const espera = appendTyping();
  let atual = null, falhas = 0;
  while (falhas < 5) {
    await new Promise(r => setTimeout(r, 2000));
    try { atual = await perguntarDaSessao(session.campaign); falhas = 0; } catch (_) { falhas++; continue; }
    if (!atual.aberta || !atual.em_turno) break;
  }
  removeTyping(espera);
  waiting = false;
  setInputDisabled(false);
  if (!atual || falhas) { appendSystem('<p>Erro de conexão: recarregue a página para ver a resposta do Mestre.</p>'); return; }
  if (!atual.aberta) { window.location.reload(); return; }
  const antes = (session.conversation_history || []).length;
  if ((atual.conversation_history || []).length !== antes) {
    document.querySelectorAll('#chat-history > .msg-row').forEach(l => l.remove());
    renderHistory(atual.conversation_history);
  }
  await refreshMemory();
  marcarUltimaFala(atual.conversation_history);
}

function marcarUltimaFala(historia) {
  if (historia?.length && historia[historia.length - 1].role === 'assistant') window.Reescrever?.marcar();
}

function showLoadingScreen(message) {
  const overlay = document.createElement('div');
  overlay.id = 'loading-overlay';
  overlay.style.cssText = `
    position: fixed; inset: 0; background: rgba(26, 26, 26, 0.9); z-index: 99999;
    display: flex; flex-direction: column; align-items: center; justify-content: center;
    backdrop-filter: blur(4px); color: var(--ink-user); font-family: var(--fonte-titulo); font-size: 20px;
  `;
  overlay.innerHTML = `<div>${message}</div>`;
  document.body.appendChild(overlay);
}

// ═══════════════════════════════════════
//  Autocomplete de comandos /
// ═══════════════════════════════════════
// A lista dos comandos mora em comandos.js (a mesma que executa e que monta
// a /ajuda). Aqui só o menu: depois do comando, ele sugere os nomes.
let _cmdIdx = -1, _menuOpen = false;

function openCmdMenu(filter = '') {
  const matches = window.Comandos ? window.Comandos.sugestoes(filter || '/') : [];
  if (!matches.length) { closeCmdMenu(); return; }

  const menu = document.getElementById('cmd-menu');
  const items = document.getElementById('cmd-menu-items');
  const titulo = menu.querySelector('.cmd-menu-title');
  if (titulo) titulo.textContent = matches[0].valor.includes(' ') ? 'Sugestões:' : 'Comandos disponíveis:';
  items.innerHTML = matches.map((c, i) => `
    <div class="cmd-item" data-i="${i}" onclick="selectCmd(${i})" onmouseenter="hlCmd(${i})">
      <span class="cmd-item-name">${escapeHtml(c.rotulo)}</span>
      ${c.arg ? `<span class="cmd-item-arg">${escapeHtml(c.arg)}</span>` : ''}
      ${c.desc ? `<span class="cmd-item-desc">${escapeHtml(c.desc)}</span>` : ''}
    </div>
  `).join('');
  menu.classList.remove('hidden'); menu.style.display = 'block';
  _menuOpen = true; _cmdIdx = -1; menu._matches = matches;
}

function closeCmdMenu() {
  const m = document.getElementById('cmd-menu');
  if (m) { m.style.display = 'none'; } _menuOpen = false; _cmdIdx = -1;
}

function hlCmd(i) {
  _cmdIdx = i;
  document.querySelectorAll('.cmd-item').forEach((el, j) => el.classList.toggle('active', j === i));
}

function selectCmd(i) {
  const matches = document.getElementById('cmd-menu')._matches || [];
  if (i < 0 || i >= matches.length) return;
  const c = matches[i], input = document.getElementById('chat-input');
  if (c.completo) { input.value = c.valor; closeCmdMenu(); sendMessage(); return; }
  // Comando com argumento: fica no campo e o menu passa a sugerir os nomes.
  input.value = c.valor + ' ';
  input.focus(); autoResize(input);
  openCmdMenu(input.value);
}

function onInputChange(el) {
  autoResize(el);
  if (el.value.startsWith('/')) { window.Sugestoes?.fechar(); openCmdMenu(el.value); }
  else closeCmdMenu();
}

function autoResize(el) { el.style.height = 'auto'; el.style.height = Math.min(el.scrollHeight, 140) + 'px'; }

function handleKey(e) {
  if (_menuOpen) {
    const items = document.querySelectorAll('.cmd-item');
    if (e.key === 'ArrowDown') { e.preventDefault(); hlCmd(Math.min(_cmdIdx + 1, items.length - 1)); items[_cmdIdx]?.scrollIntoView({ block: 'nearest' }); return; }
    if (e.key === 'ArrowUp') { e.preventDefault(); hlCmd(Math.max(_cmdIdx - 1, 0)); items[_cmdIdx]?.scrollIntoView({ block: 'nearest' }); return; }
    if (e.key === 'Tab' || (e.key === 'Enter' && _cmdIdx >= 0)) { e.preventDefault(); selectCmd(_cmdIdx >= 0 ? _cmdIdx : 0); return; }
    if (e.key === 'Escape') { e.preventDefault(); closeCmdMenu(); return; }
  }
  if (e.key === 'Enter' && !e.shiftKey) { e.preventDefault(); closeCmdMenu(); sendMessage(); }
}

// ═══════════════════════════════════════
//  Chat — envio
// ═══════════════════════════════════════
// Com o teclado do celular aberto, tocar em Enviar às vezes só fechava o
// teclado: a tela mudava de tamanho entre encostar e soltar o dedo, o botão saía
// do lugar, e o toque não virava clique. Vale onde o dedo ENCOSTOU.
function enviarNoPrimeiroToque() {
  const botao = document.getElementById('send-btn');
  let de = null;
  botao.addEventListener('touchstart', e => {
    const t = e.changedTouches[0];
    de = e.touches.length === 1 ? { x: t.clientX, y: t.clientY } : null;
  }, { passive: true });
  botao.addEventListener('touchcancel', () => { de = null; });
  botao.addEventListener('touchend', e => {
    const t = e.changedTouches[0];
    const foiToque = de && Math.hypot(t.clientX - de.x, t.clientY - de.y) < 24;
    de = null;
    if (!foiToque || botao.disabled) return;
    e.preventDefault();          // o clique que viria mandaria duas vezes
    closeCmdMenu();
    sendMessage();
  });
}

// No computador o campo já fica pronto para escrever. No celular isso abria o
// teclado por cima da resposta que acabou de chegar.
function focarNoCampo() {
  if (window.matchMedia('(pointer: coarse)').matches) return;
  document.getElementById('chat-input').focus({ preventScroll: true });
}

async function sendMessage() {
  if (waiting) return;
  const input = document.getElementById('chat-input');
  const text = input.value.trim();
  if (!text) return;
  input.value = ''; autoResize(input);
  // Comando ("/ficha"): tratado aqui, certo ou errado. Comando errado ia
  // ao Mestre como fala, gastando uma requisição e entrando na história.
  if (text.startsWith('/') && window.Comandos && await window.Comandos.executar(text)) return;
  appendUser(text);
  await sendToAgent(text, true);
}

// `interno` ('tela' | 'dado' | 'comando'): a mensagem é do jogo para o mestre,
// não fala do jogador. Fica no histórico como contexto, mas renderHistory não
// a mostra ao reabrir a campanha — antes o log inteiro do combate aparecia no
// chat como se o jogador o tivesse escrito.
// `aoTexto`: quando a fala do Mestre chega, ela também é entregue a quem
// pediu. É o que deixa a tela de combate mostrar a arbitragem da Ação Livre
// sem o jogador sair da luta para ler o chat.
async function sendToAgent(text, registrar, interno, aoTexto) {
  if (waiting) return;

  waiting = true;
  setInputDisabled(true);
  window.Reescrever?.tirar();
  window.Sugestoes?.nova();

  const typId = appendTyping();
  let pendingTools = [];

  try {
    const res = await authFetch(`${API}/api/chat`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ message: text, registrar, interno: interno || '' })
    });

    // Recusa (outro turno em andamento, limite, missão terminada): vem em JSON,
    // e antes passava em silêncio.
    if (!res.ok) throw Object.assign(new Error((await res.json().catch(() => ({}))).error || `o servidor respondeu ${res.status}`), { recusa: true });
    const reader = res.body.getReader();
    const dec = new TextDecoder();
    let buf = '';

    const processLine = (line) => {
      if (!line.startsWith('data: ')) return;
      let ev;
      try {
        ev = JSON.parse(line.slice(6));
      } catch (_) {
        // Linha SSE truncada/malformada — ignora e continua o stream
        // em vez de abortar toda a resposta com "Erro de conexão".
        return;
      }
      handleEvent(ev);
    };

    const handleEvent = (ev) => {

        if (ev.type === 'quota') {
          // Verifica se passou a meia-noite durante a sessão
          const today = new Date().toLocaleDateString('sv');
          if (localStorage.getItem('rpg_quota_date') !== today) {
            localStorage.setItem('rpg_quota_date', today);
            sessionRequests = 0;
            sessionTokens = 0;
          }
          sessionRequests++;
          sessionTokens += (ev.content.total_tokens || 0);
          localStorage.setItem('rpg_daily_reqs', sessionRequests);
          localStorage.setItem('rpg_total_tokens', sessionTokens);
          updateQuotaUI();
        }
        else if (ev.type === 'tool_call') {
          if (DICE_TOOL_NAMES.has(ev.tool.name)) _pendingDiceTools.push(ev.tool);
          else pendingTools.push(ev.tool);
        }
        else if (ev.type === 'tool_result') {
          removeTyping(typId);
          appendDiceResultLog(ev.tool_name, ev.content);
          if (STATE_TOOLS.has(ev.tool_name)) refreshMemory();
        }
        else if (ev.type === 'pede_dado') {
          abrirBandejaDeDados(ev);
        }
        else if (ev.type === 'correction') {
          // O Mestre reescreve a cena antes de mostrá-la. Para o jogador é só
          // a espera de sempre: ele não viu a primeira versão, e dizer que ela
          // tinha um erro só o faz procurar o que não existe. Se o cartão de
          // uma ferramenta já tirou os peões da espera, eles voltam.
          if (!document.getElementById(typId)) window._correctionTypId = appendTyping();
        }
        else if (ev.type === 'text') {
          if (window._correctionTypId) { removeTyping(window._correctionTypId); window._correctionTypId = null; }
          if (pendingTools.length) { appendToolLog(pendingTools); pendingTools = []; }
          if (_pendingDiceTools.length) {
            const diceNames = _pendingDiceTools.map(t => t.name);
            _pendingDiceTools = [];
            removeTyping(typId);
            renderDiceFromResponse(ev.content, diceNames);
            return;
          }
          removeTyping(typId);
          appendMaster(ev.content);
          if (typeof aoTexto === 'function') { try { aoTexto(ev.content); } catch (_) {} }
        }
        else if (ev.type === 'retrying') {
          updateTyping(typId, ev.content);
        }
        else if (ev.type === 'violations') {
          renderViolations(ev.violations);
        }
        else if (ev.type === 'level_up') {
          const list = (ev.characters || []).join(', ');
          if (list) {
            appendSystem(`<div class="cmd-list-box" style="text-align:center;">`
              + `<div class="cmd-list-title" style="border:none;margin:0;">Subiu de Nível</div>`
              + `<div style="font-size:13px;color:var(--ink-user);">${escapeHtml(list)}</div></div>`);
            // O recado e a festa na peça vêm com o estado novo (acontecimentos.js).
          }
        }
        else if (ev.type === 'missao_rapida') {
          // Missão rápida: passou de etapa. O fim chega com o estado novo.
          const feitos = (ev.feitos || []).map(o => `Objetivo cumprido: ${escapeHtml(o)}. `).join('');
          if (ev.tipo === 'objetivo') appendSystem(`<p>${feitos}</p>`);
          if (ev.tipo === 'desfecho') appendSystem(`<p>${feitos}Missão cumprida. A história segue até você encerrar.</p>`);
          if (ev.tipo === 'etapa') appendSystem(`<p>${feitos}${ev.falhou ? 'Um objetivo ficou sem cumprir. ' : ''}${ev.etapa === ev.total ? 'Começa o final da missão.' : `Etapa ${ev.etapa} de ${ev.total} da missão.`}</p>`);
        }
        else if (ev.type === 'error') {
          removeTyping(typId);
          appendSystem(`<p>Erro: ${ev.content}</p>`);
        }
        else if (ev.type === 'done') {
          removeTyping(typId);
          refreshMemory();
          if (ev.reescrever) window.Reescrever?.marcar();
        }
    };

    while (true) {
      const { value, done } = await reader.read();
      if (done) break;

      buf += dec.decode(value, { stream: true });
      const lines = buf.split('\n');
      buf = lines.pop();   // mantém a última linha (possivelmente parcial)

      for (const line of lines) processLine(line);
    }

    // Processa o que sobrou no buffer (último evento sem '\n' final)
    const tail = buf + dec.decode();
    if (tail.trim()) {
      for (const line of tail.split('\n')) processLine(line);
    }
  } catch (e) {
    removeTyping(typId);
    appendSystem(`<p>${e.recusa ? 'Aviso' : 'Erro de conexão'}: ${escapeHtml(e.message)}</p>`);
  } finally {
    removeTyping(typId);
    waiting = false;
    setInputDisabled(false);
    focarNoCampo();
  }
}

function updateQuotaUI() {
  const reqEl = document.getElementById('stat-req');
  const tokEl = document.getElementById('stat-tokens');
  const tokElSb = document.getElementById('sb-stat-tokens');
  const barEl = document.getElementById('rpm-bar');

  if (reqEl) reqEl.textContent = `${sessionRequests} / ${maxRPD}`;
  const tokStr = sessionTokens.toLocaleString();
  if (tokEl) tokEl.textContent = tokStr;
  if (tokElSb) tokElSb.textContent = tokStr;

  if (barEl) {
    const dailyPercent = Math.min((sessionRequests / maxRPD) * 100, 100);
    barEl.style.width = dailyPercent + '%';
    barEl.style.backgroundColor = dailyPercent > 85 ? 'var(--red)' : 'var(--ink-user)';
  }
}

// ═══════════════════════════════════════
//  UI de Ferramentas / Combate (Onde a Mágica RPG Acontece)
// ═══════════════════════════════════════

const TOOL_LABEL = {
  get_character: 'lendo personagem', get_location: 'lendo local', get_scene_context: 'verificando cena',
  get_full_context: 'carregando contexto', get_recent_events: 'consultando eventos', get_flag: 'verificando flag',
  get_diary: 'lendo diário', list_characters: 'listando personagens', list_locations: 'listando locais',
  list_party: 'listando grupo', list_flags: 'listando flags', save_character: 'salvando personagem',
  save_location: 'salvando local', save_event: 'salvando evento', set_flag: 'definindo flag',
  set_character_location: 'situando personagem', add_character_knowledge: 'anotando o que o grupo sabe',
  add_diary_entry: 'escrevendo no diário', update_character_status: 'atualizando personagem',
  update_story_summary: 'atualizando resumo', update_world_state: 'atualizando mundo',
  add_party_member: 'adicionando ao grupo', remove_party_member: 'removendo do grupo', clear_flag: 'removendo flag',
  roll_dice: 'rolando dado', attack_roll: 'resolvendo ataque', make_skill_check: 'teste de habilidade',
  use_ability: 'usando habilidade', roll_death_save: 'teste de morte',
  modify_hp: 'atualizando vida', modify_mana: 'atualizando mana', grant_xp: 'concedendo XP',
  short_rest: 'descanso curto', long_rest: 'descanso longo',
  offer_rest: 'preparando o descanso', offer_loot: 'pondo o saque no chão', use_hit_die: 'gastando dado de vida',
  create_character_sheet: 'criando ficha', get_character_sheet: 'lendo ficha',
  get_combat_status: 'status de combate', add_item: 'adicionando item',
  remove_item: 'removendo item', list_inventory: 'listando inventário',
  learn_ability: 'aprendendo habilidade', set_stat: 'ajustando atributo',
  equip_item: 'equipando item', unequip_item: 'desequipando item',
  apply_condition: 'aplicando condição', remove_condition: 'removendo condição',
  modify_currency: 'atualizando moedas',
  // Combate
  roll_initiative: 'rolando iniciativa', next_turn: 'passando a vez',
  end_combat: 'encerrando o combate', execute_npc_turn: 'jogando pelo NPC',
  responder_reacao: 'decidindo a reação',
  set_cover: 'marcando a cobertura', set_light: 'acertando a luz', set_legendary_resistance: 'dando a resistência lendária',
  set_lair_actions: 'preparando o covil',
  spawn_monster: 'trazendo criatura', suggest_encounter: 'medindo o desafio',
  set_npc_strategy: 'definindo a tática', set_combat_side: 'definindo o lado',
  set_battlefield: 'montando o campo', describe_battlefield: 'olhando o campo',
  move_combatant: 'movendo no campo', legendary_action: 'ação lendária',
  set_legendary_actions: 'preparando o chefe', set_recharge_ability: 'preparando recarga',
  resolve_saving_throw: 'teste de resistência', reveal_defenses: 'revelando defesas',
  grant_temp_hp: 'dando vida temporária', recruit_character: 'trazendo para o grupo',
  // Regras do personagem
  learn_spell: 'aprendendo magia', choose_feat: 'escolhendo talento',
  apply_asi: 'aumentando atributo', set_feature_choice: 'escolha de classe',
  add_exhaustion: 'marcando exaustão', remove_exhaustion: 'tirando exaustão',
  check_encumbrance: 'conferindo a carga', social_check: 'teste social',
  // Missões
  add_quest: 'anotando missão', update_quest_objective: 'atualizando objetivo',
  complete_quest: 'encerrando missão', get_quest: 'lendo missão',
  list_quests: 'listando missões',
  // Loja e itens
  open_shop: 'abrindo a loja', list_shop: 'vendo a loja', buy_item: 'comprando item',
  sell_item: 'vendendo item', haggle: 'pechinchando', identify_item: 'identificando item',
  attune_item: 'sintonizando o item', end_attunement: 'desfazendo a sintonia',
  use_magic_item: 'usando item mágico', give_item: 'passando um item',
  suggest_loot: 'sugerindo o saque',
  justify_custom_item: 'justificando o item', list_custom_items: 'listando itens próprios',
  // Mundo e tempo
  advance_time: 'adiantando o relógio', get_world_time: 'vendo a hora',
  adjust_attitude: 'mudando o que acham de vocês', get_attitude: 'lendo a atitude',
  list_attitudes: 'listando atitudes', ver_mundo: 'lendo o mundo',
  ajustar_renome: 'ajustando o renome', ajustar_reputacao: 'ajustando reputação',
  conceder_titulo: 'concedendo título', registrar_mudanca: 'registrando mudança no mundo',
  registrar_lenda: 'registrando lenda', revelar_fragmento: 'revelando fragmento',
  resolver_lenda: 'resolvendo lenda', registrar_criatura: 'registrando criatura',
  anotar_criatura: 'anotando no bestiário',
  ajustar_lealdade: 'ajustando lealdade', definir_arco: 'definindo o arco',
  avancar_arco: 'avançando o arco',
  // Romance
  ver_relacoes: 'lendo as relações', ajustar_relacao: 'ajustando a relação',
  mudar_estagio: 'mudando o estágio', marcar_momento: 'marcando um momento',
  ver_segredos: 'lendo os segredos', guardar_segredo: 'guardando segredo',
  revelar_segredo: 'revelando segredo', ajustar_tensao: 'ajustando a tensão',
  marcar_encontro: 'marcando encontro', resolver_encontro: 'resolvendo encontro',
};

// O argumento que diz alguma coisa a quem lê. Antes era o PRIMEIRO da
// chamada, cortado no caractere 40: saía `roll_initiative "Alistair Vane,
// Lyra Sunwhisper, Pip, Gob"` e `spawn_monster "3"`.
const ARG_QUE_INTERESSA = [
  'name', 'nome', 'char_name', 'character_name', 'npc_name', 'monster_name',
  'display_name', 'titulo', 'title', 'quest', 'item_name', 'item', 'spell_name',
  'location', 'local', 'zone', 'zones', 'characters_names', 'reason', 'motivo',
];

function _cortarNaPalavra(texto, limite) {
  if (texto.length <= limite) return texto;
  const corte = texto.slice(0, limite);
  const espaco = corte.lastIndexOf(' ');
  return (espaco > limite * 0.5 ? corte.slice(0, espaco) : corte).replace(/[\s,;:]+$/, '') + '…';
}

function _argDaFerramenta(args) {
  const dados = args && typeof args === 'object' ? args : null;
  if (!dados) return '';
  const chaves = Object.keys(dados);
  if (!chaves.length) return '';
  const chave = ARG_QUE_INTERESSA.find(k => String(dados[k] ?? '').trim()) || chaves[0];
  const texto = String(dados[chave] ?? '').trim();
  // Número solto e true/false não dizem nada fora do motor.
  if (!texto || texto === 'true' || texto === 'false' || /^-?\d+([.,]\d+)?$/.test(texto)) return '';
  return _cortarNaPalavra(texto, 32);
}
window._argDaFerramenta = _argDaFerramenta;

function appendToolLog(tools) {
  if (!tools.length) return;
  const c = document.getElementById('chat-history'); const w = document.createElement('div'); w.className = 'tool-log';
  tools.forEach(t => {
    const label = TOOL_LABEL[t.name] || t.name;
    const valor = _argDaFerramenta(t.args);
    const arg = valor ? `"${valor}"` : '';
    const el = document.createElement('div'); el.className = `tool-item ${t.kind}`;
    el.title = JSON.stringify(t.args, null, 2);
    el.innerHTML = `<span>${label}</span>${arg ? `<span class="tool-item-args">${arg}</span>` : ''}`;
    w.appendChild(el);
  });
  c.appendChild(w); scrollDown();
}

// Linha copiada da saída de uma ferramenta. Antes o reconhecimento era pelo
// emoji inicial que o motor punha em cada linha; sem emoji, é pelo formato:
// notação de dado, os rótulos fixos das ferramentas e os prefixos de recusa.
const LINHA_DE_FERRAMENTA = /^\s*(?:\d*d\d+\s*[:=(\[]|d20=|Dano:|Custo:|Cura:|Vida:|Mana:|Erro:|Aviso:|Nota:|CRÍTICO|FALHA CRÍTICA|ACERTO!|ERROU!|TURNO AVANÇADO|Próxima vez:)/;

function splitDiceAndNarrative(text) {
  const lines = text.split('\n');
  const raw = [], narrative = [];
  let inRawBlock = true;
  for (const line of lines) {
    if (inRawBlock && LINHA_DE_FERRAMENTA.test(line)) {
      raw.push(line);
    } else {
      inRawBlock = false;
      narrative.push(line);
    }
  }
  return { raw: raw.join('\n').trim(), narrative: narrative.join('\n').trim() };
}

function renderDiceFromResponse(text, diceToolNames) {
  const { raw, narrative } = splitDiceAndNarrative(text);
  
  if (raw) {
    appendDiceResultLog(diceToolNames[0] || 'roll_dice', raw);
    if (narrative) appendMaster(narrative);
  } else if (text && text.trim()) {
    // CORREÇÃO APLICADA: Se a IA não mandou o formato de dados no começo, é apenas a narração fluida do Mestre!
    appendMaster(text.trim());
  }
}

// Converte markdown básico em HTML (bold, italic, code, listas simples)
function _parseMd(text) {
  return escapeHtml(text)
    .replace(/\*\*(.+?)\*\*/gs, '<strong>$1</strong>')
    .replace(/\*(.+?)\*/gs, '<em>$1</em>')
    .replace(/`(.+?)`/g, '<code>$1</code>')
    .replace(/\n/g, '<br>');
}

// Recusa e falha de ferramenta são escritas para a LLM: "Erro: move_combatant
// não está disponível agora... Não tente de novo; espere [COMBATE RESOLVIDO NA
// TELA TÁTICA] para narrar." O jogador lê a parte que é da história; o resto
// (nome de ferramenta, marcador de instrução) fica no log do servidor.
function _semLinguaDeMotor(texto) {
  const frases = String(texto).split(/(?<=[.!?])\s+/);
  const limpas = frases.filter(f =>
    !/[a-z_]{3,}\(\)/.test(f)            // "use save_character()"
    && !/\[[A-ZÀ-Ú][A-ZÀ-Ú \-—]{3,}\]/.test(f)  // "[COMBATE RESOLVIDO...]"
    && !/\b[a-z][a-z0-9]*_[a-z0-9_]+\b/.test(f));  // "move_combatant", "get_scene_context"
  return limpas.join(' ').replace(/\s+/g, ' ').trim();
}
window._semLinguaDeMotor = _semLinguaDeMotor;

function appendDiceResultLog(toolName, content) {
  // Só o que veio como erro ou aviso: o resultado normal de uma ferramenta é
  // texto de jogo e passa inteiro.
  if (/^\s*(erro|aviso)\s*:/i.test(String(content))) {
    const limpo = _semLinguaDeMotor(content);
    // Sobrou só recado de motor: o jogador não vê nada, e a cena segue.
    if (!limpo || /^\s*(erro|aviso)\s*:?\s*$/i.test(limpo)) return null;
    content = limpo;
  }
  return _appendDiceResultLog(toolName, content);
}

function _appendDiceResultLog(toolName, content) {
  const labels = {
    attack_roll:      { badge: 'Ação de Combate',              color: 'var(--ink-sys)' },
    make_skill_check: { badge: 'Teste de Habilidade',           color: 'var(--ink-user)' },
    roll_dice:        { badge: 'Rolagem de Dados',              color: 'var(--ink-user)' },
    use_ability:      { badge: 'Magia / Habilidade',            color: '#7b5ea7' },
    roll_death_save:  { badge: 'Resistência à Morte',           color: 'var(--ink-sys)' },
    modify_hp:        { badge: 'Pontos de Vida',                color: '#c05858' },
    modify_mana:      { badge: 'Mana',                          color: '#4a6bbf' },
    grant_xp:         { badge: 'Experiência',                   color: '#a07828' },
    short_rest:       { badge: 'Descanso Curto',                color: 'var(--green)' },
    long_rest:        { badge: 'Descanso Longo',                color: 'var(--green)' },
    advance_turn:     { badge: 'Turno Avançado',                color: 'var(--ink-sys)' },
    // Não é ferramenta do mestre: é o fechamento do turno dizendo o que ele
    // acabou de registrar. Entra aqui porque, para o jogador, é a mesma coisa
    // que a linha de atitude — algo que ele provocou e quer ver acontecer.
    relacao:          { badge: 'Relação',                       color: '#7b5ea7' },
    // Ficha nova, lugar no mapa, página de diário, virada de capítulo. Antes
    // só a relação avisava, e o jogador via a Nyx entrar na campanha sem nada
    // aparecer no chat.
    fechamento:       { badge: 'Registrado',                    color: '#7b5ea7' },
  };
  const cfg = labels[toolName] || { badge: 'Sistema', color: 'var(--text-muted)' };

  // Parse markdown + destacar padrões RPG
  let body = _parseMd(content.trim())
    .replace(/(d\d+=|Dano:|Cura:|Custo:|Vida:|CA:|Total:|XP:|Mana:)\s*([+\-]?\d+)/gi,
      '<strong>$1</strong> <span class="sys-number">$2</span>')
    .replace(/(\d+d\d+(?:[+\-]\d+)?\s*[:=]\s*\[?[^\]<br>]+\]?)/gi,
      '<span class="sys-number" style="font-size:18px;">$1</span>')
    .replace(/(CRÍTICO NATURAL|FALHA CRÍTICA|Com Vantagem|Com Desvantagem)/gi,
      '<span class="sys-highlight">$1</span>');

  const row = document.createElement('div');
  row.className = 'msg-row system';
  row.innerHTML = `
    <div class="sys-card">
      <div class="sys-card-badge" style="color:${cfg.color}; border-color:${cfg.color};">
        ${cfg.badge}
      </div>
      <div class="sys-card-body">${body}</div>
    </div>`;

  // O resultado do mestre também cai, brilha ou treme (sem o giro: ele já
  // vem calculado no texto).
  _marcarNova(row);
  if (_animaChat()) {
    const cartao = row.querySelector('.sys-card');
    cartao.classList.add('dado-caiu');
    if (/CRÍTICO NATURAL/i.test(content)) cartao.classList.add('dado-critico');
    if (/FALHA CRÍTICA/i.test(content)) cartao.classList.add('dado-falha');
  }
  document.getElementById('chat-history').appendChild(row);
  scrollDown();
  return row;
}

// O dado rola na mesa (Anim.dado, animacoes.js) e o cartão espera por ele: o
// número, o total e o resto só aparecem quando ele para. Sem animações, o
// resultado direto.
async function _rolarDado(cartao, lados, resultado, critico, falha) {
  if (!cartao) return;
  if (window.Anim && _animaChat()) {
    cartao.classList.add('dado-rolando');
    try { await window.Anim.dado(lados, resultado, { critico, falha, destino: cartao }); } catch (_) { /* o número aparece do mesmo jeito */ }
    cartao.classList.remove('dado-rolando');
  }
  cartao.classList.add('dado-caiu');
  if (critico) cartao.classList.add('dado-critico');
  if (falha) cartao.classList.add('dado-falha');
}

function toggleDiceTray() {
  if (waiting) return;
  _diceTrayOpen = !_diceTrayOpen;
  const tray = document.getElementById('dice-tray');
  const btn  = document.getElementById('dice-tray-btn');
  tray.classList.toggle('hidden', !_diceTrayOpen);
}

// O mestre pediu o d20. A bandeja abre sozinha, com a CD à vista quando ele
// disse uma: ela ficava atrás de um ícone que ninguém achava — zero usos numa
// campanha de 91 turnos —, e agora a regra do jogo depende dela.
// Não passa pelo toggle porque este abre ANTES de o turno terminar de chegar,
// e lá `waiting` ainda é true.
// `pedido` ({cd, quem, teste, bonus}): de quem é o teste e o que o sistema vai
// somar. O jogador via só o número do dado e não sabia se o bônus contava.
function abrirBandejaDeDados(pedido) {
  const { cd = 0, quem = '', teste = '', bonus = 0, desvantagem = '' } = pedido || {};
  const frase = teste
    ? `${quem}: ${teste}${cd ? `, CD ${cd}` : ''}. O sistema soma ${bonus < 0 ? '−' : '+'}${Math.abs(bonus)} ao d20`
      + (desvantagem ? `. Com desvantagem (${desvantagem}): ele rola um segundo d20 e vale o menor` : '')
    : cd ? `O mestre pediu um d20, CD ${cd}` : 'O mestre pediu um d20';
  const tray = document.getElementById('dice-tray');
  const btn  = document.getElementById('dice-tray-btn');
  if (!tray || tray.dataset.semDnd === '1') return;
  _diceTrayOpen = true;
  tray.classList.remove('hidden');
  if (btn) {
    btn.classList.add('dado-pedido');
    btn.title = frase;
  }
  const alvo = document.getElementById('dice-cd');
  if (alvo) {
    alvo.textContent = frase;
    alvo.classList.remove('hidden');
  }
}

function limparPedidoDeDado() {
  const btn = document.getElementById('dice-tray-btn');
  if (btn) { btn.classList.remove('dado-pedido'); btn.title = 'Rolar dado (jogador)'; }
  const alvo = document.getElementById('dice-cd');
  if (alvo) alvo.classList.add('hidden');
}

function rollPlayerDie(sides) {
  if (waiting) return;
  const modifier = parseInt(document.getElementById('dice-modifier')?.value) || 0;
  const rawRoll  = Math.floor(Math.random() * sides) + 1;
  const total    = rawRoll + modifier;
  const isCrit   = sides === 20 && rawRoll === 20;
  const isFumble = sides === 20 && rawRoll === 1;

  if (_diceTrayOpen) toggleDiceTray();
  limparPedidoDeDado();          // o pedido do mestre foi atendido

  const modStr = modifier !== 0 ? ` ${modifier >= 0 ? '+' : ''}${modifier}` : '';
  const statusLabel = isCrit ? '<br><span class="sys-highlight">CRÍTICO NATURAL</span>' : isFumble ? '<br><span class="sys-highlight">FALHA CRÍTICA</span>' : '';

  const row = document.createElement('div');
  row.className = 'msg-row system';
  row.innerHTML = `
    <div class="sys-card">
      <div class="sys-card-badge" style="color:var(--ink-user); border-color:var(--ink-user);">Sua Rolagem: 1d${sides}${modStr}</div>
      <div class="sys-card-body">
        <span class="sys-number dado-numero">${rawRoll}</span><span class="dado-resto">${modStr ? ` <em>(${modStr})</em>` : ''} = <strong>${total}</strong>${statusLabel}</span>
      </div>
      <div style="font-family:var(--fonte-texto); font-size:11px; color:var(--text-dim); margin-top:10px; text-align:center; font-style:italic;">
        Enviado ao Oráculo
      </div>
    </div>`;
  _marcarNova(row);
  document.getElementById('chat-history').appendChild(row); scrollDown();
  _rolarDado(row.querySelector('.sys-card'), sides, rawRoll, isCrit, isFumble);

  const msg = `[DADO DO JOGADOR — rolado pelo sistema, não editável] 1d${sides}${modStr}: rolei ${rawRoll}, total ${total}`;
  sendToAgent(msg, true, 'dado');
}

// Enquanto o histórico é montado, nada anima: só o que chega agora.
var _montandoHistorico = false;
function _animaChat() {
  return !_montandoHistorico && typeof animacoesLigadas === 'function' && animacoesLigadas();
}
function _marcarNova(row) { if (_animaChat()) row.classList.add('msg-nova'); return row; }

function renderHistory(history) {
  _montandoHistorico = true;
  try {
  history.forEach(e => {
    if (e.role === 'user' && e.interno) {
      // A rolagem é do jogador e ele a viu como cartão; volta como uma linha.
      // Fechamento de tela e pedido de comando não voltam: não foram ditos.
      if (e.interno === 'dado') {
        const m = /\]\s*(.+)$/.exec(e.text || '');
        appendSystem(`<p>Sua rolagem: ${escapeHtml(m ? m[1] : e.text || '')}</p>`);
      }
      return;
    }
    if (e.role === 'user') appendUser(e.text);
    else if (e.role === 'assistant') {
      const row = document.createElement('div'); row.className = 'msg-row master';
      const b = document.createElement('div'); b.className = 'msg-bubble';
      b.innerHTML = renderMarkdown(e.text || '');
      row.innerHTML = '<div class="msg-label">Mestre</div>'; row.appendChild(b);
      document.getElementById('chat-history').appendChild(row);
    }
  });
  } finally { _montandoHistorico = false; }
  scrollDown();
}

// ---------------------------------------------------------------------------
// O que ficou atrás da janela
// ---------------------------------------------------------------------------
// A sessão carrega as últimas 200 mensagens — é o que o mestre lê. Antes, o
// resto era APAGADO a cada gravação: o turno 300 comia o turno 100. Agora ele
// fica na tabela de histórico, e daqui se volta nele.

let _histComecaEm = 0;          // ordem da primeira mensagem já na tela
let _histCampanha = '';
let _histCarregando = false;

function atualizarBarraDeHistorico() {
  const barra = document.getElementById('hist-barra');
  if (!barra) return;
  barra.classList.toggle('hidden', !(_histComecaEm > 0));
}

function _msgAntiga(e) {
  const row = document.createElement('div');
  if (e.role === 'assistant') {
    const b = document.createElement('div');
    b.className = 'msg-bubble'; b.style.opacity = '0.6';
    b.innerHTML = renderMarkdown(e.text || '');
    row.className = 'msg-row master';
    row.innerHTML = '<div class="msg-label">Mestre</div>';
    row.appendChild(b);
  } else {
    row.className = 'msg-row user';
    row.innerHTML = `<div class="msg-label">Você</div>`
      + `<div class="msg-bubble" style="opacity:.6">${escapeHtml(e.text || '').replace(/\n/g, '<br>')}</div>`;
  }
  return row;
}

async function carregarHistoricoAnterior() {
  if (_histCarregando || _histComecaEm <= 0) return;
  _histCarregando = true;
  const botao = document.getElementById('hist-mais');
  if (botao) { botao.disabled = true; botao.textContent = 'A recuperar...'; }
  try {
    const nome = encodeURIComponent(_histCampanha);
    const r = await authFetch(`${API}/api/campaigns/${nome}/historico?antes=${_histComecaEm}&limite=50`);
    const d = await r.json();
    const chat = document.getElementById('chat-history');
    // Prepend na ordem inversa mantém a conversa na ordem em que foi dita.
    (d.mensagens || []).slice().reverse().forEach(e => {
      if (e.role === 'user' && e.interno) return;   // não foi dito pelo jogador
      chat.insertBefore(_msgAntiga(e), chat.firstChild);
    });
    if (d.primeira_ordem != null) _histComecaEm = d.primeira_ordem;
    if (!d.tem_mais || !(d.mensagens || []).length) _histComecaEm = 0;
  } catch (e) {
    if (window.showToast) window.showToast('Não deu para recuperar o histórico.');
  } finally {
    _histCarregando = false;
    if (botao) { botao.disabled = false; botao.textContent = 'Ver mensagens anteriores'; }
    atualizarBarraDeHistorico();
  }
}

async function buscarNoHistorico(ev) {
  if (ev) ev.preventDefault();
  const campo = document.getElementById('hist-busca');
  const caixa = document.getElementById('hist-achados');
  if (!campo || !caixa) return false;
  const termo = (campo.value || '').trim();
  if (termo.length < 2) { caixa.classList.add('hidden'); return false; }
  caixa.classList.remove('hidden');
  caixa.innerHTML = '<p class="hist-vazio">A procurar...</p>';
  try {
    const nome = encodeURIComponent(_histCampanha);
    const r = await authFetch(`${API}/api/campaigns/${nome}/historico?q=${encodeURIComponent(termo)}`);
    const d = await r.json();
    const achados = d.mensagens || [];
    if (!achados.length) {
      caixa.innerHTML = `<p class="hist-vazio">Nada com “${escapeHtml(termo)}” na campanha.</p>`;
      return false;
    }
    caixa.innerHTML = `<p class="hist-vazio">${achados.length} `
      + `${achados.length === 1 ? 'trecho' : 'trechos'} com “${escapeHtml(termo)}”:</p>`
      + achados.map(e => `<div class="hist-achado"><span class="hist-quem">`
          + `${e.role === 'assistant' ? 'Mestre' : 'Você'}</span>`
          + `${escapeHtml((e.text || '').slice(0, 400))}</div>`).join('');
  } catch (e) {
    caixa.innerHTML = '<p class="hist-vazio">A busca não respondeu.</p>';
  }
  return false;
}

window.carregarHistoricoAnterior = carregarHistoricoAnterior;
window.buscarNoHistorico = buscarNoHistorico;


function appendUser(text) {
  const row = document.createElement('div'); row.className = 'msg-row user';
  row.innerHTML = `<div class="msg-label">Você</div><div class="msg-bubble">${escapeHtml(text).replace(/\n/g, '<br>')}</div>`;
  // A fala sai do campo de escrever e cai na mesa.
  if (_animaChat()) row.querySelector('.msg-bubble').classList.add('lance-novo');
  document.getElementById('chat-history').appendChild(row); scrollDown(); return row;
}

function appendMaster(text) {
  if (!text || !text.trim()) return null;
  const row = document.createElement('div'); row.className = 'msg-row master';
  const b = document.createElement('div'); b.className = 'msg-bubble';
  row.innerHTML = '<div class="msg-label">Mestre</div>'; row.appendChild(b);
  document.getElementById('chat-history').appendChild(row);
  typewriter(b, text); return row;
}

function appendSystem(text) {
  const row = document.createElement('div'); row.className = 'msg-row system';
  const b = document.createElement('div'); b.className = 'msg-bubble';
  // Se já for HTML (começa com '<'), sanitiza antes de inserir; senão,
  // _parseMd já escapa o texto. DOMPurify aqui é defesa em profundidade
  // — caso algum HTML de sistema carregue conteúdo de origem não confiável.
  const _raw = text.trimStart().startsWith('<') ? text : _parseMd(text);
  b.innerHTML = (window.DOMPurify && typeof DOMPurify.sanitize === 'function')
    ? DOMPurify.sanitize(_raw, { USE_PROFILES: { html: true } })
    : _raw;
  row.appendChild(b);
  _marcarNova(row);
  document.getElementById('chat-history').appendChild(row); scrollDown(); return row;
}

// "O mestre está escrevendo": três peões pulam em fila. Sem animações, parados.
function _peoesPensando(msg) {
  const peao = (cor) => `<svg viewBox="0 0 20 32" aria-hidden="true"><path d="M3 29c0-5 4-6 4.5-13h5c.5 7 4.5 8 4.5 13-4 2.5-10 2.5-14 0z" fill="#2b3042"/><circle cx="10" cy="9" r="8" fill="#2b3042"/><circle cx="10" cy="9" r="6" fill="${cor}" stroke="#fff" stroke-width="1.3"/></svg>`;
  return `<div class="peoes-pensando" role="status" aria-label="O mestre está escrevendo">${['#c08a5c', '#6a8fbd', '#8a70b8'].map(peao).join('')}${msg ? `<span class="peoes-msg">${msg}</span>` : ''}</div>`;
}

function appendTyping() {
  const id = 'typ-' + Date.now(); const row = document.createElement('div'); row.className = 'msg-row master'; row.id = id;
  row.innerHTML = `<div class="msg-label">Mestre</div>${_peoesPensando('')}`;
  document.getElementById('chat-history').appendChild(row); scrollDown(); return id;
}

function updateTyping(id, msg) {
  const el = document.getElementById(id); if (!el) return;
  el.innerHTML = `<div class="msg-label">Mestre</div>${_peoesPensando(msg)}`;
  scrollDown();
}

function removeTyping(id) { document.getElementById(id)?.remove(); }

function processDiceRolls(text) {
  if(!text) return '';
  // Linhas com rolagem (notação de dado ou d20=). Antes o gancho era o emoji
  // de dado no começo da linha, que o motor não usa mais.
  // Destaca do primeiro dado até o fim da linha, como era com o emoji: não
  // embrulha a linha inteira, para não quebrar marcação de lista do markdown.
  return text.replace(/((?:\bd20=|\b\d+d\d+\s*[:=(\[])[^\n]*)/g, (match) => {
    const isCrit   = /CRÍTICO/.test(match);
    const isFumble = /FALHA\s*CRÍTICA/.test(match);
    const color = isCrit ? 'var(--green)' : isFumble ? 'var(--red)' : 'var(--ink-user)';
    return `<span style="font-weight:600;color:${color};">${match}</span>`;
  });
}

// Converte markdown da IA em HTML SANITIZADO. marked.parse sozinho deixa
// passar <script>, <img onerror>, etc. — DOMPurify remove tudo que for
// executável. Se o DOMPurify não tiver carregado (CDN fora), faz fallback
// SEGURO: escapa o texto e só preserva quebras de linha (sem HTML cru).
function renderMarkdown(text) {
  const md = marked.parse(processDiceRolls(text || ''));
  if (window.DOMPurify && typeof DOMPurify.sanitize === 'function') {
    return DOMPurify.sanitize(md, { USE_PROFILES: { html: true } });
  }
  return escapeHtml(text || '').replace(/\n/g, '<br>');
}

// A resposta do mestre é posta na mesa, um parágrafo depois do outro.
async function typewriter(el, text) {
  el.innerHTML = renderMarkdown(text);
  if (_animaChat()) {
    [...el.children].forEach((bloco, i) => bloco.style.setProperty('--i', Math.min(i, 12)));
    el.classList.add('fala-nova');
  }
  scrollDown();
}

// Avisos do verificador: um botão discreto no relance, só quando há algum
// (barra.js). Antes era uma seção fixa da aba Mundo, e um erro trocava a aba.
function renderViolations(violations) {
  if (window.Barra) window.Barra.avisos(violations || []);
}

function scrollDown() { const h = document.getElementById('chat-history'); h.scrollTop = h.scrollHeight; }
function setInputDisabled(d) { document.getElementById('chat-input').disabled = d; document.getElementById('send-btn').disabled = d; document.getElementById('sug-abrir').disabled = d; }

// ═══════════════════════════════════════
//  Sidebar (desenhada por barra.js)
// ═══════════════════════════════════════
function applyCampaignConfig(cfg) {
  if (!cfg) return;
  window._campaignConfig = cfg;
  const pt = document.getElementById('sb-relance');
  if (pt) pt.setAttribute('aria-label', `De relance: ${cfg.party_label || 'o grupo'}`);
}

function renderTurnTracker(cs) {
  const tracker = document.getElementById('turn-tracker');
  if (!tracker) return;
  if (!cs || !cs.is_active || !cs.initiative_order || !cs.initiative_order.length) { tracker.classList.add('hidden'); return; }

  tracker.classList.remove('hidden');
  const roundEl = document.getElementById('tt-round');
  if (roundEl) roundEl.textContent = `Rodada ${cs.round || 1}`;

  const cards = document.getElementById('tt-cards');
  if (!cards) return;

  const order = cs.initiative_order;
  const idx   = cs.current_turn_index ?? 0;

  cards.innerHTML = order.map((name, i) => {
    const isActive = i === idx;
    const isPast   = i < idx;
    return `<div class="tt-card ${isActive ? 'tt-active' : ''} ${isPast ? 'tt-past' : ''}" title="${escapeHtml(name)}">
      <span class="tt-card-name">${escapeHtml(name)}</span>
      ${isActive ? '<span style="color:var(--ink-sys);margin-left:5px;">▶</span>' : ''}
    </div>`;
  }).join('');
}

async function refreshMemory() {
  try {
    const res = await authFetch(`${API}/api/memory`);
    // O authFetch já decide sozinho se a sessão morreu (e redireciona).
    // Limpar os tokens aqui derrubava quem só tinha perdido a corrida de
    // renovação, ou quem levou um 401 do próprio endpoint.
    if (res.status === 401) return;
    const mem = await res.json();
    if (mem.campaign_config) applyCampaignConfig(mem.campaign_config);
    renderMemory(mem);
    window.Rapida?.estado(mem.rapida, mem.campaign_type);
  } catch (_) { }
}

function _romano(n) {
  const tabela = [[1000, 'M'], [900, 'CM'], [500, 'D'], [400, 'CD'], [100, 'C'], [90, 'XC'],
                  [50, 'L'], [40, 'XL'], [10, 'X'], [9, 'IX'], [5, 'V'], [4, 'IV'], [1, 'I']];
  let s = '';
  for (const [v, r] of tabela) while (n >= v) { s += r; n -= v; }
  return s || String(n);
}

// Um capítulo novo: a casa sextavada com o número gira até o meio da mesa, com
// o título embaixo (o do diário, se o mestre já escreveu; senão, o lugar).
// Clicar tira antes. Sem animações, nada: o capítulo já aparece na barra.
function anunciarCapitulo(mem) {
  if (typeof animacoesLigadas === 'function' && !animacoesLigadas()) return;
  const area = document.getElementById('chat-area');
  if (!area) return;
  document.querySelector('.capitulo-novo')?.remove();
  const n = Number(mem.chapter) || 1;
  const titulo = (mem.diary || []).filter(d => Number(d.chapter) === n).map(d => d.title).find(Boolean)
              || mem.current_location || '';
  const cartao = document.createElement('div');
  cartao.className = 'capitulo-novo';
  cartao.setAttribute('role', 'status');
  cartao.innerHTML = `<div class="capitulo-novo-peca">
      <div class="capitulo-novo-casa">
        <span class="capitulo-novo-rotulo">Capítulo</span>
        <span class="capitulo-novo-num">${_romano(n)}</span>
      </div>
      ${titulo ? `<div class="capitulo-novo-titulo">${escapeHtml(titulo)}</div>` : ''}
    </div>`;
  cartao.addEventListener('click', () => cartao.remove());
  cartao.addEventListener('animationend', (e) => { if (e.target === cartao) cartao.remove(); });
  area.appendChild(cartao);
  if (window.Anim) setTimeout(() => {
    if (!cartao.isConnected) return;
    const c = window.Anim.centro(cartao.querySelector('.capitulo-novo-casa'));
    window.Anim.explodir(c.x, c.y, { n: 34, forca: 420, g: 160, vida: 1.6, vento: 50, tam: 12, raio: 70 });
  }, 720);
}

function renderMemory(mem) {
  // Normaliza campos que podem faltar em dados antigos/parciais — sem isso,
  // um Object.keys(undefined) abortaria toda a renderização da sidebar.
  mem.quest_flags = mem.quest_flags || {};
  mem.party       = mem.party       || [];
  mem.characters  = mem.characters  || [];
  mem.diary       = mem.diary       || [];
  mem.locations   = mem.locations   || [];
  mem.events      = mem.events      || [];
  // Capítulo novo: a casa dele chega (anunciarCapitulo). Só quando sobe durante
  // o jogo, não na primeira carga.
  const capituloAntes = window._lastMem ? Number(window._lastMem.chapter) || 1 : null;
  if (capituloAntes !== null && (Number(mem.chapter) || 1) > capituloAntes) anunciarCapitulo(mem);
  window._lastMem = mem;

  renderTurnTracker(mem.combat_state);

  const isDnd = mem.dnd_mode === true || mem.campaign_type === 'dnd';
  const diceTrayBtn = document.getElementById('dice-tray-btn');
  if (diceTrayBtn) {
    diceTrayBtn.style.display = isDnd ? '' : 'none';
    const tray = document.getElementById('dice-tray');
    // A bandeja que abre sozinha (o mestre pedindo o d20) precisa saber que
    // esta campanha não rola dado nenhum.
    if (tray) tray.dataset.semDnd = isDnd ? '0' : '1';
    if (!isDnd && tray && !tray.classList.contains('hidden')) tray.classList.add('hidden');
  }

  // O relance e os atalhos da barra (e a faixa e a barra de baixo no celular).
  if (window.Barra) window.Barra.render(mem);

  // As telas (combate, nível, loja) decidem sozinhas se aparecem — mas pela
  // fila abaixo, uma de cada vez.
  sincronizarTelas();
}

// ── Fila das telas ──────────────────────────────────────────────────────────
// Cada tela pergunta ao servidor "devo aparecer?" e decide sozinha. O que elas
// não sabiam era que as outras existiam: os três sync() rodavam em paralelo, e
// ao carregar a página parado numa forja com uma escolha de nível pendente as
// duas telas abriam juntas, uma empilhada na outra.
//
// Agora rodam em SÉRIE e nesta ordem de prioridade: combate, nível, grimório,
// descanso, loja. O grimório vem logo depois do nível porque é o nível novo
// que abre vaga de magia. A de nível vem antes da loja porque a escolha muda a compra — um ponto
// em Força muda a carga que cabe na mochila. O descanso vem antes da loja
// porque é o mestre que o abre, no meio da cena, e a loja é só um lugar onde o
// grupo por acaso está parado. Cada tela também se recusa a abrir sozinha
// por cima de outra já aberta; quando uma fecha, ela dispara 'rpg:tela-fechou'
// e a fila roda de novo, dando a vez para quem esperava.
//
// Em série também porque refreshMemory() costuma ser chamado duas vezes seguidas
// (resultado de ferramenta e fim do turno): sem a fila, duas rodadas corriam
// ao mesmo tempo e competiam pela mesma decisão.
let _filaTelas = Promise.resolve();
function sincronizarTelas() {
  const rodada = async () => {
    try { if (window.Combat)  await window.Combat.sync();  } catch (_) {}
    try { if (window.LevelUp) await window.LevelUp.sync(); } catch (_) {}
    try { if (window.Grimoire) await window.Grimoire.sync(); } catch (_) {}
    // O saque vem logo depois do nível e do grimório (a Força nova muda a
    // carga que cabe) e antes do descanso (o espólio se recolhe antes de
    // acampar).
    try { if (window.Loot)    await window.Loot.sync();    } catch (_) {}
    try { if (window.Rest)    await window.Rest.sync();    } catch (_) {}
    try { if (window.Shop)    await window.Shop.sync();    } catch (_) {}
    // A Mochila não abre sozinha: aberta, só redesenha com o que mudou.
    try { if (window.Inventory) await window.Inventory.sync(); } catch (_) {}
    // A ficha do herói também: aberta, mostra o dano, o XP e o item na hora.
    try { if (window.Herois) await window.Herois.sync(); } catch (_) {}
    // E a visão geral do grupo, pelo mesmo motivo.
    try { if (window.Grupo)  await window.Grupo.sync();  } catch (_) {}
    // E o diário: a entrada que o mestre acabou de escrever aparece na página.
    try { if (window.Diario) await window.Diario.sync(); } catch (_) {}
    try { if (window.Elenco) await window.Elenco.sync(); } catch (_) {}
    try { if (window.Relacoes) await window.Relacoes.sync(); } catch (_) {}
    try { if (window.Mundo) await window.Mundo.sync(); } catch (_) {}
  };
  _filaTelas = _filaTelas.then(rodada, rodada);
  return _filaTelas;
}
window.sincronizarTelas = sincronizarTelas;
window.addEventListener('rpg:tela-fechou', () => { sincronizarTelas(); });

// ── Altura das pílulas no mobile ────────────────────────────────────────────
// As pílulas de "voltar à tela" (combate, loja, nível) ficam no canto de baixo.
// No mobile o espaço abaixo do campo de mensagem é da barra do sistema — o
// #input-area tem padding-bottom largo de propósito para ela —, e a pílula
// caía por cima da dica "Digite / para ver os comandos".
//
// A posição é MEDIDA, não fixada no CSS: o bloco de entrada cresce para cima
// quando a bandeja de dados abre, e um valor fixo deixaria a pílula por cima
// dos dados. No desktop a variável some e vale o padrão do CSS (20px).
const _MOBILE_PILULAS = window.matchMedia('(max-width: 900px)');
function posicionarPilulas() {
  const raiz = document.documentElement;
  const area = document.getElementById('input-area');
  if (!_MOBILE_PILULAS.matches || !area) {
    raiz.style.removeProperty('--pilula-base');
    return;
  }
  let topo = area.getBoundingClientRect().top;
  // O menu de comandos (ao digitar "/") é position:absolute e flutua ACIMA do
  // bloco de entrada, então não entra na altura dele. Aberto, a pílula sobe
  // acima do menu — senão, levantá-la só trocaria qual coisa ela cobre.
  const menu = document.getElementById('cmd-menu');
  if (menu && !menu.classList.contains('hidden') && menu.offsetHeight > 0) {
    topo = Math.min(topo, menu.getBoundingClientRect().top);
  }
  // A lista de sugestões flutua do mesmo jeito.
  const sug = document.getElementById('sug-painel');
  if (sug && sug.offsetHeight > 0) topo = Math.min(topo, sug.getBoundingClientRect().top);
  // 12px de folga acima do que estiver mais alto.
  const base = Math.max(20, Math.round(window.innerHeight - topo + 12));
  raiz.style.setProperty('--pilula-base', `${base}px`);
}
window.posicionarPilulas = posicionarPilulas;
window.addEventListener('resize', posicionarPilulas);
if (_MOBILE_PILULAS.addEventListener) _MOBILE_PILULAS.addEventListener('change', posicionarPilulas);

// ── Empilhamento das pílulas ────────────────────────────────────────────────
// Várias pílulas podem estar visíveis ao mesmo tempo no mesmo canto. O
// empilhamento era CSS de irmão (#cbt-reopen:not(.hidden) ~ #shp-reopen...),
// uma regra por combinação: com três pílulas eram três regras, com a quarta
// (descanso) seriam sete. Aqui cada pílula visível recebe a sua posição na
// pilha e o CSS só multiplica — a ordem é esta lista, não a ordem do DOM.
const _PILULAS = ['cbt-reopen', 'shp-reopen', 'lvl-reopen', 'grm-reopen', 'lot-reopen', 'rst-reopen'];
function empilharPilulas() {
  let ordem = 0;
  for (const id of _PILULAS) {
    const el = document.getElementById(id);
    if (!el) continue;
    if (el.classList.contains('hidden')) el.style.removeProperty('--pilula-ordem');
    else el.style.setProperty('--pilula-ordem', String(ordem++));
  }
}
window.empilharPilulas = empilharPilulas;

document.addEventListener('DOMContentLoaded', () => {
  empilharPilulas();
  // Cada tela mostra e esconde a própria pílula trocando a classe `hidden`.
  // Observar a classe é o que deixa as telas sem saber umas das outras.
  new MutationObserver(empilharPilulas).observe(document.body, {
    childList: true, subtree: true, attributes: true, attributeFilter: ['class'],
  });
});

document.addEventListener('DOMContentLoaded', () => {
  posicionarPilulas();
  if (!('ResizeObserver' in window)) return;
  // Bandeja de dados abrindo/fechando, textarea crescendo e o menu de comandos
  // aparecendo mudam alturas sem mudar a janela: só um observador de tamanho vê.
  // A barra de baixo do celular entra na conta porque nasce vazia e ganha
  // altura quando a barra lateral desenha os botões, empurrando o campo para
  // cima: sem observá-la, a pílula ficava com a medida antiga, por cima dele.
  const obs = new ResizeObserver(posicionarPilulas);
  ['input-area', 'cmd-menu', 'sug-painel', 'barra-inferior'].forEach(id => {
    const el = document.getElementById(id);
    if (el) obs.observe(el);
  });
});

// Editor do estado do mundo: capítulo, LOCAL atual, CENA atual e resumo.
// Permite corrigir manualmente o local/cena caso o agente esqueça de chamar
// update_world_state numa transição (ex.: floresta → praia).
function openWorldEdit() {
  const m = window._lastMem || {};
  openEditModal('world', 'current_location', {
    chapter:          m.chapter || 1,
    current_location: m.current_location || '',
    current_scene:    m.current_scene || '',
    story_summary:    m.story_summary || '',
  });
}

async function openSummaryEdit() {
  // Reaproveita o editor completo do mundo (inclui local/cena/resumo).
  openWorldEdit();
}

// A rota devolve o próprio arquivo .md. Ler a resposta como JSON quebrava
// antes de qualquer coisa acontecer, e o botão não exportava nada.
async function exportDiary() {
  try {
    const res = await authFetch(`${API}/api/diary/export`, { method: 'POST' });
    if (!res.ok) throw new Error(String(res.status));
    const blob = await res.blob();
    const nome = ((res.headers.get('Content-Disposition') || '').match(/filename="?([^";]+)"?/) || [])[1]
      || 'diario.md';
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = nome;
    document.body.appendChild(a);
    a.click();
    a.remove();
    setTimeout(() => URL.revokeObjectURL(url), 1000);
    showToast('Diário exportado: ' + nome);
  } catch (_) {
    showToast('Não foi possível exportar o diário.');
  }
}

// ═══════════════════════════════════════
//  Dados D&D do editor — só rótulos. Números de regra vêm de Regras
//  (/api/dnd/regras), que é o motor.
// ═══════════════════════════════════════
const GAME_CLASS_DATA = {
  bárbaro:     { label:'Bárbaro' },
  guerreiro:   { label:'Guerreiro' },
  paladino:    { label:'Paladino' },
  patrulheiro: { label:'Patrulheiro' },
  bardo:       { label:'Bardo' },
  clérigo:     { label:'Clérigo' },
  druida:      { label:'Druida' },
  monge:       { label:'Monge' },
  ladino:      { label:'Ladino' },
  mago:        { label:'Mago' },
  feiticeiro:  { label:'Feiticeiro' },
  bruxo:       { label:'Bruxo' },
  npc:         { label:'NPC' },
};

const GAME_RACES = [
  'humano','elfo','anão','halfling','draconato','gnomo','meio-elfo','meio-orc','tiferino'
];

// Limite de magias, XP e proficiência: os do motor, lidos de Regras. As
// tabelas copiadas aqui já discordavam dele (ver test_regras_e_editores).
function getSpellLimit(classe, nivel) {
  return Regras.limiteDeMagias(classe, nivel);
}
function gameXpForNextLevel(nivel) {
  return Regras.xpProximo(nivel);
}
function gameProfForLevel(nivel) {
  return Regras.proficiencia(nivel);
}
function gameFiltros(maximo) {
  return Oficina.filtrosDeCirculo(_gameHabState._spellLevelFilter, maximo, v => `gameSetSpellLvlFilter(${v})`);
}
// Truques e magias que a ficha já tem, para comparar com o limite da classe.
function gameContaMagias() {
  const conta = (f) => (_editCtx?.data?.habilidades || []).filter(h => typeof h.nivel_magia === 'number' && f(h.nivel_magia)).length;
  return { truques: conta(n => n === 0), magias: conta(n => n > 0) };
}
function gameLinhaDaFicha(h, fim = '') {
  return `<div><b>${escapeHtml(h.nome || '')}</b>${h.dado ? Oficina.marca(escapeHtml(h.dado)) : ''}${h.custo_mana > 0 ? Oficina.marca(`${h.custo_mana} mana`, 'mana') : ''}${fim}</div>`;
}

// Troca o filtro de nível, atualiza os botões visualmente e busca
function gameSetSpellLvlFilter(val) {
  if (!_gameHabState) return;
  _gameHabState._spellLevelFilter = val;
  _gameHabState._spellResults     = [];
  // Só os botões do filtro: redesenhar tudo tiraria o foco da busca.
  const { classe, nivel } = _gameGetSheet();
  const btnsEl = document.getElementById('game-lvl-btns');
  if (btnsEl) btnsEl.innerHTML = gameFiltros(gameMaxSpellLevel(nivel, classe));
  gameDoSpellSearch();
}

function gameOnLevelChange(val) {
  const prof = gameProfForLevel(val);
  const profEl = document.getElementById('ef-sheet_proficiencia');
  if (profEl) profEl.value = String(prof);
  // Atualiza nível nas buscas e recarrega habilidades/magias
  if (_gameHabState) {
    _gameHabState._classFeatures = [];
    _gameHabState._spellResults  = [];
    _gameHabState._featLoading   = false;
    _gameHabState._spellLoading  = false;
    gameRefreshHabSection();
  }
}

function gameOnClassChange(val) {
  if (!_gameHabState) return;
  const isCaster = GAME_CASTER_CLASSES.has((val || '').toLowerCase().trim());
  _gameHabState._isCaster        = isCaster;
  _gameHabState._habTab          = isCaster ? 'spells' : 'feats';
  _gameHabState._classFeatures   = [];
  _gameHabState._spellResults    = [];
  _gameHabState._spellLevelFilter = null;
  _gameHabState._spellQuery      = '';
  _gameHabState._featLoading     = false;
  _gameHabState._spellLoading    = false;
  gameRefreshHabSection();
}

// ── Level-Up ─────────────────────────────────────────────────────────────────

async function gameLevelUpClick(event, charKey, type, idx) {
  event.stopPropagation();
  // O dado de vida vem do motor; sem esperar por ele o aviso dizia "1d?".
  await Regras.carregar();
  document.getElementById('levelup-popup')?.remove();

  const data = type === 'party'
    ? window._lastMem?.party?.[idx]
    : window._lastMem?.characters?.[idx];
  if (!data?.sheet) return;

  // O que este popup NÃO faz mais: calcular PV no navegador e gravar a ficha
  // pela rota de edição. Esse caminho pulava tudo que o grant_xp faz — as
  // habilidades da classe do nível novo, a mana, o contador de incremento de
  // atributo — e usava a média do dado enquanto o motor rola. Agora o botão
  // só confirma; quem sobe o nível é o motor, e as escolhas abrem na tela de
  // nível. Por isso o popup não promete número nenhum que ele não controla.
  const sheet     = data.sheet;
  const novoNivel = (sheet.nivel || 1) + 1;
  const classeKey = (sheet.classe || 'guerreiro').toLowerCase();
  const dado      = Regras.dadoDeVida(classeKey);
  const novaProf  = gameProfForLevel(novoNivel);
  const profMudou = novaProf !== gameProfForLevel(sheet.nivel || 1);
  const isCaster  = GAME_CASTER_CLASSES.has(classeKey);
  const nomeJs    = (data.name || '').replace(/\\/g, '\\\\').replace(/'/g, "\\'");

  const popup = document.createElement('div');
  popup.id = 'levelup-popup';
  popup.className = 'aviso-fundo';
  popup.innerHTML = `
    <div class="aviso aviso-nivel" role="dialog" aria-modal="true" aria-labelledby="levelup-popup-titulo">
      <div class="aviso-selo" aria-hidden="true"><b>${novoNivel}</b></div>
      <div class="aviso-titulo" id="levelup-popup-titulo">${escapeHtml(data.name)} chega ao nível ${novoNivel}</div>
      <ul class="aviso-ganhos">
        <li><b>Vida máxima</b><span>${dado ? `1d${dado} + CON` : 'dado de vida + CON'}<small>rolado na confirmação</small></span></li>
        ${profMudou ? `<li><b>Proficiência</b><span>+${novaProf}</span></li>` : ''}
        <li><b>Habilidades da classe</b><span>as do nível ${novoNivel}</span></li>
        ${isCaster ? '<li><b>Mana</b><span>a do novo nível</span></li>' : ''}
      </ul>
      <p class="aviso-nota">Se houver estilo, arquétipo ou incremento de atributo para escolher, a
        <strong>tela de nível</strong> abre em seguida.${isCaster ? ' As magias novas esperam no <strong>Grimório</strong>.' : ''}</p>
      <div class="aviso-botoes">
        <button type="button" class="btn-ghost" onclick="document.getElementById('levelup-popup').remove()">Agora não</button>
        <button type="button" class="btn-save" id="levelup-popup-confirmar" onclick="gameConfirmLevelUp('${nomeJs}')">Subir de nível</button>
      </div>
      <button type="button" class="aviso-link"
        onclick="document.getElementById('levelup-popup').remove();openEditModal('${type === 'party' ? 'character' : type}','${charKey}',window._lastMem.${type === 'party' ? 'party' : 'characters'}[${idx}])">Editar a ficha completa</button>
    </div>`;

  document.body.appendChild(popup);
  popup.addEventListener('click', e => { if (e.target === popup) popup.remove(); });
  popup.addEventListener('keydown', e => { if (e.key === 'Escape') popup.remove(); });
  document.getElementById('levelup-popup-confirmar').focus();
}

// Confirma a subida pelo MOTOR. Antes: PUT da ficha inteira com nível, PV e
// proficiência calculados aqui, seguido do modal de edição aberto por cima.
// Agora: levelup_action('subir') → grant_xp com o XP que a ficha já tem, e a
// tela de nível abre no personagem — sem segundo modal competindo com ela.
async function gameConfirmLevelUp(nome) {
  document.getElementById('levelup-popup')?.remove();
  if (window.LevelUp && typeof window.LevelUp._subir === 'function') {
    await window.LevelUp._subir(nome);
  } else {
    await showAlert('Erro', 'A tela de nível não carregou. Recarregue a página.', 'danger');
  }
}

const GAME_STATUS_OPTS = [
  'vivo','morto','ferido','desaparecido','preso','aliado','inimigo','exilado'
];

// ═══════════════════════════════════════
//  Modal de edição — Habilidades & Magias
// ═══════════════════════════════════════
const GAME_CASTER_CLASSES = new Set([
  'mago','feiticeiro','bruxo','clérigo','druida','bardo','paladino','patrulheiro'
]);

// Círculo máximo por tipo de conjurador (meio-conjurador não segue o nível ÷ 2).
function gameMaxSpellLevel(nivel, classe) {
  return Regras.circuloMaximo(classe, nivel);
}

let _gameHabState = null;

// Lê classe e nível do formulário (pode ter sido alterado pelo user antes de buscar)
function _gameGetSheet() {
  const classeEl = document.getElementById('ef-sheet_classe');
  const nivelEl  = document.getElementById('ef-sheet_nivel');
  const classe   = (classeEl?.value || _editCtx?.data?.sheet?.classe || 'guerreiro').toLowerCase().trim();
  const nivel    = parseInt(nivelEl?.value) || parseInt(_editCtx?.data?.sheet?.nivel) || 1;
  return { classe, nivel };
}

function gameRefreshHabSection() {
  const el = document.getElementById('game-hab-section');
  if (el) el.innerHTML = gameBuildHabSection();
}

function gameSetHabTab(tab) {
  if (!_gameHabState) return;
  _gameHabState._habTab = tab;
  if (tab === 'feats' && !_gameHabState._classFeatures?.length && !_gameHabState._featLoading) {
    _gameHabState._featLoading = true;
    gameLoadClassFeatures();
  }
  if (tab === 'spells' && !_gameHabState._spellResults?.length && !_gameHabState._spellLoading) {
    gameDoSpellSearch();
  }
  gameRefreshHabSection();
}

const _gameSpellTimer = {};
function gameTriggerSpellSearch() {
  clearTimeout(_gameSpellTimer[0]);
  _gameSpellTimer[0] = setTimeout(() => gameDoSpellSearch(), 420);
}

async function gameDoSpellSearch() {
  if (!_gameHabState) return;
  const { classe, nivel } = _gameGetSheet();
  const maxLevel = gameMaxSpellLevel(nivel, classe);
  const q = (_gameHabState._spellQuery || '').trim();
  _gameHabState._spellLoading = true;
  const panelEl = document.getElementById('game-spell-panel');
  if (panelEl) panelEl.innerHTML = gameBuildSpellPanelList();
  else gameRefreshHabSection();
  try {
    const params = new URLSearchParams({ class: classe, max_level: maxLevel });
    if (q) params.set('q', q);
    const lvlF = _gameHabState._spellLevelFilter;
    if (lvlF !== null && lvlF !== undefined) params.set('spell_level', lvlF);
    const res  = await authFetch(`${API}/api/dnd/class-spells?${params}`);
    const data = await res.json();
    _gameHabState._spellResults = data.spells || [];
  } catch(_) {
    _gameHabState._spellResults = [];
  }
  _gameHabState._spellLoading = false;
  const el2 = document.getElementById('game-spell-panel');
  if (el2) el2.innerHTML = gameBuildSpellPanelList();
  else gameRefreshHabSection();
}

async function gameLoadClassFeatures() {
  if (!_gameHabState) return;
  const { classe, nivel } = _gameGetSheet();
  _gameHabState._featLoading = true;
  const el = document.getElementById('game-feat-panel');
  if (el) el.innerHTML = gameBuildFeatPanelList();
  else gameRefreshHabSection();
  try {
    const res  = await authFetch(`${API}/api/dnd/class-features?class=${encodeURIComponent(classe)}&level=${nivel}`);
    const data = await res.json();
    _gameHabState._classFeatures = data.features || [];
  } catch(_) { _gameHabState._classFeatures = []; }
  _gameHabState._featLoading = false;
  const el2 = document.getElementById('game-feat-panel');
  if (el2) el2.innerHTML = gameBuildFeatPanelList();
  else gameRefreshHabSection();
}

function gameAddSpell(spell) {
  if (!_editCtx?.data) return;
  _editCtx.data.habilidades = _editCtx.data.habilidades || [];
  if (!_editCtx.data.habilidades.some(h => h.nome.toLowerCase() === spell.nome.toLowerCase())) {
    _editCtx.data.habilidades.push({
      nome:        spell.nome,
      descricao:   [spell.escola?`[${spell.escola}${spell.ritual?' (ritual)':''}${spell.concentracao?' (conc.)':''}]`:'', spell.descricao||''].filter(Boolean).join(' '),
      custo_mana:  spell.custo_mana ?? 0,
      dado:        spell.dado || '',
      nivel_magia: spell.nivel_magia ?? 0,
    });
  }
  gameRefreshHabSection();
}

function gameAddFeat(feat) {
  if (!_editCtx?.data) return;
  _editCtx.data.habilidades = _editCtx.data.habilidades || [];
  if (!_editCtx.data.habilidades.some(h => h.nome.toLowerCase() === feat.nome.toLowerCase())) {
    _editCtx.data.habilidades.push({ nome: feat.nome, descricao: feat.descricao||'', custo_mana: feat.custo_mana||0, dado: feat.dado||'' });
  }
  gameRefreshHabSection();
}

function gameRemoveAbility(j) {
  if (!_editCtx?.data?.habilidades) return;
  _editCtx.data.habilidades.splice(j, 1);
  gameRefreshHabSection();
}

// Renderiza apenas a lista de resultados do painel de magias (atualização parcial)
function gameBuildSpellPanelList() {
  if (!_gameHabState) return '';
  const habs = _editCtx?.data?.habilidades || [];
  const { classe, nivel } = _gameGetSheet();
  const limite  = _editCtx?.data?.freeMode ? null : getSpellLimit(classe, nivel);
  const { truques, magias } = gameContaMagias();
  const linha = (sp) => {
    const ja = habs.some(h => h.nome.toLowerCase() === sp.nome.toLowerCase());
    const noLimite = !ja && limite && (sp.nivel_magia === 0 ? truques >= limite.maxCantrips : magias >= limite.maxSpells);
    _habInfoRegistry.push(ja || noLimite ? null : () => { gameAddSpell(sp); fecharHabInfo(); });
    return Oficina.linhaDeMagia(sp, { ja, limite: noLimite, ver: _habInfoRegistry.length - 1 });
  };
  return Oficina.listaDeMagias(_gameHabState._spellResults || [], linha, {
    carregando: _gameHabState._spellLoading,
    agrupar: !(_gameHabState._spellQuery || '').trim() && _gameHabState._spellLevelFilter === null });
}

// Renderiza apenas a lista de resultados do painel de feats
function gameBuildFeatPanelList() {
  if (!_gameHabState) return '';
  if (_gameHabState._featLoading) return Oficina.nota('Carregando habilidades de classe...');
  const feats = _gameHabState._classFeatures || [];
  const habs  = _editCtx?.data?.habilidades || [];
  const { classe, nivel } = _gameGetSheet();
  if (!feats.length) return Oficina.nota(`Nenhuma habilidade encontrada para ${escapeHtml(classe)} no nível ${nivel}.`);
  return feats.map(f => {
    const ja = habs.some(h => h.nome.toLowerCase() === f.nome.toLowerCase());
    _habInfoRegistry.push(ja ? null : () => { gameAddFeat(f); fecharHabInfo(); });
    return Oficina.linhaDeHabilidade(f, { ja, ver: _habInfoRegistry.length - 1 });
  }).join('');
}

function gameBuildHabSection() {
  if (!_gameHabState || !_editCtx?.data?.sheet) return '';
  const habs = _editCtx.data.habilidades || [];
  const { classe, nivel } = _gameGetSheet();
  // Usa _isCaster fixo (definido na inicialização) para que a aba Magias
  // apareça corretamente no primeiro render, antes do DOM estar disponível.
  // Quando a classe muda via select, gameOnClassChange() atualiza _isCaster.
  const conjura = _gameHabState._isCaster ?? GAME_CASTER_CLASSES.has(classe);
  let aba = _gameHabState._habTab || 'feats';
  if (aba === 'spells' && !conjura) aba = 'feats';

  // Auto-carrega a aba ativa na primeira renderização
  if (aba === 'feats' && !_gameHabState._classFeatures?.length && !_gameHabState._featLoading) {
    _gameHabState._featLoading = true;
    setTimeout(() => gameLoadClassFeatures(), 20);
  }
  if (aba === 'spells' && !_gameHabState._spellResults?.length && !_gameHabState._spellLoading) {
    _gameHabState._spellLoading = true;
    setTimeout(() => gameDoSpellSearch(), 20);
  }

  const maximo = gameMaxSpellLevel(nivel, classe);
  const { truques, magias } = gameContaMagias();
  const busca = aba === 'feats'
    ? `<p class="of-escopo">Habilidades de ${escapeHtml(classe)} até o nível ${nivel}</p>
       <div class="ed-search-results-list" id="game-feat-panel">${gameBuildFeatPanelList()}</div>`
    : Oficina.buscaDeMagias({
        escopo: `Magias de ${escapeHtml(classe)} até o ${maximo}º círculo`,
        cota: Oficina.cota(getSpellLimit(classe, nivel), truques, magias),
        filtros: `<div id="game-lvl-btns">${gameFiltros(maximo)}</div>`,
        id: 'game-spell-q', consulta: _gameHabState._spellQuery || '', idLista: 'game-spell-panel',
        digitar: '_gameHabState._spellQuery=this.value;gameTriggerSpellSearch()', buscar: 'gameDoSpellSearch()',
        lista: gameBuildSpellPanelList() });

  const naFicha = habs.length
    ? `<div class="of-tenho">${habs.map((h, j) => gameLinhaDaFicha(h, Oficina.xis(`gameRemoveAbility(${j})`, 'Tirar da ficha'))).join('')}</div>`
    : Oficina.nota('Nenhuma habilidade na ficha.');
  return Oficina.painel('varinha', 'Habilidades e magias', `
    ${Oficina.abas([['feats', 'Habilidades', "gameSetHabTab('feats')"], conjura && ['spells', 'Magias', "gameSetHabTab('spells')"]].filter(Boolean), aba)}
    ${busca}<h4 class="of-sub of-sub-ficha">Na ficha</h4>${naFicha}`);
}

// Habilidades e magias de uma ficha em jogo: só a lista, com os atalhos para
// as telas que as mudam. A busca e o "Adicionar" do editor aprendiam magia
// sem passar pelo learn_spell.
function gameHabSomenteLeitura(data, conjura, nomeJs) {
  const habs = data.habilidades || [];
  return Oficina.painel('varinha', 'Habilidades e magias',
    habs.length ? `<div class="of-tenho">${habs.map(h => gameLinhaDaFicha(h)).join('')}</div>` : Oficina.nota('Nenhuma habilidade.'),
    { extra: `<span class="of-acoes">${conjura ? `<button type="button" class="of-mais" onclick="gameAbrirTela('grimorio','${nomeJs}')">Abrir Grimório</button>` : ''}
        <button type="button" class="of-mais" onclick="gameAbrirTela('nivel','${nomeJs}')">Abrir tela de nível</button></span>` });
}

// ═══════════════════════════════════════
//  Modal de edição
// ═══════════════════════════════════════
let _editCtx = null;
// Estado de busca de monstro no modal de edição do jogo
let _gameMonsterState = { query: '', results: [], loading: false };
let _gameMonsterTimer = null;

function gameSearchMonster(query) {
  _gameMonsterState.query = query;
  clearTimeout(_gameMonsterTimer);
  if (!query || query.length < 2) {
    _gameMonsterState.results = [];
    gameRefreshMonsterSearch();
    return;
  }
  _gameMonsterState.loading = true;
  gameRefreshMonsterSearch();
  _gameMonsterTimer = setTimeout(async () => {
    try {
      const res  = await authFetch(`${API}/api/dnd/monsters/search?q=${encodeURIComponent(query)}`);
      const data = await res.json();
      _gameMonsterState.results = data.ok ? (data.monsters || []) : [];
    } catch { _gameMonsterState.results = []; }
    _gameMonsterState.loading = false;
    gameRefreshMonsterSearch();
  }, 400);
}

function gameRefreshMonsterSearch() {
  const el = document.getElementById('game-monster-results');
  if (el) el.innerHTML = Oficina.monstros({ _monsterLoading: _gameMonsterState.loading, _monsterResults: _gameMonsterState.results }, m => `gameApplyMonster(${m})`);
}

function gameApplyMonster(monster) {
  if (!_editCtx?.data?.sheet) return;
  const s = _editCtx.data.sheet;
  s.forca        = monster.forca;
  s.destreza     = monster.destreza;
  s.constituicao = monster.constituicao;
  s.inteligencia = monster.inteligencia;
  s.sabedoria    = monster.sabedoria;
  s.carisma      = monster.carisma;
  s.vida_atual   = monster.vida;
  s.vida_max     = monster.vida;
  s.ca           = monster.ca;
  s.cr           = monster.cr;
  s.raca         = monster.nome.toLowerCase();
  if (!s.equipamentos) s.equipamentos = {};
  s.equipamentos.arma_principal  = monster.arma_principal  || '';
  s.equipamentos.arma_secundaria = monster.arma_secundaria || null;
  // Limpa busca e re-renderiza o formulário
  _gameMonsterState = { query: '', results: [], loading: false };
  document.getElementById('edit-body').innerHTML = buildEditFields('character', _editCtx.data);
}

// Como cada registro se apresenta na placa do editor.
const EDITOR = {
  character: { tipo: 'Personagem', novo: 'Novo personagem' },
  party:     { tipo: 'Grupo', novo: 'Alguém novo no grupo' },
  location:  { tipo: 'Local', novo: 'Novo local' },
  flag:      { tipo: 'Observação do mestre', novo: 'Nova observação', icone: 'rolo' },
  event:     { tipo: 'Acontecimento', novo: 'Novo acontecimento', icone: 'rolo' },
  diary:     { tipo: 'Diário', novo: 'Nova página', icone: 'livro' },
  world:     { tipo: 'Estado do mundo', titulo: 'Onde a história está agora', icone: 'alfinete' },
};

// O disco da placa: o rosto de quem se edita, o desenho do lugar ou o ícone do
// registro. Muda enquanto se digita o nome.
function edicaoNoDisco(type, nome) {
  const disco = document.getElementById('edit-disco');
  const rosto = type === 'character' || type === 'party';
  const marca = rosto ? `r:${(nome || '').trim().toLowerCase()}` : type === 'location' ? `l:${Mesa.doLugar(nome)}` : type;
  if (disco.dataset.marca === marca) return;
  const letra = disco.textContent;
  disco.dataset.marca = marca;
  disco.classList.toggle('redondo', !rosto);
  disco.innerHTML = rosto ? Mesa.rosto(nome || '?') : Oficina.icone(type === 'location' ? Mesa.doLugar(nome) : EDITOR[type].icone, 32);
  const aberto = !document.getElementById('edit-overlay').classList.contains('hidden');
  if (aberto && (!rosto || disco.textContent !== letra)) window.Anim?.virarPeca(disco);
}

// A ficha D&D dentro do editor: as mesmas peças do Editar campanha, com os
// campos ef-sheet_* que getEditValues lê.
function gameFichaHtml(data) {
  const painel = Oficina.painel, campo = Oficina.campo;
  const s = data.sheet;
  const classe  = (s.classe || 'guerreiro').toLowerCase().trim();
  const raca    = (s.raca   || '').toLowerCase().trim();
  const npc     = classe === 'npc';
  const travado = gameFichaTravada(data);
  const conjura = GAME_CASTER_CLASSES.has(classe);
  const nomeJs  = escapeHtml((data.name || '').replace(/\\/g, '\\\\').replace(/'/g, "\\'"));
  const tela = (qual, rotulo) => `<button type="button" class="of-elo" onclick="gameAbrirTela('${qual}','${nomeJs}')">${rotulo}</button>`;
  const campos = (c, classe = '') => `<div class="of-campos ${classe}">${c.join('')}</div>`;

  const aviso = npc || _editCtx?.key === '__novo__' ? '' : `<div class="of-correcao${_editCtx?.correcao ? ' ligada' : ''}">
    <label class="of-caixa ed-correcao-toggle">
      <input type="checkbox" class="ed-correcao" ${_editCtx?.correcao ? 'checked' : ''} onchange="gameAlternarCorrecao(this.checked)">
      <span>Modo de correção (passa por cima das regras)</span></label>
    ${travado ? `<p class="ed-aviso-regras"><b>Ficha em jogo.</b> Nível, atributos, CA, equipamento, magias e escolhas de classe
      mudam pelas telas: ${tela('nivel', 'tela de nível')}, ${conjura ? `${tela('grimorio', 'Grimório')}, ` : ''}${tela('mochila', 'Mochila')}.
      Para corrigir um erro aqui, ative o Modo de correção.</p>` : ''}
    ${_editCtx?.correcao ? `<p class="ed-aviso-regras ed-aviso-correcao"><b>Modo de correção.</b> O que você mudar é gravado como está, sem passar pelas
      regras. Vida e mana atuais continuam limitadas ao máximo.</p>` : ''}</div>`;

  const classes = selField('sheet_classe', 'Classe', classe, Object.entries(GAME_CLASS_DATA).map(([k, v]) => ({ value: k, label: v.label })), { onchange: 'gameOnClassChange(this.value)' });
  const origem = campos(npc ? [
    classes,
    campo('Nível de desafio', `<input id="ef-sheet_cr" type="text" value="${escapeHtml((s.cr ?? '').toString())}" placeholder="1/4, 1, 5...">`),
    `<div class="of-campo inteiro"><input type="hidden" id="ef-sheet_raca" value="${escapeHtml(raca)}">
      <span class="cwc-label">Criatura do bestiário${raca ? `: <b>${escapeHtml(raca.charAt(0).toUpperCase() + raca.slice(1))}</b>` : ''}</span>
      <input type="text" placeholder="Buscar (em inglês: goblin, zombie...)" aria-label="Buscar criatura" oninput="gameSearchMonster(this.value)">
      <div id="game-monster-results" class="ed-search-results-list"></div></div>`,
  ] : [
    classes,
    selField('sheet_raca', 'Raça', raca || 'humano', GAME_RACES),
    selField('sheet_nivel', 'Nível', String(s.nivel ?? 1), Array.from({ length: 20 }, (_, i) => ({ value: String(i + 1), label: `Nível ${i + 1}` })), { onchange: 'gameOnLevelChange(this.value)' }),
    selField('sheet_proficiencia', 'Proficiência', String(s.proficiencia ?? 2), [2, 3, 4, 5, 6].map(n => ({ value: String(n), label: `+${n}` }))),
    numField('sheet_xp', 'Experiência', s.xp ?? 0, 0, 999999),
  ]);

  const mod = v => { const m = Math.floor(((parseInt(v) || 10) - 10) / 2); return (m >= 0 ? '+' : '') + m; };
  const atributos = `<div class="stat-grid">${[['forca', 'FOR'], ['destreza', 'DES'], ['constituicao', 'CON'], ['inteligencia', 'INT'], ['sabedoria', 'SAB'], ['carisma', 'CAR']].map(([id, sigla]) => `
    <div class="stat-cell"><label class="stat-cell-name" for="ef-sheet_${id}">${sigla}</label>
      <input id="ef-sheet_${id}" type="number" min="1" max="30" value="${parseInt(s[id] ?? 10) || 0}"
             oninput="const m=Math.floor(((parseInt(this.value)||10)-10)/2);this.nextElementSibling.textContent=(m>=0?'+':'')+m">
      <span class="stat-cell-mod">${mod(s[id] ?? 10)}</span></div>`).join('')}</div>`;

  const combate = campos([numField('sheet_vida_atual', 'Vida atual', s.vida_atual ?? 0, 0, 999), numField('sheet_mana_atual', 'Mana atual', s.mana_atual ?? 0, 0, 999)])
    + gameTrava(travado, campos([numField('sheet_vida_max', 'Vida máxima', s.vida_max ?? 0, 1, 999), numField('sheet_mana_max', 'Mana máxima', s.mana_max ?? 0, 0, 999), numField('sheet_ca', 'CA (defesa)', s.ca ?? 10, 1, 30)], 'tres'))
    + campos([numField('sheet_ds_suc', 'Testes contra a morte: sucessos', s.death_saves_sucessos ?? 0, 0, 3), numField('sheet_ds_fail', 'Testes contra a morte: falhas', s.death_saves_falhas ?? 0, 0, 3)]);

  const riqueza = campos([numField('sheet_ouro', 'Ouro', s.ouro ?? 0, 0, 999999), numField('sheet_prata', 'Prata', s.prata ?? 0, 0, 999999), numField('sheet_cobre', 'Cobre', s.cobre ?? 0, 0, 999999)], 'tres')
    + gameTrava(travado, campos(SLOTS_DE_EQUIPAMENTO.map(e => field('sheet_eq_' + e.slot, e.rotulo, s.equipamentos?.[e.slot] ?? '', 'input', { classe: '' }))));

  return `<div class="of-dnd">${aviso}
    <div class="of-col">
      ${gameTrava(travado, painel(npc ? 'pata' : 'escudo', npc ? 'A criatura' : 'Classe e origem', origem))}
      ${gameTrava(travado, painel('manobra', 'Atributos', atributos))}
      ${painel('espada', 'Combate', combate)}
    </div>
    <div class="of-col">
      ${painel('joia', 'Riqueza e equipamento', riqueza, { extra: travado ? `<button type="button" class="of-mais" onclick="gameAbrirTela('mochila','${nomeJs}')">Abrir Mochila</button>` : '' })}
      ${travado ? gameHabSomenteLeitura(data, conjura, nomeJs) : `<div id="game-hab-section">${gameBuildHabSection()}</div>`}
    </div></div>`;
}

async function openEditModal(type, key, data, index = null) {
  if (window.innerWidth <= 900) toggleSidebar(true);
  // As regras (limites de magia, círculo, XP) vêm do motor.
  if (type === 'character' && data && data.sheet) await Regras.carregar();
  _editCtx = { type, key, data, index, correcao: false };
  // Reinicia estado de busca de monstro
  _gameMonsterState = { query: '', results: [], loading: false };
  // Inicializa estado das abas de habilidades para personagens D&D
  if (type === 'character' && data.sheet) {
    const isCaster = GAME_CASTER_CLASSES.has((data.sheet.classe || '').toLowerCase());
    _gameHabState = {
      _isCaster:         isCaster,          // fixo na inicialização, não depende do DOM
      _habTab:           isCaster ? 'spells' : 'feats',
      _spellLevelFilter: null,
      _spellQuery:       '',
      _spellResults:     [],
      _spellLoading:     false,
      _classFeatures:    [],
      _featLoading:      false,
    };
  } else {
    _gameHabState = null;
  }
  const tela = EDITOR[type];
  // O que ainda não existe não tem nome nem o que apagar.
  const novo = key === '__novo__' || type === 'flag' && key === 'nova' || index === -1;
  document.getElementById('edit-type').textContent = tela.tipo;
  // O editor de mundo não tem name/title/summary: sem o título dele, caía no
  // `key` e mostrava "current_location", que é o nome do campo no JSON.
  document.getElementById('edit-name').textContent =
    tela.titulo || (novo ? tela.novo : data.name || data.title || data.summary || key || '—');
  document.getElementById('edit-body').innerHTML = buildEditFields(type, data);
  document.getElementById('edit-del-btn').classList.toggle('hidden', novo || type === 'world');
  edicaoNoDisco(type, data.name || '');
  const overlay = document.getElementById('edit-overlay');
  overlay.classList.toggle('of-pequena', type !== 'character');
  overlay.dataset.tipo = type;
  overlay.classList.remove('hidden');
  document.getElementById('edit-body').scrollTop = 0;
}

function closeEditModal() { document.getElementById('edit-overlay').classList.add('hidden'); _editCtx = null; }

function field(id, label, value, type = 'input', opts = {}) {
  const comum = `id="ef-${id}"${opts.dica ? ` placeholder="${opts.dica}"` : ''}${opts.aoDigitar ? ` oninput="${opts.aoDigitar}"` : ''}`;
  const classe = opts.classe ?? 'inteiro';
  if (type === 'select') {
    return Oficina.campo(label, `<select ${comum}>${(opts.options || []).map(o => `<option value="${o}" ${o === value ? 'selected' : ''}>${o}</option>`).join('')}</select>`, classe);
  }
  if (type === 'textarea') return Oficina.campo(label, `<textarea ${comum} rows="${opts.rows || 3}">${escapeHtml(value || '')}</textarea>`, classe);
  return Oficina.campo(label, `<input ${comum} type="text" value="${escapeHtml((value ?? '').toString())}">`, classe);
}

// Campo de lugar com sugestões dos locais conhecidos. Texto livre: o lugar
// pode ainda não ter sido salvo (o motor usa o nome gravado quando existe).
function lugarField(id, label, value, excluir) {
  const nomes = ((window._lastMem || {}).locations || [])
    .map(l => l.name || '')
    .filter(n => n && n.toLowerCase() !== String(excluir || '').toLowerCase());
  return Oficina.campo(label, `<input id="ef-${id}" type="text" list="ef-${id}-lugares" value="${escapeHtml((value || '').toString())}" placeholder="(nenhum)">
    <datalist id="ef-${id}-lugares">${nomes.map(n => `<option value="${escapeHtml(n)}"></option>`).join('')}</datalist>`, 'inteiro');
}

// Select com entries {value, label} ou strings simples
function selField(id, label, value, entries, opts = {}) {
  return Oficina.campo(label, `<select id="ef-${id}"${opts.onchange ? ` onchange="${opts.onchange}"` : ''}>${entries.map(e => {
    const v = typeof e === 'string' ? e : e.value;
    const l = typeof e === 'string' ? (e.charAt(0).toUpperCase() + e.slice(1)) : e.label;
    return `<option value="${v}" ${v === String(value) ? 'selected' : ''}>${l}</option>`;
  }).join('')}</select>`);
}

// Input numérico com min/max e estilo compacto
function numField(id, label, value, min, max) {
  return Oficina.campo(label, `<input id="ef-${id}" type="number" min="${min}" max="${max}" value="${parseInt(value) || 0}">`);
}

// Ficha de personagem jogável já salvo, fora do Modo de correção: o que as
// telas controlam (nível, atributos, CA, vida e mana máximas, equipamento,
// magias, escolhas de classe) fica só para leitura, com atalho para a tela
// que muda cada coisa. O servidor aplica a mesma regra ao salvar.
function gameFichaTravada(data) {
  const s = data && data.sheet;
  return !!(s && _editCtx && !_editCtx.correcao && _editCtx.key !== '__novo__'
            && (s.classe || '').toLowerCase() !== 'npc');
}
function gameTrava(travado, html) {
  return travado ? `<fieldset class="ed-trava" disabled>${html}</fieldset>` : html;
}

// Liga/desliga o Modo de correção sem perder o que já foi digitado.
function gameAlternarCorrecao(ligado) {
  if (!_editCtx) return;
  const atuais = getEditValues();
  _editCtx.data = { ..._editCtx.data, ...atuais, sheet: { ..._editCtx.data.sheet, ...(atuais.sheet || {}) } };
  _editCtx.correcao = !!ligado;
  document.getElementById('edit-body').innerHTML = buildEditFields(_editCtx.type, _editCtx.data);
}

// Fecha o editor e abre a tela que cuida daquilo.
function gameAbrirTela(qual, nome) {
  closeEditModal();
  if (qual === 'mochila' && window.Inventory) window.Inventory._abrir(nome);
  if (qual === 'grimorio' && window.Grimoire) window.Grimoire._abrir(nome);
  if (qual === 'nivel' && window.LevelUp) { window.LevelUp._trocar(nome); window.LevelUp._abrir(); }
}

function buildEditFields(type, data) {
  const painel = Oficina.painel;
  const campos = (...c) => `<div class="of-campos">${c.join('')}</div>`;
  const lado   = (...p) => `<div class="of-fileira">${p.join('')}</div>`;
  switch (type) {
    case 'character': {
      // O papel no gênero ("Relacionamento" no romance). Com D&D o rótulo do
      // gênero vira "Classe", que é a ficha, não este campo.
      const cfg = window._campaignConfig || {};
      const papel = cfg.role_label && cfg.role_label !== 'Classe' ? cfg.role_label : 'Função no Grupo';
      // O grupo está sempre no local atual; "onde está" é para os demais.
      const doGrupo = ((window._lastMem || {}).party || [])
        .some(p => (p.name || '').toLowerCase() === (data.name || '').toLowerCase());
      const texto = lado(
        painel('peao', 'Identidade', campos(
          field('name', 'Nome', data.name, 'input', { dica: 'Nome do personagem', aoDigitar: "edicaoNoDisco('character',this.value)" }),
          data.role !== undefined ? field('role', papel, data.role, 'input', { classe: '' }) : '',
          field('status', 'Estado', data.status, 'select', { options: GAME_STATUS_OPTS, classe: data.role !== undefined ? '' : 'inteiro' }),
          doGrupo ? '' : lugarField('local', 'Onde está', data.local))),
        painel('fala', 'Aparência e jeito', campos(
          field('description', 'Como é', data.description, 'textarea', { dica: 'Aparência física, voz, forma de se vestir...', rows: 4 }),
          field('traits', 'Traços de personalidade', data.traits, 'textarea', { rows: 2, dica: 'Motivações, medos, manias...' }))),
        painel('rolo', 'O que se sabe', campos(
          field('conhecido', `${window.frase('sabe', 'O que o grupo sabe')} <small>(um fato por linha; aparece na ficha)</small>`,
            (Array.isArray(data.conhecido) ? data.conhecido : []).join('\n'), 'textarea'),
          field('notes', 'Notas do mestre <small>(segredos; não aparecem na ficha)</small>', data.notes, 'textarea'))));
      return `<div class="of-ficha-corpo">${texto}${data.sheet ? gameFichaHtml(data) : ''}</div>`;
    }
    case 'party': return painel('peao', 'Quem é', campos(
      field('name', 'Nome', data.name, 'input', { classe: '', aoDigitar: "edicaoNoDisco('party',this.value)" }), field('role', 'Função', data.role, 'input', { classe: '' }),
      field('notes', 'Notas', data.notes, 'textarea')));
    case 'location': return lado(
      painel('alfinete', 'O lugar', campos(
        field('name', 'Nome', data.name, 'input', { dica: 'Nome do local', aoDigitar: "edicaoNoDisco('location',this.value)" }), lugarField('dentro_de', 'Fica dentro de', data.dentro_de, data.name),
        field('description', 'Como é', data.description, 'textarea', { rows: 5, dica: 'O que se vê, ouve e cheira...' }))),
      painel('livro', 'Só do mestre', campos(
        field('details', 'Detalhes', data.details, 'textarea', { rows: 4, dica: 'Portões, trilhas, quem fica por ali...' }),
        field('notes', 'Notas', data.notes, 'textarea', { rows: 4, dica: 'Segredos, história do lugar...' }))));
    case 'flag': return painel('rolo', 'O que o mestre guarda', campos(
      field('flag_key', 'Nome da observação', data.key, 'input', { classe: '', dica: 'ponte_caiu' }), field('flag_value', 'Valor', data.value, 'input', { classe: '', dica: 'sim' })));
    case 'event': return painel('rolo', 'O que aconteceu', campos(
      field('summary', 'Resumo', data.summary, 'textarea'), field('characters_involved', 'Quem estava', data.characters_involved, 'input', { classe: '' }),
      field('location', 'Onde', data.location, 'input', { classe: '' }), field('consequence', 'O que mudou', data.consequence, 'textarea', { rows: 2 })));
    case 'diary': return `<div class="of-pagina"><div class="of-pagina-topo">
        ${field('chapter', 'Capítulo', data.chapter, 'input', { classe: '' })}${field('title', 'Título', data.title, 'input', { classe: 'of-nome', dica: 'Dê um título' })}</div>
      ${field('content', 'O que fica escrito', data.content, 'textarea', { rows: 12, classe: 'of-pagina-texto', dica: 'Querido diário...' })}</div>`;
    case 'world': return lado(
      painel('alfinete', 'Agora', campos(
        field('chapter', 'Capítulo', data.chapter), field('current_location', 'Local atual', data.current_location),
        field('current_scene', 'Cena atual', data.current_scene, 'textarea', { rows: 8 }))),
      painel('livro', 'A história até aqui', campos(field('story_summary', 'Resumo', data.story_summary, 'textarea', { rows: 16 })), { classe: 'of-largo' }));
    default: return '';
  }
}

function getEditValues() {
  const v = id => (document.getElementById(`ef-${id}`)?.value || '').trim();
  switch (_editCtx.type) {
    case 'character': {
      const base = { name: v('name'), description: v('description'), traits: v('traits'), status: v('status'), notes: v('notes') };
      if (document.getElementById('ef-conhecido')) {
        base.conhecido = v('conhecido').split('\n').map(s => s.trim()).filter(Boolean);
      }
      if (document.getElementById('ef-local')) base.local = v('local');
      if (_editCtx.data.role !== undefined) base.role = v('role');
      if (_editCtx.data.sheet) {
        const orig = _editCtx.data.sheet;
        // n(): lê número do input; se o elemento não existir (ex: campos omitidos p/ NPC), preserva o valor original
        const n = (id, fallback) => { const el = document.getElementById(`ef-${id}`); return el ? (parseInt(el.value) || 0) : (fallback ?? 0); };
        const f = id => (document.getElementById(`ef-${id}`)?.value || '').trim();
        // CR: campo de texto para NPCs (pode ser "1/4", "1", etc.); preserva original se elemento não existir
        const crEl  = document.getElementById('ef-sheet_cr');
        const crVal = crEl ? (crEl.value.trim() || null) : (orig.cr ?? null);
        base.sheet = { ...orig, classe: f('sheet_classe').toLowerCase() || orig.classe, raca: f('sheet_raca').toLowerCase() || orig.raca, cr: crVal, nivel: n('sheet_nivel', orig.nivel), xp: n('sheet_xp', orig.xp), vida_atual: n('sheet_vida_atual'), vida_max: n('sheet_vida_max'), mana_atual: n('sheet_mana_atual'), mana_max: n('sheet_mana_max'), ca: n('sheet_ca'), proficiencia: n('sheet_proficiencia', orig.proficiencia), forca: n('sheet_forca'), destreza: n('sheet_destreza'), constituicao: n('sheet_constituicao'), inteligencia: n('sheet_inteligencia'), sabedoria: n('sheet_sabedoria'), carisma: n('sheet_carisma'), ouro: n('sheet_ouro'), prata: n('sheet_prata'), cobre: n('sheet_cobre'), equipamentos: { ...(orig.equipamentos || {}), ...Object.fromEntries(SLOTS_DE_EQUIPAMENTO.map(e => [e.slot, f('sheet_eq_' + e.slot) || null])) }, death_saves_sucessos: n('sheet_ds_suc'), death_saves_falhas: n('sheet_ds_fail') };
        base.habilidades = _editCtx.data.habilidades || [];
        // Sem isto o servidor mantém nível, atributos, CA, equipamento e
        // magias como estavam (normalize_edited_character).
        base.correcao_manual = !!_editCtx.correcao;
      }
      return base;
    }
    case 'party': return { name: v('name'), role: v('role'), notes: v('notes') };
    case 'location': return { name: v('name'), dentro_de: v('dentro_de'), description: v('description'), details: v('details'), notes: v('notes') };
    case 'flag': return { key: v('flag_key'), value: v('flag_value') };
    case 'event': return { summary: v('summary'), characters_involved: v('characters_involved'), location: v('location'), consequence: v('consequence') };
    case 'diary': return { title: v('title'), chapter: parseInt(v('chapter')) || 1, content: v('content') };
    case 'world': return { chapter: parseInt(v('chapter')) || 1, current_location: v('current_location'), current_scene: v('current_scene'), story_summary: v('story_summary') };
    default: return {};
  }
}

function addNewFlag() { openEditModal('flag', 'nova', { key: '', value: '' }); }
function addNewCharacter() {
  const isDnd = window._lastMem?.dnd_mode === true || window._lastMem?.campaign_type === 'dnd';
  const base = { name: '', description: '', traits: '', status: 'vivo', notes: '' };
  if (isDnd) base.sheet = { classe: '', raca: '', nivel: 1, xp: 0, forca: 10, destreza: 10, constituicao: 10, inteligencia: 10, sabedoria: 10, carisma: 10, vida_atual: 10, vida_max: 10, mana_atual: 0, mana_max: 0, ca: 10, proficiencia: 2, hit_die: 8, ouro: 0, prata: 0, cobre: 0, equipamentos: equipamentosVazios(), condicoes: [], death_saves_sucessos: 0, death_saves_falhas: 0 };
  openEditModal('character', '__novo__', base);
}
function addNewPartyMember() { openEditModal('party', '__novo__', { name: '', role: '', notes: '' }); }
function addNewLocation() { openEditModal('location', '__novo__', { name: '', description: '', details: '', notes: '' }); }
function addNewDiaryEntry() { const chapter = window._lastMem?.chapter || 1; openEditModal('diary', null, { chapter, title: '', content: '' }, -1); }

async function saveCurrentItem() {
  if (!_editCtx) return;
  const { type, key, index } = _editCtx; const values = getEditValues();
  const resolvedKey = (key === '__novo__' && values.name) ? values.name.toLowerCase().trim().replace(/\s+/g, ' ') : key;
  const ep = { character: `/api/memory/characters/${encodeURIComponent(resolvedKey)}`, party: `/api/memory/party/${encodeURIComponent(resolvedKey)}`, location: `/api/memory/locations/${encodeURIComponent(resolvedKey)}`, event: `/api/memory/events/${index}`, diary: index === -1 ? `/api/memory/diary/${(window._lastMem?.diary || []).length}` : `/api/memory/diary/${index}`, world: `/api/memory/world` };
  let url = API + (ep[type] || ''); let body = values;
  if (type === 'flag') {
    if (values.key !== key) await authFetch(`${API}/api/memory/flags/${encodeURIComponent(key)}`, { method: 'DELETE' });
    url = `${API}/api/memory/flags/${encodeURIComponent(values.key)}`; body = { value: values.value };
  }
  if (!url) return;
  const res = await authFetch(url, { method: 'PUT', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) });
  if (res.ok) {
    if (type === 'character' && values.role !== undefined) {
      const isParty = (window._lastMem?.party || []).some(p => (p.name || '').toLowerCase().trim() === key);
      if (isParty) await authFetch(`${API}/api/memory/party/${encodeURIComponent(key)}`, { method: 'PUT', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ name: values.name, role: values.role || '', notes: values.notes || '' }) });
    }
    let mantidos = [];
    try { mantidos = (await res.clone().json()).mantidos || []; } catch (_) { /* resposta sem corpo */ }
    closeEditModal(); refreshMemory();
    showToast(Array.isArray(mantidos) && mantidos.length
      ? `Salvo. Mantido como estava: ${mantidos.join(', ')} (use o Modo de correção).`
      : 'Salvo com sucesso.');
  }
  else { const e = await res.json(); await showAlert('Erro ao salvar', e.error || 'Erro desconhecido.', 'danger'); }
}

async function deleteCurrentItem() {
  if (!_editCtx) return;
  const { type, key, index } = _editCtx;
  const label = document.getElementById('edit-name').textContent;
  const ok = await showConfirm('Apagar?', `<strong>${label}</strong> sai da memória da campanha.`, 'danger', 'Apagar', { icone: 'lixeira' });
  if (!ok) return;
  const ep = { character: `/api/memory/characters/${encodeURIComponent(key)}`, party: `/api/memory/party/${encodeURIComponent(key)}`, location: `/api/memory/locations/${encodeURIComponent(key)}`, flag: `/api/memory/flags/${encodeURIComponent(key)}`, event: `/api/memory/events/${index}`, diary: `/api/memory/diary/${index}` };
  const url = API + (ep[type] || ''); if (!url) return;
  const res = await authFetch(url, { method: 'DELETE' });
  if (res.ok) { closeEditModal(); refreshMemory(); showToast('Apagado.'); }
  else await showAlert('Erro', 'Não foi possível remover.', 'danger');
}

window.clearAllViolations = function() {
  if (window.Barra) window.Barra.limparAvisos();
};