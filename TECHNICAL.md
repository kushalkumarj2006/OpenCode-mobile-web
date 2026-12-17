# 🔧 Technical Deep-Dive

> Companion to [README.md](README.md). Covers internals, wiring, and operations for `main.py` (the single-file OpenCode bootstrap).

---

## 🏗 Architecture

```mermaid
flowchart TB
    subgraph BOOT["main.py (single file, stdlib-only)"]
        MAIN["main() orchestrator"]
        SYNC["_sync_configs()"]
        ENVLOAD["load_env_from_oc_setup()"]
        REMOTE["newremote()"]
        RUN["run_cmd() · set_status()"]
    end

    subgraph SYSCALL["Subprocess layer"]
        NPM["npm install -g @opencode/cli"]
        OCSVC["opencode service restart"]
        PAIRPTY["opencode pair --remote --yes<br/>(spawned on a PTY)"]
        SETUPBASH["bash oc-setup.sh"]
    end

    subgraph NET["Network"]
        RAW["raw.githubusercontent.com<br/>RULES.md · HANDOFF_TEMPLATE.md"]
        NPREG["registry.npmjs.org<br/>@opencode/cli"]
        PH["Phone browser<br/>/auth/connect/&lt;token&gt;"]
    end

    subgraph FS["Filesystem (persistent = /kaggle/working)"]
        XDGCFG[".config/opencode/"]
        XDGDATA[".local/share/opencode/"]
        XDGSTATE[".local/state/opencode/"]
        OCHOME[".opencode/ (secrets, 0600)"]
        WS["OCMobile/IST-timestamp workspace/"]
        ENVF[".opencode-env (0600)"]
    end

    MAIN --> SYNC & ENVLOAD & REMOTE
    SYNC -->|"HTTPS fetch"| RAW
    MAIN --> NPM --> NPREG
    MAIN --> SETUPBASH
    ENVLOAD -->|"env -0 diff"| ENVF
    MAIN --> OCSVC
    REMOTE --> PAIRPTY
    PAIRPTY -->|"scraped URL"| PH
    OCSVC --> XDGCFG & XDGDATA & XDGSTATE
    ENVLOAD -.->|"exports"| OCHOME

    style BOOT fill:#1e3a5f,stroke:#00bcd4,color:#fff
    style FS fill:#1b4332,stroke:#40916c,color:#fff
    style NET fill:#4a1942,stroke:#c2185b,color:#fff
    style REMOTE fill:#ff6f00,stroke:#e65100,color:#fff
```

---

## 🔢 The Seven Steps, Internally

| # | Step | Key mechanics | Failure behavior |
|---|------|---------------|------------------|
| 1 | **Directories & symlinks** | Kills stale `opencode pair --remote` processes and stops the service (`pkill`, `opencode service stop`); creates persistent dirs; re-points `/root/.config/opencode`, `/root/.local/{share,state}/opencode`, `/root/.opencode`, `/root/.mcp-auth` at `/kaggle/working` via `ensure_symlink()` | Symlink drift auto-heals: wrong target is unlinked and re-created |
| 2 | **CLI install** | `npm install -g @opencode/cli` with live status streaming; captures `opencode --version` | `run_cmd(check=True)` raises `CalledProcessError` → surfaced in `finally` |
| 3 | **Config sync** | `_sync_configs()`: `RULES.md` fetched **create-if-missing**; `HANDOFF_TEMPLATE.md` fetched **always** (fresh copy each run); `opencode.json` `instructions[]` merged idempotently | Fetch errors collected into `warnings[]`, never fatal; malformed JSON → `.bak` backup then rebuild |
| 4 | **Env wiring** | Writes `/kaggle/working/.opencode-env` (mode `0600`); merges XDG/cache vars into `/etc/environment`; idempotently prepends a `source` line to `/root/.bashrc` | `/etc/environment` edit wrapped in try/except (best-effort) |
| 5 | **Global setup replay** | Creates `oc-setup.sh` with an append-only header if absent; runs it; then `load_env_from_oc_setup()` sources it, runs every `configure_*_env` function (skipping `SKIP_ENV_FUNCS`), diffs `env -0`, and merges new exports into `os.environ` + the env file | Non-zero exit → warning; 15 s subprocess timeout |
| 6 | **Service start** | `os.chdir(workspace)`; if no `opencode.*serve` process is running, stale `service.json` files are removed; `opencode service restart` | Stale-state cleanup prevents "service thinks it's running" hangs |
| 7 | **Pairing link** | `newremote()`: spawns `opencode pair --remote --yes` on a PTY (the CLI refuses non-TTY), strips ANSI, regex-matches `https://…/auth/connect/…` with a 60 s deadline, drains the PTY, closes fds | Prints `Remote link: FAILED` plus sanitized output if no URL found |

