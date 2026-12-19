# Ichi

[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)

Ichi is a small graph memory store for AI agents, extracted from [Kyoudai](https://github.com/oguntimehinolamide12-lgtm/kyoudai). It stores facts, preferences, task outcomes and notes as entries, and links them with weighted, directed relations.

- `remember()`, `link()`, `recall()`, `pin()`, `forget()`, `list()`, `get()`, `stats()`
- Recall searches by token overlap
- Writes are atomic (temp file + `os.replace`), so a crash cannot leave a half-written store
- Secret-shaped text is redacted before it enters the store
- Optional encryption at rest: set `KYOUDAI_VAULT_PASSPHRASE` (or use the desktop keyring) and the payload is encrypted with the bundled vault. Without a passphrase the store is plaintext. An encrypted store opened without a passphrase is reported as locked, not reset.

Python 3.11+, standard library only.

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

## MCP server

`ichi-mcp` exposes the store to any MCP-capable agent over stdio:

```sh
ichi-mcp --state-dir ./data        # or: ICHI_STATE_DIR=./data ichi-mcp
```

Tools: `ichi_remember`, `ichi_recall`, `ichi_link`, `ichi_list`, `ichi_get`, `ichi_pin`, `ichi_forget`, `ichi_stats`.

Example client config:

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

Per-client setup (Claude Code, Codex, OpenCode), the full tool reference and safety notes are in [MANUAL.md](MANUAL.md).

## How this was built

I build with AI coding agents. A model drafts code and commit messages; I review the result, fix what is broken, run the tests, and decide what ships. The public history is squashed because the repo was extracted from Kyoudai after it was working.

## License

MIT. See [LICENSE](LICENSE).
