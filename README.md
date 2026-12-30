# FastAPI + Gemini Function Calling + MCP Tools

Portfolio / learning project showing one shared tool registry consumed in two ways:

1. **MCP server (stdio)** exposing three custom tools with input schemas and structured JSON responses.
2. **FastAPI service** exposing the tool schemas, direct tool invocation, and a `/agent` endpoint that runs a Gemini **function/tool calling** loop against the same tools.

> Scope: this is a hands-on demo built to practice MCP servers and LLM tool calling, **not a production service**. All tools run locally and deterministically; no external API besides Gemini is required.

## Architecture

```mermaid
flowchart LR
  U[Client] -->|HTTP| A[FastAPI /agent]
  A -->|function declarations| G[Gemini API]
  G -->|function_call| A
  A -->|execute_tool| T[(Shared tool registry\ntools.py)]
  M[MCP client] -->|stdio| S[mcp_server.py]
  S -->|execute_tool| T
  T --> J[Structured JSON response]
```

## Tools

| Tool | Input | Output |
| --- | --- | --- |
| `calculate` | `expression` (safe arithmetic AST) | `{"expression", "result"}` |
| `lookup_http_status` | `code` (100–599) | `{"code", "reason", "category"}` |
| `convert_units` | `value`, `from_unit`, `to_unit` | `{"value", "from_unit", "to_unit", "result"}` |

Every tool returns `{"ok": true, "tool": "...", "result": {...}}`, or `{"ok": false, "tool": "...", "error": "..."}` on validation errors. `calculate` uses a restricted `ast` evaluator (no `eval`).

## Setup

```bash
python -m venv .venv
# Windows: .venv\Scripts\activate | Linux/macOS: source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env   # add your GEMINI_API_KEY
```

## Run the FastAPI service

```bash
uvicorn main:app --reload
```

- `GET /health` → service status and number of tools
- `GET /tools` → JSON schemas declared to the LLM
- `POST /tools/calculate/invoke` with `{"arguments": {"expression": "(12 + 8) * 3 / 4"}}`
- `POST /agent` with `{"prompt": "What is (12 + 8) * 3 / 4?"}` (requires `GEMINI_API_KEY`)

Example:

```bash
curl -X POST http://127.0.0.1:8000/agent \
  -H "Content-Type: application/json" \
  -d '{"prompt": "Convert 100 degrees Celsius to Fahrenheit"}'
```

The response includes both the final `answer` and the `tool_calls` trace (name, arguments, structured result).

## Run the MCP server (stdio)

```bash
python mcp_server.py
```

Add it to any MCP client as a stdio server, for example:

```json
{
  "mcpServers": {
    "antonio-mcp-tools": {
      "command": "python",
      "args": ["C:/path/to/this/repo/mcp_server.py"]
    }
  }
}
```

## Tests (offline, no API key needed)

```bash
python -m unittest test_tools.py
```

## Stack

Python · FastAPI · Pydantic · MCP (`FastMCP`) · Gemini API (`google-genai`, function calling) · unittest

---

**Autor:** Antonio Emanuel Chagoya Cortes · Aguascalientes, México · [LinkedIn](https://www.linkedin.com/in/antonio-emanuel-chagoya-cortes-535682392/)
