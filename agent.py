"""Gemini function/tool calling loop backed by the shared local tool schemas.

The google-genai dependency is imported lazily so the MCP server and the unit
tests work without configuring a Gemini API key.
"""

from __future__ import annotations

import os
from typing import Any

from tools import TOOL_SCHEMAS, execute_tool

DEFAULT_MODEL = "gemini-2.5-flash"


def _build_tool():
    from google.genai import types

    declarations = []
    for schema in TOOL_SCHEMAS:
        params = schema["parameters"]
        properties = {
            name: types.Schema(type=types.Type[spec["type"]], description=spec.get("description", ""))
            for name, spec in params["properties"].items()
        }
        declarations.append(
            types.FunctionDeclaration(
                name=schema["name"],
                description=schema["description"],
                parameters=types.Schema(
                    type=types.Type.OBJECT,
                    properties=properties,
                    required=params.get("required", []),
                ),
            )
        )
    return types.Tool(function_declarations=declarations)


def run_agent(prompt: str, model: str | None = None, max_rounds: int = 4) -> dict[str, Any]:
    """Send a prompt to Gemini, execute requested tools locally and return JSON."""
    api_key = os.getenv("GEMINI_API_KEY")
    if not api_key:
        raise RuntimeError("GEMINI_API_KEY is not set. Copy .env.example to .env and add your key.")

    from google import genai
    from google.genai import types

    client = genai.Client(api_key=api_key)
    contents = [types.Content(role="user", parts=[types.Part(text=prompt)])]
    tool_events: list[dict[str, Any]] = []

    for _ in range(max_rounds):
        response = client.models.generate_content(
            model=model or os.getenv("GEMINI_MODEL", DEFAULT_MODEL),
            contents=contents,
            config=types.GenerateContentConfig(tools=[_build_tool()]),
        )
        if not response.candidates or not response.candidates[0].content.parts:
            raise RuntimeError("Gemini returned no content parts")

        candidate_content = response.candidates[0].content
        call = next((p.function_call for p in candidate_content.parts if p.function_call), None)
        if call is None:
            text = "".join(p.text or "" for p in candidate_content.parts)
            return {"answer": text, "tool_calls": tool_events}

        arguments = dict(call.args or {})
        result = execute_tool(call.name, arguments)
        tool_events.append({"call": {"name": call.name, "arguments": arguments}, "result": result})

        contents.append(candidate_content)
        contents.append(
            types.Content(
                role="tool",
                parts=[
                    types.Part(
                        function_response=types.FunctionResponse(
                            name=call.name,
                            response=result,
                        )
                    )
                ],
            )
        )

    return {"answer": "Maximum number of tool rounds reached", "tool_calls": tool_events}
