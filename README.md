# Ichi

[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)

**Ichi** is the durable brain memory store from Kyoudai — an Obsidian-style graph memory for AI agents: facts, preferences, task outcomes and notes as entries, with directed links between them.

- Graph layer over plain entries: `remember()` facts/notes, `link()` them with weighted relations, `recall()` by token/overlap search, `pin()` / `forget()`
- Atomic writes (tempfile + `os.replace`) — a crash never leaves a half-written brain
- Secrets redacted on write: secret-shaped substrings never enter the store
- Optional encryption at rest: with a vault passphrase (env `KYOUDAI_VAULT_PASSPHRASE` or desktop keyring) the whole payload is encrypted into the bundled `SecretsVault`; without one it reports plaintext custody honestly — and an encrypted store without a passphrase reads as *locked*, never silently resets

Stdlib only, Python ≥3.11. Extracted from Kyoudai (the harness that pairs it with a hash-chained ledger and governed self-update); usable standalone.

## Quickstart

```python
from ichi.store import IchiStore

brain = IchiStore("/path/to/state-dir")
brain.remember("User prefers terse answers", kind="preference", tags=["style"])
brain.remember("Kyoudai harnessd listens on port 17841", kind="fact")
hits = brain.recall("harnessd port")
```

## Tests

```sh
python3 -m pytest tests -q
```

## MCP server (for AI agents)

Any MCP-capable agent (Claude Code, Codex, OpenCode, Cursor, …) can use Ichi directly over stdio:

```sh
ichi-mcp --state-dir ./data        # or: ICHI_STATE_DIR=./data ichi-mcp
```

Tools: `ichi_remember`, `ichi_recall`, `ichi_link`, `ichi_list`, `ichi_get`, `ichi_pin`, `ichi_forget`, `ichi_stats`.

Generic MCP client config:

```json
{
  "mcpServers": {
    "ichi": {
      "command": "ichi-mcp",
      "args": ["--state-dir", "/path/to/ichi-state"]
    }
  }
}
```

See [MANUAL.md](MANUAL.md) for per-client setup (Claude Code, Codex, OpenCode), the full tools reference, and custody/safety notes.

## License

MIT — see [LICENSE](LICENSE).
