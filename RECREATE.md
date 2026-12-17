# Recreate — OpenCode Mobile Web E2E on Kaggle (exact steps, code, coordinates, URLs)

Last updated: 2026-12-17 (UTC). Session folder: `/kaggle/working/OCMobile/1712260443PM`.
This document reconstructs everything performed in this session: Kaggle notebook bootstrap → fresh pairing URL → persistent mobile Chromium (CDP) → DeepSeek Free model selection → project creation → prompt send → build of a Pomodoro timer → page-by-page UI tour with screenshots → URL-history logging → local timer test → hosting attempt.

> Note on state at time of writing: files under `/tmp` (`/tmp/pwtest`, `/tmp/pw-browsers`, `/tmp/pw-profile2`, `/tmp/cloudflared`) were later cleared by the environment. All project artifacts under `/kaggle/working/OCMobile/1712260443PM/` survived. Re-run the install section to recreate the browser tooling.

---

## 0. What was produced

| Artifact | Path |
|---|---|
| Project built by model | `/kaggle/working/OCMobile/1712260443PM/pomodoro-app/index.html` (7,978 B), `HANDOFF.md` (6,316 B), `.ockeep` |
| Screenshots | 77 PNGs in `/kaggle/working/OCMobile/1712260443PM/` (all md5-unique after dedup) |
| URL log | `/kaggle/working/OCMobile/1712260443PM/visited-links.txt` |
| Handoff | `/kaggle/working/OCMobile/1712260443PM/HANDOFF.md` |
| Helper scripts (were in `/tmp/pwtest`, wiped later) | `oc_browser.js`, `oc_appclick.js`, `oc_step2.js`, `oc_keys.js`, `oc_send.js`, `oc_zoom.js`, `oc_compose.js`, `oc_fix.js`, `oc_project.js`, `oc_scroll.js`, `newremote.py`, `url_logger.js` |

Key values from the run:

- OpenCode version: **2.6.1**
- Bootstrap workspace created by `main.py`: `/kaggle/working/OCMobile/1712260938PM` (IST folder name)
- This session folder: `/kaggle/working/OCMobile/1712260443PM`
- Model selected: **DeepSeek V4.1 Flash 1214 Free** (OpenCode Free section)
- OpenCode session id: `ses_d7b31603affdMfmtt63Qk0MkN7` (auto-title later: “Circular pomodoro timer”)
- Project selected in UI: `pomodoro-app`
- Browser: Chromium 160 (`channel: 'chromium'` from Playwright), persistent profile `/tmp/pw-profile2`, CDP on `127.0.0.1:9222`, native mobile viewport **390×664 dpr 1**
- Chat build time: 54 s / 240.9 tok/s

---

## 1. Remote Kaggle notebook: create, configure, run cells, get logs

### 1.1 Create the notebook (UI)

1. Go to Kaggle → **Create → New Notebook** (Python + Notebook).
2. Right sidebar → **Settings**:
   - **Internet**: ON (needed for npm / raw.githubusercontent).
   - **Persistence → Files**: ON (persists `/kaggle/working` and symlinked XDG state).
   - Accelerator: None (CPU is enough).
3. Rename notebook if desired; first cell is the bootstrap cell.

### 1.2 Create/run from Kaggle CLI (verified pattern from earlier work)

```bash
# one-time setup on a machine with uv
source /kaggle/working/oc-setup.sh
install_kaggle_cli                      # installs kaggle 2.2.5 into /tmp/kaggle-cli-venv
export KAGGLE_CONFIG_DIR=/tmp/kaggle-config
source /kaggle/working/oc-setup.sh
configure_kaggle_env                    # exports KAGGLE_API_TOKEN
```

Kernel folder layout `/tmp/oc-kernel/`:

`kernel-metadata.json` (standard script-kernel schema):

```json
{
  "id": "thereaper347/oc-e2e-bootstrap",
  "title": "oc-e2e-bootstrap",
  "code_file": "oc_e2e.py",
  "language": "python",
  "kernel_type": "script",
  "is_private": true,
  "enable_gpu": false,
  "enable_tpu": false,
  "enable_internet": true,
  "dataset_sources": [],
  "competition_sources": [],
  "kernel_sources": [],
  "model_sources": []
}
```

`oc_e2e.py` = the same two cells as code (see 1.4).

```bash
/tmp/kaggle-cli-venv/bin/kaggle kernels push -p /tmp/oc-kernel   # creates AND runs the kernel
/tmp/kaggle-cli-venv/bin/kaggle kernels status thereaper347/oc-e2e-bootstrap
/tmp/kaggle-cli-venv/bin/kaggle kernels output thereaper347/oc-e2e-bootstrap -p /tmp/kout
```

Statuses: `kaggle kernels status` and `kaggle kernels output` are the standard CLI log/output access; in earlier testing the test kernel was deleted while queued so output download was not observed end-to-end (UNVERIFIED). The UI notebook output stream is the primary log.

### 1.3 Notebook cells (the official two-cell flow)

Cell 1 — bootstrap (print stream shows steps 1–7):

```python
import urllib.request, time
exec(urllib.request.urlopen("https://raw.githubusercontent.com/kushalkumarj2006/OpenCode-mobile-web/main/main.py", timeout=30).read())
for _ in range(12*3600): time.sleep(1)
```

Cell 2 — keep-alive (optional if cell 1 is still sleeping; `main.py` leaves the service running after returning):

```python
import time
for _ in range(12*3600): time.sleep(1)
```

Expected summary block after step 7:

```text
----------------------------------------
OpenCode:    <version>            # here 2.6.1
Workspace:   /kaggle/working/OCMobile/<DDMMYYhhmmAM/PM>
Remote link: https://<host>/auth/connect/<token>
----------------------------------------
```

**Fresh link later:** call `newremote()` in any cell (the function is defined by the `exec` above in that notebook namespace).

### 1.4 Detached run actually used in this environment (to avoid the agent self-kill)

`main.py` step 1 stops the OpenCode service (`opencode service stop`); when the agent itself is running under that service, running bootstrap in the agent process tree killed the agent shell. Therefore bootstrap was launched detached:

```bash
cat > /tmp/bootstrap_cell.py <<'PY'
import urllib.request
exec(urllib.request.urlopen(
    "https://raw.githubusercontent.com/kushalkumarj2006/OpenCode-mobile-web/main/main.py",
    timeout=30).read())
PY

setsid nohup python3 /tmp/bootstrap_cell.py > /tmp/bootstrap_run.log 2>&1 < /dev/null &
```

Watch logs:

```bash
tail -f /tmp/bootstrap_run.log
```

Keep-alive equivalent (cell-2 equivalent used here):

```bash
setsid nohup sleep 43200 > /dev/null 2>&1 < /dev/null &
```

### 1.5 Getting logs / health checks

```bash
tail -n 60 /tmp/bootstrap_run.log          # 7-step bootstrap log
opencode --version                          # 2.6.1
ps -eo pid,args | grep -E 'opencode|serve' | grep -v grep
ss -ltnp | awk '{print $4}'                 # see listening ports
```

