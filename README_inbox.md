# INBOX presort flow — how it works

External documents (downloads, scans) arrive in `P:\INBOX`. Each
cinderellasort run sorts them into domains. Everything the machine can't
place reliably waits for a human decision. Directories are the workflow
states — a file's location says where it is in the flow.

```text
P:\INBOX                        new — unprocessed intake (drop files here)
P:\INBOX-sort\
  +presort\<domain>\            domain-sorted — JEV or deterministic,
                                pending your filing
  +domainsort\                  needs a human decision (eval queue)
    <domain>\                   you say: "belongs to this domain" —
                                asserted, detailed-filing input
    <domain>-negative\          you say: "does NOT belong to this domain"
  <domain>\<detail dirs>\       decided — deterministic detail hits
                                land here directly; the rest via you
  3D-print\                     .stl files (deterministic, direct)
```

Domains: `FAW` (private), `VIM` (music school), `WIT` (company).

Deterministic crits are decisions: a hit goes straight into
`<domain>[\<detail>]` — nothing to review. JEV is probabilistic: it
lands in `+presort\<domain>` and waits for you to file it into the
matching detail directory (e.g. `+presort\WIT\rechnung.pdf` →
`WIT\Buchhaltung\rechnungen-in\`).

## What a run does

Run `inbox.bat` (add `--dryrun` to preview without moving) — or the
app's Run button, which performs the same sequence.

0. **Preflight** — diffs the live `H:\<domain>` tree against its
   structure snapshot: removed/renamed dirs **stop the run** (handle +
   update the snapshot first); new dirs are mirrored into
   `+presort\<domain>\` so filing targets exist.
1. **Deterministic match** — filename and existing-markup criteria
   (deep detail bowls first). A hit moves the file straight to
   `<domain>[\<detail>]` — decided, no review, no API cost.
2. **Markup** — remaining documents get a `.md` next to the source
   (DOCPREP conversion) so content can be evaluated.
3. **JEV classification** — the markup is classified; the `domain`
   answer routes the file to the `+presort\<domain>` staging bowl.
4. **Eval queue** — anything still unresolved lands in `+domainsort`.
5. **Eval rescan** — `+domainsort` is re-checked every run: deterministic
   crits first (a hit resolves without a model call, ignoring stale
   `domain:` frontmatter), then the JEV answer for the rest; rejected
   files are ledgered and return to `P:\INBOX` (they can never match that
   domain again — another domain can still route them). Asserted
   `<domain>` files are **left untouched** — they are the detailed-filing
   input, not rescan material.
6. **Detail sort** — each `inbox-<domain>.ini` scans its asserted lane
   (`sourcedir = +domainsort\<domain>`) and files matches into
   `<domain>\<detail>` per its `[BOWLS_INBOX]` crits. The app runs this
   stage on its own via "Apply Rules".
7. **Proposals** — unresolved files are listed in
   `INBOX-sort\sorting-proposals_INBOX-sort.ini` with suggested criteria.

## What you do

1. **File from `+presort\<domain>`** — domain-sorted, pending you:
   - correct domain → move into the detail dir
     (`WIT\Buchhaltung\...`) — that's accepting it
   - leave it → stays in `+presort\` until you file it
   - wrong domain → move to `+domainsort\<domain>-negative`
   - wrong domain, right one known → move to `+domainsort\<domain>`
2. **Triage `+domainsort`** — couldn't be routed:
   - you know the domain → move to `+domainsort\<domain>`; it sits in
     the asserted lane as the detailed-filing input — "Apply Rules"
     (or the next run's detail sort) files it per `inbox-<domain>.ini`,
     and it feeds the proposals
3. **Detailed filing** — files asserted into `+domainsort\<domain>` wait
   for their detail dir: add/adjust a `[BOWLS_INBOX]` line in
   `inbox-<domain>.ini` and run "Apply Rules" (detail sort), or move
   the file by hand.
4. **Merge proposals** — copy useful criteria from
   `sorting-proposals_INBOX-sort.ini` into `inbox.ini`
   (`[BOWLS_INBOX]`) and/or `jev.ini` (`[DOMAIN]`), manually.
5. **Re-run** — repeat until `+presort\` and `+domainsort\` only hold
   true rejects.

## Matching criteria

`[BOWLS_INBOX]` lines: `relpath = name-terms;content-terms` — left of
`;` matches the cleaned filename, right of `;` matches the `.md`
markup; commas separate alternatives.

- Case-**insensitive** by default; prefix a term with `!` for
  case-**sensitive** matching (`=portense` hits `Portense`,
  `=!-BobDobbs` hits only `-BobDobbs`). Applies to bowl crits, `trash`,
  `ignore_files`/`ignore_dirs` and `clean`; the `*_nocase` variants are
  unchanged.
- `++` inside a term ANDs substrings, `--` forbids a group;
  `!DEFAULT`/`!MALFORMED` are bowl markers, not crits.
- Orphan `.md` files (source removed via `remove_source`) sort as
  their own document when `.md` is in `ftype_sort`.

## The files that keep state

| File | Meaning |
|---|---|
| `INBOX-sort\sorting-proposals_INBOX-sort.ini` | suggested domain + identifier crits per unresolved file |
| `INBOX-sort\inbox-negatives_INBOX-sort.ini` | recorded rejections (`file = domain`) |
| `inbox.ini` | config: bowls, deterministic crits, settings |
| `inbox-<domain>.ini` | detail sort: `sourcedir = +domainsort\<domain>` + detail bowls |
| `jev.ini` | JEV `domain`/`category` questions (routing ruleset) |

## Rules of thumb

- `<domain>-negative` is permanent: a rejection removes that domain's
  bowls from crit matching (the next matching domain wins) and vetoes a
  JEV answer naming it — the file only moves via a different domain.
- `.csv`/`.txt` sources get a plain `.md` copy as markup — matched by
  content crits, never JEV-classified, no model cost.
- Bowl crits also steer the model: they merge into the JEV `[DOMAIN]`
  criteria at load (filename/content scopes kept), so an identifier
  written once works for both passes — and the rules dialog drops
  covered JEV terms on save.
- An asserted dir (`+domainsort\<domain>`) overrides a stored rejection
  for the same file — last human decision wins.
- Asserted files are rescan-exempt: the rescan never moves them; the
  detail sort and your hands do.
- The machine never edits the rulesets; proposals are merged by hand.
  (The app's ini editor writes the same sections you would in Notepad.)
- Sidecars (`.md`, `*_pdf2md.json`) always travel with their document.
