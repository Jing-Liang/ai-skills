---
name: ai-hq-starter
description: >-
  Cross-AI shared brain and handoff protocol. Use whenever you sync progress
  across multiple AI coding/chat tools (Codex, Antigravity, Claude Code,
  ChatGPT, Grok, etc.), take over a task from another AI, hand off work,
  or check global active priorities in NOW.md.
---

# AI HQ — Cross-AI Shared Brain & Handoff Runbook

Keep a single private Git repository (e.g. `~/ai-hq`, remote `git@github.com:<your-handle>/ai-hq.git`) as the shared source of truth across every AI assistant you use.

## Repository Structure (Starter Template in `template/`)

- `AGENTS.md`: short always-read rules (< 20 lines)
- `NOW.md`: one-screen radar of active tasks (< 50 lines)
- `ONBOARDING.md`: quick paste-in bootstrap prompt for any new AI session
- `profile/context/ABOUT_ME.md`: concise personal profile & collaboration preferences
- `preferences/`: on-demand domain manuals (coding style, writing style, handoff rules)
- `tasks/`: structured task files with 5-line `Handoff` cards (`tasks/_TEMPLATE.md`)
- `skills/`: optional shared skills directory

**Dynamic ownership**: Never hardcode permanent roles to a single AI tool; assign tasks dynamically based on model strength, environment access, and quota.

## Standard Procedure

### 1. Pull Latest State First
```bash
git -C ~/ai-hq pull --rebase
```
(If the working tree has uncommitted edits, inspect `git status` first.)

### 2. Read Only What Is Needed (Avoid Context Bloat)
- Always read `AGENTS.md` and `NOW.md`.
- Read `profile/context/ABOUT_ME.md` only when personal context matters.
- Read only the specific `tasks/<task>.md` and `preferences/*.md` relevant to the current turn.

### 3. Execute / Take Over / Hand Off
- **Taking over**: Follow section `4. Handoff` of `tasks/<task>.md`.
- **Splitting work**: Split across non-overlapping files/modules so parallel AIs never conflict.
- **Updating preferences**: Distinguish explicit permanent rules from temporary one-off requests.

### 4. Sync & Push Back (Mandatory Rule)
1. **Push the target project repo first**: never leave completed edits local-only.
2. Update the task file's checklist, key conclusions/paths (never dump raw chat transcripts), and `4. Handoff`.
3. Keep `NOW.md` concise (< 50 lines). Archive completed tasks under `archive/`.
4. Commit and push `~/ai-hq`:
```bash
cd ~/ai-hq && git add -A && git commit -m "chore(ai-hq): <concise summary>" && git push
```
5. Give the user a 1-line continuation prompt for the next AI (e.g., *"Take over `tasks/<slug>.md` in `~/ai-hq`"*).
