# Retail AI Agent

A conversational retail analytics application that uses the Claude Agent SDK to answer warehouse questions, generate guarded Snowflake SQL, display query results and charts, and produce focused sales reports.

The application combines a FastAPI server, a single-page chat interface, Claude Agent SDK MCP tools, Snowflake Gold-layer data, rule-based safety checks, and persistent chat context.

## Objectives

- Answer manager questions about retail sales, products, locations, customers, inventory, and pricing.
- Discover and inspect live Snowflake Gold metadata instead of assuming table or column names.
- Generate read-only analytical SQL from the project's documented metric and query rules.
- Present text answers, query evidence, charts, clarification choices, and SDK tool steps in a browser chat.
- Reduce exposure of personal customer data and prevent database-changing operations.
- Preserve a chat's Claude session and a bounded set of masked result facts across requests.

## Key Features

- **Conversational retail analytics:** Browser-based chat with streaming server-sent answer updates.
- **Live warehouse inspection:** Discovers Gold tables and inspects their columns and Snowflake data types.
- **Value sampling:** Retrieves up to 20 distinct, non-null values for a selected table column.
- **Read-only SQL execution:** Runs one approved `SELECT` or `WITH` statement and returns up to 50 rows.
- **Clarification workflow:** Displays 2 or 3 complete, standalone choices when the agent needs to disambiguate a request.
- **Charts:** Creates validated bar or line chart specifications from the latest query results.
- **Metric reporting:** Records the business metric definitions actually used in an answer.
- **PII protection:** Masks names, email addresses, and phone numbers in supported tool output.
- **Session continuity:** Resumes Claude sessions and restores bounded factual context by chat ID and owner.
- **Report writer:** Delegates written sales narratives to a dedicated report-writing subagent.
- **Execution trace:** Shows Claude SDK tool calls and streamed SDK messages in the chat UI.

## Technology Stack

| Area | Technology |
|---|---|
| Language | Python 3.12+ |
| Web API | FastAPI, Pydantic, Uvicorn |
| AI orchestration | Claude Agent SDK |
| Data warehouse | Snowflake Connector for Python |
| Package and environment management | uv |
| Containers | Docker and Docker Compose |
| Frontend | Plain HTML, CSS, and JavaScript |
| Streaming | Server-Sent Events (`text/event-stream`) |
| Optional local warehouse helpers | PostgreSQL/`psycopg` scripts |

The Docker image is based on Python 3.13 and installs dependencies from `pyproject.toml` and `uv.lock`.

## Project Architecture

```text
Browser chat
    |
    | POST /api/ask
    v
FastAPI (app/server.py)
    |
    | Async answer stream
    v
Agent entry point (agent/run_agent.py)
    |
    +-- Input and SQL safety guards
    +-- Claude SDK session and context hooks
    +-- MCP retail-agent tools
    +-- PII masking hooks
    +-- report_writer subagent
    |
    v
Snowflake MODULE2_ETL.GOLD
```

The FastAPI endpoint is mounted at `/` and exposes `POST /api/ask`. Each request carries `question`, `chat_id`, and `user`. The server streams serialized `Answer` snapshots as Server-Sent Events, followed by a `done` event.

### Folder Structure

```text
agent/
  answer.py       Compatibility wrapper for the agent entry point
  context.py      Bounded, owner-checked conversation facts
  db.py           Snowflake connection and row conversion
  guard.py        Input, PII-request, SQL, and masking guards
  prompts.py      Main system, metric, clarification, and report prompts
  reply.py        Legacy Pydantic reply shape
  run_agent.py    Claude SDK orchestration, hooks, and subagent configuration
  session.py      Local Claude session metadata and chat ownership
  tools.py        Retail MCP tools

app/
  server.py       FastAPI routes and live-reload endpoint
  contract.py     Answer, usage, chart, and step response models
  steps.py        SDK message and tool-call trace conversion
  static/
    index.html    Chat UI

db/
  seed.py         PostgreSQL seed helper for a separate bootcamp warehouse
  add_customers.py PostgreSQL customer-data helper

docs/
  schema.md       Documented Snowflake warehouse schema and relationships
  metrics.md      Approved metric definitions
  rules.md        Query, grain, date, and privacy rules

checks/
  run.py          Day-based application check runner
  day03.yaml ... day09.yaml

playground/
  agent.py        Standalone Claude SDK example
  utils.py        Bug-fix exercise helpers
```

