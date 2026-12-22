"""
database.py
Camada de acesso ao Supabase para persistência de campanhas.
Toda operação de banco passa por aqui — o resto do sistema não conhece Supabase.

SEGURANÇA — escopo de usuário estrutural:
  O backend usa a SERVICE KEY (service role), que ignora Row-Level Security.
  Portanto o isolamento entre usuários depende de TODA query ser filtrada por
  `user_id`. Para tornar isso impossível de esquecer, NENHUMA função acessa a
  tabela `campaigns` diretamente: todo acesso passa pelos helpers
  `_scoped_select` / `_scoped_delete` / `_scoped_update` / `_scoped_upsert`,
  que (1) exigem um `user_id` válido — levantam erro se vier vazio — e
  (2) já embutem o filtro `.eq("user_id", user_id)`. A RLS habilitada no
  Supabase é a camada extra de defesa em profundidade.
"""

import os
import json
from typing import Optional
from postgrest import SyncPostgrestClient


def _client() -> SyncPostgrestClient:
    """Cria e retorna um cliente Postgrest direto."""
    url = f"{os.environ['SUPABASE_URL']}/rest/v1"
    headers = {
        "apikey": os.environ["SUPABASE_SERVICE_KEY"],
        "Authorization": f"Bearer {os.environ['SUPABASE_SERVICE_KEY']}"
    }
    return SyncPostgrestClient(url, headers=headers)


# ---------------------------------------------------------------------------
# Guard de escopo de usuário — único caminho de acesso à tabela `campaigns`
# ---------------------------------------------------------------------------

_TABLE = "campaigns"


def _require_uid(user_id: str) -> str:
    """
    Valida o user_id. Levanta PermissionError se vier vazio/None/tipo
    errado — torna estruturalmente impossível rodar uma query sem escopo
    de usuário (que vazaria ou apagaria dados de terceiros).
    """
    if not isinstance(user_id, str) or not user_id.strip():
        raise PermissionError(
            "Operação no banco sem user_id válido — bloqueada por segurança."
        )
    return user_id


def _scoped_select(user_id: str, columns: str):
    """SELECT na tabela campaigns JÁ filtrado por user_id."""
    _require_uid(user_id)
    return _client().from_(_TABLE).select(columns).eq("user_id", user_id)


def _scoped_delete(user_id: str):
    """DELETE na tabela campaigns JÁ filtrado por user_id."""
    _require_uid(user_id)
    return _client().from_(_TABLE).delete().eq("user_id", user_id)


def _scoped_update(user_id: str, patch: dict):
    """UPDATE na tabela campaigns JÁ filtrado por user_id."""
    _require_uid(user_id)
    return _client().from_(_TABLE).update(patch).eq("user_id", user_id)


def _scoped_upsert(user_id: str, name: str, linha: dict):
    """UPSERT garantindo user_id no payload e na chave de conflito."""
    _require_uid(user_id)
    return _client().from_(_TABLE).upsert(
        {"user_id": user_id, "name": name, **linha},
        on_conflict="user_id,name",
    )


# ---------------------------------------------------------------------------
# O histórico mora em coluna própria
# ---------------------------------------------------------------------------
# Medido na campanha real: o documento tinha 219 KB e 180 KB deles eram
# conversation_history — 82% que viajavam em TODA gravação, e um turno grava.
# Pior: list_campaigns (a tela de escolher campanha) faz `select name, data` e
# baixava o histórico INTEIRO de todas as campanhas só para montar a lista.
#
# Agora o histórico sai do `data` e vai para a coluna `historico`:
#
#     alter table campaigns add column if not exists historico jsonb
#       default '[]'::jsonb;
#
# O que isso resolveu, com precisão: o `data` ficou pequeno, e a tela de
# escolher campanha parou de baixar a conversa de TODAS as campanhas para
# desenhar uma lista. O que NÃO resolveu: a gravação de um turno continuava
# mandando a janela inteira, agora como coluna separada do mesmo upsert —
# quase o mesmo peso na rede. Quem resolveu isso foi a tabela de mensagens
# logo abaixo, e é por isso que a coluna para de ser escrita quando ela assume.
#
# TOLERA OS DOIS MUNDOS, de propósito: se a coluna não existir (ambiente onde
# o SQL não rodou), a primeira tentativa falha, o módulo anota isso e volta ao
# formato antigo — sem derrubar o turno de ninguém. E, na leitura, campanha
# gravada no formato ANTIGO continua abrindo: o histórico é procurado na
# coluna e, se ela estiver vazia, dentro do `data`.
_COLUNA_HISTORICO = "historico"
_CHAVE_HISTORICO = "conversation_history"
# None = ainda não se sabe; True/False = descoberto na primeira tentativa.
_tem_coluna_historico: Optional[bool] = None


