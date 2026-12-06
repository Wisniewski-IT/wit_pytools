# INBOX presort — flow diagram

Directories are the workflow states: `P:\INBOX` is intake, everything
below `P:\INBOX-sort` is machine or human placement. A file's location
tells you its state.

```text
                        external documents (Internet, scans)
                                       |
                                       v
+--------------------------------------------------------------------+
| P:\INBOX                        new — unprocessed intake           |
+--------------------------------------------------------------------+
                                       |
                     cinderellasort run (inbox.bat / app Run)
                                       |
          +----------------------------+----------------------------+
          |                                                         |
          v                                                         v
  0. PREFLIGHT                                            1. deterministic crits
     diff live H:\<domain> tree vs                           match_before_markup
     domain-structure snapshot;                              (filename ; existing .md)
     removed/renamed dirs -> STOP;                           domain crits only
     new dirs -> mirrored into                               (details = 2nd pass)     |
     <domain>\ (filing targets)                                     |
          |                                                         |
          |                                            +------------+------------+
          |                                            |                         |
          |                                            v                         v
          |                               2. DOCPREP markup            3. JEV classification
          |                                  for remaining                routing_question ->
          |                                  convertible files            +presort\<answer> bowl
          |                                            |                (confidence >= min)
          +--------------------------------------------+------------+------------+
                                                                   |
              +----------------------------------------------------+--------------------+
              |                        |                                         |
              v                        v                                         v
   +----------------------+   +----------------------+   +---------------------------+
   | <domain>[\<detail>]  |   | +presort\<domain>        |   | +domainsort                 | <-+
   | deterministic        |   | domain match — JEV or |   | needs a human decision    |   |
   | detail hit — direct  |   | deterministic,        |   | (eval queue)              |   |
   | decided, direct      |   | probabilistic,        |   |                           |   |
   |                      |   | pending check         |   |                           |   |
   +----------------------+   +----------------------+   +---------------------------+   |
                                              |                             |            |
                                              |  HUMAN                      |  HUMAN       |
                                              v                             v            |
                       file into <domain>\<detail>           <domain>\        asserted     |
                       (accept — manual only;                <domain>-negative\ rejected   |
                        dirs mirrored by preflight)          (dirs auto-created)           |
                                              ^                             |            |
                                              |              eval_rescan every run       |
                                              |              (include_asserted=False)    |
                                              |                             |            |
                                              |      +----------------------+-------+    |
                                              |      |                              |    |
                                              |      v                              v    |
                                              |  asserted: untouched —      rejected:   |
                                              |  detailed-filing input,     ledger +    |
                                              |  moved only by detail       return to   |
                                              |  sort or by hand            INBOX ------+
                                              |                   |      unresolved:    |
                                              |                   |      stay +         |
                                              |                   |      proposal       |
                                              |                   |      (domain +      |
                                              |                   |       id crits)     |
                                              |                   |          |          |
                                              +-------------------+----------+          |
                                                                  |                     |
                        detail sort (per domain, same run --------+                     |
                        or "Apply Rules" in the app)              v                     |
                                       |                  <domain>\<detail> or stays    |
          +----------------------------+----------------------------+                 |
          |                                                         |                 |
          v                                                         v                 |
  inbox-<domain>.ini                                   staging/asserted stay:         |
  sourcedir = +domainsort\<domain>                     no detail match                |
  targetdir = INBOX-sort\<domain>                      -> write crits or file by hand |
          |                                                                           |
          v                                                                           |
   <domain>\<detail>  decided — deterministic detail bowls                            |

   generated state files:
     INBOX-sort\sorting-proposals_INBOX-sort.ini  -> merge manually into
                                                    BOWLS_INBOX / jev.ini
     INBOX-sort\inbox-negatives_INBOX-sort.ini    -> recorded rejections
                                                    (file can never match
                                                    that domain again)
```

## States at a glance

| Location | Meaning | Who puts it there |
|---|---|---|
| `P:\INBOX` | new, unprocessed | you / download |
| `<domain>[\<detail>]` | deterministic match — decided, final | run |
| `+presort\<domain>` | domain match — JEV/deterministic, pending filing | run |
| `+domainsort` | couldn't be routed | run |
| `+domainsort\<domain>` | asserted domain — detailed-filing input | you |
| `+domainsort\<domain>-negative` | rejected domain | you |
| `<domain>\<detail>` | accepted — your final filing | you (manual only) |

Notes:

- Deterministic crits are decisions: a hit goes **directly** into
  `<domain>[\<detail>]` — no review step. Detail crits live in
  `inbox-<domain>.ini` (second pass on the asserted lane), domain crits
  in `inbox.ini`.
- JEV is probabilistic: a `domain` answer routes to the
  `+presort\<domain>` staging bowl (`[JEV] staging=+presort`) and stays
  there until you file it. Domain-level deterministic crits land there
  too — only *detail* crits go straight to `<domain>\<detail>`.
- `+presort\` is not rescanned; files stay until you act.
- `+domainsort\<domain>` asserted files are **exempt** from the eval
  rescan (`include_asserted=False`) — they are the input of the detail
  sort, which files them into `<domain>\<detail>` per
  `inbox-<domain>.ini` `[BOWLS_INBOX]`; unmatched files stay for more
  crits or a manual move.
- Matching is case-insensitive by default; a `!`-prefixed crit is
  case-sensitive.
- Negative entries block the domain permanently per file — its bowls
  are skipped during crit matching and a JEV answer naming it is
  vetoed, but a different matching domain still routes the file; a
  later positive assertion in `+domainsort\<domain>` wins.
- Eval rescan order: deterministic crits first (a certain match skips
  the re-classification call and overrides stale `domain:` frontmatter),
  the JEV answer as fallback.
- Proposals suggest the asserted/JEV domain + identifier crits
  (account/customer/invoice numbers found in the markup), not document
  types.
