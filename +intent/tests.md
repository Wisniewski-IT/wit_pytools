# Tests and acceptance criteria - `wit_pytools`

*Format per `+wit/development/bestpractices/tests.md`. Criteria are numbered
`A01`, `A02`, ... and never renumbered.*

## Commands

```text
test:   python -m pytest
lint:   npx markdownlint-cli2 "**/*.md"
```

## Acceptance criteria

### A01 Repository structure

- In a consuming repository checkout, `python scripts/check-repo-structure.py . --remote --skills-check`
  exits successfully using the parent `../+wit` inventory and skill source.
- `.gitmodules` is absent or contains no `+wit` entry; `wit_pytools` is
  consumed only as a submodule and does not pin its own `+wit` instance.

### A02 Test suite

- `python -m pytest` discovers and passes the repository's test suites under
  `tests/`.

### A03 Secret scanning

- `bash scripts/scan-secrets.sh history` scans the full git history with the pinned, checksum-verified Betterleaks release and exits nonzero on any unignored finding.
- The WIT pre-commit hook scans the staged diff; `bash scripts/install-hooks.sh` installs it without overwriting a non-WIT-managed hook.
- The GitHub `secret-scan` workflow runs the full-history scan on every push.
- `.betterleaksignore` contains only reviewed commit-specific fingerprints for intentional local/test findings; raw scan reports are not committed.

## Not tested

- Live behavior of external APIs and services is not a root-level acceptance
  criterion; consult each tool's documentation and tests for its coverage.