## How the Claude Agent SDK Works

`agent/run_agent.py` creates a `ClaudeSDKClient` with:

- Model: `claude-sonnet-5`
- A maximum requested spend of USD 0.350 per answer turn
- Permission mode: `dontAsk`
- Setting sources disabled
- The in-process `retail_agent` MCP server
- A `report_writer` subagent
- Hooks for saved-context injection, SQL validation, and PII masking

The main agent receives the user's question and:

1. Passes the question through the Python input guard.
2. Verifies chat and context ownership.
3. Resumes the saved Claude SDK session, when present.
4. Injects saved facts through `UserPromptSubmit`.
5. Uses the MCP tools to discover metadata, inspect values, and run SQL.
6. Records metric definitions and optional chart specifications.
7. Delegates report-writing requests to `report_writer`.
8. Saves session metadata and masked final query facts.
9. Streams the result and SDK trace to FastAPI.

The SDK tools are exposed with names such as `mcp__retail_agent__run_query`.

## Snowflake Integration and Database Configuration

Runtime Snowflake connections are created in `agent/db.py`. `get_snowflake_connection()` requires:

- Account
- User
- Password
- Warehouse
- Database
- Schema

An optional role can also be supplied. Query execution has a 10-second connector timeout and fetches at most 50 rows.

The application is designed for a pre-existing Snowflake Gold warehouse. It does not create or seed Snowflake in this repository. Tools and prompts assume the documented database is `MODULE2_ETL` and the Gold schema is `GOLD`; the live warehouse metadata is checked through `INFORMATION_SCHEMA`.

The `db/seed.py` and `db/add_customers.py` scripts are separate PostgreSQL helpers. They do not provision the Snowflake warehouse used by the FastAPI runtime. Docker Compose also declares no database service.

## Available Agent Tools

| MCP tool | Responsibility |
|---|---|
| `describe_table` | Lists Gold tables or returns a plain table name's column names and Snowflake data types. |
| `sample_values` | Returns up to 20 distinct, non-null values from a specified column. |
| `run_query` | Validates and executes one read-only analytical query; stores up to 50 result rows for the answer turn. |
| `describe_metrics` | Stores unique metric names and definitions used to produce the final answer. |
| `ask_user` | Stores a clarification question and 2 or 3 choices for the chat UI. |
| `create_chart` | Validates a bar or line chart against the latest query rows and stores it in the answer. |
| `Agent` / `report_writer` | Delegates an evidence-based written sales report to the report-writing subagent. |

## SQL Safety and Guardrails

SQL and PII behavior is implemented in `agent/guard.py` and enforced through SDK hooks.

- Input prompts are checked for:
  - Empty or invalid text
  - Prompt-injection patterns
  - Requests for identifiable customer names, emails, phones, addresses, or individual records
- SQL must be a single `SELECT` or `WITH` statement.
- The guard rejects comments or literal/identifier syntax that is malformed.
- Mutating and administrative keywords are blocked, including `INSERT`, `UPDATE`, `DELETE`, `MERGE`, `DDL`, `CALL`, `COPY`, `GRANT`, `SET`, and related operations.
- `run_query` has a second Python-level guard in addition to the SDK pre-tool hook.
- Snowflake remains responsible for SQL syntax validation.
- Query results are capped at 50 rows.

These checks are rule-based safety controls, not a complete SQL parser or a substitute for Snowflake permissions.

## PII Masking

The post-tool hook processes results from `run_query` and `sample_values`.

