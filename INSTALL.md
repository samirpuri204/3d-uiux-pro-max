# Install

## Requirements

- Python 3.10+ (tested on 3.12)
- Nothing else for `gate`, `plan`, `search`, `refs`, `resource`, `slop`, `export`,
  `dashboard`, `skill`, `serve`. The engine is standard library only.
- Optional, for `analyze` and `ingest`: `playwright` + Chromium, and network access.

## From source (this repo)

```bash
cd 3d-uiux-pro-max
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt      # pytest + playwright
.venv/bin/python -m playwright install chromium  # only needed for `analyze`
.venv/bin/python -m pytest                        # 87 tests
```

Run everything through the venv:

```bash
.venv/bin/python -m engine.cli stats
```

## As an agent skill

```bash
.venv/bin/python -m engine.cli skill
# -> dist/3d-uiux-pro-max/            (folder)
# -> dist/3d-uiux-pro-max-1.0.0.zip   (zip)
```

Unzip into your agent's skills directory:

```bash
unzip dist/3d-uiux-pro-max-1.0.0.zip -d ~/.claude/skills/       # Claude Code
# or ~/.codex/skills/, ~/.cursor/skills/, your runtime's path
```

The package is self-contained — `scripts/3dpm.py` works from the unzipped folder
with no install step:

```bash
cd ~/.claude/skills/3d-uiux-pro-max
python scripts/3dpm.py gate --assets product.glb
python scripts/3dpm.py plan "minimal product page for a chair" --name "Chair"
```

Generated output (`design-system/`, `exports/`, `dashboard/`) is written to the
**current working directory** — i.e. the user's project — not into the skill folder.
Override with `3DPM_OUT=/some/dir`.

## MCP server

Any MCP client that supports stdio servers:

```json
{
  "mcpServers": {
    "3d-uiux-pro-max": {
      "command": "python",
      "args": ["/absolute/path/to/3d-uiux-pro-max/scripts/3dpm.py", "serve"]
    }
  }
}
```

Or from this repo: `["-m", "engine.cli", "serve"]` with the repo root as cwd.

Check it by hand:

```bash
printf '%s\n' '{"jsonrpc":"2.0","id":1,"method":"initialize"}' \
  '{"jsonrpc":"2.0","id":2,"method":"tools/list"}' \
  | python scripts/3dpm.py serve
```

## Rebuilding the dataset (optional, network)

```bash
# crawl galleries again (polite: 1 req/s per host, SSRF-guarded)
.venv/bin/python -m engine.cli ingest

# tear down sites with Chromium, extract DNA, score
.venv/bin/python -m engine.cli analyze --limit 50

# re-check every asset catalog URL
.venv/bin/python -m engine.cli resource verify

# regenerate exports + dashboard + skill package
.venv/bin/python -m engine.cli export
.venv/bin/python -m engine.cli dashboard
.venv/bin/python -m engine.cli skill
```

`ingest` and `analyze` are the only commands that need the network. Everything else
runs offline against the files in `data/`.

## Troubleshooting

| Symptom | Cause | Fix |
|---|---|---|
| `ModuleNotFoundError: engine` | running from another directory | run from the repo root, or use `python scripts/3dpm.py` from the skill folder |
| `analyze` fails with "Executable doesn't exist" | Chromium not installed | `.venv/bin/python -m playwright install chromium` |
| `plan` refuses with `FileExistsError` | `MASTER.md` already exists | read it, then re-run with `--force` |
| `resource pull` returns "no public API" (exit 3) | provider is manual-download only | open the resource `page`, download by hand, record in `ASSETS.md` |
| `slop` exits 1 with a high finding | primitive hero / normal material / particles / lorem | follow the printed `fix:` line |
| pytest collects upstream tests | running `pytest` without config | use `python -m pytest` from the repo root (`pytest.ini` sets `testpaths`) |
