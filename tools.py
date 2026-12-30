"""Shared tool registry used by both the MCP server and the Gemini function-calling agent.

Each tool declares a JSON input schema and returns a uniform, structured JSON
response: {"ok": bool, "tool": str, "result": ...} or {"ok": false, "error": ...}.
No arbitrary code is evaluated: `calculate` parses a restricted AST.
"""

from __future__ import annotations

import ast
import operator
from http import HTTPStatus
from typing import Any

TOOL_SCHEMAS: list[dict[str, Any]] = [
    {
        "name": "calculate",
        "description": "Evaluate a safe arithmetic expression with +, -, *, /, **, parentheses and unary signs.",
        "parameters": {
            "type": "OBJECT",
            "properties": {
                "expression": {
                    "type": "STRING",
                    "description": "Arithmetic expression, e.g. '(12 + 8) * 3 / 4'",
                }
            },
            "required": ["expression"],
        },
    },
    {
        "name": "lookup_http_status",
        "description": "Return the reason phrase and category for an HTTP status code.",
        "parameters": {
            "type": "OBJECT",
            "properties": {
                "code": {
                    "type": "INTEGER",
                    "description": "HTTP status code between 100 and 599",
                }
            },
            "required": ["code"],
        },
    },
    {
        "name": "convert_units",
        "description": "Convert a value between common length, weight or temperature units.",
        "parameters": {
            "type": "OBJECT",
            "properties": {
                "value": {"type": "NUMBER", "description": "Numeric value to convert"},
                "from_unit": {
                    "type": "STRING",
                    "description": "Source unit: m, km, cm, ft, mi, kg, g, lb, oz, c, f, k",
                },
                "to_unit": {
                    "type": "STRING",
                    "description": "Target unit from the same family as from_unit",
                },
            },
            "required": ["value", "from_unit", "to_unit"],
        },
    },
]

_OPERATORS = {
    ast.Add: operator.add,
    ast.Sub: operator.sub,
    ast.Mult: operator.mul,
    ast.Div: operator.truediv,
    ast.Pow: operator.pow,
    ast.USub: operator.neg,
    ast.UAdd: operator.pos,
}

_LENGTH_TO_M = {"m": 1.0, "km": 1000.0, "cm": 0.01, "ft": 0.3048, "mi": 1609.344}
_WEIGHT_TO_KG = {"kg": 1.0, "g": 0.001, "lb": 0.45359237, "oz": 0.028349523125}


def _safe_eval(node: ast.AST) -> float:
    if isinstance(node, ast.Expression):
        return _safe_eval(node.body)
    if isinstance(node, ast.Constant) and isinstance(node.value, (int, float)):
        return float(node.value)
    if isinstance(node, ast.UnaryOp) and type(node.op) in _OPERATORS:
        return _OPERATORS[type(node.op)](_safe_eval(node.operand))
    if isinstance(node, ast.BinOp) and type(node.op) in _OPERATORS:
        left, right = _safe_eval(node.left), _safe_eval(node.right)
        if isinstance(node.op, ast.Pow) and abs(right) > 100:
            raise ValueError("Exponent too large")
        return _OPERATORS[type(node.op)](left, right)
    raise ValueError("Unsupported expression")


def _calculate(expression: str) -> dict[str, Any]:
    tree = ast.parse(expression.strip(), mode="eval")
    result = _safe_eval(tree)
    return {"expression": expression, "result": result}


def _lookup_http_status(code: int) -> dict[str, Any]:
    if not 100 <= code <= 599:
        raise ValueError("HTTP status code must be between 100 and 599")
    try:
        reason = HTTPStatus(code).phrase
    except ValueError:
        reason = "Unassigned"
    return {"code": code, "reason": reason, "category": f"{code // 100}xx"}


def _convert_units(value: float, from_unit: str, to_unit: str) -> dict[str, Any]:
    src, dst = from_unit.lower(), to_unit.lower()
    if src in _LENGTH_TO_M and dst in _LENGTH_TO_M:
        result = value * _LENGTH_TO_M[src] / _LENGTH_TO_M[dst]
    elif src in _WEIGHT_TO_KG and dst in _WEIGHT_TO_KG:
        result = value * _WEIGHT_TO_KG[src] / _WEIGHT_TO_KG[dst]
    elif src in ("c", "f", "k") and dst in ("c", "f", "k"):
        celsius = {"c": value, "f": (value - 32) * 5 / 9, "k": value - 273.15}[src]
        result = {"c": celsius, "f": celsius * 9 / 5 + 32, "k": celsius + 273.15}[dst]
    else:
        raise ValueError("Units must belong to the same supported family")
    return {"value": value, "from_unit": src, "to_unit": dst, "result": round(result, 6)}


_IMPLEMENTATIONS = {
    "calculate": _calculate,
    "lookup_http_status": _lookup_http_status,
    "convert_units": _convert_units,
}

_TYPE_CHECK = {
    "STRING": str,
    "INTEGER": int,
    "NUMBER": (int, float),
}


def execute_tool(name: str, arguments: dict[str, Any] | None = None) -> dict[str, Any]:
    """Validate arguments against the declared schema and run the tool."""
    args = arguments or {}
    schema = next((s for s in TOOL_SCHEMAS if s["name"] == name), None)
    if schema is None:
        return {"ok": False, "tool": name, "error": f"Unknown tool: {name}"}

    props = schema["parameters"]["properties"]
    for required in schema["parameters"].get("required", []):
        if required not in args:
            return {"ok": False, "tool": name, "error": f"Missing required argument: {required}"}
    for key, value in args.items():
        if key not in props:
            return {"ok": False, "tool": name, "error": f"Unexpected argument: {key}"}
        expected = _TYPE_CHECK[props[key]["type"]]
        if isinstance(value, bool) or not isinstance(value, expected):
            return {"ok": False, "tool": name, "error": f"Invalid type for {key}"}

    try:
        return {"ok": True, "tool": name, "result": _IMPLEMENTATIONS[name](**args)}
    except (ValueError, SyntaxError, ZeroDivisionError, OverflowError) as exc:
        return {"ok": False, "tool": name, "error": str(exc)}
