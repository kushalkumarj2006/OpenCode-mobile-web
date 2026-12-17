# RULES.md — Agent Behavior Rules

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

## 12. Global setup: `/kaggle/working/oc-setup.sh` — on-demand install functions (mandatory)

- **`/kaggle/working/oc-setup.sh` is the single global setup file.** Running it performs only the light always-on steps (skill installs, credential wiring, permission enforcement, `clrkeep`). Heavy installs (uv, Playwright, Chromium, MCP servers, etc.) are **functions** in that file and are never run automatically.
- **To install something on demand:** `source /kaggle/working/oc-setup.sh && <function>` (e.g. `install_playwright`). Call the specific function — never re-run the whole file just to install one thing.
- **If no function exists** for what was just installed: after the installation succeeds and is verified, **append** a reusable function (with a dated comment) to `/kaggle/working/oc-setup.sh`.
- **Append only:** never overwrite, truncate, or remove existing content in `oc-setup.sh`.
- Keep appended commands non-interactive (`-y`, `--yes`, `--silent`, etc.) so the file replays cleanly.

### Expected `oc-setup.sh` schema

Follow this structure when creating or appending to `/kaggle/working/oc-setup.sh`:

```bash
#!/usr/bin/env bash
# Usage:
#   ./oc-setup.sh                                     # run always-on steps
#   source /kaggle/working/oc-setup.sh && <function>  # run one on-demand install
set -uo pipefail

LOG_FILE="${SETUP_LOG_FILE:-/tmp/setup.log}"
: > "$LOG_FILE"
FAILED_STEPS=0
STEP_IDX=0
STEP_TOTAL=0   # set before running always-on steps

log_step_result() {
  local label="$1" rc="$2"
  STEP_IDX=$((STEP_IDX + 1))
  if [ "$rc" -eq 0 ]; then
    printf '[ OK ] [%d/%d] %s\n' "$STEP_IDX" "$STEP_TOTAL" "$label"
  else
    printf '[FAIL] [%d/%d] %s (exit %d; log: %s)\n' "$STEP_IDX" "$STEP_TOTAL" "$label" "$rc" "$LOG_FILE"
    FAILED_STEPS=$((FAILED_STEPS + 1))
  fi
}

run_step() {
  local label="$1"; shift
  "$@" >>"$LOG_FILE" 2>&1
  log_step_result "$label" "$?"
}

# ---- ALWAYS-ON: skills + credentials + clrkeep ----
install_<name>() { ... }
configure_<service>_env() { ... }   # exports vars when sourced

# ---- ON-DEMAND INSTALLS — never run automatically ----
# YYYY-MM-DD: short description
install_<heavy_tool>() { ... }

# ---- Always-on guard: runs only when executed directly, never when sourced ----
if [[ "${BASH_SOURCE[0]}" == "$0" ]]; then
  STEP_TOTAL=2
  run_step "skill: <name>" install_<name>
  run_step "env: <service> credentials" configure_<service>_env
  [ "$FAILED_STEPS" -eq 0 ] || exit 1
  exit 0
fi
```

## 13. Workspace hygiene: source in project dir, ALL installs in /tmp (mandatory, user rule 2026-12-16)

- **Project directories hold source files only**: code, tests, docs, configs, and the project's `setup.sh`. Never leave installed artifacts there.
- **Every install and build artifact goes under `/tmp`**: Python venvs, uv-managed pythons/tools, node_modules, npm/npx caches, framework build dirs (e.g. wrangler/pywrangler `.venv-workers`, `python_modules`, `pylock.toml`), pytest caches.
- **Each project gets its own `setup.sh` in its project dir** that performs all installation and setup for that project (sync source → `/tmp` work dir, create venv, install deps) and exposes the dev/test/deploy commands (e.g. `./setup.sh [install|test|dev|deploy|clean]`). Run installs/tests/deploys **through it** — never raw `uv`/`pip`/`npm`/`wrangler` from the project dir.
- For global python tooling keep uv artifacts out of the workspace: `export UV_PYTHON_INSTALL_DIR=/tmp/uv-python UV_TOOL_DIR=/tmp/uv-tools` (on-demand function `configure_uv_env` in `/kaggle/working/oc-setup.sh`).
- Image quirk: this environment sets `UV_SYSTEM_PYTHON=true` globally, which makes uv ignore venvs and breaks venv-based installs (e.g. pywrangler). `unset UV_SYSTEM_PYTHON` (or `env -u UV_SYSTEM_PYTHON`) before uv/pip venv operations.
- **After any dev/test session verify no pollution**: `ls -A` on the project dir and `/kaggle/working/.local` must show source + harness dirs only.
- Exception: harness/user-owned paths (`/kaggle/working/.config`, `.local/share/opencode`, credential files) are never touched by this rule.

