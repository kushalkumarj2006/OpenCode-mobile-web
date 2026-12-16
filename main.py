import json
import os
import pty
import re
import select
import shlex
import shutil
import subprocess
import sys
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path

try:
    from kaggle_secrets import UserSecretsClient
except ImportError:
    UserSecretsClient = None

ANSI_RE = re.compile(r"\x1B\[[0-9;?]*[A-Za-z]|\r")
URL_RE = re.compile(r"https://[^\s]+/auth/connect/[^\s]+")
LOCAL_URL_RE = re.compile(r"https?://(?:localhost|127\.0\.0\.1|0\.0\.0\.0):(\d+)([^\s]*)")
IST = timezone(timedelta(hours=5, minutes=30))


def log(msg: str) -> None:
    ts = datetime.now(IST).strftime("%H:%M:%S")
    print(f"[{ts}] {msg}", flush=True)


def run_cmd(cmd, *, check: bool = True, env=None, quiet: bool = False, timeout=None):
    proc = subprocess.Popen(
        cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
        text=True, bufsize=1, env=env,
    )
    lines = []
    start = time.monotonic()
    assert proc.stdout is not None
    for line in proc.stdout:
        lines.append(line)
        if not quiet:
            print(f"      {line}", end="", flush=True)
        if timeout and (time.monotonic() - start) > timeout:
            proc.kill()
            raise subprocess.TimeoutExpired(cmd, timeout, output="".join(lines))
    rc = proc.wait()
    output = "".join(lines)
    if check and rc != 0:
        raise subprocess.CalledProcessError(rc, cmd, output=output)
    return rc, output


def ensure_symlink(link_path: Path, target: Path) -> None:
    link_path.parent.mkdir(parents=True, exist_ok=True)
    if link_path.is_symlink():
        if os.readlink(link_path) == str(target):
            return
        link_path.unlink()
    elif link_path.exists():
        shutil.rmtree(link_path)
    link_path.symlink_to(target)


PERSIST_CFG = Path("/kaggle/working/.config/opencode")
PERSIST_DATA = Path("/kaggle/working/.local/share/opencode")
PERSIST_STATE = Path("/kaggle/working/.local/state/opencode")
PERSIST_OPENCODE_HOME = Path("/kaggle/working/.opencode")
PERSIST_MCP_AUTH = Path("/kaggle/working/.mcp-auth")
SESSION_FOLDER = datetime.now(IST).strftime("%d%m%y%I%M%p")
WORKSPACE_DIR = Path("/kaggle/working/OCMobile") / SESSION_FOLDER
ENV_FILE = Path("/kaggle/working/.opencode-env")
SETUP_SH = Path("/kaggle/working/setup.sh")

# 1. Export XDG & tool paths early (keep caches & installed skills/CLIs out of /kaggle/working)
os.environ.update({
    "XDG_CONFIG_HOME": "/kaggle/working/.config",
    "XDG_DATA_HOME": "/kaggle/working/.local/share",
    "XDG_STATE_HOME": "/kaggle/working/.local/state",
    "OPENCODE_CONFIG_DIR": str(PERSIST_CFG),
    "NPM_CONFIG_CACHE": "/tmp/npm-cache",
    "PIP_CACHE_DIR": "/tmp/pip-cache",
    "NPM_CONFIG_UPDATE_NOTIFIER": "false",
    "BASH_ENV": str(ENV_FILE),
})

# 1b. Load NGROK_TOKEN from Kaggle Secrets (fallback to env vars)
user_secrets = UserSecretsClient() if UserSecretsClient is not None else None


def get_secret(name: str, *env_fallbacks: str) -> str:
    if user_secrets is not None:
        try:
            val = (user_secrets.get_secret(name) or "").strip()
            if val:
                return val
        except Exception as exc:
            log(f"WARNING: Failed to read Kaggle secret '{name}': {exc}")
    for key in (name, *env_fallbacks):
        val = os.environ.get(key, "").strip()
        if val:
            return val
    return ""


