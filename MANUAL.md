# Ichi — Instruction Manual

Ichi is a durable **graph-memory brain** for AI agents: facts, preferences, outcomes and notes stored as entries, with directed weighted links between them. It runs three ways:

1. **Python library** — `from ichi.store import IchiStore`
2. **MCP server** — `ichi-mcp`, for any MCP-capable agent
3. **Photon app** — `apps/ichi` in the [Photon](https://github.com/oguntimehinolamide12-lgtm/photon) repo (built with Photon + AlloyScript)

All three share one data format: `{"entries": [...], "links": [...]}`.

## Install

```sh
git clone https://github.com/oguntimehinolamide12-lgtm/ichi.git
cd ichi
pip install .            # provides the ichi-mcp command
# or run without installing: python3 -m ichi.mcp_server --state-dir ./data
```

Requires Python ≥3.11. Zero third-party dependencies.

## Python API

```python
from ichi.store import IchiStore

brain = IchiStore("/path/to/state-dir")     # creates ichi.json if absent
entry = brain.remember("harnessd listens on port 17841",
                       kind="fact", tags=["harnessd"], pinned=True)
brain.link(entry["id"], other_id, "supports", weight=2.0)
hits = brain.recall("harnessd port", limit=5)   # [{entry, score}], best first
brain.pin(entry["id"])
brain.forget(entry["id"])
```

| Method | Purpose |
| --- | --- |
| `remember(text, kind="fact", tags=None, entities=None, source="user", pinned=False)` | Store an entry; secret-shaped substrings are redacted and counted in `entry["redactions"]`; entities auto-extracted when `entities=None` |
| `recall(query, limit=10)` | Scored retrieval: term overlap + tag/entity exact matches + pinned bonus + recency. Empty query = everything, pinned first |
| `link(from_id, to_id, relation, weight=1.0)` | Directed weighted link between entries |
| `list_entries(kind=None, tag=None)` / `list_links()` | Inventory |
| `get(entry_id)` | One entry or `None` |
| `pin(entry_id, pinned=True)` | Pin/unpin (pinned ranks first) |
| `forget(entry_id)` | Delete entry and its links |
| `custody()` | How the store is protected right now (plaintext vs vault-encrypted) |

Entry shape: `{id, text, kind (fact|preference|outcome|note), tags, entities, created_ms, updated_ms, source, pinned, redactions}`.
Link shape: `{from, to, relation, weight}`.

## MCP server (any AI agent)

State directory: `--state-dir DIR`, else `$ICHI_STATE_DIR`, else `./data`.
**Point every client at the same state dir** — that is what makes the brain shared.

### Claude Code

`.mcp.json` in the project root (or `~/.claude.json` user scope):

```json
{
  "mcpServers": {
    "ichi": {
      "command": "ichi-mcp",
      "args": ["--state-dir", "/absolute/path/to/ichi-state"]
    }
  }
}
```

### Codex

`~/.codex/config.toml`:

```toml
[mcp_servers.ichi]
command = "ichi-mcp"
args = ["--state-dir", "/absolute/path/to/ichi-state"]
```

### OpenCode

`opencode.json`:

```json
{
  "mcp": {
    "ichi": {
      "type": "local",
      "command": ["ichi-mcp", "--state-dir", "/absolute/path/to/ichi-state"],
      "enabled": true
    }
  }
}
```

### Generic / manual test

The server speaks MCP over stdio (newline-delimited JSON-RPC):

```sh
printf '%s\n' \
  '{"jsonrpc":"2.0","id":1,"method":"initialize","params":{"protocolVersion":"2024-11-05"}}' \
  '{"jsonrpc":"2.0","method":"notifications/initialized"}' \
  '{"jsonrpc":"2.0","id":2,"method":"tools/list"}' \
  | ichi-mcp --state-dir ./data
```

### Tools reference

| Tool | Arguments | Returns |
| --- | --- | --- |
| `ichi_remember` | `text` (required), `kind`, `tags`, `entities`, `pinned` | the stored entry |
| `ichi_recall` | `query` (required), `limit` | `[{entry, score}]` best first |
| `ichi_link` | `from_id`, `to_id`, `relation`, `weight` | the link |
| `ichi_list` | `kind?`, `tag?` | entries |
| `ichi_get` | `entry_id` | entry or null |
| `ichi_pin` | `entry_id`, `pinned` | the entry |
| `ichi_forget` | `entry_id` | result |
| `ichi_stats` | — | `{custody, entries, links}` |

Tool errors come back as `isError: true` results with the message — the server never crashes the client loop.

## Photon app

In the Photon repo, `apps/ichi` is a built-in manifestation (trusted app):

```sh
photon serve    # from the photon root — paths are relative to it
# open http://127.0.0.1:7420/apps/ichi/
```

The AlloyScript backend (`main.as`) persists the brain to
`apps/ichi/brain.json` via `photon.fs.read/write` — the exact same
JSON shape as the Python store, so a brain written by the Photon app
can be read by the Python library/MCP server pointed at that
directory, and vice versa. Entries you add in the UI are redacted
client-side first; a `localStorage` mirror keeps working if the
daemon file is unreachable. Launching the daemon from the wrong
directory is the one gotcha: saves will fail with a clear error —
just relaunch from the photon root.

## Custody, encryption, safety

- **Plaintext by default, honestly reported**: `custody()` / `ichi_stats` tells you which mode you're in.
- **Encrypted at rest**: set `KYOUDAI_VAULT_PASSPHRASE` (or use the desktop keyring) and the payload is encrypted into the bundled vault (`vault.json`); `ichi.json` becomes a pointer file with no entry text. An encrypted store opened without the passphrase reads as **locked** (empty reads, writes raise) — it never silently resets.
- **Secret redaction on write**: `sk-…`, `Bearer …`, `api_key=…`, `password=…` shaped substrings are replaced with `[REDACTED]` before storage, tags/entities included.
- **Treat the state directory as sensitive**: whoever holds it holds your agent's memory (plaintext mode) or can attempt offline passphrase guessing (encrypted mode). Never commit it (`data/`, `brain.json`, `vault.json` are gitignored in the repos).

## Troubleshooting

| Symptom | Fix |
| --- | --- |
| MCP client doesn't see ichi | `ichi-mcp` on PATH (`pip install .` in the clone) or use an absolute command path; run the manual stdio test above |
| Agent remembers nothing later | Different clients pointing at different `--state-dir`s — unify them |
| Empty recall from a non-empty brain | You opened an encrypted store without the passphrase (locked reads as empty) — set `KYOUDAI_VAULT_PASSPHRASE` |
| Photon app: “daemon save failed” | Daemon wasn't launched from the photon root — relaunch `photon serve` there |
| Writes raise / corrupted file fears | Writes are atomic (tempfile + `os.replace` + fsync); a crash mid-write leaves the previous intact file |
