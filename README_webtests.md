# webtests

`webtests` measures local page-speed of a deployed site (e.g. a CMS running
in Docker) with repeated, throttled lab tests. It wraps `sitespeed.io` and
`lighthouse` via `npx` and writes versioned, comparable result folders.

Lab results are for diagnosis and regression detection only — real-user
(field) data decides priorities.

## Prerequisites

- Node.js LTS (`npx` on PATH for Lighthouse); Chrome for Testing is used
  by default. `sitespeed.io` is resolved via a `sitespeed.io` shim on
  PATH (e.g. after `npm i -g sitespeed.io`) or the newest npx-cache
  install — `npx` is only a last resort because `npm exec` can fail to
  spawn package bins on Windows and opens the POSIX shim instead.
- The site reachable at `BASE_URL`.
- The `throttle` connectivity engine (default) applies packet-level
  throttling via Linux `tc`/NET_ADMIN — run on the Linux host (or inside
  Docker with `--cap-add=NET_ADMIN`) with sudo rights. On other platforms
  use `--engine cdp` or `--engine none`, or run inside Docker.
- Keep the test machine constant between runs: same machine, browser
  version, throttle profile, cache state and CMS content.

## URLs file

One URL or path per line; `#` comments and blank lines are allowed.
Absolute `http(s)://` entries are used as-is, everything else is appended
to `BASE_URL`:

```text
# perf/urls.txt
/
/article/example
/search?q=test
https://staging.example.com/full-url
```

Cover the page types that matter: homepage, article/content, listing,
search results and one key user journey.

## CLI

```text
python -m wit_pytools.webtests run --urls perf/urls.txt \
    --base-url http://localhost:3000 --label baseline --runs 5 --profile cable

python -m wit_pytools.webtests compare perf-results/baseline perf-results/after-change
```

Environment fallbacks: `BASE_URL`, `RUNS` (default 5), `PROFILE`
(default `cable`), `LABEL`.

A batch runner with a configuration section is available:
`runners/webtests_runner.bat` (`MODE=run` for tests, `MODE=compare`
with `DIR_A`/`DIR_B` for diffs).

Results land in `<results-dir>/<label>/` (default `perf-results/<label>/`):

```text
perf-results/baseline/
  urls.txt            normalized absolute URLs (sitespeed.io input)
  sitespeed/          sitespeed.io output (video, visual metrics, raw data)
  lighthouse/         one JSON report per URL per run
  summary.json        per-page medians over all lighthouse runs
  summary.md          same as a markdown table

perf-results/         <- results root
  summary.md          aggregate across ALL run folders: one column per
  summary.json        label plus an avg column; regenerated after every run
```

`compare` prints a markdown table of medians and percentage deltas between
two result folders. `aggregate <results-dir>` rebuilds the cross-run
`summary.md`/`summary.json` at the results root without running tests —
one column per run label plus an average, so consecutive runs can be
compared at a glance.

### Options

- `--runs N` — sitespeed.io iterations per URL (default 5; compare medians,
  never single runs).
- `--lighthouse-runs N` — lighthouse audits per URL (default: same as
  `--runs`). Lighthouse uses simulated throttling; that is intentional.
- `--engine {throttle,cdp,none}` — browsertime connectivity engine.
- `--profile` — connectivity profile (`cable`, `4g`, `3g`, ...).
- `--chrome-flags` — default `--headless=new`; add `--no-sandbox` when
  running as root inside a container.
- `--skip-sitespeed` / `--skip-lighthouse` — run only one tool.
- `--skip-preflight` — skip the URL probe (default: each URL is fetched
  once first; unreachable ones are skipped with a warning so a single
  bad URL cannot waste a run).
- `--dry-run` — print the commands without executing them.

## Metrics recorded

LCP, FCP, CLS, TBT (lab proxy for INP — Lighthouse cannot measure INP),
TTFB, performance score, page weight and request count. sitespeed.io adds
video and visual metrics (SpeedIndex, VisualComplete) under `sitespeed/`.

## Rules for valid results

1. Always throttle the network; unthrottled runs track your bandwidth.
2. Use at least 5 runs per URL and compare medians.
3. Keep machine, browser, profile, cache state and CMS data constant
   between before/after runs.
4. Do not compare Lighthouse results across different machines.
5. If results are noisy, increase `--runs` or isolate the server.
6. A failing Lighthouse audit for one URL is skipped with a warning —
   check `summary.json` for pages with `runs: 0`.

## Python API

```python
from wit_pytools.webtests import load_urls, extract_metrics, summarize_runs
```

## Tests

```text
python -m pytest wit_pytools/tests/webtests_test.py
```

Tests are offline: subprocess calls are faked and a minimal Lighthouse
JSON fixture lives in `tests/webtests/lh_sample.json`.