### Workspace naming

`session_folder = datetime.now(IST).strftime("%d%m%y%I%M%p")` → e.g. `1712260443PM`.
IST = UTC+5:30, hard-coded. Workspace = `/kaggle/working/OCMobile/<session_folder>`.

---

## 🔀 Environment Propagation Chain

```mermaid
flowchart LR
    A["oc-setup.sh<br/>configure_*_env functions"] -->|"export VAR=…"| B["env -0 snapshot<br/>(15s timeout)"]
    B -->|"diff vs os.environ"| C["os.environ<br/>(current process)"]
    B -->|"export lines"| D[".opencode-env<br/>mode 0600"]
    D -->|"BASH_ENV"| E["every non-interactive<br/>bash invocation"]
    D -->|"sourced at top of"| F["/root/.bashrc<br/>interactive shells"]
    G["/etc/environment"] -.->|"PAM login sessions"| H["system-wide"]

    style D fill:#ff6f00,stroke:#e65100,color:#fff
```

**Why three layers?** Notebook cells see `os.environ`; terminal cells inherit `BASH_ENV`; SSH/interactive sessions get `.bashrc` + `/etc/environment`. Without all three, a credential exported in step 5 would be invisible to later cells.

**`SKIP_ENV_FUNCS`** (`configure_uv_env`, `configure_playwright_env`) are excluded from auto-load because they only set cache *locations* for on-demand tooling — loading them eagerly would point global caches at paths the caller may not want.

---

## 📚 Function Reference

| Function | Signature | Role |
|----------|-----------|------|
| `set_status` | `(msg: str) -> None` | Single live status line: `IPython.display` update when in a notebook, `\r`-rewritten stdout otherwise. IST timestamp prefix. |
| `run_cmd` | `(cmd, *, check=True, env=None, on_line=None, timeout=None)` | Popen with merged stdout, line-streamed callback (ANSI-stripped), optional monotonic deadline that kills the process. Returns `(rc, output)`. |
| `ensure_symlink` | `(link_path: Path, target: Path) -> None` | Idempotent symlink: correct target → no-op; wrong symlink or real file → replaced (files `rmtree`d). |
| `fetch_text` | `(url: str, timeout=30.0) -> str` | `urllib` GET → UTF-8 text. Used for repo-hosted configs. |
| `load_env_from_oc_setup` | `(setup_sh: Path, env_file: Path) -> list[str]` | Sources `oc-setup.sh`, runs all `configure_*_env` (minus skips), NUL-delimited env diff, merges into process + env file. Returns sorted changed var **names** only. |
| `newremote` | `(timeout=60.0, *, print_link=True) -> str` | PTY-spawns `opencode pair --remote --yes`, scrapes the `/auth/connect/` URL, prints and returns it. Sets XDG defaults for the child. |
| `_sync_configs` | `(workspace_dir: Path, warnings: list[str]) -> None` | RULES.md create-if-missing, HANDOFF_TEMPLATE.md refresh, `opencode.json` atomic merge. Workspace gets a `RULES.md` symlink for agent visibility. |
| `main` | `() -> None` | 7-step orchestrator with tqdm bar + `finally` cleanup; prints the summary block and warnings. |

### Module-level constants

