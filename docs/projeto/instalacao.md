[Documentação](../README.md)

# Configuração e execução

## Pré-requisitos

- Python 3.10+
- Projeto Supabase com:
  - Auth habilitado (confirmação de e-mail recomendada).
  - Tabela `campaigns(user_id uuid, name text, data jsonb,
    updated_at timestamptz)` + chave composta `(user_id, name)`.
  - RLS configurada (opcional, service key é usada do servidor).

## Variáveis de ambiente

```bash
export SUPABASE_URL="https://xxxx.supabase.co"
export SUPABASE_ANON_KEY="..."           # GoTrue (login do navegador)
export SUPABASE_SERVICE_KEY="..."        # Postgrest (servidor escreve campanhas)

# Opcional, modelos locais via Ollama
export OLLAMA_API_BASE="http://localhost:11434"
```

As chaves de **Gemini** e **DeepSeek** são fornecidas pelo jogador no menu e
guardadas cifradas na conta dele (`rpg/chaves.py`).

## Dependências

O `requirements.txt` do repositório fixa as versões testadas (Python 3.10+).
Núcleo mínimo:

```
Flask, gunicorn, google-adk (1.31.1), google-genai, litellm,
postgrest, gotrue, authlib, requests
```

```bash
pip install -r requirements.txt
```

Para desenvolver e rodar os testes, `requirements-dev.txt` acrescenta o
`pytest`. Ele fica **fora** do `requirements.txt` de propósito: esse é o que
o Render instala em produção, e o runtime não precisa de pytest.

```bash
pip install -r requirements-dev.txt
```

## Rodar local

```bash
python server.py
# Acesse http://0.0.0.0:7777
```

## Deploy (Render)

O repositório vem com `render.yaml` configurado:

```yaml
services:
  - type: web
    runtime: python
    buildCommand: pip install -r requirements.txt
    # --preload: importa o app no master antes de abrir a porta, evita o
    # "Port scan timeout" do Render (porta aberta = app pronto).
    startCommand: gunicorn server:app --worker-class gthread
                  --threads 4 --timeout 120 --preload --bind 0.0.0.0:$PORT
    envVars:
      - SUPABASE_URL / SUPABASE_ANON_KEY / SUPABASE_SERVICE_KEY
```

As chaves do Supabase ficam nos *Environment* do Render. As chaves de
Gemini/DeepSeek são de cada jogador, cifradas na conta, não do ambiente.
