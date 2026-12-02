# Finance Agent

Agente de IA no Discord que gerencia as despesas de uma planilha do Google Sheets.
Você conversa em linguagem natural ("quanto sobrou pra mim em julho?", "lança 45,90 de mercado no Pix") e o agente lê ou altera a planilha por meio de ferramentas (MCP). Ele também usa RAG para buscas por significado e mantém o contexto da conversa sob controle. Todas as execuções são rastreadas no LangSmith.

## Funcionalidades

- **Bot no Discord**: responde quando é mencionado, divide respostas longas (limite de 2000 caracteres) e aceita uma lista de usuários autorizados.
- **Agente com tool calling** (Groq, `llama-3.3-70b-versatile` por padrão): laço limitado por `AGENT_MAX_STEPS`, erros de ferramentas devolvidos ao modelo para que ele se corrija, e rotação entre várias chaves Groq em caso de rate limit.
- **Planilha via MCP**: 9 ferramentas de leitura e escrita (resumo, saldo, receitas, despesas filtradas por pessoa e status de pagamento, comparação entre meses, cartão de crédito parcelado, marcar como pago). As escritas preservam formatação, checkbox, fórmulas `SUM` e tabelas dinâmicas.
- **RAG** (ChromaDB + sentence-transformers) com duas fontes:
  - `spreadsheet`: cada linha de despesa, receita e cartão da planilha, reindexada na inicialização e após qualquer escrita.
  - `knowledge`: arquivos `.md`/`.txt` da pasta `api/knowledge/` (regras, glossário, anotações).
  O agente decide quando chamar a ferramenta `semantic_search`.
- **Controle de contexto**: memória por sessão (um usuário do Discord = uma sessão) guardando só as mensagens visíveis, com janela máxima, TTL e descarte LRU. Resultados de ferramentas são truncados.
- **Observabilidade**: traces no LangSmith (cadeia, chamada ao LLM e cada ferramenta), agrupados por `session_id`. Segredos e clientes não são enviados nos traces.

## Arquitetura

```
Discord ──▶ discord_bot ──HTTP──▶ api (FastAPI) ──▶ Groq (LLM)
                                   │  ├─ ConversationMemory (contexto por sessão)
                                   │  ├─ RagService ──▶ ChromaDB (planilha + knowledge/)
                                   │  └─ LangSmith (traces)
                                   │
                                   └─ stdio ──▶ mcp_server (FastMCP) ──▶ Google Sheets
```

Fluxo de uma mensagem: o bot envia `{prompt, session_id}` → a API monta `system prompt + histórico + pergunta` → o LLM pede ferramentas (MCP ou `semantic_search`) → os resultados voltam ao LLM até ele responder → a resposta é salva na memória e devolvida ao Discord. Se houve escrita, o índice RAG da planilha é atualizado em segundo plano.

## Estrutura

```
.
├── docker-compose.yml
├── api/
│   ├── main.py                    # app FastAPI, lifespan, /health
│   ├── app/
│   │   ├── core/                  # config, logging, tracing, security
│   │   ├── controllers/           # rotas HTTP
│   │   ├── schemas/               # modelos de request/response
│   │   ├── usecases/              # AgentUseCase (laço do agente)
│   │   ├── services/              # memory, rag_service, local_tools
│   │   ├── prompts/               # system prompt
│   │   └── dependencies.py        # composição das dependências
│   ├── infrastructure/            # chroma/, groq/, mcp/ (adaptadores externos)
│   ├── knowledge/                 # seus documentos para o RAG
│   └── tests/
├── mcp_server/
│   ├── main.py, server.py, config.py
│   ├── tools/                     # read.py, write.py, export.py
│   ├── domain/                    # parsing e layout (lógica pura)
│   ├── infrastructure/            # sheets.py, sheet_writer.py (gspread)
│   └── tests/
└── discord_bot/                   # bot.py, api_client.py, text_utils.py, config.py
```

## Pré-requisitos