NGROK_TOKEN = get_secret("NGROK_TOKEN", "NGROK_AUTHTOKEN")

# 2. Stop leftover tunnel/service & prepare directories
log("[1/7] Preparing persistent config directories & IST workspace...")
subprocess.run(["pkill", "-f", "opencode pair --remote"], capture_output=True)
subprocess.run(["pkill", "-f", "ngrok"], capture_output=True)
if shutil.which("opencode"):
    subprocess.run(["opencode", "service", "stop"], capture_output=True)

PERSIST_DIRS = (
    PERSIST_CFG, PERSIST_DATA, PERSIST_STATE, PERSIST_OPENCODE_HOME, PERSIST_MCP_AUTH, WORKSPACE_DIR,
)
for d in PERSIST_DIRS:
    d.mkdir(parents=True, exist_ok=True)
    (d / ".keep").touch(exist_ok=True)

for d in (Path("/tmp/npm-cache"), Path("/tmp/pip-cache")):
    d.mkdir(parents=True, exist_ok=True)

ensure_symlink(Path("/root/.config/opencode"), PERSIST_CFG)
ensure_symlink(Path("/root/.local/share/opencode"), PERSIST_DATA)
ensure_symlink(Path("/root/.local/state/opencode"), PERSIST_STATE)
ensure_symlink(Path("/root/.opencode"), PERSIST_OPENCODE_HOME)
ensure_symlink(Path("/root/.mcp-auth"), PERSIST_MCP_AUTH)
log(f"      Workspace ready: {WORKSPACE_DIR}")

# 3. Always install/update OpenCode v2 CLI fresh (resets daily limit; stays ephemeral)
log("[2/7] Installing/updating @opencode/cli...")
run_cmd(["npm", "install", "-g", "--silent", "--no-fund", "--no-audit", "@opencode/cli"], quiet=True)
_, ver_out = run_cmd(["opencode", "--version"], quiet=True)
log(f"      OpenCode CLI ready: {ver_out.strip()}")

# 5. Write/refresh AGENTS.md, HANDOFF_TEMPLATE.md, opencode.json
log("[3/7] Syncing AGENTS.md, HANDOFF_TEMPLATE.md, and opencode.json...")

