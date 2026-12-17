# HANDOFF.md — Template & Rules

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