### 1.6 Fresh pairing URL (newremote)

The first generated URL (`…/auth/connect/CA1RJy-uq1E_U0hvsfQgt…`, partial) was consumed by crashed page loads. A new link was generated by running the same logic as `main.py:newremote()` — spawn `opencode pair --remote --yes` on a **PTY** (ASCII CLI requires TTY), scrape with regex.

Save as `/tmp/pwtest/newremote.py`:

```python
#!/usr/bin/env python3
import os, pty, re, select, subprocess, time

ANSI_RE = re.compile(r"\x1B\[[0-9;?]*[A-Za-z]|\r")
URL_RE = re.compile(r"https://[^\s]+/auth/connect/[^\s]+")

def newremote(timeout: float = 60.0) -> str:
    env = os.environ.copy()
    env.setdefault("XDG_CONFIG_HOME", "/kaggle/working/.config")
    env.setdefault("XDG_DATA_HOME", "/kaggle/working/.local/share")
    env.setdefault("XDG_STATE_HOME", "/kaggle/working/.local/state")
    env.setdefault("OPENCODE_CONFIG_DIR", "/kaggle/working/.config/opencode")

    master_fd, slave_fd = pty.openpty()
    proc = subprocess.Popen(
        ["opencode", "pair", "--remote", "--yes"],
        stdin=slave_fd, stdout=slave_fd, stderr=slave_fd,
        env=env, close_fds=True,
    )
    os.close(slave_fd)

    url, raw_buf = "", ""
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
                    m = URL_RE.search(ANSI_RE.sub("", raw_buf))
                    if m:
                        url = m.group(0)
                        break
            if proc.poll() is not None:
                break
    finally:
        try:
            os.close(master_fd)
        except OSError:
            pass
    print(f"Remote link: {url}" if url else "Remote link: FAILED")
    return url

if __name__ == "__main__":
    newremote()
```

Run: `python3 /tmp/pwtest/newremote.py`

Fresh URL obtained (used in this session):

```
https://9c2aea03f1898a14.2fu2xse45dg6.opentunnel.xyz/auth/connect/KpmNNdQvZVlkpO0K28Nsdw
```

Token rules observed: old tokens fail once loaded/consumed; do not repeatedly navigate to the same token URL after a crash — generate a new one with `newremote()`.

---

## 2. Playwright + persistent mobile Chromium (CDP 9222)

### 2.1 Install (all artifacts in `/tmp`)

```bash
source /kaggle/working/oc-setup.sh
configure_playwright_env      # exports PLAYWRIGHT_BROWSERS_PATH=/tmp/pw-browsers, NPM_CONFIG_CACHE=/tmp/npm-cache
install_playwright            # mkdir /tmp/pwtest, npm init -y, npm install playwright, npx playwright install chromium
install_playwright_deps       # apt deps for chromium headless shell
```

Relevant `oc-setup.sh` definitions (already present, do not edit):

```bash
configure_playwright_env() {
  export PLAYWRIGHT_BROWSERS_PATH=/tmp/pw-browsers
  export NPM_CONFIG_CACHE=/tmp/npm-cache
}
install_playwright() {
  mkdir -p /tmp/pwtest || return 1
  ( cd /tmp/pwtest || exit 1
    if [ ! -f package.json ]; then npm init -y || exit 1; fi
    npm install playwright || exit 1
    npx playwright install chromium || exit 1 )
}
install_playwright_deps() {
  DEBIAN_FRONTEND=noninteractive PLAYWRIGHT_BROWSERS_PATH=/tmp/pw-browsers \
    npx --prefix /tmp/pwtest playwright install-deps chromium
}
```

### 2.2 Persistent browser holder `oc_browser.js`

Saves to `/tmp/pwtest/oc_browser.js`. Reconstructed to match the verified launch parameters (`channel:'chromium'`, persistent profile `/tmp/pw-profile2`, CDP 9222, mobile device emulation):

```javascript
const { chromium, devices } = require('playwright');

(async () => {
  const ctx = await chromium.launchPersistentContext('/tmp/pw-profile2', {
    headless: true,
    channel: 'chromium',
    ...devices['iPhone 13'],
    viewport: { width: 390, height: 664 },     // actual inner viewport observed: 390x664, dpr 1
    args: [
      '--no-sandbox',
      '--disable-dev-shm-usage',
      '--disable-gpu',
      '--remote-debugging-port=9222',
    ],
  });
  const page = ctx.pages()[0] || await ctx.newPage();
  if (process.env.OC_URL) {
    await page.goto(process.env.OC_URL, { waitUntil: 'domcontentloaded' })
      .catch((e) => console.error('GOTO', e.message));
    await page.waitForTimeout(3000);
  }
  console.log('BROWSER_UP', page.url(), 'VP', JSON.stringify(await page.evaluate(() => [innerWidth, innerHeight])));
  await new Promise(() => {});   // stay alive forever
})().catch((e) => { console.error('ERR', e.message); process.exit(1); });
```

Start it detached (smoke test on `https://example.com/` first was how the first History entry appeared; then navigate to pairing URL):

```bash
cd /tmp/pwtest
export PLAYWRIGHT_BROWSERS_PATH=/tmp/pw-browsers
setsid nohup node oc_browser.js > /tmp/oc_browser.log 2>&1 < /dev/null &
sleep 5
cat /tmp/oc_browser.log
curl -s http://127.0.0.1:9222/json/version | head -5
```

To open the pairing URL in the persistent browser:

```javascript
// /tmp/pwtest/open_pairing.js
const { chromium } = require('playwright');
const FRESH_URL = 'https://9c2aea03f1898a14.2fu2xse45dg6.opentunnel.xyz/auth/connect/KpmNNdQvZVlkpO0K28Nsdw';
const DIR = '/kaggle/working/OCMobile/1712260443PM';
(async () => {
  const browser = await chromium.connectOverCDP('http://127.0.0.1:9222');
  const ctx = browser.contexts()[0];
  const page = ctx.pages()[0];
  await page.goto(FRESH_URL, { waitUntil: 'domcontentloaded' });
  await page.waitForTimeout(5000);
  console.log('URL', page.url(), 'TITLE', await page.title());
  await page.screenshot({ path: DIR + '/oc-01-landing.png' });
  process.exit(0);                    // NEVER browser.close() — keeps Chrome alive
})().catch((e) => { console.error('ERR', e.message); process.exit(1); });
```

After pairing, URL becomes:

```
https://9c2aea03f1898a14.2fu2xse45dg6.opentunnel.xyz/?session=ses_d7b31603affdMfmtt63Qk0MkN7
```

### 2.3 Critical rules for this UI

- The OpenCode web UI is **canvas-rendered (Rune engine)** — `canvas[data-rune-canvas]` intercepts pointer events; Playwright locators fail. Interact with `page.mouse` coordinates + `page.keyboard`.
- Do **not** call `browser.close()` / `ctx.close()`. Every helper ends with `process.exit(0)`; holder stays alive.
- External links open in **new browser tabs**; select the app tab by URL for every script:

```javascript
const page = ctx.pages().find((p) => p.url().includes('opentunnel.xyz'));
await page.bringToFront();
```

- `page.setViewportSize()` override is **per CDP session**: it reverts when the script exits. Set the desired viewport at the top of every one-shot script. Coordinates below are valid only for the viewport noted (native 390×664 or zoomed 488×830).
- Click pattern that worked on canvas:

```javascript
await page.mouse.move(X - 12, Y - 3);
await page.waitForTimeout(110);
await page.mouse.move(X, Y, { steps: 5 });
await page.waitForTimeout(180);
await page.mouse.down();
await page.waitForTimeout(70);
await page.mouse.up();
await page.waitForTimeout(900);
```

---

## 3. Reusable helper scripts (exact code)

### 3.1 `oc_appclick.js` — click at coordinates on app tab + screenshot

```javascript
const { chromium } = require('playwright');

const DIR = '/kaggle/working/OCMobile/1712260443PM';
const [x, y, name] = process.argv.slice(2);

(async () => {
  const browser = await chromium.connectOverCDP('http://127.0.0.1:9222');
  const ctx = browser.contexts()[0];
  const page = ctx.pages().find((p) => p.url().includes('opentunnel.xyz'));
  await page.bringToFront();
  await page.waitForTimeout(300);

  const X = Number(x);
  const Y = Number(y);
  await page.mouse.move(X - 12, Y - 3);
  await page.waitForTimeout(110);
  await page.mouse.move(X, Y, { steps: 5 });
  await page.waitForTimeout(180);
  await page.mouse.down();
  await page.waitForTimeout(70);
  await page.mouse.up();
  await page.waitForTimeout(1000);
  await page.screenshot({ path: `${DIR}/${name}.png` });
  console.log('CLICKED', X, Y, 'SHOT', name);
  process.exit(0);
})().catch((e) => { console.error('ERR', e.message); process.exit(1); });
```

Usage: `node oc_appclick.js 330 72 oc-65-dropdown-open`

### 3.2 `oc_shoot.js` — screenshot only

```javascript
const { chromium } = require('playwright');
const DIR = '/kaggle/working/OCMobile/1712260443PM';
const [name, vw, vh] = process.argv.slice(2);
(async () => {
  const browser = await chromium.connectOverCDP('http://127.0.0.1:9222');
  const ctx = browser.contexts()[0];
  const page = ctx.pages().find((p) => p.url().includes('opentunnel.xyz'));
  await page.bringToFront();
  if (vw && vh) await page.setViewportSize({ width: Number(vw), height: Number(vh) });
  await page.waitForTimeout(700);
  await page.screenshot({ path: `${DIR}/${name}.png` });
  console.log('SHOT', name);
  process.exit(0);
})().catch((e) => { console.error('ERR', e.message); process.exit(1); });
```

### 3.3 `oc_zoom.js` — change viewport and screenshot

```javascript
const { chromium } = require('playwright');
const DIR = '/kaggle/working/OCMobile/1712260443PM';
const [w, h, name] = process.argv.slice(2);
(async () => {
  const browser = await chromium.connectOverCDP('http://127.0.0.1:9222');
  const ctx = browser.contexts()[0];
  const page = ctx.pages().find((p) => p.url().includes('opentunnel.xyz'));
  await page.bringToFront();
  await page.setViewportSize({ width: Number(w), height: Number(h) });
  await page.waitForTimeout(1200);
  console.log('VIEWPORT', (await page.evaluate(() => [innerWidth, innerHeight])).join('x'));
  await page.screenshot({ path: `${DIR}/${name}.png` });
  process.exit(0);
})().catch((e) => { console.error('ERR', e.message); process.exit(1); });
```

Usage: `node oc_zoom.js 488 830 oc-16-zoomed`

### 3.4 `oc_send.js` — click Send at zoomed viewport 488×830

```javascript
const { chromium } = require('playwright');
const DIR = '/kaggle/working/OCMobile/1712260443PM';
const [x, y, name] = process.argv.slice(2);
(async () => {
  const browser = await chromium.connectOverCDP('http://127.0.0.1:9222');
  const ctx = browser.contexts()[0];
  const page = ctx.pages().find((p) => p.url().includes('opentunnel.xyz'));
  await page.bringToFront();
  await page.setViewportSize({ width: 488, height: 830 });   // MUST set in same session
  await page.waitForTimeout(500);
  const X = Number(x), Y = Number(y);
  await page.mouse.move(X - 25, Y - 4);
  await page.waitForTimeout(150);
  await page.mouse.move(X, Y, { steps: 6 });
  await page.waitForTimeout(200);
  await page.mouse.down();
  await page.waitForTimeout(60);
  await page.mouse.up();
  await page.waitForTimeout(3000);
  await page.screenshot({ path: `${DIR}/${name}.png` });
  console.log('SENT', name);
  process.exit(0);
})().catch((e) => { console.error('ERR', e.message); process.exit(1); });
```

Usage: `node oc_send.js 430 797 oc-28-sent`

### 3.5 Typing helper pattern

```javascript
// type text into whatever is focused (canvas input / search)
await page.keyboard.type(text, { delay: 25 });
// special keys
await page.keyboard.press('End');        // move caret to end
await page.keyboard.press('Backspace');  // canvas has no Ctrl+A selection; press N times
await page.keyboard.press('Enter');      // submit
await page.keyboard.press('Escape');     // close sheet/menu
```

### 3.6 Wheel scroll

Works on regular Settings page; does NOT scroll the canvas model list / file pane / bottom-sheet lists.

```javascript
await page.mouse.move(195, 400);
await page.mouse.wheel(0, 600);   // dy; used 450, 500, 600, 700 in settings
await page.waitForTimeout(900);
```

---

## 4. Step-by-step UI flow, exact coordinates

Two viewports were used:

- **Native N = 390×664** (default when no override) — most reliable for clicks.
- **Zoomed Z = 488×830** — chosen by user to fit more content; used for project creation/chat because the toolbar appeared there.

### 4.1 Landing → model selection (native 390×664)

| Step | Action | Coordinate (N) | Evidence |
|---|---|---|---|
| 1 | Fresh pairing URL loaded | — | `oc-01-landing.png` |
| 2 | Open model picker (click model label “Cloudflare / GPT-6…” on selector row) | `(180, 340)` | `oc-02-model-picker.png`, `oc-05-picker-open.png` |
| 3 | Search input is auto-focused in bottom sheet; type `deepseek` | `keyboard.type('deepseek')` | `oc-03-deepseek-search.png` |
| 4 | Click **DeepSeek V4.1 Flash 1214 Free** (visible under “OpenCode Free” at bottom) | `(140, 576)` | `oc-04-model-selected.png` |
| 5 | Close sheet via backdrop | `(195, 100)` | `oc-12-sheet-closed.png` |