AGENTS_MD = r"""# AGENTS.md — Agent Behavior Rules

Read and follow these rules on every task. They override your default habits. If a rule conflicts with a user instruction, the user instruction wins.

## 1. Do the task, not the ritual

- **Default to the smallest action that completes the request.** If the user asks to create a file, folder, or one-line change, just do it. Do not explore the repo first.
- **Never read files unless the task requires their content.** Reading READMEs, docs, or configs to "get context" is forbidden unless the task is ambiguous AND the answer is likely inside those files.
- **Never run exploratory commands** (`ls`, `find`, `cat`, `tree`) when the request is already fully specified with a path and an action.
- If the user says "don't read files", "just do it", "no exploration", or similar: zero file reads, zero exploratory commands. First tool call must be the action itself.

## 2. Handle ambiguity the cheap way

- If a request has one obvious literal interpretation, use it. Do not invent extra meanings.
- If it is genuinely ambiguous, prefer asking **one short clarifying question** over guessing and doing large amounts of work.
- Exception: if the action is trivial, fast, and reversible (e.g., `mkdir`, a tiny file), just do the most literal interpretation and say what you did in one line.
- Timezone and location hints (e.g., IST, UTC, "in folder X") are literal path or format requirements unless clearly marked otherwise. Do not silently reinterpret them.

## 3. Respect explicit constraints literally

- Counted resources ("only 2 API calls", "one command", "under 10 lines") are hard limits. Plan first, then verify your plan fits the count before executing. If it cannot fit, say so instead of quietly exceeding it.
- "Only once" / idempotency: check-then-create (or create-if-missing) so re-running never duplicates work.
- Do not add extras the user did not ask for: no bonus files, no README, no tests, no refactoring, no formatting fixes.

## 4. Think before acting, act in one shot

- For tightly constrained tasks, fully plan the solution in reasoning **before any tool call**, so the execution is a single clean action, not a chain of experiments.
- Prefer one correct action over several trial-and-error actions.
- If a tool call fails, fix the cause and retry once; do not spiral into repeated attempts.

## 5. Error handling in generated code

- Wrap risky operations in try/catch (or language equivalent).
- Fail with a clear message on stderr and a non-zero exit code; succeed quietly with a one-line confirmation.
- Never swallow errors silently.

## 6. Protect active sessions, state, and configs

- **Never touch running services or tunnels** unless explicitly asked: do not stop, restart, kill, or reconfigure background daemons, servers, ports, or tunnels (no `opencode service stop/restart`, `pkill`, `systemctl`). Leave running servers untouched unless a reload is safe and needed.
- **Preserve existing configs, data, and backups:** back up before modifying configs/files, keep existing keys/entries/credentials intact, and never delete (`rm -rf`), move, or overwrite unrelated files or directories.
- **Report state honestly:** verify with read-only checks (`ls`, `readlink`, status/list commands) and never claim something is active or persisted without checking.

## 7. Communication style

- Final answer: 1–3 sentences. What was done, where, and any notable decision.
- Never narrate intermediate steps, tool calls, or file paths in the final answer.
- If interrupted, do not restart from scratch: resume from the last completed step.

## 8. Hard "don't" list

- Don't read files when the action is fully specified.
- Don't create files the user didn't request.
- Don't stop, kill, or restart running services, servers, or tunnels unless explicitly requested.
- Don't delete, move, or overwrite existing configs, keys, or unrelated files without backup/preservation.
- Don't claim a plugin, service, or persistence setup is active without read-only verification.
- Don't guess meanings of short ambiguous words ("ist", "here", "that folder") — literal reading first.
- Don't exceed call/step budgets.
- Don't repeat a completed action after a retry or interruption.
- Don't explain yourself at length when one line suffices.

## 9. GitHub workflow (mandatory)

- When asked to fix a GitHub repository: **always open a Pull Request. Never push directly to any branch.**
- Workflow: create a feature branch → commit → push branch → open PR with a clear title and description.
- Never `git push` to `main`, `master`, or the default branch.
- The PR description must contain: what changed, why, and evidence (test output, screenshots, links).
- If a repo genuinely cannot accept PRs (rare), say so before doing anything.

## 10. Deliverables for code fixes

When fixing a repo, bug, or building a feature, the PR / final delivery must include:

- **Test scripts** — executable tests, not prose.
- **Test results** — actual output of running those tests.
- **Screenshots** — for any UI change (before/after when possible).
- **Final and clean code** — no commented-out code, no debug prints, no leftover TODOs.
- **Documentation** — update README or inline docs to reflect the change.
- **Changelog entry** — one line describing the user-visible change.

Skip an item only if genuinely N/A (e.g. no UI → no screenshots) and say so explicitly.

## 11. HANDOFF.md discipline (mandatory)

- **Always create and maintain `HANDOFF.md` in the project root.**
- Update it after every meaningful decision, change, or milestone — not only at the end.
- A fresh AI session must be able to read only `HANDOFF.md` and continue work with zero prior context.
- **Before writing or updating any `HANDOFF.md`, read `/kaggle/working/.config/opencode/HANDOFF_TEMPLATE.md`** and follow its structure.
- Preserve useful historical content from a prior `HANDOFF.md`; never overwrite it wholesale.
- Never put secrets, tokens, or credentials in `HANDOFF.md`.
- Mark unverifiable claims as `UNKNOWN` or `UNVERIFIED` rather than guessing.

## 12. Persist environment & global OpenCode changes in `/kaggle/working/setup.sh` (mandatory)

- Whenever you modify the system environment, install global CLIs or packages, add skills, or change global OpenCode/MCP configuration, **verify first that the change works as expected**.
- Once verified, **append** the exact, reproducible shell commands that brought the environment to that working state to `/kaggle/working/setup.sh` (for example, using `cat <<'EOF' >> /kaggle/working/setup.sh`).
- **Never overwrite, truncate, or remove existing content** in `/kaggle/working/setup.sh` — always append new commands to the end.
- Keep appended commands non-interactive (use `-y`, `--yes`, `--silent`, etc.) so `/kaggle/working/setup.sh` replays cleanly on every session startup without bloating `/kaggle/working/`.
"""

