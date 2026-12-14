# Instructions for AI agents

## Rules

The shared rules in the consuming repository's `+wit/AGENTS.md` (*Shared rules* section) apply; in the normal submodule layout that file is `../+wit/AGENTS.md` from this checkout.

- Never use `>nul`, `2>nul` or other `nul` redirects in shell commands — under Git Bash they create a literal `nul` file in the working directory. Use `>/dev/null` / `2>/dev/null` instead.

## Secret scanning

- Use scanner-recognized placeholders for committed examples and local test fixtures; never commit raw secret-scan reports.
- `bash scripts/install-hooks.sh` installs the WIT pre-commit hook once per clone; `bash scripts/scan-secrets.sh history` scans the full history and `bash scripts/scan-secrets.sh staged` scans staged changes.