Scroll attempts on the picker failed (wheel `dy=500`, CDP `Input.dispatchTouchEvent` drag 195,560→195,280, mouse drag 600→320): none moved the canvas list; **search is the way** (user confirmed `DeepSeek V4.1 Flash 1214 Free` is the intended model).

References for selector row layout at 390×664: composer card y≈283–370; selector row y≈340 (`Build` left, model label center, `Default` right); project row y≈385–392; bottom toolbar (when composer focused) + / attach / ! / Send ↑ at y≈615–655; Send button center ≈ `(335, 636)` native.

### 4.2 Create a project folder on disk first

```bash
mkdir -p /kaggle/working/OCMobile/1712260443PM/pomodoro-app
touch /kaggle/working/OCMobile/1712260443PM/.ockeep
```

### 4.3 Switch project from `root` → `pomodoro-app` (zoomed 488×830)

| Step | Action | Coordinate (Z) | Evidence |
|---|---|---|---|
| 1 | Zoom viewport | `node oc_zoom.js 488 830 oc-16-zoomed` | 488×830 |
| 2 | (Accidental) clicking Build opened Build/Plan sheet | `(63, 476)` | `oc-19-project-picker.png` |
| 3 | Close sheet by clicking backdrop | `(240, 150)` | — |
| 4 | Click project row `R root ⌄` (row y≈534) | `(76, 534)` | `oc-20-project-picker.png` |
| 5 | Click **Add project** in sheet | `(75, 223)` | `oc-21-add-project.png` |
| 6 | Open project dialog: click path input, `Ctrl+A` works in this real input, type path | click `(150, 213)`, type `/kaggle/working/OCMobile/1712260443PM/pomodoro-app` | `oc-22-path-typed.png` |
| 7 | Bug: typing left a stray trailing `-` → “Unable to read this folder”. Fix: click input `(240, 213)`, `End`, `Backspace`, `Enter` | | `oc-23-path-entered.png` → `oc-24-path-fixed.png` → `oc-25-path-loaded.png` |
| 8 | Click **Select folder** (enabled, dark button) | `(407, 627)` | `oc-26-project-selected.png` (project row now `P pomodoro-app ⌄` at y≈534) |

User rule observed: project must be inside `/kaggle/working/OCMobile` — anything else is forbidden to write anyway (RULES.md §14).

### 4.4 Compose prompt, append note, send (mix native + zoomed)

Prompt sent (exact text; line-wrapped in UI):

```
Build a small pomodoro timer app in a new folder called pomodoro: one self-contained index.html with inline CSS and JS, dark theme, 25/5 minute work-break cycles, start/pause/reset buttons, and a circular progress ring. Keep it simple and make sure it works. Put index.html at the root of this project folder.
```

| Step | Action | Coordinate | Evidence |
|---|---|---|---|
| 1 | (Earlier diagnostics left “hello” in composer) clear it: canvas input does NOT honor Ctrl+A; click input, `End`, `Backspace` ×5 | click `(195, 300)` native | `oc-13-prompt-typed.png` → `oc-14-prompt-fixed.png` |
| 2 | Type first part of prompt | `keyboard.type(prompt, {delay: 25})` | — |
| 3 | Zoom to 488×830 | `setViewportSize(488, 830)` | `oc-16-zoomed.png` |
| 4 | Focus composer end, `End`, type appended sentence ` Put index.html at the root of this project folder.` | click `(420, 450)` | `oc-27-prompt-final.png` |
| 5 | Click **Send ↑** | `(430, 797)` | `oc-28-sent.png` |
| 6 | Wait; model replies. Streaming states polled with screenshots | sleep 25 s twice | `oc-29-progress.png`, `oc-30-progress.png` |
| 7 | Final: “Edited index.html, HANDOFF.md · Ran 2 commands · Read 1 file”, summary text, 54 s / 240.9 tok/s | — | `oc-30-progress.png` |
| 8 | Session auto-titled “Circular pomodoro timer” in header | — | native screenshots |

Result files: `/kaggle/working/OCMobile/1712260443PM/pomodoro-app/index.html` and `HANDOFF.md`.

### 4.5 Bottom toolbar coordinates (native 390×664, composer focused)

`+` ≈ (25, 631), `/` ≈ (67, 631), attach ≈ (103, 631), `!` ≈ (142, 631), Send ↑ button spans ≈ x 296–372, y 617–654 (center ≈ 335, 636). Screenshot `oc-14-prompt-fixed.png`.

### 4.6 Page tour — all pages visited, exact click map

#### A. Header tabs + Changes (at zoomed 488×830; centered positions scale with width)

| Page / Action | Click (Z=488×830) | Screenshot |
|---|---|---|
| Changes tab | `(236, 67)` | `oc-31-changes.png` |
| Git changes dropdown | `(72, 113)` | `oc-32-git-dropdown.png` |
| Last turn changes option | `(77, 204)` | `oc-33-last-turn-changes.png` |
| More… tab (to open bottom sheet) | `(401, 67)` | `oc-34-more.png` |
| Session tab / Changes / More at native 390×664 | `(65,67)` / `(195,67)` / `(324,67)` | native screenshots |

Changes views both showed “Not a Git repository” (project dir is not a git repo).

#### B. More… sheet → Files / Terminal / Context / Session details (native 390×664)

Open sheet: click **More…** tab at `(324, 67)` (or `(401,67)` in Z). Sheet items (native):

| Sheet item | Click (N=390×664) | Screenshot |
|---|---|---|
| Files | `(80, 490)` | `oc-39-files.png` |
| Terminal | `(75, 537)` | `oc-44-terminal.png` |
| Context | `(75, 583)` | `oc-47-context.png` |
| Session details | `(85, 630)` | `oc-49-session-details.png` |

Files page (native 390×664): title row tabs y=67; breadcrumb “All files” y≈107; project `pomodoro-app` y≈150; filter row y≈197; file rows: `.ockeep` `(75, 224)`, `HANDOFF.md` `(75, 254)`, `index.html` `(75, 282)` (clicked `(84, 281)` → opens viewer). In viewer: `index.html` tab y≈108; breadcrumb `pomodoro-app/ index.html` y≈154; three icons at right y≈157: source/preview toggle ≈ `(296, 157)` (switches rendered preview → highlighted source code), search ≈ `(327,157)`, copy ≈ `(362,157)`. Rendered preview shows Focus / 25:00 / Round 1 · 25 min focus / 5 min break; wheel did not scroll the file pane. Evidence: `oc-40-file-index.png`, `oc-42-file-source-toggle.png`.

Terminal page: tab “Terminal 1” + `+` button at top; prompt shows `/kaggle/working/OCMobile/1712260443PM/pomodoro-app#`; mobile key bar at bottom (Esc, Tab, Ctrl, ^C, ↑, ↓, ←, →). Typing `ls -la` + Enter works and output lists `.ockeep`, `HANDOFF.md`, `index.html`. Evidence: `oc-44-terminal.png`, `oc-45-terminal-ls.png`.