def _erro_de_coluna_ausente(erro: Exception) -> bool:
    texto = str(erro).lower()
    return ("historico" in texto and
            any(m in texto for m in ("column", "coluna", "pgrst204", "42703",
                                     "does not exist", "schema cache")))


def _separar_historico(data: dict) -> tuple[dict, list]:
    """(data sem a conversa, conversa). Não altera o dict recebido."""
    resto = dict(data or {})
    historico = resto.pop(_CHAVE_HISTORICO, None) or []
    # A tela de campanhas precisa saber se HÁ conversa sem baixar a conversa.
    resto["_n_historico"] = len(historico)
    return resto, list(historico)


def _juntar_historico(data: dict, historico) -> dict:
    """
    Devolve a campanha inteira para quem lê. A coluna manda; sem ela, vale o
    que estiver no `data` (campanha ainda no formato antigo).
    """
    completo = dict(data or {})
    if historico:
        completo[_CHAVE_HISTORICO] = list(historico)
    else:
        completo.setdefault(_CHAVE_HISTORICO, [])
    completo.pop("_n_historico", None)
    return completo


def versao_de(data: dict):
    """A versão que veio do banco, para a sessão devolver na gravação."""
    return (data or {}).get(CAMPO_VERSAO)


# ---------------------------------------------------------------------------
# O histórico em tabela própria: uma linha por mensagem
# ---------------------------------------------------------------------------
# A coluna `historico` resolveu o peso da gravação, mas não isto:
# memory.MAX_HISTORY_SAVED corta a conversa nas últimas 200 mensagens A CADA
# GRAVAÇÃO. O turno 300 de uma campanha apaga o turno 100 — de vez. O jogador
# não tem como reler a cena em que conheceu alguém, e o sistema não tem como
# procurar "onde foi mesmo que a gente deixou o cavalo".
#
# Uma linha por mensagem resolve os dois: nada é apagado, a janela de trabalho
# continua sendo as últimas 200 (é isso que o mestre lê e a tela desenha), e o
# que ficou para trás se alcança por página ou por busca.
#
# O QUE ISSO CUSTA EM ESPAÇO, medido no banco de verdade:
#
#     dentro do `data` (jsonb comprimido) .... ~0,75 kB por mensagem
#     na tabela (uma linha por mensagem) ..... ~1,50 kB por mensagem
#
# O dobro, e a razão é o formato: dentro do documento a conversa é um jsonb
# grande, que vai para o TOAST COMPRIMIDO — e prosa comprime bem. Como linha,
# cada mensagem carrega o cabeçalho da tupla, repete `user_id` e
# `campaign_name`, e um `content` abaixo de ~2 kB fica inline, sem compressão.
#
# É uma troca consciente: o dobro do espaço pelo histórico inteiro, a busca e
# a paginação. Campanha antiga que nunca mais for jogada fica no formato
# antigo e continua sendo a mais econômica — a migração acontece sozinha na
# primeira gravação, e só para quem ainda está jogando.
#
# Se um dia o espaço apertar, o caminho é guardar em BLOCOS (dezenas de
# mensagens por linha jsonb): devolve a compressão e corta o custo por linha,
# ao preço de uma busca pior e de reescrever o último bloco a cada turno. Com
# ~1 MB de banco num plano de 500 MB, essa complexidade ainda não se paga.
#
#     create table if not exists historico_mensagens (
#       id             bigserial primary key,
#       user_id        uuid    not null,
#       campaign_name  text    not null,
#       ordem          integer not null,
#       role           text    not null,
#       content        text    not null default '',
#       interno        text,
#       bastidores     jsonb,
#       created_at     timestamptz not null default now(),
#       unique (user_id, campaign_name, ordem)
#     );
#     alter table historico_mensagens enable row level security;
#
# `bastidores` veio depois (dezembro de 2026), e numa tabela que já existe é:
#
#     alter table historico_mensagens add column if not exists bastidores jsonb;
#
# Guarda, na fala do Mestre, o que aconteceu por trás dela: as ferramentas
# chamadas no turno e as cobranças do verificador. Sem isso, medir um
# verificador com campanha real esbarrava em não saber se o Mestre rolou o
# dado ou chamou add_quest naquele turno. Enquanto o ALTER não rodar, a
# coluna simplesmente não é lida nem gravada (_sem_coluna_bastidores), como a
# tabela antes do CREATE.
#
# `user_id` é UUID, como em `campaigns`. A primeira versão o declarou `text`
# sem conferir o tipo da tabela que já existia: o mesmo valor guardado de dois
# jeitos. Nada quebrava — o código nunca cruza as duas tabelas, e cada uma era
# coerente consigo mesma —, mas juntá-las numa consulta dava
# "operator does not exist: text = uuid", e o texto custa ~37 bytes por linha
# contra 16 do uuid.
#
# SEM CHAVE ESTRANGEIRA para campaigns(user_id, name), embora ela fosse o
# natural aqui. `save_campaign` grava as MENSAGENS antes da linha da campanha
# (ela precisa da contagem para pôr `_n_historico` no `data`), então uma FK
# recusaria a primeira gravação de toda campanha nova. Trocar a ordem para
# ganhar a FK é possível e seria melhor, mas é mudança de código, não de
# esquema — fica para quando valer a pena. Quem apaga as mensagens da campanha
# apagada é `delete_campaign`, chamando `_apagar_historico`.
#
# NENHUM ÍNDICE A MAIS, e é de propósito: o da restrição `unique` já serve
# tudo. Toda consulta daqui filtra por `user_id` e `campaign_name` e ordena
# por `ordem desc` — que é exatamente esse índice, percorrido de trás para
# frente, coisa que um btree faz sem custo.
#
# Conferido no banco, com os dois índices extras já removidos:
#
#     Index Scan Backward using historico_mensagens_user_id_campaign_name_ordem_key
#       Index Cond: ((user_id = ...) AND (campaign_name = ...))
#     Execution Time: 0.271 ms        (199 linhas, a janela inteira)
#
# A primeira versão criava mais dois, por reflexo. Medido no banco de verdade,
# com 327 mensagens:
#
#     dados ........................   176 kB
#     índice do `unique` ...........    72 kB
#     índice da chave primária .....    32 kB
#     índice composto (redundante) .    80 kB   ← as MESMAS colunas do unique
#     índice GIN de trigrama .......  2176 kB   ← 76% de tudo
#
# O trigrama ficava 12 vezes maior que o texto que indexava: GIN tem custo
# estrutural alto e prosa em português gera um vocabulário enorme de trigramas.
# O composto repetia coluna por coluna o índice do `unique`, mudando só o
# sentido do `ordem` — que não separa nada.
#
# `historico_busca` não tem índice de texto nenhum: o filtro por campanha vem
# primeiro, e o ILIKE só olha as linhas daquela campanha. Num plano gratuito
# de 500 MB, 2 MB de índice para 176 kB de conversa come a cota sem ninguém
# perceber. Se um dia uma campanha passar de dezenas de milhares de mensagens
# e a busca ficar lenta, o trigrama volta — com `explain analyze` na mão, e
# não por precaução.
#
# ENQUANTO O SQL NÃO RODAR, nada muda: a primeira tentativa falha, o módulo
# anota isso e a conversa continua na coluna `historico`, como está hoje. É a
# mesma tolerância da coluna, pelo mesmo motivo — ambiente sem a DDL não pode
# parar de gravar.
_TABELA_HISTORICO = "historico_mensagens"
# None = ainda não se sabe; True/False = descoberto na primeira tentativa.
_tem_tabela_historico: Optional[bool] = None
# O mesmo para a coluna `bastidores` da tabela.
_tem_coluna_bastidores: Optional[bool] = None
_COLUNA_BASTIDORES = "bastidores"
# Quantas mensagens a leitura traz para a janela de trabalho. É o mesmo teto
# de memory.MAX_HISTORY_SAVED; aqui o resto não some, só fica fora da janela.
JANELA_HISTORICO = 200