- Python 3.12 e Docker (opcional, mas recomendado)
- Conta de serviço do Google com a planilha compartilhada com o `client_email` dela (permissão de editor)
- Token de um bot do Discord com o intent **Message Content** habilitado
- Chave(s) da [Groq](https://console.groq.com) e chave do [LangSmith](https://smith.langchain.com)

## Configuração

Cada serviço tem seu `.env`. Copie os exemplos e preencha:

```bash
cp api/.env.example api/.env
cp mcp_server/.env.example mcp_server/.env
cp discord_bot/.env.example discord_bot/.env
```

| Arquivo | Variável | Descrição |
|---|---|---|
| `api/.env` | `GROQ_API_KEYS` | Uma ou mais chaves separadas por vírgula |
| | `LLM_MODEL` | Modelo Groq (padrão `llama-3.3-70b-versatile`) |
| | `LANGSMITH_API_KEY`, `LANGSMITH_PROJECT`, `LANGCHAIN_TRACING_V2`, `LANGCHAIN_ENDPOINT` | Tracing |
| | `MEMORY_MAX_MESSAGES`, `MEMORY_MAX_SESSIONS`, `MEMORY_TTL_SECONDS` | Limites da memória |
| | `AGENT_MAX_STEPS` | Máximo de rodadas LLM/ferramentas por pergunta |
| | `API_SHARED_SECRET` | Opcional. Se definido, exige o header `X-API-Key` |
| `mcp_server/.env` | `GOOGLE_CREDENTIALS` | JSON da conta de serviço, em uma linha |
| | `SPREADSHEET_ID` | ID na URL da planilha |
| | `PEOPLE` | Nomes das pessoas na planilha, separados por vírgula |
| | `SHEET_YEAR`, `TIMEZONE` | Opcionais (ano atual e `America/Sao_Paulo`) |
| `discord_bot/.env` | `DISCORD_TOKEN` | Token do bot |
| | `ALLOWED_USER_IDS` | IDs de usuários autorizados, separados por vírgula |
| | `API_SHARED_SECRET` | Mesmo valor da API, se usado |

> **Nunca versione os arquivos `.env`.** O `.gitignore` já os exclui e o `.dockerignore` impede que entrem nas imagens.

## Executando

### Docker

```bash
docker compose up --build
```

A API sobe em `http://127.0.0.1:8000`. O bot só inicia depois que `/health` responde. O primeiro start baixa o modelo de embeddings (alguns minutos).

### Local (sem Docker)

```bash
cd api && python -m venv .venv && source .venv/bin/activate
pip install -r requirements-dev.txt
uvicorn main:app --reload

# em outro terminal
cd discord_bot && pip install -r requirements.txt
API_URL=http://localhost:8000/agent/chat python bot.py
```

O servidor MCP não precisa ser iniciado à parte: a API o executa como subprocesso.

## Estrutura esperada da planilha

Uma aba por mês (`JAN` … `DEZ`) com as seções `Despesas Fixas`, `Despesas Variáveis`, `Entradas - <pessoa>` e `Cartão de crédito - <pessoa>`, cada uma terminando em uma linha `Total`. A posição das colunas segue a planilha original do projeto. Para que `get_summary` devolva o saldo individual de cada pessoa, liste os nomes em `PEOPLE` (`mcp_server/.env`). Para outro layout, ajuste `mcp_server/tools/` e `mcp_server/infrastructure/sheet_writer.py`.

Regra do cartão: compras até o dia 20 entram na fatura do mês seguinte; depois do dia 20, dois meses à frente. Como a planilha cobre um único ano, parcelas que passam de dezembro são recusadas (nada é inserido).

## RAG

- Coloque `.md`/`.txt` em `api/knowledge/` (veja `finance_rules.example.md`).
- Reindexar manualmente: `curl -X POST http://127.0.0.1:8000/agent/reindex` (com `-H "X-API-Key: ..."` se configurado).
- A planilha é reindexada na inicialização (`RAG_INDEX_ON_STARTUP=true`) e depois de cada escrita feita pelo agente.

## API

| Método | Rota | Descrição |
|---|---|---|
| `POST` | `/agent/chat` | Corpo: `{"prompt": "...", "session_id": "..."}`. Resposta: `{"message": "..."}` |
| `POST` | `/agent/reindex` | Reconstrói os índices RAG |
| `GET` | `/health` | Verificação de saúde |

## Testes

```bash
cd mcp_server && python -m pytest        # parsing, datas, layout, export
cd api && GROQ_API_KEYS=x python -m pytest   # memória e laço do agente (LLM/MCP simulados)
```

## Segurança

- Segredos só em `.env` (ignorados pelo Git e pelas imagens Docker).
- O bot só atende os usuários listados em `ALLOWED_USER_IDS`. Se a lista estiver vazia, recusa todos (o agente tem permissão de escrita na planilha).
- A API publica a porta apenas em `127.0.0.1` por padrão; defina `API_SHARED_SECRET` antes de expô-la.
- Contêineres rodam sem root; o volume do servidor MCP é montado somente leitura.
- Os traces do LangSmith contêm o texto das perguntas e dos resultados da planilha. Use um projeto seu e privado.
- Se uma chave já foi enviada para qualquer lugar (chat, commit, print), gere outra e revogue a antiga.

## Stack

FastAPI · Groq · MCP (FastMCP) · gspread · ChromaDB · sentence-transformers · LangSmith · discord.py · Docker
