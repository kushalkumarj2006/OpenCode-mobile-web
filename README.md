<div align="center">

# 📱 OpenCode Mobile Web

**Self-hosted [OpenCode](https://opencode.ai) AI coding agent on free notebook compute — paired to your phone in one link.**

*Run a full OpenCode server on Kaggle. Connect from any phone browser. No app install, no paid servers, no third-party rendering.*

[🚀 Quick Start](#-quick-start) · [🧠 How It Works](#-how-it-works) · [📚 Technical Deep-Dive](TECHNICAL.md) · [❓ FAQ](#-faq)

</div>

---

## 🎯 Overview

| Property | Value |
|----------|-------|
| **What it is** | A single-file Python bootstrap (`main.py`) that turns a Kaggle notebook into a persistent OpenCode server |
| **Runtime** | Kaggle notebook (Python 3.10+, Kaggle Paths enabled) |
| **Dependencies** | Python standard library only — `IPython` and `tqdm` are optional cosmetics |
| **Output** | A one-tap **remote pairing link** (`…/auth/connect/…`) you open on your phone |
| **Client** | Any mobile or desktop browser — nothing to install |
| **Persistence** | Config, sessions, and credentials survive across notebook runs via `/kaggle/working` |
| **Cost** | Free — runs on Kaggle's free-tier VMs |

> **Why this exists:** OpenCode is a powerful terminal AI coding agent, but it normally lives on your laptop. This project lifts it onto free cloud compute, keeps its state persistent, and hands you a secure pairing URL so you can drive it from your pocket.

---

## ✨ Features

- **🔗 One-link pairing** — a PTY-scraped `opencode pair --remote` URL, printed the moment the server is up. Cookie-free pairing on OpenCode v2.6+.
- **💾 Persistence that survives reboots** — XDG directories are symlinked into `/kaggle/working`, so config, auth, and MCP state outlive the ephemeral VM.
- **🧭 IST-stamped workspaces** — every run gets a fresh, timestamped workspace (`OCMobile/<DDMMYYhhmmAP>`), so sessions never collide.
- **🔄 Self-updating configs** — `RULES.md` and `HANDOFF_TEMPLATE.md` are pulled from this repo on every run; `opencode.json` is merged atomically with a `.bak` safety copy.
- **🔐 Credential hygiene** — env files written `0600`, secrets never echoed to output, global setup delegated to `oc-setup.sh` with an append-only contract.
- **📊 Clean output** — live status line in Kaggle/Jupyter (via `IPython.display`), progress bar when `tqdm` is present, plain stdout otherwise.
- **🚫 Zero third-party assets** — this README uses only native Markdown, emoji, and Mermaid diagrams. No badge services, no icon CDNs, nothing that can 404 or get rate-limited.

---

## 🚀 Quick Start

### 1. Open a Kaggle notebook

Enable **Internet** and **Persist variables / Kaggle Paths** (writes go to `/kaggle/working`).

### 2. Run the bootstrap

In a cell:

```python
%load https://raw.githubusercontent.com/kushalkumarj2006/OpenCode-mobile-web/refs/heads/main/main.py
```

then run the cell (or paste `main.py` into a cell and execute). Everything happens automatically.

### 3. Grab your link

The cell finishes with:

```text
----------------------------------------
OpenCode:    <version>
Workspace:   /kaggle/working/OCMobile/<IST-timestamp>
Remote link: https://<host>/auth/connect/<token>
----------------------------------------
```

### 4. Open the link on your phone

That's it — your phone's browser becomes the OpenCode client, talking to the server running on the notebook VM.

> 💡 **Need a fresh link later?** Call `newremote()` in any cell.
> ⚠️ **Upgrading from OpenCode v2.5.1?** Pairing is cookie-free on v2.6+ — re-pair once after upgrading.

---

## 🧠 How It Works

The bootstrap runs seven deterministic steps, then leaves a running service and a URL:

```mermaid
flowchart TB
    subgraph VM["☁️ Kaggle Notebook VM (ephemeral)"]
        S1["1 · Directories & symlinks<br/>XDG dirs → /kaggle/working"]
        S2["2 · Install @opencode/cli<br/>npm global, fresh each run"]
        S3["3 · Sync configs<br/>RULES.md · HANDOFF_TEMPLATE.md · opencode.json"]
        S4["4 · Env wiring<br/>.opencode-env · /etc/environment · .bashrc"]
        S5["5 · Run oc-setup.sh<br/>replay global setup, load credentials"]
        S6["6 · Start OpenCode service<br/>inside IST-stamped workspace"]
        S7["7 · Pairing link<br/>opencode pair --remote via PTY"]
        S1 --> S2 --> S3 --> S4 --> S5 --> S6 --> S7
    end

    subgraph PERSIST["💾 Persistent Storage (/kaggle/working)"]
        CFG[".config/opencode<br/>RULES.md · opencode.json"]
        DATA[".local/share/opencode<br/>sessions · auth"]
        STATE[".local/state/opencode<br/>service state"]
        SECRETS[".opencode<br/>credentials (0600)"]
    end

    subgraph PHONE["📱 Your Devices"]
        BROWSER["Mobile / Desktop Browser<br/>OpenCode Web Client"]
    end

    S3 -. "fetch from GitHub raw" .-> CFG
    S6 -. "reads / writes" .-> DATA
    S6 -. "service.json" .-> STATE
    S5 -. "configure_*_env" .-> SECRETS
    S7 -->|"pairing URL"| BROWSER
    BROWSER <-->|"HTTPS · WebSocket"| S6

    style VM fill:#1e3a5f,stroke:#00bcd4,color:#fff
    style PERSIST fill:#1b4332,stroke:#40916c,color:#fff
    style PHONE fill:#4a1942,stroke:#c2185b,color:#fff
    style S7 fill:#ff6f00,stroke:#e65100,color:#fff
```

### The pairing handshake

```mermaid
sequenceDiagram
    participant NB as 📓 Notebook (main.py)
    participant SVC as ⚙️ OpenCode Service
    participant CLI as 🔗 opencode pair --remote
    participant PH as 📱 Phone Browser

    NB->>SVC: opencode service restart (workspace cwd)
    SVC-->>NB: service.json written, server listening
    NB->>CLI: spawn in PTY, --yes
    loop up to 60s
        CLI-->>NB: PTY output (ANSI-stripped)
        NB->>NB: regex scan for /auth/connect/ URL
    end
    NB-->>PH: prints Remote link (one-time use)
    PH->>SVC: opens link, authenticates session
    SVC-->>PH: OpenCode web client ready
```

---

## 📂 What Lives Where

| Path | Purpose | Survives reboots? |
|------|---------|:-----------------:|
| `/kaggle/working/.config/opencode` | OpenCode config, `RULES.md`, `opencode.json` | ✅ |
| `/kaggle/working/.local/share/opencode` | Sessions, auth state | ✅ |
| `/kaggle/working/.local/state/opencode` | Service state (`service.json`) | ✅ |
| `/kaggle/working/.opencode` | Credentials & MCP auth (mode `0600`) | ✅ |
| `/kaggle/working/OCMobile/<timestamp>` | Per-session IST workspace | ✅ |
| `/kaggle/working/oc-setup.sh` | Append-only global setup script | ✅ |
| `/kaggle/working/.opencode-env` | Exported env vars (mode `0600`, via `BASH_ENV`) | ✅ |
| `/root/.config`, `/root/.local`, … | Symlinks into the paths above | n/a (recreated) |
| `/tmp/npm-cache`, `/tmp/pip-cache` | Package caches | ❌ (ephemeral) |

---

## 🛡️ Security Posture

- **Secrets never touch stdout.** Credentials live under `/kaggle/working/.opencode` with `0600` permissions; the script only exports variable *names*, never values, into logs.
- **Atomic config writes.** `opencode.json` is written to a temp file and `os.replace`d — a crash mid-write can't corrupt it, and a malformed existing file is backed up to `.bak` first.
- **`oc-setup.sh` is append-only.** Global setup functions are added, never overwritten, so your environment can't be silently reset.
- **Single-use pairing URL.** The `/auth/connect/` link is generated per request via `newremote()`; old pairings die with the service.

---

## ❓ FAQ

<details>
<summary><b>Does this work on Google Colab?</b></summary>

The script hard-codes Kaggle Paths (`/kaggle/working`) and Kaggle-specific env (`BASH_ENV` wiring). It runs on Colab only if you recreate those directory layouts — designed for Kaggle first.
</details>

<details>
<summary><b>Why reinstall <code>@opencode/cli</code> every run?</b></summary>

The VM is ephemeral; a fresh global install guarantees a clean, known-good CLI version and resets any daily quota state. Config and auth live in persistent dirs, so nothing is lost.
</details>

<details>
<summary><b>What is the <code>OCMobile/&lt;timestamp&gt;</code> folder?</b></summary>

The workspace for this session, named by IST time of creation (e.g. `1712260443PM` → 17 Dec 2026, 04:43 PM). Each bootstrap run creates a new one, so parallel or repeated sessions never overwrite each other.
</details>

<details>
<summary><b>Are there any images or external services in the docs?</b></summary>

No. Every diagram is Mermaid (rendered natively by GitHub), and all styling is emoji + tables. If a CDN ever dies, this README still renders perfectly.
</details>

<details>
<summary><b>How do I get a new pairing link?</b></summary>

Call `newremote()` in any notebook cell — it spawns a fresh `opencode pair --remote` and prints the URL.
</details>

---

## 📚 Documentation

| Document | Audience | Contents |
|----------|----------|----------|
| **README.md** (this file) | Everyone | Overview, quick start, features, FAQ |
| **[TECHNICAL.md](TECHNICAL.md)** | Developers & operators | Architecture internals, env wiring, function reference, security model, troubleshooting |

---

<div align="center">

**Part of the [kushalkumarj2006](https://github.com/kushalkumarj2006) AI-tooling collection** — free-tier compute, self-hosted agents, zero paid dependencies.

</div>