Context page: token usage ring 11% · 23k / 200k, cache hit 70.60%, Context used breakdown (Thinking / Catalog / Files), Added over time, Session, Setup & rules. Evidence: `oc-47-context.png`.

Session details sheet (native 390×664): shows **Extensions** submenu:

| Item | Click (N) | Screenshot |
|---|---|---|
| MCP | `(75, 515)` | `oc-50-mcp.png` |
| Plugins | `(76, 562)` | `oc-52-plugins.png` |
| Skills | `(72, 607)` | `oc-54-skills.png` |
| Back arrow inside subpage | ≈ `(85, 450)` | `oc-51-back-to-extensions.png` |
| Close sheet | `Escape` or backdrop click | — |

MCP page: `cloudflare` (toggle on), `github` (toggle on), “Copy configuration file path”, “Manage MCP servers” (not expanded). Plugins: “No plugins configured”, “+ Add a plugin with OpenCode”, “Copy configuration file path”. Skills: Browser, caveman, find-skills, GitHub, napkin, OpenCode, ponytail, Report, “+ New skill with OpenCode”, “Copy configuration file path”. (Clicks on back arrow were inconsistent; `Escape` cleanly closes sheet.)

#### C. Session drawer (native 390×664)

Open: click header title area (top-left `P Circular pomodoro timer`) at `(100, 23)`. Screenshot `oc-55-header-menu.png`. Sheet items (native):

| Item | Click (N) | Status |
|---|---|---|
| Current session row “Circular pomodoro timer” | y≈478 | shown, not clicked |
| + New session | y≈525 | not clicked |
| Search sessions | y≈573 | not clicked |
| Settings | `(68, 617)` | clicked → `oc-56-settings.png` |
| Help | `(355, 617)` | not clicked |

#### D. Settings pages (native 390×664)

Settings header: `← Back to app` at ≈ `(75, 72)`; dropdown button `Preferences ⌄` at `(330, 72)` opens section menu (menu items x≈270):

| Section | Menu y (N) | Screenshot |
|---|---|---|
| Preferences (default) | 106 | `oc-56-settings.png` + scrolls `oc-57..62` |
| Appearance | 149 | `oc-66-settings-appearance.png`, scroll `oc-67-settings-appearance-scroll.png` |
| Notifications | 191 | `oc-settings-notifications.png` |
| Shortcuts | 232 | `oc-settings-shortcuts.png` |
| Providers | 273 | `oc-68-settings-providers.png` |
| Models | 315 | `oc-68-settings-models.png` |
| Extensions | 357 | `oc-68-settings-extensions.png` |
| Projects | 399 | `oc-68-settings-projects.png` |
| Worktrees | 441 | `oc-68-settings-worktrees.png` |
| Server | 482 | `oc-68-settings-server.png` |
| Experimental | 524 | `oc-68-settings-experimental.png` |
| About | 566 | `oc-68-settings-about.png` |

Open dropdown: click `(330, 72)`, wait 400ms, then click item `(270, y)`. Evidence of menu: `oc-65-dropdown-open.png`, `oc-63-settings-dropdown.png`, `oc-71-about-dropdown.png`.

Preferences page scroll sequence (works with wheel): mouse at `(195, 400)`, `page.mouse.wheel(0, dy)` with dy values: 450, 450, 600, 600, 700, 700, each followed by 900 ms wait and screenshot (`oc-57`…`oc-62`). Sections seen: Layout Tabs/Sidebar, Tab position, Language, New sessions start, Worktree, Auto-accept permissions, Show agent, Follow-up behavior, Keep side panel open, Pinch to zoom, Wrap lines, Bottom navigation, Terminal placement Side/Bottom, Timeline width, Background activity, Collapse long messages, Advanced, Scroll to bottom on submit, Updates → Release notes / Check for updates / Check now.

Other settings content seen:
- Appearance: Color scheme System, Theme OpenCode, UI Font Inter, Code Font, Terminal Font OpenMono, Zoom 100%, Reduce motion System, Smooth timeline.
- Notifications: Agent / Permissions / Questions toggles.
- Shortcuts: search shortcuts, Terminal leader key, General rows.
- Providers: Connected providers (two Environment + Nvidia API key), Popular providers (OpenCode Recommended Connect, Google AI Ultra plan, OpenAI GPT models…).
- Models: Title generation model, Cloudflare AI Gateway models with toggles (Beam 1.0 501B A23B, Claude Fable 5, Claude Fable 5.1 …).
- Extensions: tabs MCPs / Plugins / Skills (row y≈230; MCPs active showing cloudflare + github toggles; “Available to all projects / Manage in opencode.json”). Settings-level Plugins/Skills tabs were NOT successfully captured — UNVERIFIED.
- Projects: `pomodoro-app` row with `⋯` menu, Other projects 12 collapsed.
- Worktrees: No worktrees yet.
- Server: connection card `9c2aea03f1898a14.2fu2xse45dg6.opentunnel.xyz`, Terminal shell Auto (Default).
- Experimental: New Code Mode timeline (on), Media in the timeline, Model favorites.
- About: Version 2.6.1, MIT, credits (clicking credit areas opened external GitHub tabs), opencode.ai link.

Gotcha: on About page, attempts to open dropdown while mis-coordinated clicked credit/links and spawned GitHub tabs (profiles, issues/new, desktop-feedback). Never close them; just `bringToFront()` the app tab by URL filter.

### 4.7 Test the Pomodoro timer (local `file://` tab)

Open new tab from browser-level CDP session (page stays alive after script exits):

```javascript
const { chromium } = require('playwright');
(async () => {
  const browser = await chromium.connectOverCDP('http://127.0.0.1:9222');
  const bclient = await browser.newBrowserCDPSession();
  const res = await bclient.send('Target.createTarget', {
    url: 'file:///kaggle/working/OCMobile/1712260443PM/pomodoro-app/index.html',
  });
  console.log('TARGET', res.targetId);
  await new Promise((r) => setTimeout(r, 2500));
  const ctx = browser.contexts()[0];
  const tp = ctx.pages().find((p) => p.url().startsWith('file://'));
  await tp.bringToFront();
  console.log('VP', await tp.evaluate(() => [innerWidth, innerHeight]));
  await tp.screenshot({ path: '/kaggle/working/OCMobile/1712260443PM/oc-76-pomodoro-initial.png' });
  process.exit(0);
})().catch((e) => { console.error(e.message); process.exit(1); });
```

Functional test (real HTML here → DOM locators work):