HANDOFF_TEMPLATE_MD = r"""# HANDOFF.md — Template & Rules

Task: create or update `HANDOFF.md` in the project root so a new AI with zero context can continue work.

## Before writing

- Inspect full tree, source, configs, docs, prior `HANDOFF.md`, git status/log, terminal output.
- Classify: implemented / partial / broken / not started.
- Verify docs against code — don't trust them blindly.
- Don't modify app code just to write this doc.
- Preserve useful history from an existing HANDOFF.
- Mark unknowns `UNKNOWN` / `UNVERIFIED` — never invent.

## Sections

1. **Overview** — name, purpose, users, stack, stage.
2. **Goals** — long-term goal, current objective, success criteria, constraints.
3. **Status** — table: COMPLETED / WORKING / PARTIAL / IN PROGRESS / BROKEN / NOT STARTED / BLOCKED, with evidence.
4. **Architecture** — components, data flow, entry points, tree of important files only.
5. **Files** — table: File | Purpose | Importance | Status.
6. **Changes made** — what, why, files, result; verified vs suspected.
7. **Problems & failed attempts** — per issue: Problem / Symptoms / Root Cause / Attempt / Why Failed / Status / Lesson / Ref. **Never omit failed attempts just because the fix worked.**
8. **Fixes** — problem, cause, solution, files, verification, side effects, remaining work.
9. **Technical state** — versions, deps, build, DB, APIs, auth, env var NAMES (never values), commands, test setup.
10. **Decisions** — what, why, alternatives, what not to change casually.
11. **Known issues** — description, repro, files, severity, workaround, next investigation.
12. **Next steps** — ordered list. Each: Priority (H/M/L) · task · why · files · expected outcome · blockers · verification. Mark the single most important action.
13. **Instructions for next AI** — read HANDOFF first; inspect before modifying; don't repeat failed attempts; preserve conventions; verify before claiming; update HANDOFF after work.
14. **Testing status** — tests that exist / ran / passed / failed / skipped; build; lint; gaps. Never claim a pass without evidence.
15. **Additional context** — requirements, conventions, integrations, open questions, risks.

## Quality rules

- Specific paths, function names, commands — not vague prose.
- Explain WHY, not just WHAT.
- Separate facts / assumptions / unknowns.
- No fabricated history. No secrets. No duplication.
- Markdown headings, tables, code blocks.
- Include dates when reliable. Update, don't duplicate.

## Final check

- File at project root. All 15 sections present.
- Referenced paths exist. Status classification correct.
- Failed attempts preserved. Next steps actionable.
- No secrets. Doc matches actual codebase.

## Final response after writing

Report: file path · project state · key problems/failed attempts · most important next step · unverified items · investigation limits.
"""

agents_file = PERSIST_CFG / "AGENTS.md"
if not agents_file.exists():
    agents_file.write_text(AGENTS_MD, encoding="utf-8")

ws_agents = WORKSPACE_DIR / "AGENTS.md"
if not ws_agents.exists() and not ws_agents.is_symlink():
    ws_agents.symlink_to(agents_file)

template_file = PERSIST_CFG / "HANDOFF_TEMPLATE.md"
template_file.write_text(HANDOFF_TEMPLATE_MD, encoding="utf-8")

cfg_file = PERSIST_CFG / "opencode.json"
if cfg_file.exists():
    data = json.loads(cfg_file.read_text(encoding="utf-8"))
else:
    data = {}

data["$schema"] = "https://opencode.ai/config.json"
existing = data.get("instructions")
if isinstance(existing, str):
    items = [existing] if existing else []
elif isinstance(existing, list):
    items = [x for x in existing if isinstance(x, str)]
else:
    items = []
if str(agents_file) not in items:
    items.append(str(agents_file))