- `FULL_NAME`, `EMAIL`, `PHONE`, and common aliases are replaced with `[NAME]`, `[EMAIL]`, or `[PHONE]`.
- Email and phone patterns are masked in other string values.
- Queries or samples that touch `DIM_CUSTOMER` load a server-side customer-name reference list for name detection.
- If masking cannot inspect or safely format a tool result, the result is fail-closed: rows and charts are cleared and the original result is withheld.
- Final query facts are stored only after successful masking.

PII masking does not guarantee protection against every possible data representation. Snowflake role permissions and least-privilege database design remain important.

## Session and Conversation Context

The browser creates:

- A per-tab `chat_id`, stored in `sessionStorage`
- A browser owner ID, stored in `localStorage`

These values are sent with each `/api/ask` request.

### Claude session metadata

`agent/session.py` stores `.session.json` in the repository root. A chat entry contains:

- Chat ID
- Owning browser/user ID
- Claude SDK session ID
- Accumulated reported cost

A new or mismatched owner cannot use another chat's session. The SDK session ID is passed back to `ClaudeSDKClient` through the `resume` option.

### Saved conversation facts

`agent/context.py` stores `.context.json` in the repository root. It keeps owner-checked facts for each chat and injects them into Claude through `UserPromptSubmit`.

- Facts are limited to a 2000-estimated-token budget.
- Facts are category/key pairs.
- A final, successful PII-masked `run_query` result is saved under `query_result / final_query_result`.
- Existing facts with the same category and key are replaced.
- The context is approximate: token usage is estimated at 4 characters per token.

Both local JSON files are excluded by `.gitignore`. They are suitable for local/development state, not as an audited or distributed session store.

## Report-Writer Subagent

`report_writer` is an SDK `AgentDefinition` in `agent/run_agent.py`.

Its responsibilities are to:

- Write a concise, business-oriented sales report from exact supplied rows.
- Use no more than four sentences.
- Use only the original question, reporting period, and supplied query rows.
- Format supported money values as Rs with thousands separators.
- Format supported percentages to one decimal place.
- Avoid unsupported trends and speculative causes or implications.
- Return `error empty_period` or `error wrong_period` when the supplied data is insufficient.

The subagent has no warehouse tools. The main agent must retrieve the data, delegate synchronously, verify every number against the original rows, and return the completed report. A written sales summary or narrative automatically triggers this mandatory delegation workflow.

## Installation and Setup

### Prerequisites

- Python 3.12 or newer
- `uv`
- Docker and Docker Compose
- `just`
- A Claude Agent SDK authentication token
- Access to a Snowflake account, warehouse, database, and Gold schema

### 1. Create the local environment

```bash
cp .env.example .env
just install
```

`just install` runs `uv sync`. Docker uses `uv sync --frozen` inside the image.

### 2. Configure the environment

Set the variables described below in `.env`. Do not commit this file.

```dotenv
CLAUDE_CODE_OAUTH_TOKEN=

SNOWFLAKE_ACCOUNT=
SNOWFLAKE_USER=
SNOWFLAKE_PASSWORD=
SNOWFLAKE_WAREHOUSE=
SNOWFLAKE_DATABASE=
SNOWFLAKE_SCHEMA=
SNOWFLAKE_ROLE=
```

The runtime reads `CLAUDE_CODE_OAUTH_TOKEN` through the Claude SDK environment; it is not read directly in the application files.

| Variable | Required | Purpose |
|---|---:|---|
| `CLAUDE_CODE_OAUTH_TOKEN` | Yes | Claude Agent SDK authentication |
| `SNOWFLAKE_ACCOUNT` | Yes | Snowflake account identifier |
| `SNOWFLAKE_USER` | Yes | Snowflake login user |
| `SNOWFLAKE_PASSWORD` | Yes | Snowflake password |
| `SNOWFLAKE_WAREHOUSE` | Yes | Warehouse used to execute queries |
| `SNOWFLAKE_DATABASE` | Yes | Database used by the connector |
| `SNOWFLAKE_SCHEMA` | Yes | Default schema used by the connector |
| `SNOWFLAKE_ROLE` | No | Optional Snowflake role |
| `DOCS_DIR` | No | Documentation directory override; defaults to `docs` |
| `APP_PORT` | No | Host port for Docker Compose; defaults to `8501` |

