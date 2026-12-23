// ═══════════════════════════════════════
//  auth.js  —  usado em login.html
// ═══════════════════════════════════════
let _authMode = 'login';

function switchTab(mode) {
  const mudou = mode !== _authMode;
  _authMode = mode;
  const isLogin = mode === 'login';
  document.getElementById('tab-login').classList.toggle('active', isLogin);
  document.getElementById('tab-register').classList.toggle('active', !isLogin);
  document.getElementById('tab-login').setAttribute('aria-selected', String(isLogin));
  document.getElementById('tab-register').setAttribute('aria-selected', String(!isLogin));
  // O gerenciador de senhas oferece a guardada ao entrar e uma nova ao criar.
  document.getElementById('auth-password').autocomplete = isLogin ? 'current-password' : 'new-password';
  document.getElementById('auth-submit-btn').textContent = isLogin ? 'Entrar' : 'Criar conta';
  document.getElementById('auth-error').textContent = '';
  if (mudou && window.Anim) window.Anim.trocouDeAba(isLogin ? -1 : 1);
}

async function submitAuth() {
  const email    = document.getElementById('auth-email').value.trim();
  const password = document.getElementById('auth-password').value;
  const errorEl  = document.getElementById('auth-error');
  const btn      = document.getElementById('auth-submit-btn');

  if (!email || !password) { errorEl.textContent = 'Preencha email e senha.'; return; }

  btn.disabled    = true;
  btn.textContent = 'Aguarde...';
  errorEl.textContent = '';

  try {
    const endpoint = _authMode === 'login' ? '/api/auth/login' : '/api/auth/register';
    const res  = await fetch(`${API}${endpoint}`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ email, password }),
    });
    const data = await res.json();

    if (!res.ok || !data.ok) {
      // O backend sinaliza email não confirmado com reason:'unconfirmed'
      // (campo estruturado — não dependemos mais de keyword na mensagem).
      const msg = data.error || '';
      if (data.reason === 'unconfirmed') {
        errorEl.innerHTML = `${_seguro(msg)}<br><span>Verifique sua caixa de entrada e clique no link de confirmação.</span>`;
      } else {
        errorEl.textContent = msg || 'Erro desconhecido.';
      }
      if (window.Anim) window.Anim.negado();
      btn.disabled    = false;
      btn.textContent = _authMode === 'login' ? 'Entrar' : 'Criar conta';
      return;
    }

    // Registro bem-sucedido mas aguarda confirmação
    if (data.needs_confirmation) {
      showPendingConfirmation(email);
      return;
    }

    // Trocou de conta neste navegador? O que era do anterior sai antes de
    // qualquer coisa nova entrar — inclusive a chave de API dele, que o
    // logout nem sempre chega a apagar (sessão expirada, aba fechada).
    if (typeof entrarComoUsuario === 'function') entrarComoUsuario(data.user_id);

    // Salvando os dois tokens na memória do navegador
    setTokens(data.access_token, data.refresh_token);
    if (window.Anim) await window.Anim.entrou();
    window.location.href = '/menu.html';

  } catch (e) {
    errorEl.textContent  = 'Erro de conexão. Verifique se o servidor está rodando.';
    btn.disabled    = false;
    btn.textContent = _authMode === 'login' ? 'Entrar' : 'Criar conta';
  }
}

// ═══════════════════════════════════════
//  Tela de confirmação pendente
// ═══════════════════════════════════════
const _seguro = t => String(t ?? '')
  .replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;').replace(/"/g, '&quot;');

const _DESENHOS = {
  carta:     '<rect x="3" y="5" width="18" height="14" rx="2"/><path d="M3.5 6.5l8.5 6 8.5-6"/>',
  ampulheta: '<path d="M6 3h12M6 21h12M7 3c0 5 10 5 10 9s-10 4-10 9M17 3c0 5-10 5-10 9s10 4 10 9"/>',
  certo:     '<circle cx="12" cy="12" r="9"/><path d="M8 12.5l2.8 2.8L16.5 9.5"/>',
};

// Troca o formulário por um recado: confirme o e-mail, confirmando, pronto.
function _recadoNoPainel(desenho, titulo, corpo) {
  document.getElementById('auth-painel').innerHTML = `
    <div class="tb-aviso-auth" role="status">
      <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">${_DESENHOS[desenho]}</svg>
      <h2>${titulo}</h2>
      ${corpo}
    </div>`;
  if (window.Anim) window.Anim.recadoDoEmail(desenho);
}

function showPendingConfirmation(email) {
  _recadoNoPainel('carta', 'Confirme o seu e-mail', `
      <p>Enviamos um link de confirmação para<br><b>${_seguro(email)}</b></p>
      <p>Clique no link para ativar a conta e depois volte aqui para entrar.</p>
      <button type="button" class="tb-botao" onclick="location.reload()">Voltar ao login</button>`);
}

// ═══════════════════════════════════════
//  Confirmação de email via hash do Supabase
//  Supabase redireciona para: /#access_token=...&type=signup
// ═══════════════════════════════════════
function parseHash() {
  return Object.fromEntries(new URLSearchParams(window.location.hash.replace(/^#/, '')));
}

async function handleEmailConfirmation() {
  const params = parseHash();
  if (!params.access_token || params.type !== 'signup') return false;

  showConfirmingScreen();

  try {
    // Tenta registrar no backend
    const res  = await fetch(`${API}/api/auth/confirm`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        access_token:  params.access_token,
        refresh_token: params.refresh_token || '',
        token_type:    params.token_type    || 'bearer',
      }),
    });
    const data = await res.json();
    const token = (res.ok && data.ok && data.access_token) ? data.access_token : params.access_token;
    const refresh = (res.ok && data.ok && data.refresh_token) ? data.refresh_token : params.refresh_token;
    
    // Salva os dois tokens recebidos
    setTokens(token, refresh);
  } catch (_) {
    // Backend sem rota /confirm → usa token do hash diretamente
    setTokens(params.access_token, params.refresh_token);
  }

  history.replaceState(null, '', window.location.pathname);
  showConfirmSuccess();
  setTimeout(() => { window.location.href = '/menu.html'; }, 2200);
  return true;
}

function showConfirmingScreen() {
  _recadoNoPainel('ampulheta', 'Confirmando o e-mail', '<p>Só um momento.</p>');
}

function showConfirmSuccess() {
  _recadoNoPainel('certo', 'E-mail confirmado', '<p>Abrindo as suas campanhas...</p>');
}

// ═══════════════════════════════════════
//  Init
// ═══════════════════════════════════════
document.addEventListener('DOMContentLoaded', async () => {
  // 1. Chegou via link de confirmação do Supabase?
  const confirmed = await handleEmailConfirmation();
  if (confirmed) return;

  // 2. Já tem sessão salva → vai direto ao menu (agora usando a nova função de leitura)
  const tokens = getTokens();
  if (tokens && tokens.access) { window.location.href = '/menu.html'; return; }

  // 3. Tela de login normal
  // Enter no e-mail leva à senha quando ela ainda está vazia; com as duas
  // preenchidas, e na senha, quem envia é o formulário.
  document.getElementById('auth-email')?.addEventListener('keydown', e => {
    const senha = document.getElementById('auth-password');
    if (e.key === 'Enter' && !senha.value) { e.preventDefault(); senha.focus(); }
  });
});
