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

### A04 payloadtools publish-input merge-marker preflight

- `python -m wit_pytools.payloadtools preflight --repo <content-repo>` scans every non-binary file in the content repository for git conflict markers at column zero; `--extra-root` adds file or directory publish inputs.
- Findings are reported as file/line and produce exit code 1 before publish writes; clean inputs produce exit code 0.
- Binary files, symlinks, `.git`, `node_modules` and `__pycache__` are excluded.

### A05 payloadtools orphan detection

- A full `sync` or `check` run reports a same-`sourceRepo` remote document as
  `orphaned` when its non-empty `sourcePath` no longer exists in the scanned
  local sources for the same configured content collection.
- A remote `structures` document is reported as `orphaned` when its `name` no
  longer exists as a local `+structure/*.yml`/`*.yaml` file stem.
- Foreign-repository documents and documents without `sourcePath` are ignored;
  `--file` and `media` runs skip orphan detection.
- Orphan detection performs no writes or deletes and does not change the exit
  code unless the detection read itself fails.

## Not tested

- Live behavior of external APIs and services is not a root-level acceptance
  criterion; consult each tool's documentation and tests for its coverage.
