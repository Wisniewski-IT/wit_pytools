# Intent: `webtests`

## Package purpose

`webtests` measures local page-speed of a deployed site (e.g. a CMS in
Docker) through repeated, throttled lab tests, so developers can compare
results before and after a change.

## Concepts

- **URL list**: a text file with one URL or path per line; relative
  entries are resolved against `BASE_URL`.
- **Run**: one labelled execution producing a versioned result folder
  (`<results-dir>/<label>/`) with raw tool output and a `summary.json`
  of per-page metric medians.
- **Compare**: median deltas between two run folders.

## Configuration

CLI flags with environment fallbacks:

- `BASE_URL` / `--base-url` — site under test.
- `RUNS` / `--runs` — iterations per URL, default `5`.
- `PROFILE` / `--profile` — connectivity profile, default `cable`.
- `LABEL` / `--label` — result folder name.
- `--results-dir` — results root, default `perf-results`.
- `--engine` — browsertime connectivity engine, default `throttle`
  (needs Linux + NET_ADMIN).
- `--lighthouse-runs` — lighthouse audits per URL, default same as runs.

## Processing order

1. Load and normalize the URL list.
2. Run sitespeed.io once over all URLs with `RUNS` iterations.
3. Run Lighthouse `--only-categories=performance` per URL per run.
4. Extract LCP, FCP, CLS, TBT, TTFB, performance score, page weight and
   request count; compute per-page medians.
5. Write `summary.json` and `summary.md` into the run folder.

`compare` reads two `summary.json` files and prints median deltas.

## Safety and preservation

- Read-only against the tested site: GET page loads only.
- No credentials handled.
- Result folders are never deleted; rerunning a label overwrites its
  contents.

## Tests and verification

Offline pytest suite (`tests/webtests_test.py`) with a Lighthouse JSON
fixture; subprocess execution is faked.

## Non-goals and limitations

- Real-user monitoring (RUM/`web-vitals`) and CI gating (Lighthouse CI).
- Metric ingestion into Graphite/InfluxDB/Grafana.
- Parsing sitespeed.io raw output into the summary.

## Open items

- Confirm the final URL list and key user journey per CMS.
- Confirm throttle method per OS used by the team.
- Decide on performance budgets for later CI gating.
