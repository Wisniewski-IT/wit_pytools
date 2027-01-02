# Decision records - `wit_pytools`

*Session date: `2026-11-28`. Format per
`+wit/common/conventions/decisions.md`; requirement levels per
`+wit/common/specifications.md`.*

## Template source

- **D01 Initialized as a development project with `+wit/scripts/init-repo`**
  from the `+wit` templates (revision
  `31225f7d6bef4da1f245bb0057b3cfd3b8f6b2fd`, `2026-11-21`). The pin is
  recorded by the repository initialization commit
  `7311bcd5fdbf0a145b705197afacc39fe2164a85`.

- **D02 (2026-12-13): `wit_pytools` is a submodule-only library repository and does not carry its own `+wit` submodule.** Shared WIT guidance, agent skills and the repository inventory are resolved from the consuming repository's `+wit` instance (`../+wit` in the normal layout); standalone checkouts are unsupported for WIT automation, and standalone CI skips checks that require that parent context. Alternatives considered: keeping a nested pinned `+wit` (rejected — duplicate pins drift and cannot be committed through the consuming repository); removing the dependent automation (rejected — the owner chose to keep it backed by the parent `+wit`). Reason: owner decision in the arr review session. (Recorded by Devin interactive session.)

- **D03 (2026-12-14): Secret scanning uses the pinned, checksum-verified Betterleaks v1.10.1 CLI** with staged pre-commit scans and full-history scans in the GitHub `secret-scan` workflow (alternatives: GitHub push protection alone; no local hook; repository-specific ad-hoc scanners). Owner decision: roll out the arr pilot to Wisniewski-IT GitHub repositories. `.betterleaksignore` accepts only reviewed commit-specific fingerprints for intentional local/test findings; real credentials must be rotated rather than ignored, and raw scan reports are never committed.

- **D04 (2026-12-22): `payloadtools preflight` treats unresolved git conflict markers as publish-blocking input corruption** (alternatives: warning only; scanning only publishable webtexts; relying on YAML/markdown parse failures). Owner request in the arr publish session: every non-binary file in the content repository is scanned because drafts, briefings, structures and media-side text files are all part of the source of truth; callers can add publish-input roots through repeatable `--extra-root`. Markers are exact column-zero git conflict-marker lines (`<<<<<<<`, `|||||||`, `=======`, `>>>>>>>`); findings print file/line and exit 1 before publish writes. Binary files, symlinks, `.git`, `node_modules` and `__pycache__` are excluded.

- **D05 (2027-01-01): `payloadtools` remote cleanup is detect-only until the owner chooses a deletion workflow** (alternatives: automatic mirror deletion by the content bot; immediate review-gated deletion inside arr). Owner decision in the arr cleanup session: full `sync`/`check` runs may compare same-`sourceRepo` remote `sourcePath`/structure `name` values with the local scan and report disappeared sources as `orphaned`, but they must not delete, unpublish, or mutate those remote documents. This preserves the D04-style human publication gate and the arr additive-sync rule while making stale routes visible. Files that still exist but are not publishable count as existing sources in this slice; status withdrawal and actual deletion semantics remain undecided.
