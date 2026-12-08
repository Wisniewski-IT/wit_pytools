"""Metric extraction, median summaries and run comparison."""

import json
import statistics
from datetime import datetime, timezone
from pathlib import Path


# lighthouse audit paths -> summary metric name
AUDIT_METRICS = {
    "performance_score": ("categories", "performance", "score"),
    "lcp_ms": ("audits", "largest-contentful-paint", "numericValue"),
    "fcp_ms": ("audits", "first-contentful-paint", "numericValue"),
    "cls": ("audits", "cumulative-layout-shift", "numericValue"),
    "tbt_ms": ("audits", "total-blocking-time", "numericValue"),
    "ttfb_ms": ("audits", "server-response-time", "numericValue"),
    "page_weight_bytes": ("audits", "total-byte-weight", "numericValue"),
}

METRIC_ORDER = [
    "performance_score",
    "lcp_ms",
    "fcp_ms",
    "cls",
    "tbt_ms",
    "ttfb_ms",
    "page_weight_bytes",
    "requests",
]


def _dig(data, path):
    node = data
    for key in path:
        if not isinstance(node, dict):
            return None
        node = node.get(key)
    return node


def extract_metrics(lhr_path):
    """Extract the tracked metrics from one Lighthouse JSON report."""
    data = json.loads(Path(lhr_path).read_text(encoding="utf-8"))
    metrics = {}
    for name, audit_path in AUDIT_METRICS.items():
        value = _dig(data, audit_path)
        if isinstance(value, (int, float)):
            metrics[name] = float(value)
    requests = _dig(data, ("audits", "network-requests", "details", "items"))
    if isinstance(requests, list):
        metrics["requests"] = float(len(requests))
    return metrics


def summarize_runs(run_metrics):
    """Median per metric over a list of per-run metric dicts."""
    summary = {}
    for name in METRIC_ORDER:
        values = [m[name] for m in run_metrics if name in m]
        if values:
            summary[name] = {
                "median": statistics.median(values),
                "values": values,
            }
    return summary


def build_summary(
    *,
    label,
    base_url,
    runs,
    profile,
    engine,
    pages,
):
    """Assemble the summary dict written to summary.json."""
    return {
        "label": label,
        "base_url": base_url,
        "generated": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "config": {"runs": runs, "profile": profile, "engine": engine},
        "pages": pages,
    }


def write_summary(summary, out_dir):
    """Write summary.json and summary.md into out_dir."""
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / "summary.json").write_text(
        json.dumps(summary, indent=2) + "\n", encoding="utf-8"
    )
    (out_dir / "summary.md").write_text(render_summary_markdown(summary), encoding="utf-8")
    return out_dir / "summary.json"


def _format_value(metric, value):
    if metric == "performance_score":
        return f"{value:.0f}"
    if metric == "cls":
        return f"{value:.3f}"
    if metric in ("page_weight_bytes",):
        return f"{value / 1_000_000:.2f} MB"
    return f"{value:.0f}"


def render_summary_markdown(summary):
    """Markdown table: one row per page, columns per metric."""
    lines = [
        f"# Web test summary: {summary.get('label', '')}",
        "",
        f"- base_url: `{summary.get('base_url', '')}`",
        f"- generated: {summary.get('generated', '')}",
        f"- config: `{json.dumps(summary.get('config', {}), sort_keys=True)}`",
        "",
        "| page | " + " | ".join(METRIC_ORDER) + " |",
        "|" + "---|" * (len(METRIC_ORDER) + 1),
    ]
    for slug, page in summary.get("pages", {}).items():
        cells = [slug]
        for metric in METRIC_ORDER:
            entry = page.get("metrics", {}).get(metric)
            cells.append(
                _format_value(metric, entry["median"]) if entry else "-"
            )
        lines.append("| " + " | ".join(cells) + " |")
    return "\n".join(lines) + "\n"


def _page_key(page):
    return page.get("url") or ""


