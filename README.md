# `wit_pytools`

Reusable Python modules and command-line tools for WIT workflows. Tool behavior
and configuration are documented in the corresponding module README or
package-specific intent file.

## WIT guidance

`wit_pytools` is consumed only as a submodule and does not carry its own
`+wit` instance. Before making changes, read the shared WIT development
guidance in the consuming repository's `+wit/` (normally `../+wit` from this
checkout). Start with `+wit/development/README.md` and
`+wit/development/AGENTS.md`, then read the relevant convention or
best-practice files.

## Getting started

Run the test suite from the repository root:

```bash
python -m pytest
```

## Contents

| Path | Purpose |
|------|---------|
| `+intent/` | Repository purpose and acceptance criteria |
| `+team/` | Team task files and local handoff notes |
| `../+wit/` | Shared WIT definitions and templates, supplied by the consuming repository |
| `.agents/`, `.devin/` | Synced agent skills and session hooks |
| `.github/`, `.vscode/` | CI workflows and editor configuration |
| `aitools/`, `anonymization/`, `audiotools/`, `aufmass/` | AI, anonymization, audio, and measurement tools |
| `cinderellasort/`, `csvtools/`, `davtools/`, `documenttools/` | File sorting, CSV, DAV, and document tools |
| `filetools/`, `imgtools/`, `jsontools/`, `mappingtools/`, `xlstools/` | File, image, JSON, mapping, and spreadsheet tools |
| `itsaplantools/`, `mailtools/`, `matrixtools/`, `migrationtools/` | Platform, mail, Matrix, and migration integrations |
| `marketingautomation/`, `payloadtools/`, `scrapetools/`, `webtools/`, `webtests/`, `ytdlptools/` | Marketing, CMS, scraping, browser, web-performance and media-download tools |
| `examples/`, `runners/` | Example inputs and command runners |
| `scripts/`, `tests/` | Repository automation and pytest suites/fixtures |
| `knowledge/`, `locale/` | Durable repository knowledge and translations |
| `structure/`, `taxonomies/` | Repository structure guidance and the existing taxonomy template |
| `thraell/` | Thraell initialization files |
| Root `*.py` modules | Shared helpers and legacy tool entry points |

## Secret scanning

This repository scans commits with the pinned, checksum-verified
Betterleaks v1.10.1 release.

```sh
bash scripts/install-hooks.sh          # install the pre-commit hook once per clone
bash scripts/scan-secrets.sh staged    # scan staged changes
bash scripts/scan-secrets.sh history   # scan full git history
```

GitHub runs the same full-history scan on every push through
`.github/workflows/secret-scan.yml`. Use scanner-recognized placeholder
values for examples and local test fixtures. `.betterleaksignore` is only
for reviewed commit-specific fingerprints of intentional local/test
findings; real credentials must be rotated, not ignored. Never commit raw
scan reports because they contain matched values.

## Repository setup

Branches (`main`, `work`, `wip`, one per persona) follow the consuming
repository's `+wit/common/conventions/repo-setup.md`. The repository itself
has no submodules; shared WIT content is resolved from the parent checkout.
