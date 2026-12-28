# Cross-AI Handoff & Dynamic Routing Manual (`preferences/handoff.md`)

> Meta-principle: State taste, boundaries, and verification rules clearly — never hardcode rigid tool roles or brittle templates.

## 1. Dynamic Ownership & Transparency
- Never permanently bind a task category to one AI tool; choose dynamically based on model capability, environment access, and live remaining quota.
- Whenever one AI invokes or hands off to another Agent:
  1. Inform the user beforehand (which Agent, scope, and touched paths).
  2. Report per-Agent ownership and status clearly in replies.
  3. Keep `NOW.md`'s `Owner` column and the task file's checklist in sync.
- Enforce single-hop dispatch protection (`AI_ROUTED=1`) so Agents never recursively call each other in loops.

## 2. Standard 4-Line Handoff Card
Every active task under `tasks/YYYY-MM-DD-<slug>.md` ends with:
- **Previous step completed**: Concrete deliverables & commit hashes (no raw chat dumps).
- **Artifacts & paths**: Exact repo paths, branches, and local outputs.
- **Current blocker / decision needed**: What is waiting on the user or an external check.
- **Next AI do directly**: One actionable starting instruction.

## 3. Mandatory Git Sync Rule
1. Always commit & push the target project repo first (never leave completed edits local-only).
2. `git pull --rebase` in `~/ai-hq`, update `NOW.md` (< 50 lines) and `tasks/<slug>.md`, then commit & push `~/ai-hq`.