```javascript
const { chromium } = require('playwright');
const DIR = '/kaggle/working/OCMobile/1712260443PM';
(async () => {
  const browser = await chromium.connectOverCDP('http://127.0.0.1:9222');
  const ctx = browser.contexts()[0];
  const page = ctx.pages().find((p) => p.url().startsWith('file://'));
  await page.bringToFront();
  const read = async () => ({
    time: await page.textContent('#time'),
    btn: await page.textContent('#startBtn'),
    mode: await page.textContent('#mode'),
    title: await page.title(),
  });
  console.log('INITIAL', JSON.stringify(await read()));
  await page.click('#startBtn');
  await page.waitForTimeout(2300);
  console.log('RUNNING', JSON.stringify(await read()));
  await page.screenshot({ path: DIR + '/oc-77-pomodoro-running.png' });
  await page.click('#startBtn');
  await page.waitForTimeout(400);
  console.log('PAUSED1', JSON.stringify(await read()));
  await page.screenshot({ path: DIR + '/oc-78-pomodoro-paused.png' });
  await page.waitForTimeout(1600);
  console.log('PAUSED2', JSON.stringify(await read()));
  await page.click('#resetBtn');
  await page.waitForTimeout(400);
  console.log('RESET', JSON.stringify(await read()));
  await page.screenshot({ path: DIR + '/oc-79-pomodoro-reset.png' });
  process.exit(0);
})().catch((e) => { console.error(e.message); process.exit(1); });
```

Observed output (PASS):

```
INITIAL  {"time":"25:00","btn":"Start","mode":"Focus","title":"25:00 · Focus"}
RUNNING  {"time":"24:58","btn":"Pause","mode":"Focus","title":"24:58 · Focus"}
PAUSED1  {"time":"24:58","btn":"Start","mode":"Focus","title":"24:58 · Focus"}
PAUSED2  {"time":"24:58","btn":"Start","mode":"Focus","title":"24:58 · Focus"}
RESET    {"time":"25:00","btn":"Start","mode":"Focus","title":"25:00 · Focus"}
```

Screenshots: `oc-76-pomodoro-initial.png` (dark theme, coral ring, 25:00, Start/Reset), `oc-77-pomodoro-running.png`, `oc-78-pomodoro-paused.png`, `oc-79-pomodoro-reset.png`.

### 4.8 Hosting attempt with localhost + cloudflared (failed; abandoned at user request)

Local static server:

```bash
cd /kaggle/working/OCMobile/1712260443PM/pomodoro-app
setsid nohup python3 -m http.server 8788 --bind 127.0.0.1 > /tmp/pomodoro_http.log 2>&1 < /dev/null &
sleep 1
curl -s -o /dev/null -w "HTTP %{http_code}\n" http://127.0.0.1:8788/index.html   # HTTP 200
```

cloudflared:

```bash
uname -m   # x86_64
curl -fsSL -o /tmp/cloudflared \
  https://github.com/cloudflare/cloudflared/releases/latest/download/cloudflared-linux-amd64
chmod +x /tmp/cloudflared
/tmp/cloudflared --version     # cloudflared version 2026.12.1
setsid nohup /tmp/cloudflared tunnel --no-autoupdate --url http://127.0.0.1:8788 \
  > /tmp/cloudflared.log 2>&1 < /dev/null &
sleep 8
grep -o 'https://[a-z0-9-]*\.trycloudflare\.com' /tmp/cloudflared.log | head -1
```

Printed link: `https://finger-scanners-ownership-aurora.trycloudflare.com`

Result: tunnel registered (`Registered tunnel connection … location=cdg11 protocol=quic`, connectivity pre-checks PASS) but hostname returned **DNS NXDOMAIN** on local resolver and DoH (`https://cloudflare-dns.com/dns-query?name=finger-scanners-ownership-aurora.trycloudflare.com&type=A` → Status 3). `curl` exit code 6. User said “Forget it.” Processes were left running (rule: don’t kill tunnels/services unasked).

---

## 5. URL history capture

### 5.1 Chrome History SQLite

Profile DB: `/tmp/pw-profile2/Default/History`. Copy first (live DB is locked). Chrome epoch = microseconds since 1601-01-01.

```python
import sqlite3, datetime, os, shutil
log = '/kaggle/working/OCMobile/1712260443PM/visited-links.txt'
shutil.copy('/tmp/pw-profile2/Default/History', '/tmp/pwtest/history_copy.sqlite')
con = sqlite3.connect('/tmp/pwtest/history_copy.sqlite')
rows = con.execute("SELECT url, title, last_visit_time FROM urls ORDER BY last_visit_time").fetchall()
con.close()
existing = set()
if os.path.exists(log):
    for line in open(log):
        p = line.strip().split('\t')
        if len(p) >= 2: existing.add(p[1])
with open(log, 'a') as f:
    if not os.path.exists(log) or os.path.getsize(log) == 0:
        f.write('# Visited URLs (timestamp\ttitle\turl)\n')
    for url, title, last in rows:
        if url in existing: continue
        dt = datetime.datetime(1601, 1, 1) + datetime.timedelta(microseconds=last)
        ts = dt.strftime('%Y-%m-%dT%H:%M:%S')
        f.write(f'{ts}\t{title}\t{url}\n')
```

This only gives document URLs — the app is a canvas SPA (in-app pages don’t change the URL), hence `view:` entries below.

CDP navigation history / tabs check:

```javascript
const client = await ctx.newCDPSession(page);
const hist = await client.send('Page.getNavigationHistory');
hist.entries.forEach((e, i) => console.log(i, e.transitionType, e.url, '|', e.title));
const t = await client.send('Target.getTargets');
console.log(t.targetInfos.filter(x => x.type === 'page').map(x => x.url + ' | ' + x.title).join('\n'));
```

### 5.2 Live URL monitor `/tmp/pwtest/url_logger.js`

Appends any new URL (new tabs, SPA pushState, navigations) every 800 ms and on `framenavigated`:

```javascript
const { chromium } = require('playwright');
const fs = require('fs');

const LOG = '/kaggle/working/OCMobile/1712260443PM/visited-links.txt';
const seen = new Set();
try {
  for (const line of fs.readFileSync(LOG, 'utf8').split('\n')) {
    const p = line.split('\t');
    if (p.length >= 3) seen.add(p[2]);
  }
} catch (e) {}

function append(url, title) {
  if (!url || url === 'about:blank' || seen.has(url)) return;
  seen.add(url);
  const ts = new Date().toISOString().slice(0, 19);
  fs.appendFileSync(LOG, `${ts}\t${(title || '').replace(/\s+/g, ' ')}\t${url}\n`);
  console.log('LOGGED', ts, url);
}

(async () => {
  const browser = await chromium.connectOverCDP('http://127.0.0.1:9222');
  const ctx = browser.contexts()[0];
  const attach = (page) => {
    if (page.__logged) return;
    page.__logged = true;
    page.on('framenavigated', async (frame) => {
      if (frame !== page.mainFrame()) return;
      try {
        const url = frame.url();
        let title = '';
        try { title = await page.title(); } catch (e) {}
        append(url, title);
      } catch (e) {}
    });
  };
  for (const p of ctx.pages()) attach(p);
  ctx.on('page', (p) => attach(p));
  setInterval(async () => {
    try {
      for (const p of ctx.pages()) {
        if (!p.__logged) attach(p);
        const url = p.url();
        if (!seen.has(url)) {
          let title = '';
          try { title = await p.title(); } catch (e) {}
          append(url, title);
        }
      }
    } catch (e) { console.error('POLL_ERR', e.message); }
  }, 800);
  console.log('MONITOR_UP');
  setInterval(() => {}, 1 << 30);
})().catch((e) => { console.error('ERR', e.message); process.exit(1); });
```

