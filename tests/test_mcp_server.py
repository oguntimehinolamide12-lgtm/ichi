"""MCP stdio server: unit dispatch + real subprocess round-trip."""
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from ichi.mcp_server import TOOLS, handle_request  # noqa: E402
from ichi.store import IchiStore  # noqa: E402


class TestHandleRequest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.store = IchiStore(self.tmp)

    def test_initialize_and_ping(self):
        init = handle_request(
            {"jsonrpc": "2.0", "id": 1, "method": "initialize",
             "params": {"protocolVersion": "2024-11-05"}},
            self.store,
        )
        self.assertEqual(init["result"]["serverInfo"]["name"], "ichi")
        self.assertEqual(init["result"]["protocolVersion"], "2024-11-05")
        pong = handle_request(
            {"jsonrpc": "2.0", "id": 2, "method": "ping"}, self.store)
        self.assertEqual(pong["result"], {})

    def test_tools_list_has_eight_tools(self):
        resp = handle_request(
            {"jsonrpc": "2.0", "id": 1, "method": "tools/list"}, self.store)
        names = [t["name"] for t in resp["result"]["tools"]]
        self.assertEqual(len(names), 8)
        self.assertIn("ichi_remember", names)
        self.assertEqual(names, [t["name"] for t in TOOLS])

    def test_remember_recall_roundtrip(self):
        call = handle_request(
            {"jsonrpc": "2.0", "id": 1, "method": "tools/call",
             "params": {"name": "ichi_remember", "arguments": {
                 "text": "harnessd listens on port 17841", "kind": "fact"}}},
            self.store,
        )
        self.assertFalse(call["result"]["isError"])
        entry = json.loads(call["result"]["content"][0]["text"])
        self.assertEqual(entry["kind"], "fact")

        call = handle_request(
            {"jsonrpc": "2.0", "id": 2, "method": "tools/call",
             "params": {"name": "ichi_recall", "arguments": {
                 "query": "harnessd port"}}},
            self.store,
        )
        hits = json.loads(call["result"]["content"][0]["text"])
        self.assertTrue(hits)
        self.assertIn("17841", hits[0]["entry"]["text"])

    def test_tool_error_is_result_not_crash(self):
        call = handle_request(
            {"jsonrpc": "2.0", "id": 1, "method": "tools/call",
             "params": {"name": "ichi_remember", "arguments": {"text": ""}}},
            self.store,
        )
        self.assertTrue(call["result"]["isError"])

    def test_unknown_method_and_notification(self):
        resp = handle_request(
            {"jsonrpc": "2.0", "id": 9, "method": "nope/whatever"}, self.store)
        self.assertEqual(resp["error"]["code"], -32601)
        note = handle_request(
            {"jsonrpc": "2.0", "method": "notifications/initialized"}, self.store)
        self.assertIsNone(note)

    def test_stats_tool(self):
        self.store.remember("one fact")
        call = handle_request(
            {"jsonrpc": "2.0", "id": 1, "method": "tools/call",
             "params": {"name": "ichi_stats", "arguments": {}}},
            self.store,
        )
        stats = json.loads(call["result"]["content"][0]["text"])
        self.assertEqual(stats["entries"], 1)
        self.assertIn("custody", stats)


class TestStdioSubprocess(unittest.TestCase):
    def test_stdio_roundtrip(self):
        tmp = tempfile.mkdtemp()
        lines = [
            {"jsonrpc": "2.0", "id": 1, "method": "initialize",
             "params": {"protocolVersion": "2024-11-05"}},
            {"jsonrpc": "2.0", "method": "notifications/initialized"},
            {"jsonrpc": "2.0", "id": 2, "method": "tools/list"},
            {"jsonrpc": "2.0", "id": 3, "method": "tools/call",
             "params": {"name": "ichi_remember", "arguments": {
                 "text": "stdio brain entry", "kind": "note"}}},
            {"jsonrpc": "2.0", "id": 4, "method": "tools/call",
             "params": {"name": "ichi_recall",
                        "arguments": {"query": "stdio brain"}}},
        ]
        payload = "\n".join(json.dumps(x) for x in lines) + "\n"
        proc = subprocess.run(
            [sys.executable, "-m", "ichi.mcp_server", "--state-dir", tmp],
            input=payload, capture_output=True, text=True, timeout=30,
            cwd=str(Path(__file__).resolve().parent.parent),
        )
        self.assertEqual(proc.returncode, 0, proc.stderr)
        responses = [json.loads(x) for x in proc.stdout.splitlines() if x.strip()]
        by_id = {r["id"]: r for r in responses}
        self.assertEqual(by_id[1]["result"]["serverInfo"]["name"], "ichi")
        self.assertEqual(len(by_id[2]["result"]["tools"]), 8)
        hits = json.loads(by_id[4]["result"]["content"][0]["text"])
        self.assertTrue(hits[0]["entry"]["text"].startswith("stdio brain"))


if __name__ == "__main__":
    unittest.main()
