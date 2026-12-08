# webtests — open items

## General

- Confirm the final URL list and key user journey per CMS under test.
- Confirm the throttle method for each OS the team uses (`throttle`
  needs Linux + NET_ADMIN; `cdp`/`none` elsewhere or in Docker).
- Choose a results storage location (git-ignored folder vs shared storage).
- Decide on budgets (LCP, TBT, page weight) for later CI gating.
- Optional: scheduled runs against staging with Graphite/InfluxDB +
  Grafana trend export.