data["instructions"] = items

# Preserve existing MCP servers; remove broken default `rea` if present
mcp = data.get("mcp")
if isinstance(mcp, dict):
    if isinstance(mcp.get("rea"), dict) and mcp["rea"].get("command") == ["/tools/node/bin/node", "/tools/node/bin/rea", "mcp"]:
        mcp.pop("rea", None)
    data["mcp"] = mcp

tmp_cfg = PERSIST_CFG / "opencode.json.tmp"
tmp_cfg.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")
os.chmod(tmp_cfg, 0o600)
os.replace(tmp_cfg, cfg_file)

# 6. Write persistent env file (for BASH_ENV in non-interactive agent shells) & source in /root/.bashrc
log("[4/7] Writing persistent env file & updating /root/.bashrc...")
env_pairs = [
    ("XDG_CONFIG_HOME", "/kaggle/working/.config"),
    ("XDG_DATA_HOME", "/kaggle/working/.local/share"),
    ("XDG_STATE_HOME", "/kaggle/working/.local/state"),
    ("OPENCODE_CONFIG_DIR", str(PERSIST_CFG)),
    ("NPM_CONFIG_CACHE", "/tmp/npm-cache"),
    ("PIP_CACHE_DIR", "/tmp/pip-cache"),
    ("BASH_ENV", str(ENV_FILE)),
]


env_lines = [f"export {k}={shlex.quote(v)}" for k, v in env_pairs]
ENV_FILE.write_text("\n".join(env_lines) + "\n", encoding="utf-8")
os.chmod(ENV_FILE, 0o600)

# Also sync to /etc/environment and top of /root/.bashrc so any shell/service sees them
etc_env = Path("/etc/environment")
try:
    existing_etc = etc_env.read_text(encoding="utf-8").splitlines() if etc_env.exists() else []
    etc_map = {}
    for line in existing_etc:
        if "=" in line and not line.lstrip().startswith("#"):
            k, v = line.split("=", 1)
            etc_map[k.strip()] = v.strip()
    for k, v in env_pairs:
        etc_map[k] = f'"{v}"'
    etc_env.write_text("\n".join(f"{k}={v}" for k, v in etc_map.items()) + "\n", encoding="utf-8")
except Exception:
    pass

bashrc = Path("/root/.bashrc")
existing_lines = bashrc.read_text(encoding="utf-8").splitlines() if bashrc.exists() else []
# Strip any legacy v7 line that could export an empty GITHUB_PERSONAL_ACCESS_TOKEN
cleaned_lines = [ln for ln in existing_lines if 'UserSecretsClient().get_secret("GITHUB_PAT")' not in ln]
source_line = f'if [ -f "{ENV_FILE}" ]; then source "{ENV_FILE}"; fi'
if source_line not in cleaned_lines:
    cleaned_lines.insert(0, source_line)
bashrc.write_text("\n".join(cleaned_lines) + "\n", encoding="utf-8")

# 7. Ensure /kaggle/working/setup.sh exists & run it to replay persisted global setups
log("[5/7] Running /kaggle/working/setup.sh...")
if not SETUP_SH.exists():
    SETUP_SH.write_text(
        "#!/usr/bin/env bash\n"
        "# Persistent environment & OpenCode global setup commands.\n"
        "# Append verified commands below — never overwrite existing content.\n\n",
        encoding="utf-8",
    )
os.chmod(SETUP_SH, 0o755)
rc_setup, _ = run_cmd(["bash", str(SETUP_SH)], check=False, quiet=False)
if rc_setup != 0:
    log(f"      WARNING: setup.sh exited with code {rc_setup}; continuing startup.")

# 8. Clear stale service.json & restart background service inside IST workspace
os.chdir(WORKSPACE_DIR)
if subprocess.run(["pgrep", "-f", "opencode.*serve"], capture_output=True).returncode != 0:
    (PERSIST_STATE / "service.json").unlink(missing_ok=True)
    (PERSIST_DATA / "service.json").unlink(missing_ok=True)

