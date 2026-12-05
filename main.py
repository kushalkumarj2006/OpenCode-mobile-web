import glob
import json
import os
import pty
import re
import select
import shutil
import subprocess
import sys
import time
from datetime import datetime
from pathlib import Path

ANSI_RE = re.compile(r"\x1B\[[0-9;?]*[A-Za-z]|\r")
URL_RE = re.compile(r"https://[^\s]+/auth/connect/[^\s]+")


def log(msg: str) -> None:
    ts = datetime.now().strftime("%H:%M:%S")
    print(f"[{ts}] {msg}", flush=True)


def run_cmd(cmd, *, check: bool = True, env=None, quiet: bool = False, timeout=None):
    proc = subprocess.Popen(
        cmd,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        bufsize=1,
        env=env,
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


def find_browser() -> str:
    for name in ("google-chrome-stable", "google-chrome", "chromium"):
        found = shutil.which(name)
        if found:
            return found
    return ""


PERSIST_CFG = Path("/kaggle/working/.config/opencode")
PERSIST_DATA = Path("/kaggle/working/.local/share/opencode")
PERSIST_STATE = Path("/kaggle/working/.local/state/opencode")
PERSIST_AGENTS = Path("/kaggle/working/.agents")
WORKSPACE_DIR = Path("/kaggle/working/opencodemobile")

# 1. Export XDG & tool paths early (keep caches in /tmp so /kaggle/working stays tiny)
os.environ.update({
    "XDG_CONFIG_HOME": "/kaggle/working/.config",
    "XDG_DATA_HOME": "/kaggle/working/.local/share",
    "XDG_STATE_HOME": "/kaggle/working/.local/state",
    "OPENCODE_CONFIG_DIR": str(PERSIST_CFG),
    "NPM_CONFIG_CACHE": "/tmp/npm-cache",
    "PIP_CACHE_DIR": "/tmp/pip-cache",
    "PLAYWRIGHT_BROWSERS_PATH": "/tmp/pw-browsers",
    "NPM_CONFIG_UPDATE_NOTIFIER": "false",
})

# 2. Stop leftover tunnel/service before touching symlinks or updating CLI
log("[1/7] Preparing persistent directories & symlinks...")
subprocess.run(["pkill", "-f", "opencode pair --remote"], capture_output=True)
if shutil.which("opencode"):
    subprocess.run(["opencode", "service", "stop"], capture_output=True)

for d in (
    PERSIST_CFG,
    PERSIST_DATA,
    PERSIST_STATE,
    PERSIST_AGENTS,
    WORKSPACE_DIR,
    Path("/tmp/npm-cache"),
    Path("/tmp/pip-cache"),
    Path("/tmp/pw-browsers"),
):
    d.mkdir(parents=True, exist_ok=True)

ensure_symlink(Path("/root/.config/opencode"), PERSIST_CFG)
ensure_symlink(Path("/root/.local/share/opencode"), PERSIST_DATA)
ensure_symlink(Path("/root/.local/state/opencode"), PERSIST_STATE)
ensure_symlink(Path("/root/.agents"), PERSIST_AGENTS)

# 3. Install/update OpenCode v2 CLI
log("[2/7] Installing/updating @opencode/cli...")
run_cmd(["npm", "install", "-g", "--silent", "--no-fund", "--no-audit", "@opencode/cli"], quiet=True)
_, ver_out = run_cmd(["opencode", "--version"], quiet=True)
log(f"      OpenCode CLI ready: {ver_out.strip()}")

# 4. Restore Chrome & Playwright browsers ephemerally (0 MB in /kaggle/working)
log("[3/7] Checking browser engine (ephemeral paths, no /kaggle/working bloat)...")
debs = sorted(glob.glob("/kaggle/input/opencode-tools/debs/*.deb"))
if debs:
    log("      Installing cached .deb packages from /kaggle/input/opencode-tools/debs...")
    rc, _ = run_cmd(["dpkg", "-i", *debs], check=False, quiet=True)
    if rc != 0:
        run_cmd(["apt-get", "update", "-qq"], check=False, quiet=True)
        run_cmd(["apt-get", "install", "-f", "-y", "-qq"], check=False, quiet=True)

pw_src = sorted(glob.glob("/kaggle/input/opencode-tools/ms-playwright/*"))
if pw_src:
    log("      Linking Playwright browsers from /kaggle/input/opencode-tools/ms-playwright...")
    run_cmd(["cp", "-rsf", *pw_src, "/tmp/pw-browsers/"], check=False, quiet=True)

chrome_bin = find_browser()
if not chrome_bin:
    log("      Browser not found; installing google-chrome-stable into /usr/bin (ephemeral)...")
    deb_tmp = Path("/tmp/chrome.deb")
    rc, _ = run_cmd(
        ["curl", "-fsSL", "https://dl.google.com/linux/direct/google-chrome-stable_current_amd64.deb", "-o", str(deb_tmp)],
        check=False,
        quiet=True,
    )
    if rc == 0 and deb_tmp.exists():
        rc_dpkg, _ = run_cmd(["dpkg", "-i", str(deb_tmp)], check=False, quiet=True)
        if rc_dpkg != 0:
            run_cmd(["apt-get", "update", "-qq"], check=False, quiet=True)
            run_cmd(["apt-get", "install", "-f", "-y", "-qq"], check=False, quiet=True)
        deb_tmp.unlink(missing_ok=True)
    else:
        log("      WARNING: Failed to download Chrome .deb; continuing without system Chrome.")
    chrome_bin = find_browser()

if chrome_bin:
    os.environ["CHROME_PATH"] = chrome_bin
    os.environ["PUPPETEER_EXECUTABLE_PATH"] = chrome_bin
    log(f"      Browser ready: {chrome_bin}")
else:
    log("      WARNING: No browser binary detected; browser workflows may need manual setup.")

# 5. Write/refresh master AGENTS.md & opencode.json
log("[4/7] Syncing AGENTS.md and opencode.json...")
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
"""

agents_file = PERSIST_CFG / "AGENTS.md"
agents_file.write_text(AGENTS_MD, encoding="utf-8")
(WORKSPACE_DIR / "AGENTS.md").write_text(AGENTS_MD, encoding="utf-8")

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

tmp_cfg = PERSIST_CFG / "opencode.json.tmp"
tmp_cfg.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")
os.replace(tmp_cfg, cfg_file)

# 6. Persist env vars in /root/.bashrc individually
log("[5/7] Updating /root/.bashrc environment variables...")
bashrc = Path("/root/.bashrc")
existing_lines = bashrc.read_text(encoding="utf-8").splitlines() if bashrc.exists() else []
desired_exports = [
    'export XDG_CONFIG_HOME="/kaggle/working/.config"',
    'export XDG_DATA_HOME="/kaggle/working/.local/share"',
    'export XDG_STATE_HOME="/kaggle/working/.local/state"',
    'export OPENCODE_CONFIG_DIR="/kaggle/working/.config/opencode"',
    'export PLAYWRIGHT_BROWSERS_PATH="/tmp/pw-browsers"',
    'export NPM_CONFIG_CACHE="/tmp/npm-cache"',
    'export PIP_CACHE_DIR="/tmp/pip-cache"',
]
if chrome_bin:
    desired_exports.extend([
        f'export CHROME_PATH="{chrome_bin}"',
        f'export PUPPETEER_EXECUTABLE_PATH="{chrome_bin}"',
    ])

missing = [line for line in desired_exports if line not in existing_lines]
if missing:
    with bashrc.open("a", encoding="utf-8") as f:
        if existing_lines and bashrc.read_text(encoding="utf-8")[-1:] != "\n":
            f.write("\n")
        f.write("\n".join(missing) + "\n")

# 7. Clear stale service.json & restart background service
os.chdir(WORKSPACE_DIR)
if subprocess.run(["pgrep", "-f", "opencode.*serve"], capture_output=True).returncode != 0:
    (PERSIST_STATE / "service.json").unlink(missing_ok=True)
    (PERSIST_DATA / "service.json").unlink(missing_ok=True)

log("[6/7] Starting OpenCode background service...")
run_cmd(["opencode", "service", "restart"], quiet=True)
log("      Background service is running.")

# 8. Start remote tunnel via PTY for zero-buffer live output, wait up to 60s for URL1
log("[7/7] Starting remote tunnel & generating pairing links (usually ~20s)...")
master_fd, slave_fd = pty.openpty()
tunnel_proc = subprocess.Popen(
    ["opencode", "pair", "--remote", "--yes"],
    stdin=slave_fd,
    stdout=slave_fd,
    stderr=slave_fd,
    close_fds=True,
)
os.close(slave_fd)

url1 = ""
raw_buf = ""
deadline = time.monotonic() + 60.0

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
                m = URL_RE.search(clean)
                if m:
                    url1 = m.group(0)
                    break
        if tunnel_proc.poll() is not None:
            break

    if not url1:
        log("      WARNING: Primary URL not detected within 60s. Tunnel output:")
        print(ANSI_RE.sub("", raw_buf), flush=True)

    url2 = ""
    try:
        res2 = subprocess.run(
            ["opencode", "pair", "--remote", "--yes"],
            stdin=subprocess.DEVNULL,
            capture_output=True,
            text=True,
            timeout=30,
        )
        clean2 = ANSI_RE.sub("", (res2.stdout or "") + "\n" + (res2.stderr or ""))
        m2 = URL_RE.search(clean2)
        if m2:
            url2 = m2.group(0)
    except subprocess.TimeoutExpired:
        pass

    print("----------------------------------------", flush=True)
    print(f"Your link:     {url1 or 'FAILED'}", flush=True)
    print(f"Friend's link: {url2 or 'FAILED'}", flush=True)
    print("----------------------------------------", flush=True)
    log(f"Tunnel active (PID: {tunnel_proc.pid}). Keep this cell running.")

    # Drain PTY continuously so the tunnel never blocks on full output buffer
    while tunnel_proc.poll() is None:
        ready, _, _ = select.select([master_fd], [], [], 1.0)
        if ready:
            try:
                os.read(master_fd, 4096)
            except OSError:
                break
except KeyboardInterrupt:
    log("Stopping tunnel...")
    tunnel_proc.terminate()
    tunnel_proc.wait(timeout=5)
finally:
    try:
        os.close(master_fd)
    except OSError:
        pass
