import json
import os
import pty
import re
import select
import shlex
import shutil
import subprocess
import time
import urllib.request
from datetime import datetime, timedelta, timezone
from pathlib import Path

try:
    from IPython.display import clear_output, display
    HAS_IPYTHON = True
except ImportError:
    HAS_IPYTHON = False
    clear_output = None
    display = None

try:
    from tqdm.auto import tqdm
    HAS_TQDM = True
except ImportError:
    HAS_TQDM = False
    tqdm = None

ANSI_RE = re.compile(r"\x1B\[[0-9;?]*[A-Za-z]|\r")
URL_RE = re.compile(r"https://[^\s]+/auth/connect/[^\s]+")
IST = timezone(timedelta(hours=5, minutes=30))

REPO_RAW_BASE = "https://raw.githubusercontent.com/kushalkumarj2006/OpenCode-mobile-web/refs/heads/main"
RULES_URL = f"{REPO_RAW_BASE}/RULES.md"
HANDOFF_TEMPLATE_URL = f"{REPO_RAW_BASE}/HANDOFF_TEMPLATE.md"

PERSIST_CFG = Path("/kaggle/working/.config/opencode")
PERSIST_DATA = Path("/kaggle/working/.local/share/opencode")
PERSIST_STATE = Path("/kaggle/working/.local/state/opencode")
PERSIST_OPENCODE_HOME = Path("/kaggle/working/.opencode")
PERSIST_MCP_AUTH = Path("/kaggle/working/.mcp-auth")
ENV_FILE = Path("/kaggle/working/.opencode-env")
SETUP_SH = Path("/kaggle/working/oc-setup.sh")

SKIP_ENV_FUNCS = {"configure_uv_env", "configure_playwright_env"}
_status_handle = None


def set_status(msg: str) -> None:
    """Update a single live status line in Kaggle/Jupyter (falls back to stdout)."""
    global _status_handle
    ts = datetime.now(IST).strftime("%H:%M:%S")
    line = f"[{ts}] {msg}"
    if HAS_IPYTHON and display is not None:
        if _status_handle is None:
            _status_handle = display(line, display_id=True)
        else:
            _status_handle.update(line)
    else:
        print(f"\r{line:<100}", end="", flush=True)


def run_cmd(cmd, *, check: bool = True, env=None, on_line=None, timeout=None):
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
    for raw_line in proc.stdout:
        lines.append(raw_line)
        clean = ANSI_RE.sub("", raw_line).strip()
        if on_line and clean:
            on_line(clean)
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


def fetch_text(url: str, timeout: float = 30.0) -> str:
    with urllib.request.urlopen(url, timeout=timeout) as resp:
        return resp.read().decode("utf-8")


def load_env_from_oc_setup(setup_sh: Path, env_file: Path) -> list[str]:
    """Source oc-setup.sh, run configure_*_env credential functions, and load exports into os.environ & env_file."""
    if not setup_sh.exists():
        return []

    script = (
        f'source {shlex.quote(str(setup_sh))} >/dev/null 2>&1 || exit 0\n'
        "for fn in $(declare -F | awk '{print $3}' | grep -E '^configure_.*_env$'); do\n"
        '  case "$fn" in\n'
        '    ' + '|'.join(sorted(SKIP_ENV_FUNCS)) + ') continue ;;\n'
        '  esac\n'
        '  "$fn" >/dev/null 2>&1 || true\n'
        'done\n'
        'env -0\n'
    )
    res = subprocess.run(
        ["bash", "-c", script],
        capture_output=True,
        env=os.environ.copy(),
        timeout=15,
    )
    if res.returncode != 0 or not res.stdout:
        return []

    loaded = {}
    for entry in res.stdout.split(b"\0"):
        if b"=" not in entry:
            continue
        k_b, v_b = entry.split(b"=", 1)
        k = k_b.decode("utf-8", errors="ignore")
        v = v_b.decode("utf-8", errors="ignore")
        if k in ("_", "SHLVL", "PWD", "OLDPWD"):
            continue
        if v and os.environ.get(k) != v:
            loaded[k] = v

    if not loaded:
        return []

    os.environ.update(loaded)

    existing = env_file.read_text(encoding="utf-8") if env_file.exists() else ""
    existing_lines = [
        ln for ln in existing.splitlines()
        if not any(ln.startswith(f"export {k}=") for k in loaded)
    ]
    for k, v in loaded.items():
        existing_lines.append(f"export {k}={shlex.quote(v)}")
    env_file.write_text("\n".join(existing_lines) + "\n", encoding="utf-8")
    os.chmod(env_file, 0o600)
    return sorted(loaded.keys())


