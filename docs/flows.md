# How a question flows through the system

Two paths reach the same knowledge base. A person searches through the web UI (or the API directly). An AI agent such as Claude Code or Cursor goes through the MCP server, which calls the same API. Both paths end in `handle()` in [api.py](../src/knowledge/api.py), which runs the shared steps in [pipeline.py](../src/knowledge/pipeline.py): `find()` searches, `answer_from()` writes the answer, and `logged()` wraps both and writes the query log. The CLI and the evals use the same three functions, so every path gets the same permission filter and the same log.

The diagrams use Mermaid. GitHub renders them, and so do most editors with a Mermaid preview.

## The short version

### A person searches

```mermaid
flowchart LR
    P[Person types a question] --> UI[Web UI]
    UI --> API[Query API]
    API --> DB[(Knowledge base)]
    DB -->|matching passages| API
    API -->|passages, or an answer with sources| UI
    UI --> P
```

1. You type a question in the web UI.
2. The UI sends it to the API.
3. The API finds the passages that best match the question, out of only the ones you're allowed to see.
4. If you clicked **Search**, you get those passages back. If you clicked **Ask**, Claude reads them first and writes an answer with numbered sources.

### A person asks an agent

```mermaid
flowchart LR
    P[Person asks Claude Code a question] --> AG[Agent]
    AG -->|calls a tool| MCP[MCP server]
    MCP --> API[Query API]
    API --> DB[(Knowledge base)]
    DB -->|matching passages| API
    API --> MCP
    MCP -->|passages as text| AG
    AG -->|answer with sources| P
```

1. You ask Claude Code (or Cursor) a question in chat.
2. The agent sees it has a knowledge base tool and decides the question fits.
3. It calls the tool. The MCP server passes the call to the same API the web UI uses.
4. The API finds matching passages, the same way it does for a search, and sends them back.
5. The agent reads the passages and writes the answer for you. If they don't answer it, it calls the tool again with different words.

The agent has three tools to choose from:

| Tool | What it does | When the agent uses it |
| --- | --- | --- |
| `search_knowledge` | Returns passages | Most of the time: the agent writes the answer itself |
| `ask_knowledge` | Returns a finished answer with sources | When you want the knowledge base's own answer |
| `read_concept` | Opens one OKF concept and lists its links | After a search lands on a concept and the answer is in a linked one |

The only difference between the two paths is who sits in the middle. A person uses the web UI. An agent uses the MCP server. Both reach the same API, so they get the same results and the same permissions.

The sections below show each path in more detail.

## 1. Standard search (web UI or API)

### User flow

```mermaid
flowchart TD
    A[Person opens the UI at localhost:5173] --> B[Picks a test user and catalogs in the side panel]
    B --> C[Types a question]
    C --> D{Search or ask?}
    D -->|Search| E["POST /search<br/>mode: hybrid by default"]
    D -->|Ask| F["POST /query<br/>mode: rerank by default"]
    E --> G[Ranked passages with distances,<br/>and the question on the 2D map]
    F --> H[Cited answer first, then each step:<br/>reword, search, rerank, answer, and cost]
    G --> I{Good enough?}
    H --> I
    I -->|No| J[Change wording, mode, k, or catalogs] --> C
    I -->|Yes| K[Open the cited source]
```

### What happens inside `/search`

A plain search is free: no call to Claude. It embeds the question locally, then runs a vector search and a keyword search and fuses them by rank.

```mermaid
sequenceDiagram
    autonumber
    participant UI as Web UI
    participant API as Query API
    participant EMB as Embedding model
    participant DB as Postgres + pgvector
    participant PIPE as pipeline.py
    participant LOG as query_log

    UI->>API: POST /search {question, k, catalogs}<br/>headers X-User, X-Caller: ui
    API->>API: identify(): X-User → access groups
    API->>PIPE: handle() opens logged(), then calls find()
    PIPE->>EMB: embed_query(question)
    EMB-->>PIPE: 384-number vector
    par Vector side
        PIPE->>DB: nearest 30 chunks by cosine distance, HNSW index<br/>WHERE access_groups && groups AND catalog = ANY(catalogs)
    and Keyword side
        PIPE->>DB: 30 chunks by full-text match<br/>same WHERE clause
    end
    DB-->>PIPE: two ranked lists
    PIPE->>PIPE: fuse(): reciprocal rank fusion, keep top k
    PIPE-->>API: hits and the question's vector
    PIPE->>LOG: logged() closes: one row with who, question, mode, chunk ids, timing
    API-->>UI: hits, timings, position on the 2D map
```

The permission filter sits inside the SQL, so a chunk the user may not see never leaves the database. Catalogs only narrow the search.

The vector side walks an HNSW index rather than comparing with every chunk. `EF_SEARCH` sets how many candidates it keeps while walking; `EXACT_SEARCH = True` compares with every chunk instead, which is slower but never misses.

If a Claude step fails (only possible in `rewrite` or `rerank` mode), `logged()` still writes the row, with the error.

### What `/query` adds

`/query` uses the `rerank` mode by default and then writes an answer. Each Claude step costs a little, which the UI shows.