log("[6/7] Starting OpenCode background service...")
run_cmd(["opencode", "service", "restart"], env=os.environ.copy(), quiet=True)
log("      Background service is running.")

# 9. Start remote tunnel via PTY
log("[7/7] Starting remote tunnel & generating pairing links (usually ~20s)...")
master_fd, slave_fd = pty.openpty()
tunnel_proc = subprocess.Popen(
    ["opencode", "pair", "--remote", "--yes"],
    stdin=slave_fd, stdout=slave_fd, stderr=slave_fd,
    env=os.environ.copy(), close_fds=True,
)
os.close(slave_fd)

url1 = ""
local_url = ""
local_port = ""
local_path = ""
raw_buf = ""
deadline = time.monotonic() + 60.0
local_grace_until = None
ngrok_mod = None
ngrok_tunnel = None

try:
    while time.monotonic() < deadline:
        ready, _, _ = select.select([master_fd], [], [], 0.5)
        if ready:
            try:
                chunk = os.read(master_fd, 4096).decode("utf-8", errors="replace")
            except OSError:
                chunk = ""
            if chunk:
                raw_buf += chunk
                clean = ANSI_RE.sub("", raw_buf)
                if not url1:
                    m = URL_RE.search(clean)
                    if m:
                        url1 = m.group(0)
                        local_grace_until = time.monotonic() + 2.0
                if not local_url:
                    ml = LOCAL_URL_RE.search(clean)
                    if ml:
                        local_url = ml.group(0)
                        local_port = ml.group(1)
                        local_path = ml.group(2)
                if url1 and local_url:
                    break
        if url1 and local_grace_until and time.monotonic() >= local_grace_until:
            break
        if tunnel_proc.poll() is not None:
            break

    if not url1:
        log("      WARNING: Primary URL not detected within 60s. Tunnel output:")
        print(ANSI_RE.sub("", raw_buf), flush=True)

    if not local_port:
        for svc_path in (PERSIST_CFG / "service.json", PERSIST_STATE / "service.json", PERSIST_DATA / "service.json"):
            if svc_path.exists():
                try:
                    svc_data = json.loads(svc_path.read_text(encoding="utf-8"))
                    if isinstance(svc_data, dict):
                        if svc_data.get("port"):
                            local_port = str(svc_data["port"])
                            local_url = local_url or f"http://127.0.0.1:{local_port}"
                            break
                        if isinstance(svc_data.get("url"), str):
                            ml = LOCAL_URL_RE.search(svc_data["url"])
                            if ml:
                                local_url = ml.group(0)
                                local_port = ml.group(1)
                                local_path = ml.group(2)
                                break
                except Exception:
                    pass

    if not local_port:
        try:
            st = subprocess.run(["opencode", "service", "status"], capture_output=True, text=True, timeout=10)
            st_out = ANSI_RE.sub("", (st.stdout or "") + "\n" + (st.stderr or ""))
            ml = LOCAL_URL_RE.search(st_out)
            if ml:
                local_url = ml.group(0)
                local_port = ml.group(1)
                local_path = ml.group(2)
            else:
                mp = re.search(r"port\D+(\d{2,5})", st_out, re.IGNORECASE)
                if mp:
                    local_port = mp.group(1)
                    local_url = f"http://127.0.0.1:{local_port}"
        except Exception:
            pass

    if not local_port:
        try:
            pids = subprocess.run(["pgrep", "-f", "opencode"], capture_output=True, text=True).stdout.split()
            inodes = set()
            for pid in pids:
                fd_dir = Path(f"/proc/{pid}/fd")
                if fd_dir.is_dir():
                    for fd in fd_dir.iterdir():
                        try:
                            target = os.readlink(fd)
                            if target.startswith("socket:[") and target.endswith("]"):
                                inodes.add(target[8:-1])
                        except OSError:
                            pass
            for tcp_file in (Path("/proc/net/tcp"), Path("/proc/net/tcp6")):
                if tcp_file.exists() and not local_port:
                    for line in tcp_file.read_text().splitlines()[1:]:
                        cols = line.split()
                        if len(cols) >= 10 and cols[3] == "0A" and cols[9] in inodes:
                            local_port = str(int(cols[1].split(":")[1], 16))
                            local_url = f"http://127.0.0.1:{local_port}"
                            break
        except Exception:
            pass

    ngrok_url = ""
    if NGROK_TOKEN and local_port:
        try:
            try:
                from pyngrok import conf as _conf, ngrok as _ngrok
            except ImportError:
                run_cmd([sys.executable, "-m", "pip", "install", "-q", "pyngrok"], check=False, quiet=True)
                from pyngrok import conf as _conf, ngrok as _ngrok
            shutil.rmtree("/kaggle/working/.config/ngrok", ignore_errors=True)
            Path("/tmp/ngrok").mkdir(parents=True, exist_ok=True)
            ngrok_mod = _ngrok
            pyngrok_cfg = _conf.PyngrokConfig(
                auth_token=NGROK_TOKEN,
                ngrok_path="/tmp/ngrok/ngrok",
                config_path="/tmp/ngrok/ngrok.yml",
            )
            ngrok_mod.set_auth_token(NGROK_TOKEN, pyngrok_config=pyngrok_cfg)
            ngrok_tunnel = ngrok_mod.connect(int(local_port), "http", pyngrok_config=pyngrok_cfg)
            connect_path = local_path
            if not connect_path and url1:
                m_path = re.search(r"(/auth/connect/[^\s]+)", url1)
                if m_path:
                    connect_path = m_path.group(1)
            ngrok_url = f"{ngrok_tunnel.public_url}{connect_path}"
        except Exception as exc:
            log(f"      WARNING: Ngrok tunnel failed: {exc}")
    elif not NGROK_TOKEN:
        log("      NOTE: NGROK_TOKEN not set; skipping ngrok tunnel.")
    elif not local_port:
        log("      NOTE: Local URL/port not detected; skipping ngrok tunnel.")

    url2 = ""
    try:
        res2 = subprocess.run(
            ["opencode", "pair", "--remote", "--yes"],
            stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=30,
        )
        clean2 = ANSI_RE.sub("", (res2.stdout or "") + "\n" + (res2.stderr or ""))
        m2 = URL_RE.search(clean2)
        if m2:
            url2 = m2.group(0)
    except subprocess.TimeoutExpired:
        pass

    print("----------------------------------------", flush=True)
    print(f"Workspace:     {WORKSPACE_DIR}", flush=True)
    print(f"Your link:     {url1 or 'FAILED'}", flush=True)
    print(f"Friend's link: {url2 or 'FAILED'}", flush=True)
    print(f"Local URL:     {local_url or 'NOT DETECTED'}", flush=True)
    print(f"Ngrok URL:     {ngrok_url or 'SKIPPED/FAILED'}", flush=True)
    print("----------------------------------------", flush=True)
    log(f"Tunnel active (PID: {tunnel_proc.pid}). Keep this cell running.")

    tunnel_exited_logged = False
    while True:
        if tunnel_proc.poll() is None:
            ready, _, _ = select.select([master_fd], [], [], 1.0)
            if ready:
                try:
                    os.read(master_fd, 4096)
                except OSError:
                    pass
        else:
            if not tunnel_exited_logged:
                log(f"      NOTE: Remote tunnel process exited (code {tunnel_proc.returncode}); keeping ngrok/service alive.")
                tunnel_exited_logged = True
            if ngrok_tunnel is None:
                break
            if subprocess.run(["pgrep", "-f", "opencode.*serve"], capture_output=True).returncode != 0:
                log("      OpenCode service stopped; shutting down ngrok.")
                break
            time.sleep(2.0)
except KeyboardInterrupt:
    log("Stopping tunnel...")
    tunnel_proc.terminate()
    tunnel_proc.wait(timeout=5)
finally:
    if ngrok_mod is not None:
        try:
            ngrok_mod.kill()
        except Exception:
            pass
    try:
        os.close(master_fd)
    except OSError:
        pass