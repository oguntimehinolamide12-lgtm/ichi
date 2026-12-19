"""Ichi MCP server — stdio JSON-RPC (MCP 2024-11-05), stdlib only.

Lets any MCP-capable agent (Claude Code, Codex, OpenCode, Cursor, …)
use the Ichi brain directly: remember/recall/link/list/get/pin/
forget/stats over the same IchiStore the library API exposes.

Run:  ichi-mcp [--state-dir DIR]     (or: python3 -m ichi.mcp_server)
Env:  ICHI_STATE_DIR — default state directory (fallback ./data)
"""

from __future__ import annotations

import argparse
import json
import os
import sys

try:
    from .store import IchiStore
except ImportError:  # direct script execution fallback
    from store import IchiStore  # type: ignore[no-redef]

SERVER_NAME = "ichi"
SERVER_VERSION = "0.1.0"
SUPPORTED_PROTOCOL = "2024-11-05"
KINDS = ("fact", "preference", "outcome", "note")

TOOLS = [
    {
        "name": "ichi_remember",
        "description": "Store a new entry in the Ichi brain (secret-shaped substrings are redacted automatically).",
        "inputSchema": {
            "type": "object",
            "properties": {
                "text": {"type": "string", "description": "What to remember."},
                "kind": {"type": "string", "enum": list(KINDS), "default": "fact"},
                "tags": {"type": "array", "items": {"type": "string"}},
                "entities": {"type": "array", "items": {"type": "string"}},
                "pinned": {"type": "boolean", "default": False},
            },
            "required": ["text"],
        },
    },
    {
        "name": "ichi_recall",
        "description": "Scored retrieval over the brain: [{entry, score}], best first.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "query": {"type": "string"},
                "limit": {"type": "integer", "default": 10},
            },
            "required": ["query"],
        },
    },
    {
        "name": "ichi_link",
        "description": "Create a directed, weighted link between two entries.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "from_id": {"type": "string"},
                "to_id": {"type": "string"},
                "relation": {"type": "string"},
                "weight": {"type": "number", "default": 1.0},
            },
            "required": ["from_id", "to_id", "relation"],
        },
    },
    {
        "name": "ichi_list",
        "description": "List entries, optionally filtered by kind and/or tag.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "kind": {"type": "string", "enum": list(KINDS)},
                "tag": {"type": "string"},
            },
        },
    },
    {
        "name": "ichi_get",
        "description": "Fetch one entry by id (null when absent).",
        "inputSchema": {
            "type": "object",
            "properties": {"entry_id": {"type": "string"}},
            "required": ["entry_id"],
        },
    },
    {
        "name": "ichi_pin",
        "description": "Pin or unpin an entry (pinned entries rank first in recall).",
        "inputSchema": {
            "type": "object",
            "properties": {
                "entry_id": {"type": "string"},
                "pinned": {"type": "boolean", "default": True},
            },
            "required": ["entry_id"],
        },
    },
    {
        "name": "ichi_forget",
        "description": "Delete an entry (and its links) by id.",
        "inputSchema": {
            "type": "object",
            "properties": {"entry_id": {"type": "string"}},
            "required": ["entry_id"],
        },
    },
    {
        "name": "ichi_stats",
        "description": "Store custody mode plus entry/link counts.",
        "inputSchema": {"type": "object", "properties": {}},
    },
]


def _result(rid, result):
    return {"jsonrpc": "2.0", "id": rid, "result": result}


def _error(rid, code, message):
    return {"jsonrpc": "2.0", "id": rid, "error": {"code": code, "message": message}}


def call_tool(store, name, args):
    """Dispatch one tools/call to the store. Raises on bad input."""
    args = args or {}
    if name == "ichi_remember":
        return store.remember(
            args.get("text", ""),
            kind=args.get("kind", "fact"),
            tags=args.get("tags"),
            entities=args.get("entities"),
            source=args.get("source", "mcp"),
            pinned=bool(args.get("pinned", False)),
        )
    if name == "ichi_recall":
        return store.recall(args.get("query", ""), limit=args.get("limit", 10))
    if name == "ichi_link":
        return store.link(
            args["from_id"],
            args["to_id"],
            args.get("relation", ""),
            weight=args.get("weight", 1.0),
        )
    if name == "ichi_list":
        return store.list_entries(kind=args.get("kind"), tag=args.get("tag"))
    if name == "ichi_get":
        return store.get(args["entry_id"])
    if name == "ichi_pin":
        return store.pin(args["entry_id"], pinned=bool(args.get("pinned", True)))
    if name == "ichi_forget":
        return store.forget(args["entry_id"])
    if name == "ichi_stats":
        return {
            "custody": store.custody(),
            "entries": len(store.list_entries()),
            "links": len(store.list_links()),
        }
    raise ValueError(f"unknown tool: {name}")


def handle_request(req, store):
    """One JSON-RPC request -> response dict, or None for notifications."""
    if not isinstance(req, dict) or "id" not in req:
        return None
    rid = req.get("id")
    method = req.get("method")
    params = req.get("params") or {}

    if method == "initialize":
        requested = params.get("protocolVersion")
        version = requested if requested == SUPPORTED_PROTOCOL else SUPPORTED_PROTOCOL
        return _result(rid, {
            "protocolVersion": version,
            "capabilities": {"tools": {}},
            "serverInfo": {"name": SERVER_NAME, "version": SERVER_VERSION},
        })
    if method == "ping":
        return _result(rid, {})
    if method == "tools/list":
        return _result(rid, {"tools": TOOLS})
    if method == "tools/call":
        name = params.get("name", "")
        try:
            result = call_tool(store, name, params.get("arguments") or {})
            text = json.dumps(result, default=str)
            return _result(rid, {
                "content": [{"type": "text", "text": text}],
                "isError": False,
            })
        except Exception as exc:  # tool errors are results, not crashes
            return _result(rid, {
                "content": [{"type": "text", "text": str(exc)}],
                "isError": True,
            })
    return _error(rid, -32601, f"method not found: {method}")


def main(argv=None):
    parser = argparse.ArgumentParser(description="Ichi MCP server (stdio)")
    parser.add_argument(
        "--state-dir",
        default=os.environ.get("ICHI_STATE_DIR", "data"),
        help="Ichi state directory (default: $ICHI_STATE_DIR or ./data)",
    )
    args = parser.parse_args(argv)
    store = IchiStore(args.state_dir)
    for line in sys.stdin:
        line = line.strip()
        if not line:
            continue
        try:
            req = json.loads(line)
        except Exception:
            sys.stdout.write(json.dumps(
                _error(None, -32700, "parse error")) + "\n")
            sys.stdout.flush()
            continue
        resp = handle_request(req, store)
        if resp is not None:
            sys.stdout.write(json.dumps(resp, default=str) + "\n")
            sys.stdout.flush()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