```mermaid
flowchart LR
    Q[Question] --> RW["Rewrite<br/>small Claude model writes 2 other wordings"]
    RW --> S["Hybrid search<br/>for the question and each wording"]
    S --> F[Fuse all lists by rank]
    F --> RR["Rerank<br/>Claude picks the best k from 30"]
    RR --> N["Add neighbors<br/>1 chunk each side, same section"]
    N --> P["Prompt: question + numbered chunks,<br/>answer only from them, cite [n]"]
    P --> A[Claude writes the answer]
    A --> C["check_citations()<br/>split citations into real and made-up numbers"]
    C --> R[Answer + citations + cost]
```

Settings for every box live in [config.py](../src/knowledge/config.py): `RETRIEVAL_MODE`, `ANSWER_MODE`, `TOP_K`, `CANDIDATES`, `RRF_K`, `REWRITES`, `NEIGHBORS`, `EXACT_SEARCH`, `EF_SEARCH`, `HELPER_MODEL` (rewrite and rerank) and `CLAUDE_MODEL` (the answer).

In code, `find()` covers everything up to and including the neighbors, and `answer_from()` covers the prompt, the answer and the citation check.

## 2. MCP (an AI agent asks)

### Setup: how the agent finds the tools

The agent starts the MCP server itself, as a child process, and talks to it over stdin and stdout. The server is a thin translator: every tool call becomes an HTTP request to the API.

```mermaid
flowchart LR
    CFG[".mcp.json or .cursor/mcp.json<br/>command + KNOWLEDGE_USER"] --> AG[Claude Code or Cursor]
    AG -->|starts process, stdio| MCP[MCP server<br/>mcp_server.py]
    MCP -->|"on connect: INSTRUCTIONS,<br/>tool names, docstrings, parameters"| AG
    MCP -->|HTTP, X-User = KNOWLEDGE_USER<br/>X-Caller = mcp| API[Query API]
    API --> DB[(Postgres)]
```

The user is fixed in the config, not a tool parameter. An agent can choose catalogs, but it can't be talked into searching as `executive`.

### User flow: how the agent picks a tool

The agent decides which tool to call from the instructions and docstrings alone. That text works like a prompt.

```mermaid
flowchart TD
    U[Person asks the agent a question] --> D{Does it fit a catalog<br/>named in INSTRUCTIONS?}
    D -->|No| X[Agent answers without the tools]
    D -->|Yes| W{Does the person want<br/>the knowledge base's own answer?}
    W -->|Usually no| S["search_knowledge<br/>fast, free, returns passages"]
    W -->|Yes| K["ask_knowledge<br/>~1.5 cents, returns a cited answer"]
    S --> R{Do the passages answer it?}
    R -->|No| S2[Search again: new words,<br/>higher k, or one part at a time] --> R
    R -->|Landed on an OKF concept,<br/>answer is in a linked one| C["read_concept<br/>whole concept + its links"]
    C --> R
    R -->|Yes| A[Agent writes the answer,<br/>citing section, catalog, file]
    K --> KA{Answered?}
    KA -->|Yes| A2[Agent relays the cited answer]
    KA -->|NO ANSWER FOUND| S
```

### Sequence: one `search_knowledge` call

```mermaid
sequenceDiagram
    autonumber
    actor P as Person
    participant AG as Agent
    participant MCP as MCP server
    participant API as Query API
    participant DB as Postgres

    P->>AG: "What is GitLab's parental leave policy?"
    AG->>AG: reads tool descriptions, picks search_knowledge
    AG->>MCP: tools/call search_knowledge {question, k, catalogs: [company]}
    MCP->>API: POST /search<br/>X-User: employee, X-Caller: mcp
    API->>DB: find(): hybrid search, filtered by employee's groups
    DB-->>API: ranked chunks
    API->>API: logged() writes the query log, caller = mcp
    API-->>MCP: hits as JSON
    MCP->>MCP: label(): section, catalog, file,<br/>LEGACY or DEPRECATED flags
    MCP-->>AG: passages as plain text, separated by ---
    AG->>AG: checks the passages actually answer it
    AG-->>P: answer in its own words, with citations
```

`ask_knowledge` follows the same path to `POST /query` instead, and the answer is written by the API's Claude model rather than the agent. `read_concept` goes to `GET /concept`, a lookup with no ranking and no Claude, filtered by the same groups.

## Side by side

| | Standard search | MCP |
| --- | --- | --- |
| Who asks | A person, in the UI or with curl | An agent, for a person |
| Who is the user | Chosen in the UI, sent as `X-User` | Fixed in `.mcp.json` as `KNOWLEDGE_USER` |
| Who writes the answer | `/query`'s Claude model | Usually the agent itself, from `search_knowledge` passages |
| Can it search twice | The person retries by hand | The agent retries on its own |
| Result format | JSON with scores, timings, map position | Plain text labeled for citing |
| Filter and log | `handle()` in api.py, through `find()` and `logged()` in pipeline.py | The same path, `caller = mcp` |

## Places to experiment

- Rewrite a docstring in [mcp_server.py](../src/knowledge/mcp_server.py), for example drop "Prefer this tool", and watch whether the agent calls `ask_knowledge` more often. Check with `scripts/show_log.py`.
- Change `KNOWLEDGE_USER` in `.mcp.json` to a lower-permission user and ask the agent about restricted content.
- Switch `RETRIEVAL_MODE` between `vector`, `keyword`, and `hybrid` and compare the UI results for the same question.
