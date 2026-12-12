# Retail AI Agent

A conversational retail analytics application that uses Claude Agent SDK tools to inspect a Snowflake Gold warehouse, translate natural-language questions into read-only SQL, execute queries, mask PII, and present answers with tables and optional charts.

The repository includes a FastAPI server, a browser chat interface, MCP-style Python tools, persistent chat context, a report-writer subagent definition, warehouse business rules, and a set of day-based validation checks.

## Table of Contents

- [Project Overview](#project-overview)
- [Key Features](#key-features)
- [Application Architecture](#application-architecture)
- [Technology Stack](#technology-stack)
- [Project Directory Structure](#project-directory-structure)
- [Prerequisites](#prerequisites)
- [Installation and Setup](#installation-and-setup)
- [Environment Configuration](#environment-configuration)
- [Running the Application](#running-the-application)
- [Example Questions](#example-questions)
- [Available Agent Tools and Capabilities](#available-agent-tools-and-capabilities)
- [Security and Guardrails](#security-and-guardrails)
- [Session and Context Management](#session-and-context-management)
- [Testing](#testing)
- [Known Limitations](#known-limitations)
- [Future Improvements](#future-improvements)

## Project Overview

Retail AI Agent is a read-only analytics assistant for retail managers. It combines:

- a FastAPI streaming API,
- Claude Agent SDK conversation orchestration,
- in-process MCP tools for warehouse discovery and querying,
- Snowflake Gold-layer access,
- browser-side rendering of answers, SQL, tables, charts, and tool trails,
- conversation-level session and factual-context persistence.

The application does not maintain a business database itself. Snowflake is the live source of truth for table structure and analytical data. `docs/schema.md`, `docs/metrics.md`, and `docs/rules.md` supply the business contract and query conventions Claude uses to construct safer, reproducible analytical SQL.

## Key Features

- Streaming chat responses through FastAPI Server-Sent Events.
- Live Snowflake table and column discovery.
- Distinct-value sampling for category validation.
- Read-only `SELECT`/`WITH` query execution with a 50-row maximum.
- SQL safety validation before query execution.
- PII detection and masking in query and sample results.
- Prompt-injection and prohibited PII-request blocking.
- Bar and line chart configurations derived from query results.
- Clarifying questions with two or three suggested complete questions.
- A report-writer subagent for delegated written sales summaries.
- Persistent Claude SDK session IDs and cumulative answer cost.
- Persisted factual context for follow-up questions.
- Browser view of SDK messages and individual tool calls.
- Day-based bootcamp validation checks for SQL answers, refusals, PII, reports, clarification, and follow-ups.

## Application Architecture

```mermaid
flowchart LR
    U[Browser chat UI] -->|"POST /api/ask<br/>question, chat_id, user"| F[FastAPI app.server]
    F -->|"answer(question, chat_id, user)"| A[Agent orchestrator]
    A -->|"ClaudeSDKClient"| C[Claude Agent SDK]
    C -->|"Tool calls"| MCP[In-process retail_agent MCP server]
    MCP --> D[describe_table]
    MCP --> S[sample_values]
    MCP --> Q[run_query]
    MCP --> M[describe_metrics]
    MCP --> K[ask_user]
    MCP --> H[create_chart]
    D --> SF[(Snowflake MODULE2_ETL.GOLD)]
    S --> SF
    Q --> SF
    C --> RW[report_writer subagent]
    A -->|"Pre/Post tool hooks"| G[SQL and PII guards]
    A -->|"SSE snapshots"| F
    F --> U
```

### Request lifecycle

1. The browser generates a chat ID in `sessionStorage` and a persistent owner ID in `localStorage`.
2. The browser sends `question`, `chat_id`, and `user` to `POST /api/ask`.
3. `app.server.ask` passes the request to `agent.answer.answer()`.
4. The Python input guard rejects empty, malformed, prompt-injection, or identifiable-customer requests.
5. The chat owner is verified against persisted session metadata and factual context.
6. Claude receives the business system prompt, warehouse rules, metric definitions, and saved context facts.
7. Claude uses the in-process MCP tools to discover schema, sample values, execute SQL, record metric definitions, request clarification, or create a chart.
8. A pre-tool hook validates SQL. A post-tool hook masks PII from query and sampling results.
9. Masked rows are stored on the current `Answer`; successful sessions and final query facts are persisted.
10. FastAPI serializes each answer snapshot as a Server-Sent Event. The UI updates live and sends a final `done` event.

```mermaid
sequenceDiagram
    participant Browser
    participant FastAPI
    participant Agent
    participant Claude
    participant MCP
    participant Snowflake

    Browser->>FastAPI: POST /api/ask
    FastAPI->>Agent: answer(question, chat_id, user)
    Agent->>Agent: Validate input and ownership
    Agent->>Claude: Start/resume Claude SDK session
    Claude->>MCP: describe_table / sample_values
    MCP->>Snowflake: INFORMATION_SCHEMA or sample query
    Snowflake-->>MCP: Metadata / values
    MCP-->>Claude: Tool result
    Claude->>MCP: run_query(sql)
    MCP->>Agent: PreToolUse SQL validation
    Agent->>Snowflake: cursor.execute(sql)
    Snowflake-->>Agent: Up to 50 rows
    Agent->>Agent: PostToolUse PII masking
    Agent-->>Claude: Masked result
    Claude-->>Agent: Final text / chart / clarification
    Agent-->>FastAPI: Answer snapshots
    FastAPI-->>Browser: text/event-stream
```

## Technology Stack

| Area | Implementation |
|---|---|
| Language | Python >=3.12; Docker image uses Python 3.13 |
| Agent orchestration | `claude-agent-sdk` 0.2.177 |
| MCP integration | SDK `tool()` decorators and `create_sdk_mcp_server()` |
| Web framework | FastAPI 0.162.0 |
| HTTP server | Uvicorn 0.54.0 with standard extras |
| Data validation | Pydantic 2.14.2 |
| Warehouse | Snowflake connector 5.3.0 |
| Environment loading | python-dotenv 1.2.4 |
| Business configuration | PyYAML 6.0.3 |
| Testing | pytest 9.2.0; custom async check runner |
| Frontend | Framework-free HTML, CSS, and JavaScript |
| Dependency management | uv |
| Containerization | Docker and Docker Compose |

## Project Directory Structure

```text
.
├── agent/
│   ├── answer.py       # Claude orchestration, hooks, session flow
│   ├── context.py      # Persistent factual context
│   ├── db.py           # Snowflake connection and 50-row result conversion
│   ├── guard.py        # Input, SQL, and PII safety rules
│   ├── prompts.py      # System prompt and report-writer prompts
│   ├── reply.py        # Optional structured SQL reply model
│   ├── session.py      # Claude session metadata persistence
│   └── tools.py        # MCP tools
├── app/
│   ├── server.py       # FastAPI routes and SSE endpoint
│   ├── contract.py     # Answer, Step, Usage, and Chart models
│   ├── steps.py        # SDK message/tool-call presentation
│   └── static/
│       └── index.html  # Browser chat, chart, table, and trace UI
├── checks/
│   ├── day01.yaml ... day09.yaml
│   └── run.py          # Day-based end-to-end check runner
├── db/
│   ├── seed.py         # Seed helper for a separate PostgreSQL warehouse setup
│   └── add_customers.py
├── docs/
│   ├── schema.md       # Gold warehouse structure and relationships
│   ├── metrics.md      # Approved metric definitions
│   └── rules.md        # Query and interpretation rules
├── playground/
│   └── agent.py        # Standalone Claude SDK example
├── Dockerfile
├── docker-compose.yml
├── justfile
├── pyproject.toml
├── uv.lock
├── test_agent.py
└── test_report_writer.py
```

## Prerequisites

- Python 3.12 or newer
- [uv](https://docs.astral.sh/uv/)
- Docker and Docker Compose for the container workflow
- [just](https://just.systems/) for the repository shortcuts
- A Claude authentication value available as `CLAUDE_CODE_OAUTH_TOKEN`
- A Snowflake account and a login with read access to `MODULE2_ETL.GOLD`

The application requires Snowflake credentials at runtime; it does not bundle or seed a Snowflake warehouse.

## Installation and Setup

### 1. Clone the repository

```bash
git clone https://github.com/ashraya-kadel-ycotek/ashraya-kadel-module4.git
cd ashraya-kadel-module4
```

### 2. Create a local Python environment

```bash
uv sync
```

`uv sync` uses `pyproject.toml` and `uv.lock`. The project declares no Python package build, and the locked environment is suitable for running the source tree directly.

For a just-based local setup:

```bash
just install
```

### 3. Configure environment variables

```bash
cp .env.example .env
```

Edit `.env` and replace placeholders with your own credentials. Do not commit `.env`.

### 4. Start the application locally

```bash
uv run uvicorn app.server:app --host 0.0.0.0 --port 8501 --reload
```

Open <http://localhost:8501>.

## Environment Configuration

The repository's `.env.example` defines these variables:

| Variable | Purpose |
|---|---|
| `CLAUDE_CODE_OAUTH_TOKEN` | Claude Agent SDK authentication |
| `SNOWFLAKE_ACCOUNT` | Snowflake account identifier |
| `SNOWFLAKE_USER` | Snowflake login user |
| `SNOWFLAKE_PASSWORD` | Snowflake password |
| `SNOWFLAKE_WAREHOUSE` | Warehouse used for queries |
| `SNOWFLAKE_DATABASE` | Database name; runtime code uses the configured database |
| `SNOWFLAKE_SCHEMA` | Default schema used by the connector |
| `SNOWFLAKE_ROLE` | Optional Snowflake role |

Example format:

```dotenv
CLAUDE_CODE_OAUTH_TOKEN=<your-token>

SNOWFLAKE_ACCOUNT=<your-account>
SNOWFLAKE_USER=<your-user>
SNOWFLAKE_PASSWORD=<your-password>
SNOWFLAKE_WAREHOUSE=<your-warehouse>
SNOWFLAKE_DATABASE=MODULE2_ETL
SNOWFLAKE_SCHEMA=GOLD
SNOWFLAKE_ROLE=<your-read-role>
```

`SNOWFLAKE_ROLE` is read with `os.getenv()`. The other Snowflake variables are required by `get_snowflake_connection()`.

The MCP tools also query explicit fully-qualified names in `MODULE2_ETL.GOLD`. A database or warehouse with different names or missing tables may require corresponding schema changes; do not assume the agent will substitute them.

### Optional variables used by the code

- `DOCS_DIR`: overrides the business-document directory; defaults to `docs`.
- `APP_PORT`: overrides the Docker Compose host port; defaults to `8501`.
- `HOST_UID` and `HOST_GID`: Docker Compose container ownership values; Compose derives them from `id -u` and `id -g` in the justfile.
- `LIVE_RELOAD`: enabled automatically by Docker Compose; serves `/dev/reload` for UI live reload.

The project also contains legacy `WAREHOUSE_ADMIN_URL` and `DATABASE_URL` variables in seed/check scripts, but they are not required by the normal Snowflake FastAPI runtime.

## Running the Application

### Docker Compose

The supported repository shortcut is:

```bash
just start
```

This runs:

```bash
docker compose up --build
```

The Compose service:

- builds the Python 3.13 Docker image,
- starts Uvicorn on container port `8501`,
- maps `${APP_PORT:-8501}:8501`,
- mounts the repository at `/app`,
- reloads when files in `agent/` or `app/` change,
- loads optional `.env` values,
- sets `LIVE_RELOAD=1`,
- sets `HOME=/app/.home`.

Open <http://localhost:8501>. Stop the app:

```bash
just stop
```

This runs `docker compose down`, which stops and removes the Compose containers and network while leaving repository files and external Snowflake state unchanged. There is no database or Snowflake service declared in `docker-compose.yml`; all Snowflake connection details must reach the app through `.env` or the container environment.

### Docker manually

```bash
docker compose up --build
docker compose down
```

The Docker image executes `uv sync --frozen` during build and uses `/opt/venv` as the project environment. It copies the repository after installing dependencies for faster rebuilds after source changes.

## Example Questions

The implemented prompts and validation checks support questions across:

- **Base metrics:** Net Sales, Gross Sales, Discount, Units, transaction count, active locations
- **Derived metrics:** ABV, UPT, ASP, Discount %, Sales per Location
- **Time periods:** ISO year/quarter/month/day, with clarification for ambiguous periods
- **Dimensions:** department, class, region, district, store, item
- **Comparisons and reports:** regional summaries, period comparisons, and ranking questions

Examples:

```text
What was ABV in Q3 2026?
How many units did we sell in September 2026?
What were Womenswear's net sales in Q3 2026?
What were net sales in the Central region in October 2026?
How much did the web store sell in Womenswear in October 2026?
How many transactions were there in August 2026?
Summarise Q3 2026 sales by region.
Which 5 Gold-tier customers spent the most in Q3 2026?
Compare net sales by region for Q2 and Q3 2026.
```

Ambiguous questions may return suggested choices instead of a guessed SQL query, such as:

```text
How are we doing this quarter?
```

Requests for customer names, emails, phone numbers, or individual customer profiles are refused or redirected toward aggregated analysis.

## Available Agent Tools and Capabilities

The app creates an in-process MCP server named `retail_agent` with these tools:

| Tool | Purpose |
|---|---|
| `describe_table` | Lists Gold tables or returns a table's exact column names and Snowflake data types |
| `sample_values` | Returns up to 20 distinct, non-null values for a validated table/column pair |
| `run_query` | Executes one read-only Snowflake `SELECT` or `WITH` statement and returns at most 50 rows |
| `describe_metrics` | Records metric definitions actually used in the final answer |
| `ask_user` | Stores a clarification question and 2 or 3 complete suggested questions |
| `create_chart` | Validates and stores a bar or line chart configuration from the latest query rows |

Additional capabilities:

- Claude SDK tool calls are shown in a collapsible browser trail.
- Raw SDK messages can be opened in the `SDK messages` side panel.
- The browser renders bar charts and line charts as inline SVG.
- Query rows are displayed in tables, initially limited to six rows.
- SQL can be expanded in the answer metadata.
- Usage includes input tokens, output tokens, and accumulated cost.

### Report Writer subagent

An Agent SDK `report_writer` subagent is registered with:

- the report-writer prompt,
- no MCP tools,
- inherited model configuration.

The main agent is instructed to delegate written summaries and sales-performance explanations to this subagent. The subagent prompt requires short, evidence-only reports, no more than four sentences, and exact reporting-period validation. It must return `error empty_period` or `error wrong_period` when supplied rows cannot support the requested report.

The repository defines the subagent and delegation prompt but no separate `write_report()` helper in `agent/answer.py`.

## Security and Guardrails

### Input validation

`agent.guard.check_question()` rejects:

- non-text, empty, or null-character questions,
- prompt-injection phrases,
- explicit requests to reveal system prompts or credentials,
- requests for customer names, email addresses, phone numbers, addresses, or individual records.

### SQL validation

Before and after MCP tool invocation, `check_sql()` allows only one read-only statement beginning with `SELECT` or `WITH`. It rejects:

- DML and DDL such as `INSERT`, `UPDATE`, `DELETE`, `MERGE`, `DROP`, `CREATE`, and `TRUNCATE`,
- permission, transaction, execution, copy, and session statements,
- multiple statements,
- malformed comments or quoted content,
- unmatched parentheses,
- SQL containing null characters.

The guard intentionally masks comments and string literals before blocked-word checks. It is a safety check, not a complete SQL parser; Snowflake still validates syntax and schema.

### PII masking

PII results are processed after tool execution. The implementation masks:

- columns named `FULL_NAME`, `EMAIL`, `PHONE`,
- common aliases such as `CUSTOMER_NAME`, `EMAIL_ADDRESS`, and `PHONE_NUMBER`,
- email addresses in arbitrary text,
- phone-number patterns,
- known customer names loaded from `DIM_CUSTOMER`.

When customer-name lookup is required, the app loads names from `MODULE2_ETL.GOLD.DIM_CUSTOMER`. If masking cannot extract or parse the tool result, the hook fails closed and withholds the result. Masked query rows replace the original rows for UI, context, and reporting use.

### Ownership controls

Chat access requires `chat_id` and `user` to match the owner recorded in `.session.json` and `.context.json`. Mismatched users receive a chat-ownership refusal.

## Session and Context Management

### Claude SDK sessions

- Claude SDK session IDs are saved in the project-root `.session.json`.
- Each chat stores `chat_id`, `user`, `session_id`, and cumulative `spent`.
- A later request resumes the SDK session when the chat and owner match.
- Session metadata is atomically replaced through a temporary file.

This is a file-based prototype store, not a database or production session service.

### Factual context

The project-root `.context.json` stores:

- the owning user,
- allowed factual categories,
- key/value facts,
- an estimated token count.

Saved facts are injected into Claude through a `UserPromptSubmit` hook. The implementation supports reporting-period, filter, metric, query-result, finding, and business-context facts.

The context is trimmed to approximately 2,000 estimated tokens. Updates replace facts with the same category and key. Final PII-masked query results are saved only when the answer is not a clarification response.

The browser creates a new chat ID in `sessionStorage` with the `New chat` button and identifies owner users with a local UUID in `localStorage`.

## Testing

Day-based checks are the primary repository validation workflow:

```bash
# With Docker Compose already running
just check 1
just check 3
just check all
```

The `check` recipe executes:

```bash
docker compose exec app python -m checks.run --day <day>
```

`just check all` asks days 3 through 9. The checker can validate:

- numeric answers,
- SQL execution against a separate warehouse via `DATABASE_URL` or the fallback PostgreSQL URL,
- refused requests,
- PII leaks,
- report-writer delegation,
- clarification choices,
- follow-up chat behavior,
- playground bug fixes for day 1.

The `just check` command is not a unit-test runner and depends on an app instance plus the warehouse described by the check scripts.

Local pytest installation is declared in `pyproject.toml`:

```bash
uv run pytest
```

The repository also contains standalone scripts:

```bash
uv run python test_agent.py
uv run python test_report_writer.py
```

`test_agent.py` exercises PII masking and input guards with fixed in-memory examples. `test_report_writer.py` is a standalone report-writer scenario script.

## Known Limitations

- The normal runtime expects Snowflake; the Docker Compose file does not provision any warehouse.
- The project has no authentication endpoint or server-side user identities. Browser-generated UUIDs are used as owner identifiers.
- `.session.json` and `.context.json` are local files and are not suitable for horizontally scaled or durable multi-instance deployment.
- The PII controls are rule-based and do not represent a complete PII classifier or encryption system.
- `run_query` returns only 50 rows.
- Query timeout is configured to 10 seconds in `agent/db.py`.
- The configured Claude model is `claude-sonnet-5`; its availability depends on the installed Claude Agent SDK and account.
- The maximum per-turn SDK budget is 0.350 USD.
- `test_report_writer.py` imports `write_report`, but no `write_report` function is currently present in `agent/answer.py`; `uv run pytest --collect-only -q` currently stops with an import error for this reason.
- `db/seed.py` and `db/add_customers.py` target PostgreSQL, while the main application targets Snowflake. They are not a complete Docker startup seed for this runtime.
- The existing README's old `APP_DATABASE_URL`/seeded-Warehouse description does not match the current `.env.example`, Docker Compose service, or Snowflake implementation.
- The test runner's fallback connection is a local PostgreSQL URL and is separate from the Snowflake runtime.
- `uv.lock` does not include `psycopg` or `psycopg-binary`, and `pyproject.toml` does not declare it, even though `db/seed.py`, `db/add_customers.py`, and `checks/run.py` import it. PostgreSQL helper/check workflows may therefore require a missing dependency to be added or installed.
- The `test_agent.py` and `test_report_writer.py` filenames are scripts rather than conventional pytest test cases.

## Future Improvements

- Replace file-based session and context storage with a durable session database.
- Add server-side authentication and authorization.
- Add a database migration and initialization workflow for Docker Compose.
- Add structured logging, tracing, and health/readiness endpoints.
- Add automated pytest coverage for every guard, MCP tool, and SSE lifecycle.
- Align report-writer helper implementation and standalone tests.
- Add a consistent warehouse setup for Snowflake or clearly separate PostgreSQL bootcamp helpers.
- Declare all runtime and check dependencies explicitly in `pyproject.toml`.
- Add output schemas for stronger structured answers and SQL.
- Expand PII masking and add secret redaction for logs and SDK traces.


![](./evidence/Retail%201%20(1).png)
![](./evidence/Retail%201%20(2).png)
![](./evidence/Retail%201%20(3).png)