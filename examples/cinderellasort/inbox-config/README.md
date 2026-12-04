# Example `.inbox-config`

Starter configuration for the cinderellasort inbox pipeline and the
verldbridge Inbox UI. Copy this directory to the inbox's config location
(e.g. `X:\INBOX\.inbox-config`) and adjust the `X:\…` placeholders.

## Files

- `inbox.ini` — main pipeline config: `[TABLE]` source/target dirs and
  file types, `[SETTINGS]`, `[JEV]` (LLM classifier: definitions file,
  model, `min_confidence`, `routing_question`), `[DOCPREP]`, and
  `[BOWLS_INBOX]` deterministic domain bowls (`+presort\<DOMAIN>`) plus
  `+domainsort=!DEFAULT` for the assert/reject eval queue.
- `inbox-<domain>.ini` — per-domain detail sort: `[BOWLS_INBOX]` maps
  detail directories (relative to `targetdir`) to filename/markup
  criteria. One file per domain; name must match `inbox-<domain>.ini`.
- `jev.ini` — JEV definitions: one section per question (`[DOMAIN]`,
  `[CATEGORY]`, …). Keys are the allowed answers, values
  `KEY,Name: criteria`. `[INSTRUCTIONS] <question>` holds free-form
  per-question guidance. See `SKILLS/jev-basics.txt` for the full rules.
- `verldbridge.ini` — app UI settings (`[ui] domain_hide`, …).
- `SKILLS/` — LLM skills invoked from the UI (skill-review stage):
  - `review-ambiguity` — audits `[DOMAIN]` definitions for overlaps,
    proposes `KEY,Name:` amendments.
  - `propose-rule-domain` — given a document + target domain, proposes
    rule amendments (domain line + optional `[INSTRUCTIONS]` tie-break).
  - `propose-rule-target` — given a document + selected detail directory,
    proposes a `[BOWLS_INBOX]` line for `inbox-<domain>.ini`.
  - `jev-basics.txt` — shared JEV definition rules referenced by skills.
- `.env-template` — copy to `.env` and fill in `OPENROUTER_API_KEY` /
  `OPENROUTER_MODEL` (used by skill reviews and JEV classification).
  `.env` must never be committed.

## Layout on disk

```text
X:\INBOX                 # intake (sourcedir)
X:\INBOX-sort            # pipeline root (targetdir)
  +presort\<DOMAIN>      # JEV-proposed staging per domain
  +domainsort\<DOMAIN>   # user-asserted, pending detail filing
  +domainsort\<DOMAIN>-negative  # rejected proposals
  <DOMAIN>\<detail dirs> # final filing destinations
```