Start detached:

```bash
cd /tmp/pwtest
export PLAYWRIGHT_BROWSERS_PATH=/tmp/pw-browsers
setsid nohup node url_logger.js > /tmp/url_logger.log 2>&1 < /dev/null &
sleep 2; cat /tmp/url_logger.log      # MONITOR_UP
```

Append canvas app-view entries manually:

```python
import datetime
log = '/kaggle/working/OCMobile/1712260443PM/visited-links.txt'
existing = set()
for line in open(log):
    p = line.rstrip('\n').split('\t')
    if len(p) >= 3: existing.add(p[2])
views = ['view: pairing landing', 'view: model picker (DeepSeek search/select)', 'view: project picker', 'view: open-project dialog', 'view: session chat (prompt + build)', 'view: Changes > Git changes', 'view: Changes > Last turn changes', 'view: More menu', 'view: Files list', 'view: file viewer pomodoro-app/index.html (rendered)', 'view: file viewer pomodoro-app/index.html (source)', 'view: Terminal', 'view: Context', 'view: Session details', 'view: Extensions > MCP', 'view: Extensions > Plugins', 'view: Extensions > Skills', 'view: session drawer', 'view: Settings > Preferences', 'view: Settings > Notifications', 'view: Settings > Shortcuts', 'view: Settings > Appearance', 'view: Settings > Providers', 'view: Settings > Models', 'view: Settings > Extensions (MCPs tab)', 'view: Settings > Projects', 'view: Settings > Worktrees', 'view: Settings > Server', 'view: Settings > Experimental', 'view: Settings > About', 'view: Pomodoro timer app (Start/Pause/Reset tested)']
ts = datetime.datetime.now(datetime.UTC).strftime('%Y-%m-%dT%H:%M:%S')
with open(log, 'a') as f:
    for v in views:
        if v not in existing:
            f.write(f'{ts}\t\t{v}\n')
```

File format: `timestamp<TAB>title<TAB>url` (or `view: …` as the URL field for app views). Dedupe by URL; monitor scans existing file at start.

---

## 6. Screenshots: capture, verification, dedup

- Naming: sequential `oc-NN-slug.png` in `/kaggle/working/OCMobile/1712260443PM/`.
- `page.screenshot({ path })` at 390×664 yields 390×664 PNG; at 488×830 yields 488×830.
- Never call `browser.close()`; scripts `process.exit(0)`.

Exact-duplicate check (md5):

```python
import glob, hashlib, os
from collections import defaultdict
files = sorted(glob.glob('/kaggle/working/OCMobile/1712260443PM/*.png'))
byhash = defaultdict(list)
for f in files:
    byhash[hashlib.md5(open(f, 'rb').read()).hexdigest()].append(os.path.basename(f))
dups = {k: v for k, v in byhash.items() if len(v) > 1}
print('FILES', len(files), 'UNIQUE', len(byhash), 'DUP_GROUPS', len(dups))
for v in dups.values(): print(v)
```

Near-duplicate check (16×16 dhash + pixel-diff %):

```python
from PIL import Image, ImageChops
def dhash(path, size=16):
    im = Image.open(path).convert('L').resize((size+1, size), Image.LANCZOS)
    px = list(im.getdata()); bits = 0; n = 0
    for y in range(size):
        for x in range(size):
            if px[y*(size+1)+x+1] > px[y*(size+1)+x]: bits |= (1 << n)
            n += 1
    return bits

def pct_diff(a, b):
    ia, ib = Image.open(a).convert('RGB'), Image.open(b).convert('RGB')
    if ia.size != ib.size: return None
    d = ImageChops.difference(ia, ib).convert('L')
    return 100.0 * sum(d.histogram()[1:]) / (ia.size[0] * ia.size[1])
```

Cleanup performed 2026-12-17 — **12 files removed**:
- exact dups removed: `oc-07-scroll2.png`, `oc-36-hover-files.png`, `oc-37-files-clicked.png`, `oc-41-file-index-scroll.png`, `oc-64-back-to-app.png`, `oc-69-settings-extensions-plugins.png`, `oc-75-extensions-try2.png`, `oc-73-settings-extensions.png`
- GitHub-login misfires removed: `oc-settings-appearance.png`, `oc-settings-providers.png`, `oc-settings-models.png`, `oc-settings-extensions.png`
- Final: **77 PNGs, 77 unique md5, 0 duplicate groups**.
- Known mislabeled but kept (unique content): `oc-53-skills.png` is actually Context (real skills list = `oc-54-skills.png`); `oc-70-settings-extensions-skills.png` is About page + “Copied” toast; `oc-72-settings-extensions.png` is About + open settings dropdown.

---

## 7. All URLs

### 7.1 Visited URLs log (`visited-links.txt`, exact contents)

```text
# Visited URLs (timestamp	title	url)
2026-12-17T16:12:51	Example Domain	https://example.com/
2026-12-17T16:12:52	OpenCode	https://9c2aea03f1898a14.2fu2xse45dg6.opentunnel.xyz/auth/connect/KpmNNdQvZVlkpO0K28Nsdw
2026-12-17T16:12:52	OpenCode	https://9c2aea03f1898a14.2fu2xse45dg6.opentunnel.xyz/#pair=KpmNNdQvZVlkpO0K28Nsdw
2026-12-17T16:12:52	OpenCode	https://9c2aea03f1898a14.2fu2xse45dg6.opentunnel.xyz/
2026-12-17T16:21:03	OpenCode	https://9c2aea03f1898a14.2fu2xse45dg6.opentunnel.xyz/?session=ses_d7b31603affdMfmtt63Qk0MkN7
2026-12-17T16:27:05	OpenCode	https://9c2aea03f1898a14.2fu2xse45dg6.opentunnel.xyz/?session=ses_d7b31603affdMfmtt63Qk0MkN7&settings=
2026-12-17T16:28:15	Sign in to GitHub · GitHub	https://opencode.ai/desktop-feedback
2026-12-17T16:28:15	Sign in to GitHub · GitHub	https://github.com/anomalyco/opencode/issues/new
2026-12-17T16:28:15	Sign in to GitHub · GitHub	https://github.com/login?return_to=https%3A%2F%2Fgithub.com%2Fanomalyco%2Fopencode%2Fissues%2Fnew
2026-12-17T16:30:29		view: pairing landing
2026-12-17T16:30:29		view: model picker (DeepSeek search/select)
2026-12-17T16:30:29		view: project picker
2026-12-17T16:30:29		view: open-project dialog
2026-12-17T16:30:29		view: session chat (prompt + build)
2026-12-17T16:30:29		view: Changes > Git changes
2026-12-17T16:30:29		view: Changes > Last turn changes
2026-12-17T16:30:29		view: More menu
2026-12-17T16:30:29		view: Files list
2026-12-17T16:30:29		view: file viewer pomodoro-app/index.html (rendered)
2026-12-17T16:30:29		view: file viewer pomodoro-app/index.html (source)
2026-12-17T16:30:29		view: Terminal
2026-12-17T16:30:29		view: Context
2026-12-17T16:30:29		view: Session details
2026-12-17T16:30:29		view: Extensions > MCP
2026-12-17T16:30:29		view: Extensions > Plugins
2026-12-17T16:30:29		view: Extensions > Skills
2026-12-17T16:30:29		view: session drawer
2026-12-17T16:30:29		view: Settings > Preferences
2026-12-17T16:30:29		view: Settings > Notifications
2026-12-17T16:30:29		view: Settings > Shortcuts
2026-12-17T16:32:14	rekram1-node (Aiden Cline) · GitHub	https://github.com/rekram1-node
2026-12-17T16:33:42	25:00 · Focus	file:///kaggle/working/OCMobile/1712260443PM/pomodoro-app/index.html
2026-12-17T16:36:00		view: Settings > Appearance
2026-12-17T16:36:00		view: Settings > Providers
2026-12-17T16:36:00		view: Settings > Models
2026-12-17T16:36:00		view: Settings > Extensions (MCPs tab)
2026-12-17T16:36:00		view: Settings > Projects
2026-12-17T16:36:00		view: Settings > Worktrees
2026-12-17T16:36:00		view: Settings > Server
2026-12-17T16:36:00		view: Settings > Experimental
2026-12-17T16:36:00		view: Settings > About
2026-12-17T16:36:00		view: Pomodoro timer app (Start/Pause/Reset tested)
```