## 14. File access — hard limits (mandatory)

- **Write only inside `/kaggle/working/OCMobile/`.** Every other file under `/kaggle/working/` is important user data: never create, modify, move, or delete it.
- **Exceptions outside OCMobile (the only files an agent may edit):**
  - `/kaggle/working/oc-setup.sh` — append on-demand install functions only (see §12).
  - `/kaggle/working/.config/opencode/RULES.md` — only when the user explicitly asks to change these rules.
  - `/kaggle/working/.opencode/<service>/<secret>.txt` — written **only** by the user-run §16 helper script; the agent never reads these files.
- **Reading is allowed everywhere except `/kaggle/working/.opencode/` and `/kaggle/working/.config/`.** The only read exceptions: `.config/opencode/RULES.md` (these rules) and `.config/opencode/HANDOFF_TEMPLATE.md` (required by §11). `.opencode/` holds credentials and secrets — never read it.
- **A project's `setup.sh` is scoped to that project only.** Never run or modify another project's `setup.sh`, and never treat a project's `setup.sh` as global setup — global setup lives in `oc-setup.sh`.

## 15. Folder persistence marker (`.ockeep`)

- When working in a project/session folder under `/kaggle/working/OCMobile/`, create an empty `.ockeep` file in the current folder if it does not already exist (`touch .ockeep`). Never overwrite an existing `.ockeep`.
- Do not create `.ockeep` files in folders where you are not actively working.
- Never create `.keep` files — `.keep` is reserved for the `clrkeep` cleanup command (§12).

## 16. Secret / credential entry helper scripts (mandatory)

- When connecting an MCP server or service that needs API keys, tokens, or credentials, **never ask the user to paste secrets into chat** and never write secret values into code, configs, `RULES.md`, `HANDOFF.md`, or git repos.
- Instead, create **one** shell script inside the current `/kaggle/working/OCMobile/<subfolder>/` that prompts the user silently and saves each secret under `/kaggle/working/.opencode/<servicename>/<secretname>.txt` with `umask 077` and `chmod 600`.
- **If a service needs more than one secret**, prompt for **all of them in a single script** and save each to its own file.
- Give the user the exact command to run: `bash /kaggle/working/OCMobile/<subfolder>/<shfilename>.sh`.
- Template:

```bash
#!/usr/bin/env bash
set -euo pipefail

service_dir="/kaggle/working/.opencode/servicename"
mkdir -p "$service_dir"
chmod 700 "$service_dir"
umask 077

save_secret() {
  local prompt="$1" out="$2" value=""
  if [ -t 0 ]; then
    printf 'Enter %s: ' "$prompt" >&2
    IFS= read -r -s value || exit 1
    printf '\n' >&2
  else
    IFS= read -r value || exit 1
  fi
  [ -n "$value" ] || { printf 'Empty value for %s; aborting.\n' "$prompt" >&2; exit 1; }
  printf '%s\n' "$value" > "$out"
  chmod 600 "$out"
  printf 'Saved %d bytes to %s (content not echoed).\n' "${#value}" "$out"
}

save_secret "secretval1_name" "$service_dir/secretval1.txt"
# Add more lines if the service needs multiple secrets:
# save_secret "secretval2_name" "$service_dir/secretval2.txt"
```
