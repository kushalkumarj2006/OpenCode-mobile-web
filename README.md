<div align="center">

# 📱 OpenCode Mobile Web

**Self-hosted [OpenCode](https://opencode.ai) on free Kaggle notebook compute — paired to your phone in one link.**

[Quick Start](#-quick-start) · [Screenshots](#-screenshots) · [Technical Deep-Dive](TECHNICAL.md) · [Recreate the E2E](RECREATE.md)

</div>

---

## 🎯 Overview

`main.py` is a single-file Python bootstrap (stdlib only) that turns a Kaggle notebook into a persistent OpenCode server and prints a one-time pairing link. State (config, sessions, credentials) survives across notebook runs via `/kaggle/working`.

## 🚀 Quick Start

1. In the Kaggle notebook sidebar enable **Internet** and **Persistence → Files**.
2. Run this cell:

```python
import urllib.request, time
exec(urllib.request.urlopen("https://raw.githubusercontent.com/kushalkumarj2006/OpenCode-mobile-web/main/main.py", timeout=30).read())
for _ in range(12*3600): time.sleep(1)
```

3. Open the printed `Remote link: https://.../auth/connect/...` on your phone. Need another link later? Call `newremote()` in any cell.

> New Kaggle accounts may need phone verification to enable Internet (one verification per phone number).

## 🧠 What It Does

1. Creates XDG dirs and symlinks them into `/kaggle/working`
2. Installs `@opencode/cli` globally
3. Syncs `RULES.md`, `HANDOFF_TEMPLATE.md`, and merges `opencode.json`
4. Wires environment variables (`.opencode-env`, `.bashrc`, `/etc/environment`)
5. Runs `oc-setup.sh` and loads credentials
6. Starts the OpenCode service inside the IST-stamped workspace `OCMobile/<timestamp>`
7. Spawns `opencode pair --remote --yes` in a PTY and scrapes the pairing URL

See [TECHNICAL.md](TECHNICAL.md) for architecture and internals, and [RECREATE.md](RECREATE.md) for the exact end-to-end walkthrough (bootstrap, mobile Playwright/CDP automation, coordinates, URL log, screenshots).

## 🖼️ Screenshots

Real captures from a mobile viewport (390×664 and 488×830). Click a thumbnail to open the full-size image; all 77 are unique — no duplicates.

<details>
<summary><b>Pairing, model &amp; project setup</b> (25)</summary>

<table>
<tr><td align="center"><a href="assets/oc-01-landing.png"><img src="assets/oc-01-landing.png" width="110" alt="landing"></a><br><sub>landing</sub></td><td align="center"><a href="assets/oc-02-model-picker.png"><img src="assets/oc-02-model-picker.png" width="110" alt="model picker"></a><br><sub>model picker</sub></td><td align="center"><a href="assets/oc-03-deepseek-search.png"><img src="assets/oc-03-deepseek-search.png" width="110" alt="deepseek search"></a><br><sub>deepseek search</sub></td><td align="center"><a href="assets/oc-04-model-selected.png"><img src="assets/oc-04-model-selected.png" width="110" alt="model selected"></a><br><sub>model selected</sub></td><td align="center"><a href="assets/oc-05-picker-open.png"><img src="assets/oc-05-picker-open.png" width="110" alt="picker open"></a><br><sub>picker open</sub></td></tr>
<tr><td align="center"><a href="assets/oc-06-scroll1.png"><img src="assets/oc-06-scroll1.png" width="110" alt="scroll1"></a><br><sub>scroll1</sub></td><td align="center"><a href="assets/oc-08-free-search.png"><img src="assets/oc-08-free-search.png" width="110" alt="free search"></a><br><sub>free search</sub></td><td align="center"><a href="assets/oc-09-touch-scroll.png"><img src="assets/oc-09-touch-scroll.png" width="110" alt="touch scroll"></a><br><sub>touch scroll</sub></td><td align="center"><a href="assets/oc-12-sheet-closed.png"><img src="assets/oc-12-sheet-closed.png" width="110" alt="sheet closed"></a><br><sub>sheet closed</sub></td><td align="center"><a href="assets/oc-13-prompt-typed.png"><img src="assets/oc-13-prompt-typed.png" width="110" alt="prompt typed"></a><br><sub>prompt typed</sub></td></tr>
<tr><td align="center"><a href="assets/oc-14-prompt-fixed.png"><img src="assets/oc-14-prompt-fixed.png" width="110" alt="prompt fixed"></a><br><sub>prompt fixed</sub></td><td align="center"><a href="assets/oc-16-zoomed.png"><img src="assets/oc-16-zoomed.png" width="110" alt="zoomed"></a><br><sub>zoomed</sub></td><td align="center"><a href="assets/oc-17-sent.png"><img src="assets/oc-17-sent.png" width="110" alt="sent"></a><br><sub>sent</sub></td><td align="center"><a href="assets/oc-19-project-picker.png"><img src="assets/oc-19-project-picker.png" width="110" alt="project picker"></a><br><sub>project picker</sub></td><td align="center"><a href="assets/oc-20-project-picker.png"><img src="assets/oc-20-project-picker.png" width="110" alt="project picker"></a><br><sub>project picker</sub></td></tr>
<tr><td align="center"><a href="assets/oc-21-add-project.png"><img src="assets/oc-21-add-project.png" width="110" alt="add project"></a><br><sub>add project</sub></td><td align="center"><a href="assets/oc-22-path-typed.png"><img src="assets/oc-22-path-typed.png" width="110" alt="path typed"></a><br><sub>path typed</sub></td><td align="center"><a href="assets/oc-23-path-entered.png"><img src="assets/oc-23-path-entered.png" width="110" alt="path entered"></a><br><sub>path entered</sub></td><td align="center"><a href="assets/oc-24-path-fixed.png"><img src="assets/oc-24-path-fixed.png" width="110" alt="path fixed"></a><br><sub>path fixed</sub></td><td align="center"><a href="assets/oc-25-path-loaded.png"><img src="assets/oc-25-path-loaded.png" width="110" alt="path loaded"></a><br><sub>path loaded</sub></td></tr>
<tr><td align="center"><a href="assets/oc-26-project-selected.png"><img src="assets/oc-26-project-selected.png" width="110" alt="project selected"></a><br><sub>project selected</sub></td><td align="center"><a href="assets/oc-27-prompt-final.png"><img src="assets/oc-27-prompt-final.png" width="110" alt="prompt final"></a><br><sub>prompt final</sub></td><td align="center"><a href="assets/oc-28-sent.png"><img src="assets/oc-28-sent.png" width="110" alt="sent"></a><br><sub>sent</sub></td><td align="center"><a href="assets/oc-29-progress.png"><img src="assets/oc-29-progress.png" width="110" alt="progress"></a><br><sub>progress</sub></td><td align="center"><a href="assets/oc-30-progress.png"><img src="assets/oc-30-progress.png" width="110" alt="progress"></a><br><sub>progress</sub></td></tr>
</table>
</details>

<details>
<summary><b>Session: changes, files, terminal, context &amp; extensions</b> (22)</summary>

<table>
<tr><td align="center"><a href="assets/oc-31-changes.png"><img src="assets/oc-31-changes.png" width="110" alt="changes"></a><br><sub>changes</sub></td><td align="center"><a href="assets/oc-32-git-dropdown.png"><img src="assets/oc-32-git-dropdown.png" width="110" alt="git dropdown"></a><br><sub>git dropdown</sub></td><td align="center"><a href="assets/oc-33-last-turn-changes.png"><img src="assets/oc-33-last-turn-changes.png" width="110" alt="last turn changes"></a><br><sub>last turn changes</sub></td><td align="center"><a href="assets/oc-34-more.png"><img src="assets/oc-34-more.png" width="110" alt="more"></a><br><sub>more</sub></td><td align="center"><a href="assets/oc-35-files.png"><img src="assets/oc-35-files.png" width="110" alt="files"></a><br><sub>files</sub></td></tr>
<tr><td align="center"><a href="assets/oc-38-more-native.png"><img src="assets/oc-38-more-native.png" width="110" alt="more native"></a><br><sub>more native</sub></td><td align="center"><a href="assets/oc-39-files.png"><img src="assets/oc-39-files.png" width="110" alt="files"></a><br><sub>files</sub></td><td align="center"><a href="assets/oc-40-file-index.png"><img src="assets/oc-40-file-index.png" width="110" alt="file index"></a><br><sub>file index</sub></td><td align="center"><a href="assets/oc-42-file-source-toggle.png"><img src="assets/oc-42-file-source-toggle.png" width="110" alt="file source toggle"></a><br><sub>file source toggle</sub></td><td align="center"><a href="assets/oc-43-more-menu.png"><img src="assets/oc-43-more-menu.png" width="110" alt="more menu"></a><br><sub>more menu</sub></td></tr>
<tr><td align="center"><a href="assets/oc-44-terminal.png"><img src="assets/oc-44-terminal.png" width="110" alt="terminal"></a><br><sub>terminal</sub></td><td align="center"><a href="assets/oc-45-terminal-ls.png"><img src="assets/oc-45-terminal-ls.png" width="110" alt="terminal ls"></a><br><sub>terminal ls</sub></td><td align="center"><a href="assets/oc-46-more-from-terminal.png"><img src="assets/oc-46-more-from-terminal.png" width="110" alt="more from terminal"></a><br><sub>more from terminal</sub></td><td align="center"><a href="assets/oc-47-context.png"><img src="assets/oc-47-context.png" width="110" alt="context"></a><br><sub>context</sub></td><td align="center"><a href="assets/oc-48-more-from-context.png"><img src="assets/oc-48-more-from-context.png" width="110" alt="more from context"></a><br><sub>more from context</sub></td></tr>
<tr><td align="center"><a href="assets/oc-49-session-details.png"><img src="assets/oc-49-session-details.png" width="110" alt="session details"></a><br><sub>session details</sub></td><td align="center"><a href="assets/oc-50-mcp.png"><img src="assets/oc-50-mcp.png" width="110" alt="mcp"></a><br><sub>mcp</sub></td><td align="center"><a href="assets/oc-51-back-to-extensions.png"><img src="assets/oc-51-back-to-extensions.png" width="110" alt="back to extensions"></a><br><sub>back to extensions</sub></td><td align="center"><a href="assets/oc-52-plugins.png"><img src="assets/oc-52-plugins.png" width="110" alt="plugins"></a><br><sub>plugins</sub></td><td align="center"><a href="assets/oc-53-skills.png"><img src="assets/oc-53-skills.png" width="110" alt="skills"></a><br><sub>skills</sub></td></tr>
<tr><td align="center"><a href="assets/oc-54-skills.png"><img src="assets/oc-54-skills.png" width="110" alt="skills"></a><br><sub>skills</sub></td><td align="center"><a href="assets/oc-55-header-menu.png"><img src="assets/oc-55-header-menu.png" width="110" alt="header menu"></a><br><sub>header menu</sub></td><td></td><td></td><td></td></tr>
</table>
</details>

<details>
<summary><b>Settings</b> (25)</summary>

<table>
<tr><td align="center"><a href="assets/oc-56-settings.png"><img src="assets/oc-56-settings.png" width="110" alt="settings"></a><br><sub>settings</sub></td><td align="center"><a href="assets/oc-57-settings-scroll1.png"><img src="assets/oc-57-settings-scroll1.png" width="110" alt="scroll1"></a><br><sub>scroll1</sub></td><td align="center"><a href="assets/oc-58-settings-scroll2.png"><img src="assets/oc-58-settings-scroll2.png" width="110" alt="scroll2"></a><br><sub>scroll2</sub></td><td align="center"><a href="assets/oc-59-settings-scroll3.png"><img src="assets/oc-59-settings-scroll3.png" width="110" alt="scroll3"></a><br><sub>scroll3</sub></td><td align="center"><a href="assets/oc-60-settings-scroll4.png"><img src="assets/oc-60-settings-scroll4.png" width="110" alt="scroll4"></a><br><sub>scroll4</sub></td></tr>
<tr><td align="center"><a href="assets/oc-61-settings-scroll5.png"><img src="assets/oc-61-settings-scroll5.png" width="110" alt="scroll5"></a><br><sub>scroll5</sub></td><td align="center"><a href="assets/oc-62-settings-scroll6.png"><img src="assets/oc-62-settings-scroll6.png" width="110" alt="scroll6"></a><br><sub>scroll6</sub></td><td align="center"><a href="assets/oc-63-settings-dropdown.png"><img src="assets/oc-63-settings-dropdown.png" width="110" alt="dropdown"></a><br><sub>dropdown</sub></td><td align="center"><a href="assets/oc-65-dropdown-open.png"><img src="assets/oc-65-dropdown-open.png" width="110" alt="dropdown open"></a><br><sub>dropdown open</sub></td><td align="center"><a href="assets/oc-66-settings-appearance.png"><img src="assets/oc-66-settings-appearance.png" width="110" alt="appearance"></a><br><sub>appearance</sub></td></tr>
<tr><td align="center"><a href="assets/oc-67-settings-appearance-scroll.png"><img src="assets/oc-67-settings-appearance-scroll.png" width="110" alt="appearance scroll"></a><br><sub>appearance scroll</sub></td><td align="center"><a href="assets/oc-68-settings-about.png"><img src="assets/oc-68-settings-about.png" width="110" alt="about"></a><br><sub>about</sub></td><td align="center"><a href="assets/oc-68-settings-experimental.png"><img src="assets/oc-68-settings-experimental.png" width="110" alt="experimental"></a><br><sub>experimental</sub></td><td align="center"><a href="assets/oc-68-settings-extensions.png"><img src="assets/oc-68-settings-extensions.png" width="110" alt="extensions"></a><br><sub>extensions</sub></td><td align="center"><a href="assets/oc-68-settings-models.png"><img src="assets/oc-68-settings-models.png" width="110" alt="models"></a><br><sub>models</sub></td></tr>
<tr><td align="center"><a href="assets/oc-68-settings-projects.png"><img src="assets/oc-68-settings-projects.png" width="110" alt="projects"></a><br><sub>projects</sub></td><td align="center"><a href="assets/oc-68-settings-providers.png"><img src="assets/oc-68-settings-providers.png" width="110" alt="providers"></a><br><sub>providers</sub></td><td align="center"><a href="assets/oc-68-settings-server.png"><img src="assets/oc-68-settings-server.png" width="110" alt="server"></a><br><sub>server</sub></td><td align="center"><a href="assets/oc-68-settings-worktrees.png"><img src="assets/oc-68-settings-worktrees.png" width="110" alt="worktrees"></a><br><sub>worktrees</sub></td><td align="center"><a href="assets/oc-70-settings-extensions-skills.png"><img src="assets/oc-70-settings-extensions-skills.png" width="110" alt="extensions skills"></a><br><sub>extensions skills</sub></td></tr>
<tr><td align="center"><a href="assets/oc-71-about-dropdown.png"><img src="assets/oc-71-about-dropdown.png" width="110" alt="about dropdown"></a><br><sub>about dropdown</sub></td><td align="center"><a href="assets/oc-72-settings-extensions.png"><img src="assets/oc-72-settings-extensions.png" width="110" alt="extensions"></a><br><sub>extensions</sub></td><td align="center"><a href="assets/oc-74-escape.png"><img src="assets/oc-74-escape.png" width="110" alt="escape"></a><br><sub>escape</sub></td><td align="center"><a href="assets/oc-settings-notifications.png"><img src="assets/oc-settings-notifications.png" width="110" alt="notifications"></a><br><sub>notifications</sub></td><td align="center"><a href="assets/oc-settings-shortcuts.png"><img src="assets/oc-settings-shortcuts.png" width="110" alt="shortcuts"></a><br><sub>shortcuts</sub></td></tr>
</table>
</details>

<details>
<summary><b>Built app &amp; timer test</b> (5)</summary>

<table>
<tr><td align="center"><a href="assets/oc-76-pomodoro-initial.png"><img src="assets/oc-76-pomodoro-initial.png" width="110" alt="pomodoro initial"></a><br><sub>pomodoro initial</sub></td><td align="center"><a href="assets/oc-77-pomodoro-running.png"><img src="assets/oc-77-pomodoro-running.png" width="110" alt="pomodoro running"></a><br><sub>pomodoro running</sub></td><td align="center"><a href="assets/oc-78-pomodoro-paused.png"><img src="assets/oc-78-pomodoro-paused.png" width="110" alt="pomodoro paused"></a><br><sub>pomodoro paused</sub></td><td align="center"><a href="assets/oc-79-pomodoro-reset.png"><img src="assets/oc-79-pomodoro-reset.png" width="110" alt="pomodoro reset"></a><br><sub>pomodoro reset</sub></td><td align="center"><a href="assets/oc-diag1.png"><img src="assets/oc-diag1.png" width="110" alt="diag1"></a><br><sub>diag1</sub></td></tr>
</table>
</details>

## 📚 Documentation

| Document | Contents |
|----------|----------|
| **[TECHNICAL.md](TECHNICAL.md)** | Architecture, internals, env wiring, function reference, troubleshooting |
| **[RECREATE.md](RECREATE.md)** | Step-by-step recreation of the full E2E run with exact code, coordinates, and URLs |