def _erro_de_tabela_ausente(erro: Exception) -> bool:
    texto = str(erro).lower()
    # "column historico_mensagens.bastidores does not exist" traz o nome da
    # tabela e o "does not exist": é a COLUNA que falta, não a tabela.
    if _COLUNA_BASTIDORES in texto:
        return False
    return (_TABELA_HISTORICO in texto and
            any(m in texto for m in ("relation", "table", "42p01", "pgrst205",
                                     "does not exist", "schema cache",
                                     "not find the table")))


def _sem_tabela(erro: Exception) -> bool:
    """
    True (e anota, avisando UMA vez) quando o erro é a tabela não existir.
    Qualquer outro erro devolve False e quem chamou torna a levantá-lo — erro
    de rede não pode ser confundido com ambiente sem DDL.
    """
    global _tem_tabela_historico
    if not _erro_de_tabela_ausente(erro):
        return False
    if _tem_tabela_historico is not False:
        print(f"Aviso: tabela '{_TABELA_HISTORICO}' não existe — a conversa "
              f"continua na coluna 'historico' (rode o SQL para guardar a "
              f"campanha inteira, e não só as últimas 200 mensagens).")
    _tem_tabela_historico = False
    return True


def _sem_coluna_bastidores(erro: Exception) -> bool:
    """
    True (e anota, avisando UMA vez) quando o erro é a coluna `bastidores` não
    existir: 42703 na leitura, PGRST204 na gravação. Quem chamou tenta de novo
    sem ela.
    """
    global _tem_coluna_bastidores
    texto = str(erro).lower()
    if _COLUNA_BASTIDORES not in texto or not any(
            m in texto for m in ("42703", "pgrst204", "does not exist",
                                 "schema cache", "could not find")):
        return False
    if _tem_coluna_bastidores is not False:
        print(f"Aviso: a coluna '{_COLUNA_BASTIDORES}' não existe em "
              f"'{_TABELA_HISTORICO}' — as ferramentas de cada turno não são "
              f"guardadas (rode: alter table {_TABELA_HISTORICO} add column "
              f"if not exists {_COLUNA_BASTIDORES} jsonb;).")
    _tem_coluna_bastidores = False
    return True


