# Engineering & Coding Preferences (`preferences/coding.md`)

> Meta-principle: Focus on engineering quality, safety guardrails, and verifiability — leave implementation elegance open to better future models.

## Core Guardrails
- **Original Data Read-Only**: Never modify or delete user archives, source media, or production data without explicit approval.
- **Verify Before Claiming Done**: Run builds, unit tests, or headless browser QA checks before reporting completion.
- **Zero Hardcoded Secrets**: Never commit API keys, cookies, personal IPs, or private tokens to any public repository; audit diffs before every push.
- **Concise & Reversible Changes**: Prefer small, modular files and data-driven configs (JSON/YAML) over copy-pasted boilerplate.