For the normal application, use a read-only role and set:

- `SNOWFLAKE_DATABASE=MODULE2_ETL`
- `SNOWFLAKE_SCHEMA=GOLD`

The repository also references `WAREHOUSE_ADMIN_URL` and `DATABASE_URL` in separate helper/check scripts. They are not used by normal FastAPI/Snowflake operation:

- `WAREHOUSE_ADMIN_URL`: PostgreSQL admin URL for `db/seed.py` and `db/add_customers.py`
- `DATABASE_URL`: PostgreSQL reference-data URL for `checks/run.py`

Do not add real credentials or customer values to `.env.example`.

## Running the Application

### Docker Compose

```bash
just start
```

This runs:

```bash
docker compose up --build
```

Open <http://localhost:8501>, or use `APP_PORT` if it was changed.

Stop the application with:

```bash
just stop
```

This runs `docker compose down`.

Docker Compose mounts the repository at `/app`, enables reload behavior for `agent/` and `app/`, and loads `.env` when present. Compose declares no warehouse service; the configured Snowflake warehouse must already exist and be accessible.

### Local Uvicorn

After `just install`, run:

```bash
uv run uvicorn app.server:app --host 0.0.0.0 --port 8501 --reload
```

The application also exposes a live-reload-only endpoint when `LIVE_RELOAD=1`.

## How to Use the Retail AI Agent

1. Open the application in a browser.
2. Ask a clear retail analytics question, for example:
   - "What were Net Sales by department in Q3 2026?"
   - "Which locations had the highest Net Sales last quarter?"
   - "Compare Net Sales by month for 2026."
   - "Summarize regional sales performance for Q3 2026."
3. If the agent needs clarification, select one of the 2 or 3 displayed choices.
4. Open **steps** under the answer to inspect tool calls and the recorded SQL.
5. Open **SDK messages** to inspect streamed SDK message types and content.
6. Use **New chat** to start a new browser chat ID.

The UI shows textual answers, recorded metric definitions, clarification choices, chart cards, query tables, token usage, cost, and the tool trace.

## Day Checks

With the app running and the required warehouse/reference setup available:

```bash
just check 3
just check all
```

The underlying command is:

```bash
docker compose exec app python -m checks.run --day <day>
```

`just check all` runs days 3 through 9. `checks/run.py` checks the app and also uses PostgreSQL reference queries through `DATABASE_URL` or a default local seeded-copy URL. It is a bootcamp scoring/check runner, not a unit-test suite.

## Implementation Notes and Limitations

- The runtime data source is Snowflake; it does not provision or automatically seed Snowflake.
- `db/seed.py` and `db/add_customers.py` target PostgreSQL and should not be described as the application's Snowflake setup.
- No authentication system is implemented. Browser owner IDs are generated locally and checked in local JSON files only.
- `.session.json` and `.context.json` are local process state. They are not encrypted, distributed, or suitable as the only multi-instance session store.
- Conversation context is a small fact store, not a full chat transcript.
- Claude session reuse depends on the saved SDK session ID and can be affected by SDK or credential availability.
- The main agent is configured with a USD 0.350 per-turn SDK budget.
- `run_query` is limited to 50 returned rows and Snowflake calls have a 10-second connector timeout.
- PII checks are pattern- and column-name-based; they should be combined with Snowflake access controls and least-privilege roles.
- SQL validation is deliberately read-only and rule-based, but it cannot replace database grants or complete SQL parsing.
- The report writer uses only supplied rows and may decline reports with missing or mismatched period data.
- The current repository does not include a unit-test suite. `justfile` provides application checks rather than `pytest` commands.
- Some `db/` and `checks/` helpers depend on `psycopg`, which is not declared in `pyproject.toml`; these helper workflows may require a separately available PostgreSQL/`psycopg` environment.