def _colunas_lidas() -> str:
    base = "ordem, role, content, interno"
    return base if _tem_coluna_bastidores is False else f"{base}, {_COLUNA_BASTIDORES}"


def _ler_mensagens(montar):
    """
    Executa a leitura montada por `montar(colunas)`. Se a coluna `bastidores`
    não existir, anota e lê de novo sem ela.
    """
    global _tem_coluna_bastidores
    try:
        r = montar(_colunas_lidas()).execute()
    except Exception as e:
        if not _sem_coluna_bastidores(e):
            raise
        r = montar(_colunas_lidas()).execute()
    else:
        if _tem_coluna_bastidores is None:
            _tem_coluna_bastidores = True
    return r


def _mensagens(user_id: str):
    """SELECT na tabela de mensagens JÁ filtrado por user_id."""
    _require_uid(user_id)
    return _client().from_(_TABELA_HISTORICO)


def _linha_de_mensagem(user_id: str, name: str, ordem: int, msg) -> dict:
    if not isinstance(msg, dict):
        msg = {"role": "user", "text": str(msg)}
    return {
        "user_id": user_id, "campaign_name": name, "ordem": ordem,
        "role": (msg.get("role") or "user")[:20],
        "content": msg.get("text") or msg.get("content") or "",
        "interno": (msg.get("interno") or None),
        # Toda linha leva a chave (PostgREST quer as mesmas em todas as linhas
        # de um upsert); some de todas se a coluna não existir.
        _COLUNA_BASTIDORES: (msg.get(_COLUNA_BASTIDORES) or None),
    }


def _mensagem_para_a_memoria(linha: dict) -> dict:
    msg = {"role": linha.get("role") or "user", "text": linha.get("content") or ""}
    if linha.get("interno"):
        msg["interno"] = linha["interno"]
    if linha.get(_COLUNA_BASTIDORES):
        msg[_COLUNA_BASTIDORES] = linha[_COLUNA_BASTIDORES]
    return msg


def _mesma_mensagem(msg, linha: dict) -> bool:
    if not isinstance(msg, dict):
        msg = {"role": "user", "text": str(msg)}
    return ((msg.get("text") or msg.get("content") or "") == (linha.get("content") or "")
            and (msg.get("role") or "user") == (linha.get("role") or "user"))