### 7.2 Other URLs referenced/requested but not in the visit log

| URL | Purpose / status |
|---|---|
| `https://9c2aea03f1898a14.2fu2xse45dg6.opentunnel.xyz/auth/connect/CA1RJy-uq1E_U0hvsfQgt…` | first pairing token (partial; consumed by crashed load — do not reuse) |
| `https://raw.githubusercontent.com/kushalkumarj2006/OpenCode-mobile-web/main/main.py` | bootstrap script fetched by Cell 1 |
| `https://github.com/kushalkumarj2006/OpenCode-mobile-web` | repo (branch `main`, merged PR #1 & #2, squash `8dca97e`) |
| `https://github.com/kushalkumarj2006/OpenCode-mobile-web/pull/1` | docs PR (merged as `548489f`) |
| `https://github.com/kushalkumarj2006/OpenCode-mobile-web/pull/2` | README rewrite PR (merged as `8dca97e`) |
| `https://raw.githubusercontent.com/kushalkumarj2006/OpenCode-mobile-web/refs/heads/main/RULES.md` / `.../HANDOFF_TEMPLATE.md` | config files synced by `main.py` step 3 |
| `http://127.0.0.1:8788/index.html` | local `python3 -m http.server 8788` serving `pomodoro-app` (`HTTP 200` via curl) |
| `https://finger-scanners-ownership-aurora.trycloudflare.com` | cloudflared quick-tunnel URL; DNS NXDOMAIN; abandoned |
| `https://github.com/cloudflare/cloudflared/releases/latest/download/cloudflared-linux-amd64` | downloaded `/tmp/cloudflared` binary |
| `https://www.opencode.ai` | link shown on Settings → About page (not clicked) |
| `https://cloudflare-dns.com/dns-query?name=finger-scanners-ownership-aurora.trycloudflare.com&type=A` | DoH check returning NXDOMAIN Status 3 |

### 7.3 Browser tabs that existed (for reference)

During the run, clicked About-page credits opened GitHub tabs:
`https://github.com/rekram1-node`, `https://opencode.ai/desktop-feedback`, `https://github.com/anomalyco/opencode/issues/new`, `https://github.com/login?return_to=…`. App tab remained `https://9c2aea03f1898a14.2fu2xse45dg6.opentunnel.xyz/?session=ses_d7b31603affdMfmtt63Qk0MkN7&settings=`. The local timer tab `file:///…/pomodoro-app/index.html` was opened via CDP `Target.createTarget`. Chrome was never closed while collecting links.

---

## 8. Cleanup / final state checklist

- Project dir `pomodoro-app/` contains only `index.html`, `HANDOFF.md`, `.ockeep`.
- Session dir contains 77 screenshots, `visited-links.txt`, `HANDOFF.md`, `RECREATE.md`, user helpers (`change_kaggle_api_key.sh`, `update_kaggle_token.sh`), `AGENTS.md`, `opencode-mobile-work/` clone. No build artifacts in project tree (all installs went to `/tmp` per RULES.md §13).
- `visited-links.txt` format is append-only `timestamp\ttitle\turl` / `timestamp\t\tview: …`; monitor script is idempotent (reads existing URLs into `seen` on start).
- Session/OpenCode service was left running for the task duration; keep-alive process was `sleep 43200` detached.
- `/tmp/*` artifacts (pwtest scripts, browser profile, cloudflared binary/logs, bootstrap log) were later wiped by the environment — only `/kaggle/working/...` survives.

## 9. Known gotchas (summary)

1. Running `main.py` inside the agent process tree triggers `opencode service stop` → kills the agent; use `setsid nohup … &` detached.
2. `opencode pair --remote --yes` needs a PTY; scrape URL with regex; single-use tokens.
3. Canvas UI — no DOM locators; use mouse + keyboard; canvas input has no Ctrl+A selection (use `End` + repeated `Backspace`); real DOM inputs (project path dialog, shortcuts page search? etc.) do support Ctrl+A.
4. Coordinate mismatch if viewport assumption wrong: inner viewport is 390×664, not 844 height. Check `page.evaluate(() => [innerWidth, innerHeight])`.
5. `setViewportSize` is per-session and reverts on script exit; set it inside every script that needs zoomed coords (488×830) or native (390×664).
6. Wheel/touch/mouse-drag do not scroll canvas lists (model picker, file viewer, bottom sheets); use search field or native viewport instead. Settings page wheel scroll DOES work.
7. External links open new tabs — scripts must select the app tab by URL, never `pages()[0]` blindly.
8. `Ctrl+A` / caret issues in canvas composer left junk text (“hello”); verify screenshot before Send.
9. About-page link clicks easily open random GitHub tabs when mis-clicking menu/dropdown; harmless, but check screen after mis-clicks.
10. cloudflared quick tunnels may register (`trycloudflare.com`) but DNS can be NXDOMAIN in restricted resolvers; verify with `getent hosts` / DoH before announcing a link.
11. Keep Chrome + CDP holder alive (`await new Promise(() => {})`, scripts `process.exit(0)`); never `browser.close()`.
12. Processes rule: leave running services/tunnels alone unless user asks; the cloudflared + http.server + browser were left alive during the task.
