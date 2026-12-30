"""Basic offline tests for the tool schemas and implementations.

Run with:
    python -m unittest test_tools.py
"""

from __future__ import annotations

import unittest

from fastapi.testclient import TestClient

from main import app
from tools import TOOL_SCHEMAS, execute_tool


class ToolRegistryTests(unittest.TestCase):
    def test_schema_names_are_unique(self):
        names = [schema["name"] for schema in TOOL_SCHEMAS]
        self.assertEqual(len(names), len(set(names)))
        self.assertEqual(names, ["calculate", "lookup_http_status", "convert_units"])

    def test_calculate_valid_expressions(self):
        result = execute_tool("calculate", {"expression": "(12 + 8) * 3 / 4"})
        self.assertTrue(result["ok"])
        self.assertEqual(result["result"]["result"], 15.0)

    def test_calculate_rejects_unsafe_input(self):
        result = execute_tool("calculate", {"expression": "__import__('os').system('echo hi')"})
        self.assertFalse(result["ok"])

    def test_missing_required_argument(self):
        result = execute_tool("calculate", {})
        self.assertFalse(result["ok"])
        self.assertIn("Missing required argument", result["error"])

    def test_lookup_http_status(self):
        result = execute_tool("lookup_http_status", {"code": 404})
        self.assertTrue(result["ok"])
        self.assertEqual(result["result"]["reason"], "Not Found")
        self.assertEqual(result["result"]["category"], "4xx")

    def test_convert_units(self):
        result = execute_tool("convert_units", {"value": 100, "from_unit": "c", "to_unit": "f"})
        self.assertTrue(result["ok"])
        self.assertEqual(result["result"]["result"], 212.0)


class ApiTests(unittest.TestCase):
    def setUp(self):
        self.client = TestClient(app)

    def test_health_and_tools(self):
        self.assertEqual(self.client.get("/health").json()["tools"], 3)
        self.assertEqual(len(self.client.get("/tools").json()["tools"]), 3)

    def test_invoke_endpoint(self):
        response = self.client.post("/tools/calculate/invoke", json={"arguments": {"expression": "2 ** 10"}})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["result"]["result"], 1024.0)

    def test_agent_without_api_key_returns_400(self):
        response = self.client.post("/agent", json={"prompt": "Compute (12 + 8) * 3 / 4"})
        self.assertEqual(response.status_code, 400)
        self.assertIn("GEMINI_API_KEY", response.json()["detail"])


if __name__ == "__main__":
    unittest.main()