def _gravar_mensagens(user_id: str, name: str, historico: list) -> int:
    """
    Manda para a tabela só o que ainda não está lá e devolve o total gravado.

    O que chega aqui é a JANELA (as últimas 200), e ela ANDA: no turno
    seguinte a primeira mensagem caiu fora e uma nova entrou no fim. Contar
    pelo tamanho não serve — janela de 200 depois de 200 gravadas não teria
    novidade nenhuma, e a mensagem nova se perderia em silêncio.

    Quem diz onde a janela se encaixa é a ÚLTIMA linha gravada: procurada de
    trás para a frente na janela, tudo o que vem depois dela é novo. Se ela
    não aparecer na janela (conversa reiniciada, ou mais de 200 mensagens
    entre duas gravações), a janela inteira é acrescentada ao fim: repetir é
    ruim, perder é pior.
    """
    global _tem_tabela_historico
    if _tem_tabela_historico is False:
        return 0

    ultima = _ultima_mensagem(user_id, name)
    if ultima is None:
        novas_msgs, proxima = list(historico), 0
    else:
        corte = -1
        for j in range(len(historico) - 1, -1, -1):
            if _mesma_mensagem(historico[j], ultima):
                corte = j
                break
        novas_msgs = list(historico[corte + 1:])
        proxima = int(ultima["ordem"]) + 1

    if not novas_msgs:
        return proxima
    linhas = [_linha_de_mensagem(user_id, name, proxima + i, m)
              for i, m in enumerate(novas_msgs)]
    if _tem_coluna_bastidores is False:
        linhas = [{k: v for k, v in l.items() if k != _COLUNA_BASTIDORES} for l in linhas]
    try:
        try:
            _mensagens(user_id).upsert(
                linhas, on_conflict="user_id,campaign_name,ordem").execute()
        except Exception as e:
            if not _sem_coluna_bastidores(e):
                raise
            linhas = [{k: v for k, v in l.items() if k != _COLUNA_BASTIDORES}
                      for l in linhas]
            _mensagens(user_id).upsert(
                linhas, on_conflict="user_id,campaign_name,ordem").execute()
    except Exception as e:
        if not _sem_tabela(e):
            raise
        return 0
    _tem_tabela_historico = True
    total = proxima + len(linhas)
    _TOTAL_GRAVADO[(user_id, name)] = total
    _ULTIMA_GRAVADA[(user_id, name)] = dict(linhas[-1])
    return total


def trocar_ultima_fala(user_id: str, name: str, antes: dict, depois: dict) -> None:
    """
    Troca o texto da última mensagem gravada (o jogador pediu para reescrever).
    A tabela só cresce: sem mexer na linha aqui, a próxima gravação não acharia
    a última fala na janela e repetiria a conversa inteira. Sem a tabela, ou
    com a fala ainda por gravar, não há o que trocar.
    """
    ultima = _ultima_mensagem(user_id, name)
    if ultima is None or not _mesma_mensagem(antes, ultima):
        return
    texto = depois.get("text") or ""
    (_mensagens(user_id).update({"content": texto})
     .eq("user_id", user_id).eq("campaign_name", name).eq("ordem", ultima["ordem"]).execute())
    _ULTIMA_GRAVADA[(user_id, name)] = {**ultima, "content": texto}


# Cache de processo: quantas mensagens cada campanha tem e qual é a última.
# A resposta certa está sempre no banco — quando não se sabe, pergunta-se.
_TOTAL_GRAVADO: dict = {}
_ULTIMA_GRAVADA: dict = {}


def _ultima_mensagem(user_id: str, name: str) -> Optional[dict]:
    """A última linha gravada desta campanha, ou None se não há nenhuma."""
    global _tem_tabela_historico
    chave = (user_id, name)
    if chave in _ULTIMA_GRAVADA:
        return _ULTIMA_GRAVADA[chave]
    if _tem_tabela_historico is False:
        return None
    try:
        r = (_mensagens(user_id).select("ordem, role, content")
             .eq("user_id", user_id).eq("campaign_name", name)
             .order("ordem", desc=True).limit(1).execute())
        _tem_tabela_historico = True
    except Exception as e:
        if not _sem_tabela(e):
            raise
        return None
    linha = dict(r.data[0]) if r.data else None
    _ULTIMA_GRAVADA[chave] = linha
    _TOTAL_GRAVADO[chave] = (int(linha["ordem"]) + 1) if linha else 0
    return linha


def _total_gravado(user_id: str, name: str) -> int:
    chave = (user_id, name)
    if chave not in _TOTAL_GRAVADO:
        _ultima_mensagem(user_id, name)
    return _TOTAL_GRAVADO.get(chave, 0)


def _ler_janela(user_id: str, name: str) -> Optional[list]:
    """
    As últimas JANELA_HISTORICO mensagens, na ordem em que foram ditas.

    None quando a tabela não existe (quem chama volta para a coluna) ou
    quando esta campanha ainda não tem linha nenhuma lá.
    """
    global _tem_tabela_historico
    if _tem_tabela_historico is False:
        return None
    try:
        r = _ler_mensagens(lambda colunas: (
            _mensagens(user_id).select(colunas)
            .eq("user_id", user_id).eq("campaign_name", name)
            .order("ordem", desc=True).limit(JANELA_HISTORICO)))
        _tem_tabela_historico = True
    except Exception as e:
        if not _sem_tabela(e):
            raise
        return None
    linhas = list(reversed(r.data or []))
    if not linhas:
        return None
    _TOTAL_GRAVADO[(user_id, name)] = int(linhas[-1]["ordem"]) + 1
    _ULTIMA_GRAVADA[(user_id, name)] = {
        "ordem": linhas[-1]["ordem"], "role": linhas[-1].get("role"),
        "content": linhas[-1].get("content"),
    }
    return [_mensagem_para_a_memoria(l) for l in linhas]