def newremote(timeout: float = 60.0, *, print_link: bool = True) -> str:
    """Generate and print a single new remote pairing link via OpenCode v2."""
    env = os.environ.copy()
    env.setdefault("XDG_CONFIG_HOME", "/kaggle/working/.config")
    env.setdefault("XDG_DATA_HOME", "/kaggle/working/.local/share")
    env.setdefault("XDG_STATE_HOME", "/kaggle/working/.local/state")
    env.setdefault("OPENCODE_CONFIG_DIR", str(PERSIST_CFG))

    master_fd, slave_fd = pty.openpty()
    proc = subprocess.Popen(
        ["opencode", "pair", "--remote", "--yes"],
        stdin=slave_fd,
        stdout=slave_fd,
        stderr=slave_fd,
        env=env,
        close_fds=True,
    )
    os.close(slave_fd)

    url = ""
    raw_buf = ""
    deadline = time.monotonic() + timeout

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
                        url = m.group(0)
                        break
            if proc.poll() is not None:
                break
    finally:
        if proc.poll() is None:
            end_drain = time.monotonic() + 1.0
            while time.monotonic() < end_drain and proc.poll() is None:
                ready, _, _ = select.select([master_fd], [], [], 0.1)
                if ready:
                    try:
                        os.read(master_fd, 4096)
                    except OSError:
                        break
        try:
            os.close(master_fd)
        except OSError:
            pass

    if print_link:
        if url:
            print(f"Remote link: {url}", flush=True)
        else:
            print("Remote link: FAILED (could not detect pairing URL)", flush=True)
            clean_out = ANSI_RE.sub("", raw_buf).strip()
            if clean_out:
                print(clean_out, flush=True)
    return url


def _sync_configs(workspace_dir: Path, warnings: list[str]) -> None:
    rules_file = PERSIST_CFG / "RULES.md"
    if not rules_file.exists():
        try:
            rules_file.write_text(fetch_text(RULES_URL), encoding="utf-8")
        except Exception as e:
            warnings.append(f"Could not fetch RULES.md: {e}")

    if rules_file.exists():
        ws_rules = workspace_dir / "RULES.md"
        if not ws_rules.exists() and not ws_rules.is_symlink():
            ws_rules.symlink_to(rules_file)

    template_file = PERSIST_CFG / "HANDOFF_TEMPLATE.md"
    try:
        template_file.write_text(fetch_text(HANDOFF_TEMPLATE_URL), encoding="utf-8")
    except Exception as e:
        warnings.append(f"Could not fetch HANDOFF_TEMPLATE.md: {e}")

    cfg_file = PERSIST_CFG / "opencode.json"
    if cfg_file.exists():
        try:
            data = json.loads(cfg_file.read_text(encoding="utf-8"))
        except json.JSONDecodeError:
            shutil.copy2(cfg_file, PERSIST_CFG / "opencode.json.bak")
            data = {}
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
    if str(rules_file) not in items:
        items.append(str(rules_file))
    data["instructions"] = items

    tmp_cfg = PERSIST_CFG / "opencode.json.tmp"
    tmp_cfg.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")
    os.chmod(tmp_cfg, 0o600)
    os.replace(tmp_cfg, cfg_file)