| Constant | Value / meaning |
|----------|-----------------|
| `REPO_RAW_BASE` | `raw.githubusercontent.com/kushalkumarj2006/OpenCode-mobile-web/refs/heads/main` — self-referential config source |
| `PERSIST_CFG` / `PERSIST_DATA` / `PERSIST_STATE` | XDG dirs under `/kaggle/working` |
| `PERSIST_OPENCODE_HOME` | `/kaggle/working/.opencode` (secrets) |
| `PERSIST_MCP_AUTH` | `/kaggle/working/.mcp-auth` |
| `ENV_FILE` | `/kaggle/working/.opencode-env` |
| `SETUP_SH` | `/kaggle/working/oc-setup.sh` |
| `ANSI_RE` / `URL_RE` | ANSI escape stripper / `https://…/auth/connect/…` matcher |
| `IST` | `timezone(+5:30)` — used for timestamps and workspace naming |

---

## 🔐 Security Model

| Concern | Mitigation |
|---------|------------|
| Secret leakage to logs | `load_env_from_oc_setup` returns only variable **names**; summary prints version/workspace/link only; `run_cmd` output is never dumped on success |
| File permissions | `ENV_FILE` and `opencode.json.tmp` written `0600` before `os.replace` |
| Config corruption | Atomic temp+replace; `.bak` copy on JSON parse failure |
| Stale services | Step 1 kills old pair processes + stops service; step 6 clears stale `service.json` only when no serve process exists |
| Credential store ownership | Secrets live in `/kaggle/working/.opencode`, written by user-run helper scripts — the bootstrap only reads via `configure_*_env` exports |

**Throttling note:** the pairing URL is the only secret that transits stdout, and only once, in the final summary — treat that cell output as sensitive.

---

## 🩺 Troubleshooting

| Symptom | Likely cause | Fix |
|---------|--------------|-----|
| `Remote link: FAILED` | Pairing URL not emitted within 60 s (slow npm/service start, or CLI version changed its output format) | Re-run `newremote()`; check `opencode --version`; inspect PTY dump printed under the failure line |
| `oc-setup.sh exited with code N` | A step in global setup failed | Check `/tmp/setup.log` (written by `oc-setup.sh`'s `run_step`) |
| Env vars missing in a new cell | Cell ran before step 5 finished, or BASH_ENV not inherited | Re-run the cell; verify `BASH_ENV=/kaggle/working/.opencode-env` |
| `opencode service restart` hangs | Stale `service.json` while a serve process is alive | The script only clears `service.json` when `pgrep opencode.*serve` finds nothing — kill the orphan manually if this recurs |
| RULES.md/HANDOFF fetch warnings | No internet or GitHub raw blocked in the notebook | Enable internet; configs are non-fatal — the run continues with local copies |
| Pairing from v2.5.1 fails after upgrade | Cookie-based pairing removed | Re-pair once (v2.6+ is cookie-free) |

---

## 🧩 Design Decisions

- **One file, stdlib-only.** The bootstrap must run in a bare Kaggle cell with no `pip install` step; optional `IPython`/`tqdm` degrade gracefully.
- **Self-referential configs.** RULES/HANDOFF template are fetched from *this* repo's `main` branch, so the repo is its own distribution channel — no second hosting needed.
- **PTY for pairing.** `opencode pair` writes its URL to a TTY; a PTY + regex is the only stable way to capture it without interactive input.
- **IST everywhere.** Timestamps and workspace names use IST deliberately (owner's timezone) — changing `IST` changes folder names, so treat it as load-bearing.
- **Append-only `oc-setup.sh`.** Global setup is user-owned; the bootstrap may run it and create a header if missing, but never rewrites it.

---

## 🗺 Repo Layout

```text
OpenCode-mobile-web/
├── main.py               # the bootstrap (this document's subject)
├── RULES.md              # agent behavior rules, fetched by main.py
├── HANDOFF_TEMPLATE.md   # session handoff template, fetched by main.py
├── README.md             # overview & quick start
└── TECHNICAL.md          # this file
```