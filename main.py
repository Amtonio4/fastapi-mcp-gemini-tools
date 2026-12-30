"""FastAPI adapter for the shared tool registry and the Gemini tool-calling loop.

Run with:
    uvicorn main:app --reload
"""

from __future__ import annotations

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field

from agent import run_agent
from tools import TOOL_SCHEMAS, execute_tool

app = FastAPI(title="MCP Tools + Gemini Function Calling Demo", version="0.1.0")


class ToolInvocation(BaseModel):
    arguments: dict = Field(default_factory=dict)


class AgentRequest(BaseModel):
    prompt: str = Field(..., min_length=1, max_length=4000)
    model: str | None = None


@app.get("/health")
def health() -> dict:
    return {"status": "ok", "tools": len(TOOL_SCHEMAS)}


@app.get("/tools")
def list_tools() -> dict:
    """Expose the JSON input schemas consumed by the LLM function declarations."""
    return {"tools": TOOL_SCHEMAS}


@app.post("/tools/{name}/invoke")
def invoke_tool(name: str, payload: ToolInvocation) -> dict:
    return execute_tool(name, payload.arguments)


@app.post("/agent")
def agent(request: AgentRequest) -> dict:
    try:
        return run_agent(request.prompt, model=request.model)
    except RuntimeError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