def total_de_mensagens(user_id: str, name: str) -> int:
    """
    Quantas mensagens esta campanha tem guardadas. 0 quando a tabela não
    existe — e é assim que a tela sabe que não há nada atrás da janela.
    """
    try:
        return _total_gravado(user_id, name)
    except Exception:
        return 0


def historico_pagina(user_id: str, name: str, antes_de: Optional[int] = None,
                     limite: int = 50) -> dict:
    """
    Uma página da conversa, para trás. `antes_de` é a `ordem` da mensagem mais
    antiga que a tela já tem; sem ela, a página começa no fim.

    Devolve {"mensagens": [...], "tem_mais": bool, "primeira_ordem": int|None}.
    A tela usa `primeira_ordem` como `antes_de` do próximo pedido.
    """
    limite = max(1, min(int(limite or 50), 200))

    def montar(colunas):
        q = (_mensagens(user_id).select(colunas)
             .eq("user_id", user_id).eq("campaign_name", name))
        if antes_de is not None:
            q = q.lt("ordem", int(antes_de))
        return q.order("ordem", desc=True).limit(limite + 1)
    try:
        r = _ler_mensagens(montar)
    except Exception as e:
        if not _sem_tabela(e):
            raise
        return {"mensagens": [], "tem_mais": False, "primeira_ordem": None}
    linhas = list(r.data or [])
    tem_mais = len(linhas) > limite
    linhas = list(reversed(linhas[:limite]))
    return {
        "mensagens": [dict(_mensagem_para_a_memoria(l), ordem=l.get("ordem"))
                      for l in linhas],
        "tem_mais": tem_mais,
        "primeira_ordem": linhas[0]["ordem"] if linhas else None,
    }


def historico_busca(user_id: str, name: str, termo: str,
                    limite: int = 30) -> list[dict]:
    """
    Mensagens desta campanha que contêm `termo`, da mais recente para a mais
    antiga. Busca literal (ilike): é o que responde "onde a gente deixou o
    cavalo" sem depender de dicionário de idioma no banco.

    Sem índice de texto, de propósito (ver o cabeçalho da tabela): o filtro por
    campanha vem primeiro, e o ILIKE só olha as linhas daquela campanha. Um GIN
    de trigrama aqui custou 2176 kB para indexar 176 kB de conversa.
    """
    termo = (termo or "").strip()
    if len(termo) < 2:
        return []
    limite = max(1, min(int(limite or 30), 100))
    # `%` e `_` são curingas do LIKE: escapados, a busca procura o que o
    # jogador digitou.
    seguro = termo.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
    try:
        r = _ler_mensagens(lambda colunas: (
            _mensagens(user_id).select(colunas)
            .eq("user_id", user_id).eq("campaign_name", name)
            .ilike("content", f"%{seguro}%")
            .order("ordem", desc=True).limit(limite)))
    except Exception as e:
        if not _sem_tabela(e):
            raise
        return []
    return [dict(_mensagem_para_a_memoria(l), ordem=l.get("ordem"))
            for l in (r.data or [])]


def _apagar_historico(user_id: str, name: str) -> None:
    if _tem_tabela_historico is False:
        return
    try:
        (_mensagens(user_id).delete()
         .eq("user_id", user_id).eq("campaign_name", name).execute())
    except Exception as e:
        if not _sem_tabela(e):
            raise


# ---------------------------------------------------------------------------
# Campanhas
# ---------------------------------------------------------------------------

def list_campaigns(user_id: str) -> list[dict]:
    """
    Lista todas as campanhas de um usuário com metadados resumidos.
    """
    # Importado aqui: a vitrine lê as regras de gênero de memory, que importa
    # este módulo.
    from rpg import vitrine

    result = (
        _scoped_select(user_id, "name, data")
        .order("updated_at", desc=True)
        .execute()
    )
    rows = result.data or []
    out  = []
    for row in rows:
        d = row.get("data", {})
        out.append({
            "name":        row["name"],
            "chapter":     d.get("chapter", 1),
            "location":    d.get("current_location", ""),
            "characters":  len(d.get("characters", {})),
            "events":      len(d.get("events", [])),
            "diary":       len(d.get("diary", [])),
            # A conversa não vem mais no `data` (ela tem coluna própria), e
            # baixá-la para montar o MENU era o desperdício mais caro do
            # sistema: todas as campanhas inteiras para desenhar uma lista.
            # O contador é gravado junto e responde a mesma pergunta de graça.
            # `or` para a campanha ainda no formato antigo.
            "has_history": bool(d.get("_n_historico")
                                or d.get("conversation_history")),
            # Gênero, grupo, hora do mundo, missão e último acontecimento:
            # sai do mesmo data, sem consulta a mais.
            **vitrine.resumo(d),
        })
    return out