def compare_summaries(summary_a, summary_b):
    """Markdown comparison of two summary dicts; returns (text, rows).

    ``rows`` is a list of dicts for programmatic use; ``text`` is the
    rendered markdown table.
    """
    pages_b = {_page_key(p): (slug, p) for slug, p in summary_b.get("pages", {}).items()}
    rows = []
    for slug_a, page_a in summary_a.get("pages", {}).items():
        match = pages_b.get(_page_key(page_a))
        slug_b, page_b = match if match else (slug_a, {"metrics": {}})
        for metric in METRIC_ORDER:
            a = page_a.get("metrics", {}).get(metric, {}).get("median")
            b = page_b.get("metrics", {}).get(metric, {}).get("median")
            if a is None and b is None:
                continue
            delta = None
            if a is not None and b is not None and a != 0:
                delta = (b - a) / abs(a) * 100
            rows.append(
                {
                    "page": slug_a,
                    "url": _page_key(page_a),
                    "metric": metric,
                    "a": a,
                    "b": b,
                    "delta_pct": delta,
                }
            )

    lines = [
        "| page | metric | "
        f"{summary_a.get('label', 'A')} | {summary_b.get('label', 'B')} | delta |",
        "|---|---|---|---|---|",
    ]
    for row in rows:
        a = _format_value(row["metric"], row["a"]) if row["a"] is not None else "-"
        b = _format_value(row["metric"], row["b"]) if row["b"] is not None else "-"
        delta = f"{row['delta_pct']:+.1f}%" if row["delta_pct"] is not None else "-"
        lines.append(
            f"| {row['page']} | {row['metric']} | {a} | {b} | {delta} |"
        )
    return "\n".join(lines) + "\n", rows


def load_summary(path):
    """Load a summary.json file."""
    return json.loads(Path(path).read_text(encoding="utf-8"))


def aggregate_runs(results_dir):
    """Aggregate every <results_dir>/<label>/summary.json into root files.

    Returns the aggregate dict. Writes ``summary.md`` and ``summary.json``
    into ``results_dir`` itself: one column per run label plus an average
    across all runs, so consecutive runs can be compared.
    """
    results_dir = Path(results_dir)
    runs = []
    for path in results_dir.glob("*/summary.json"):
        try:
            summary = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        runs.append(
            {
                "label": summary.get("label") or path.parent.name,
                "generated": summary.get("generated", ""),
                "summary": summary,
            }
        )
    runs.sort(key=lambda run: (run["generated"], run["label"]))

    # union of pages in first-seen order
    pages = {}
    for run in runs:
        for slug, page in run["summary"].get("pages", {}).items():
            entry = pages.setdefault(slug, {"url": page.get("url", ""), "runs": {}})
            entry["runs"][run["label"]] = page.get("metrics", {})

    aggregate_pages = {}
    for slug, entry in pages.items():
        metrics = {}
        for metric in METRIC_ORDER:
            per_run = {
                label: m[metric]["median"]
                for label, m in entry["runs"].items()
                if metric in m and "median" in m[metric]
            }
            if per_run:
                metrics[metric] = {
                    "runs": per_run,
                    "avg": sum(per_run.values()) / len(per_run),
                }
        aggregate_pages[slug] = {"url": entry["url"], "metrics": metrics}

    aggregate = {
        "results_dir": str(results_dir),
        "generated": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "runs": [{"label": r["label"], "generated": r["generated"]} for r in runs],
        "pages": aggregate_pages,
    }

    labels = [r["label"] for r in runs]
    lines = [
        "# Web test aggregate",
        "",
        f"- results_dir: `{results_dir}`",
        f"- generated: {aggregate['generated']}",
        f"- runs ({len(labels)}): {', '.join(labels) if labels else '-'}",
        "",
        "| page | metric | " + " | ".join(labels + ["avg"]) + " |",
        "|" + "---|" * (len(labels) + 3),
    ]
    for slug, page in aggregate_pages.items():
        for metric in METRIC_ORDER:
            entry = page["metrics"].get(metric)
            if not entry:
                continue
            cells = [slug, metric]
            for label in labels:
                value = entry["runs"].get(label)
                cells.append(_format_value(metric, value) if value is not None else "-")
            cells.append(_format_value(metric, entry["avg"]))
            lines.append("| " + " | ".join(cells) + " |")
    markdown = "\n".join(lines) + "\n"

    results_dir.mkdir(parents=True, exist_ok=True)
    (results_dir / "summary.json").write_text(
        json.dumps(aggregate, indent=2) + "\n", encoding="utf-8"
    )
    (results_dir / "summary.md").write_text(markdown, encoding="utf-8")
    return aggregate