def main() -> None:
    session_folder = datetime.now(IST).strftime("%d%m%y%I%M%p")
    workspace_dir = Path("/kaggle/working/OCMobile") / session_folder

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

    warnings: list[str] = []
    opencode_ver = "unknown"
    remote_url = ""

    global _status_handle
    _status_handle = None
    if HAS_IPYTHON and clear_output is not None:
        clear_output(wait=True)

    bar = tqdm(total=7, desc="OpenCode Setup", unit="step", leave=False) if HAS_TQDM else None

    def step(num: int, label: str) -> None:
        set_status(f"[{num}/7] {label}")
        if bar is not None:
            bar.set_description(f"OpenCode [{num}/7]")

    def done() -> None:
        if bar is not None:
            bar.update(1)

    try:
        # 1. Directories & symlinks
        step(1, "Preparing persistent directories & IST workspace...")
        subprocess.run(["pkill", "-f", "opencode pair --remote"], capture_output=True)
        if shutil.which("opencode"):
            subprocess.run(["opencode", "service", "stop"], capture_output=True)

        for d in (
            PERSIST_CFG,
            PERSIST_DATA,
            PERSIST_STATE,
            PERSIST_OPENCODE_HOME,
            PERSIST_MCP_AUTH,
            workspace_dir,
            Path("/tmp/npm-cache"),
            Path("/tmp/pip-cache"),
        ):
            d.mkdir(parents=True, exist_ok=True)

        ensure_symlink(Path("/root/.config/opencode"), PERSIST_CFG)
        ensure_symlink(Path("/root/.local/share/opencode"), PERSIST_DATA)
        ensure_symlink(Path("/root/.local/state/opencode"), PERSIST_STATE)
        ensure_symlink(Path("/root/.opencode"), PERSIST_OPENCODE_HOME)
        ensure_symlink(Path("/root/.mcp-auth"), PERSIST_MCP_AUTH)
        done()

        # 2. Fresh OpenCode v2 CLI install (resets daily limit; stays ephemeral)
        step(2, "Installing/updating @opencode/cli...")
        run_cmd(
            ["npm", "install", "-g", "--silent", "--no-fund", "--no-audit", "@opencode/cli"],
            on_line=lambda ln: set_status(f"[2/7] {ln[:90]}"),
        )
        _, ver_out = run_cmd(["opencode", "--version"])
        opencode_ver = ver_out.strip()
        done()

        # 3. Sync configs from repo (RULES.md create-if-missing)
        step(3, "Syncing RULES.md, HANDOFF_TEMPLATE.md, and opencode.json...")
        _sync_configs(workspace_dir, warnings)
        done()

        # 4. Write persistent env file & wire into /etc/environment + top of /root/.bashrc
        step(4, "Writing persistent env file & updating shell profiles...")
        env_pairs = [
            ("XDG_CONFIG_HOME", "/kaggle/working/.config"),
            ("XDG_DATA_HOME", "/kaggle/working/.local/share"),
            ("XDG_STATE_HOME", "/kaggle/working/.local/state"),
            ("OPENCODE_CONFIG_DIR", str(PERSIST_CFG)),
            ("NPM_CONFIG_CACHE", "/tmp/npm-cache"),
            ("PIP_CACHE_DIR", "/tmp/pip-cache"),
            ("BASH_ENV", str(ENV_FILE)),
        ]
        ENV_FILE.write_text(
            "\n".join(f"export {k}={shlex.quote(v)}" for k, v in env_pairs) + "\n",
            encoding="utf-8",
        )
        os.chmod(ENV_FILE, 0o600)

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
        source_line = f'if [ -f "{ENV_FILE}" ]; then source "{ENV_FILE}"; fi'
        if source_line not in existing_lines:
            existing_lines.insert(0, source_line)
        bashrc.write_text("\n".join(existing_lines) + "\n", encoding="utf-8")
        done()

        # 5. Replay /kaggle/working/oc-setup.sh
        step(5, "Running /kaggle/working/oc-setup.sh...")
        if not SETUP_SH.exists():
            SETUP_SH.write_text(
                "#!/usr/bin/env bash\n"
                "# Persistent environment & OpenCode global setup commands.\n"
                "# Append verified commands below — never overwrite existing content.\n\n",
                encoding="utf-8",
            )
        os.chmod(SETUP_SH, 0o755)
        rc_setup, _ = run_cmd(
            ["bash", str(SETUP_SH)],
            check=False,
            on_line=lambda ln: set_status(f"[5/7] oc-setup.sh: {ln[:90]}"),
        )
        if rc_setup != 0:
            warnings.append(f"oc-setup.sh exited with code {rc_setup}")
        loaded_vars = load_env_from_oc_setup(SETUP_SH, ENV_FILE)
        if loaded_vars:
            set_status(f"[5/7] Exported env vars: {', '.join(loaded_vars)}")
        done()

        # 6. Restart OpenCode background service inside IST workspace
        step(6, "Starting OpenCode background service...")
        os.chdir(workspace_dir)
        if subprocess.run(["pgrep", "-f", "opencode.*serve"], capture_output=True).returncode != 0:
            (PERSIST_STATE / "service.json").unlink(missing_ok=True)
            (PERSIST_DATA / "service.json").unlink(missing_ok=True)
        run_cmd(["opencode", "service", "restart"], env=os.environ.copy())
        done()

        # 7. Generate a single remote pairing link
        step(7, "Generating remote pairing link...")
        remote_url = newremote(timeout=60.0, print_link=False)
        done()
    finally:
        if bar is not None:
            bar.close()

    if HAS_IPYTHON and clear_output is not None:
        clear_output(wait=True)
    else:
        print("", flush=True)

    print("----------------------------------------", flush=True)
    print(f"OpenCode:    {opencode_ver}", flush=True)
    print(f"Workspace:   {workspace_dir}", flush=True)
    print(f"Remote link: {remote_url or 'FAILED'}", flush=True)
    print("----------------------------------------", flush=True)
    for w in warnings:
        print(f"WARNING: {w}", flush=True)
    print("Tip: Call newremote() in any cell to generate a fresh link.", flush=True)
    print("Note (v2.6+): Cookie-free pairing is active — re-pair if upgrading from v2.5.1.", flush=True)


if __name__ == "__main__":
    main()