def get_campaign(user_id: str, name: str) -> Optional[dict]:
    """
    Carrega os dados completos de uma campanha — inclusive o histórico, que
    hoje mora em coluna própria e antes morava dentro do `data`.
    """
    global _tem_coluna_historico

    colunas = "data" if _tem_coluna_historico is False else f"data, {_COLUNA_HISTORICO}"
    try:
        result = _scoped_select(user_id, colunas).eq("name", name).limit(1).execute()
        if _tem_coluna_historico is None and colunas != "data":
            _tem_coluna_historico = True
    except Exception as e:
        if not _erro_de_coluna_ausente(e):
            raise
        _tem_coluna_historico = False
        result = _scoped_select(user_id, "data").eq("name", name).limit(1).execute()

    if not result.data:
        return None
    linha = result.data[0]
    # A tabela manda quando existe e já tem linha desta campanha; a coluna é
    # o que sobra para campanha antiga e para ambiente sem o SQL rodado.
    janela = _ler_janela(user_id, name)
    return _juntar_historico(linha.get("data") or {},
                             janela if janela is not None
                             else linha.get(_COLUNA_HISTORICO))


# ---------------------------------------------------------------------------
# Escrita perdida: detectar em vez de descobrir tarde
# ---------------------------------------------------------------------------
# Duas abas na mesma campanha, ou o chat gravando enquanto a tela de saque
# grava: quem termina por último apaga o turno do outro, em silêncio e no
# documento inteiro. O `_version` dentro do `data` transforma isso em fato
# conhecido — a gravação só vale se a versão que está no banco ainda for a que
# esta sessão leu.
#
# Sem DDL: a condição é um filtro no caminho do JSON, que o PostgREST entende.
# E com desconfiança: se a condição NÃO pegar nenhuma linha, a gravação não é
# descartada antes de conferir se houve conflito de verdade — um filtro que se
# comporte diferente do esperado neste Postgrest travaria TODAS as gravações,
# que é muito pior do que o problema que ele resolve.
CAMPO_VERSAO = "_version"
_versao_condicional = True      # desligado sozinho se o filtro não servir


class ConflitoDeGravacao(Exception):
    """Alguém gravou esta campanha depois de a sessão tê-la lido."""

    def __init__(self, esperada, encontrada):
        super().__init__(f"versão esperada {esperada}, encontrada {encontrada}")
        self.esperada, self.encontrada = esperada, encontrada


def _versao_gravada(user_id: str, name: str):
    """A versão que está no banco agora, ou None se a linha não existe."""
    r = _scoped_select(user_id, "data").eq("name", name).limit(1).execute()
    if not r.data:
        return None
    return (r.data[0].get("data") or {}).get(CAMPO_VERSAO)


