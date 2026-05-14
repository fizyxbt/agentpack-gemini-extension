from __future__ import annotations

import importlib.util
import json
import sys
import tempfile
import unittest
from pathlib import Path

SERVER = Path(__file__).resolve().parents[1] / "server" / "agentpack_mcp.py"
SPEC = importlib.util.spec_from_file_location("agentpack_gemini_mcp", SERVER)
server = importlib.util.module_from_spec(SPEC)
assert SPEC and SPEC.loader
sys.modules[SPEC.name] = server
SPEC.loader.exec_module(server)


class GeminiExtensionTests(unittest.TestCase):
    def test_manifest_is_valid(self) -> None:
        manifest = json.loads((Path(__file__).resolve().parents[1] / "gemini-extension.json").read_text(encoding="utf-8"))

        self.assertEqual("agentpack-gemini-extension", manifest["name"])
        self.assertIn("agentpack", manifest["mcpServers"])

    def test_tools_list(self) -> None:
        response = server.handle_message({"jsonrpc": "2.0", "id": 1, "method": "tools/list"})
        names = {tool["name"] for tool in response["result"]["tools"]}

        self.assertIn("agentpack_preflight", names)
        self.assertIn("agentpack_budget", names)
        self.assertIn("agentpack_route", names)

    def test_budget_excludes_file_contents(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "GEMINI.md").write_text("sensitive implementation detail", encoding="utf-8")

            result = server.call_tool("agentpack_budget", {"path": str(root), "warn_tokens": 1})
            text = result["content"][0]["text"]

            self.assertIn("GEMINI.md", text)
            self.assertNotIn("sensitive implementation detail", text)

    def test_route_maps_review_to_kimi(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            task_file = Path(directory) / "TASKS.md"
            task_file.write_text("- Review edge cases\n", encoding="utf-8")

            result = server.call_tool("agentpack_route", {"task_file": str(task_file)})
            text = result["content"][0]["text"]

            self.assertIn("kimi", text)
            self.assertIn("auditor", text)

    def test_write_refuses_overwrite_without_force(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            target = root / "REPORT.md"
            target.write_text("keep me", encoding="utf-8")

            with self.assertRaises(ValueError):
                server.call_tool("agentpack_budget", {"path": str(root), "out": "REPORT.md"})

            self.assertEqual("keep me", target.read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
