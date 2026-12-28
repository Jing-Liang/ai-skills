# AI Quota Calendar & Cross-AI Dynamic Router (`ai-quota-router`)

A local-first **macOS SwiftUI floating quota dashboard (`AI Quota.app`)** paired with a **quota-aware cross-AI CLI router (`ai-route`)** for builders switching daily across **Codex, Antigravity (`agy`), and Grok (`grok`)**.

Zero hardcoded API keys or scraped cookies — `read.py` queries your already-signed-in local official CLIs (`codex app-server`, `agy usage --json`, `grok usage --json`) and persists a clean real-time JSON snapshot for both the visual calendar and the router CLI.

## Included Components

| File | Role |
| :--- | :--- |
| `Quota.swift` + `Icon.swift` + `build.sh` | Native macOS SwiftUI menu/desktop quota & reset-countdown calendar app (5-hour rolling window + weekly quota + projected reset timeline + Vision OCR screenshot-paste fallback) |
| `read.py` | Parallel local quota probe using official CLI JSON/RPC interfaces (zero external credentials) |
| `notices.py` | Optional official promotion / temporary boost notice fetcher |
| `ai-route` | Python CLI (`status` / `suggest` / `dispatch` / `runs`) that scores live remaining quota + boost/expiring urgency, prints human-in-the-loop confirmation cards, enforces single-hop `AI_ROUTED=1` anti-loop protection, and logs every cross-AI dispatch to a transparent run ledger |
| `PROMPT.md` | Full-fidelity architecture & build prompt to recreate or customize the stack on macOS/Linux/Windows |

## Quick Start (macOS)

```bash
# 1. Build the native SwiftUI app
chmod +x build.sh && ./build.sh

# 2. Install the router CLI
chmod +x ai-route && cp ai-route ~/.local/bin/ai-route

# 3. Inspect live quotas & get routing recommendations
ai-route status
ai-route suggest "Refactor data pipeline and run tests" --current antigravity --large
ai-route runs
```