def save_campaign(user_id: str, name: str, data: dict,
                  versao_esperada=None) -> int:
    """
    Salva (insert ou update) os dados de uma campanha. Devolve a versão
    gravada.

    ONDE A CONVERSA VAI, na ordem de preferência:
      • tabela `historico_mensagens` (uma linha por mensagem, nada se perde);
      • coluna `historico` (a janela inteira, regravada a cada turno);
      • dentro do `data`, o formato antigo, quando não há nenhuma das duas.

    As duas primeiras não se acumulam. Assim que a tabela assume, a coluna
    PARA de ser escrita: mandar as duas seria carregar a janela inteira — os
    180 KB medidos na campanha real — em toda gravação, para guardar uma
    segunda cópia do que a tabela já guarda inteiro. Ela continua sendo LIDA
    como reserva, e volta a ser escrita sozinha se a tabela falhar.

    `versao_esperada` liga a trava contra escrita perdida: a gravação só
    acontece se o banco ainda estiver nessa versão. Levanta
    ConflitoDeGravacao quando não estiver. Sem ela, grava como sempre.
    """
    global _tem_coluna_historico, _versao_condicional

    # A conversa sai do documento sempre que houver para onde mandá-la.
    tem_onde = (_tem_coluna_historico is not False
                or _tem_tabela_historico is not False)
    resto, historico = (_separar_historico(data) if tem_onde
                        else (dict(data or {}), None))

    # A tabela primeiro: é ela que impede o corte das últimas 200 de apagar o
    # começo da campanha.
    if historico is not None:
        gravadas = _gravar_mensagens(user_id, name, historico)
        if gravadas:
            resto["_n_historico"] = gravadas

    nova = int(versao_esperada or resto.get(CAMPO_VERSAO) or 0) + 1
    resto[CAMPO_VERSAO] = nova
    linha = {"data": resto}
    # `_gravar_mensagens` acabou de descobrir se a tabela existe, então esta
    # decisão é tomada com a informação do turno, não com a da semana passada.
    manda_coluna = (historico is not None
                    and _tem_tabela_historico is not True
                    and _tem_coluna_historico is not False)
    if manda_coluna:
        linha[_COLUNA_HISTORICO] = historico

    def _gravar_sem_trava():
        _scoped_upsert(user_id, name, linha).execute()
        return nova

    try:
        if versao_esperada is None or not _versao_condicional:
            resultado = _gravar_sem_trava()
        else:
            r = (_scoped_update(user_id, linha)
                 .eq("name", name)
                 .eq(f"data->>{CAMPO_VERSAO}", str(versao_esperada))
                 .execute())
            if r.data:
                resultado = nova
            else:
                # Zero linhas: pode ser conflito de verdade, pode ser linha
                # nova, pode ser o filtro não servir neste Postgrest. Conferir
                # custa uma leitura, e só acontece neste caso raro.
                atual = _versao_gravada(user_id, name)
                if atual is None:
                    resultado = _gravar_sem_trava()
                elif str(atual) == str(versao_esperada):
                    _versao_condicional = False
                    print("Aviso: a trava de versão não filtrou nada neste "
                          "Postgrest — desligada, gravando como antes.")
                    resultado = _gravar_sem_trava()
                else:
                    raise ConflitoDeGravacao(versao_esperada, atual)
        if manda_coluna:
            _tem_coluna_historico = True
        return resultado
    except ConflitoDeGravacao:
        raise
    except Exception as e:
        if not _erro_de_coluna_ausente(e):
            raise
        # Ambiente sem a coluna: volta ao formato antigo e não tenta de novo.
        _tem_coluna_historico = False
        print("Aviso: coluna 'historico' não existe — gravando no formato "
              "antigo (rode o ALTER TABLE para aliviar as gravações).")
        antigo = dict(data or {})
        antigo[CAMPO_VERSAO] = nova
        _scoped_upsert(user_id, name, {"data": antigo}).execute()
        return nova


def delete_campaign(user_id: str, name: str) -> None:
    """Remove uma campanha do banco — inclusive a conversa dela."""
    _scoped_delete(user_id).eq("name", name).execute()
    _apagar_historico(user_id, name)
    _esquecer_a_conversa(user_id, name)


def _esquecer_a_conversa(user_id: str, name: str) -> None:
    """Os dois caches da conversa. Só o total saía, e uma campanha nova com o
    nome de uma apagada continuava a numeração da antiga."""
    _TOTAL_GRAVADO.pop((user_id, name), None)
    _ULTIMA_GRAVADA.pop((user_id, name), None)


def regravar_campanha(user_id: str, name: str, data: dict) -> int:
    """
    Troca a campanha inteira pela de `data`, INCLUSIVE a conversa.

    save_campaign só acrescenta mensagens, e de propósito. Voltar a um ponto
    anterior (rpg/rapida.py, "Tentar o final de novo") precisa do contrário: o
    que veio depois do ponto sai.
    """
    _apagar_historico(user_id, name)
    _esquecer_a_conversa(user_id, name)
    return save_campaign(user_id, name, data)


def rename_campaign(user_id: str, old_name: str, new_name: str) -> None:
    """
    Renomeia uma campanha. As mensagens são ligadas pelo NOME, então elas
    mudam junto — sem isto, renomear largava a conversa inteira órfã.
    """
    global _tem_tabela_historico
    _scoped_update(user_id, {"name": new_name}).eq("name", old_name).execute()
    if _tem_tabela_historico is False:
        return
    try:
        (_mensagens(user_id).update({"campaign_name": new_name})
         .eq("user_id", user_id).eq("campaign_name", old_name).execute())
    except Exception as e:
        if not _sem_tabela(e):
            raise
        _tem_tabela_historico = False
    _TOTAL_GRAVADO[(user_id, new_name)] = _TOTAL_GRAVADO.pop(
        (user_id, old_name), 0)


def campaign_exists(user_id: str, name: str) -> bool:
    """Verifica se uma campanha com esse nome já existe."""
    result = (
        _scoped_select(user_id, "name")
        .eq("name", name)
        .limit(1)
        .execute()
    )
    return bool(result.data)
