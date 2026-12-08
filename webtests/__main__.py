"""Command-line entry point for webtests."""

import argparse
import os
import sys
from pathlib import Path

from .report import (
    build_summary,
    compare_summaries,
    extract_metrics,
    load_summary,
    summarize_runs,
    write_summary,
)
from .runner import ToolMissingError, build_lighthouse_command, build_sitespeed_command, find_npx, run_command
from .urls import load_urls, url_slug


def _env(name, default=None):
    return os.environ.get(name, default)


def _run(args):
    base_url = args.base_url or _env("BASE_URL")
    if not base_url:
        print("error: --base-url or BASE_URL env var is required", file=sys.stderr)
        return 2
    label = args.label or _env("LABEL") or "run"
    runs = args.runs if args.runs is not None else int(_env("RUNS", "5"))
    profile = args.profile or _env("PROFILE", "cable")
    engine = args.engine
    results_dir = Path(args.results_dir)
    out_dir = results_dir / label

    urls = load_urls(args.urls, base_url)
    npx = None if args.dry_run else find_npx()

    # normalized absolute URL list for sitespeed.io
    sitespeed_urls = out_dir / "urls.txt"
    if not args.dry_run:
        sitespeed_urls.parent.mkdir(parents=True, exist_ok=True)
        sitespeed_urls.write_text("\n".join(urls) + "\n", encoding="utf-8")

    commands = []
    if not args.skip_sitespeed:
        commands.append(
            build_sitespeed_command(
                npx or "npx",
                sitespeed_urls,
                out_dir / "sitespeed",
                runs=runs,
                profile=profile,
                engine=engine,
                browser=args.browser,
            )
        )

    lh_dir = out_dir / "lighthouse"
    lighthouse_runs = args.lighthouse_runs or runs
    lh_outputs = []
    if not args.skip_lighthouse:
        for url in urls:
            slug = url_slug(url)
            for i in range(lighthouse_runs):
                output = lh_dir / f"{slug}-{i + 1}.json"
                lh_outputs.append((url, slug, output))
                commands.append(
                    build_lighthouse_command(
                        npx or "npx",
                        url,
                        output,
                        chrome_flags=args.chrome_flags,
                    )
                )

    if not args.dry_run and lh_outputs:
        lh_dir.mkdir(parents=True, exist_ok=True)

    for cmd in commands:
        run_command(cmd, dry_run=args.dry_run)

    if args.dry_run:
        print(f"[dry-run] results would go to {out_dir}")
        return 0

    per_page = {}
    for url, slug, output in lh_outputs:
        per_page.setdefault(slug, {"url": url, "files": []})["files"].append(output)

    pages = {}
    for slug, entry in per_page.items():
        run_metrics = []
        for output in entry["files"]:
            if output.exists():
                try:
                    run_metrics.append(extract_metrics(output))
                except (OSError, ValueError) as error:
                    print(f"warning: skipping {output}: {error}", file=sys.stderr)
        pages[slug] = {
            "url": entry["url"],
            "runs": len(run_metrics),
            "metrics": summarize_runs(run_metrics),
        }

    summary = build_summary(
        label=label,
        base_url=base_url,
        runs=runs,
        profile=profile,
        engine=engine,
        pages=pages,
    )
    path = write_summary(summary, out_dir)
    print(f"Results saved to {out_dir}")
    print(f"Summary: {path}")
    return 0


def _compare(args):
    try:
        summary_a = load_summary(args.dir_a)
        summary_b = load_summary(args.dir_b)
    except (OSError, ValueError) as error:
        print(f"error: {error}", file=sys.stderr)
        return 2
    text, _ = compare_summaries(summary_a, summary_b)
    print(text)
    return 0


def main(argv=None):
    parser = argparse.ArgumentParser(
        prog="python -m wit_pytools.webtests",
        description="Local web performance tests via sitespeed.io and Lighthouse.",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    run_parser = sub.add_parser("run", help="run throttled performance tests")
    run_parser.add_argument("--urls", required=True, help="file with one URL/path per line")
    run_parser.add_argument("--base-url", help="override BASE_URL env var")
    run_parser.add_argument("--label", help="run label; override LABEL env var")
    run_parser.add_argument("--results-dir", default="perf-results", help="results root (default: perf-results)")
    run_parser.add_argument("--runs", type=int, help="iterations per URL; override RUNS env var (default 5)")
    run_parser.add_argument("--lighthouse-runs", type=int, help="lighthouse audits per URL (default: same as --runs)")
    run_parser.add_argument("--profile", help="connectivity profile; override PROFILE env var (default cable)")
    run_parser.add_argument("--engine", default="throttle", choices=("throttle", "cdp", "none"),
                            help="browsertime connectivity engine (default throttle; needs Linux+NET_ADMIN)")
    run_parser.add_argument("--browser", default="chrome")
    run_parser.add_argument("--chrome-flags", default="--headless=new")
    run_parser.add_argument("--skip-sitespeed", action="store_true")
    run_parser.add_argument("--skip-lighthouse", action="store_true")
    run_parser.add_argument("--dry-run", action="store_true", help="print commands without executing")
    run_parser.set_defaults(func=_run)

    cmp_parser = sub.add_parser("compare", help="compare two result folders")
    cmp_parser.add_argument("dir_a")
    cmp_parser.add_argument("dir_b")
    cmp_parser.set_defaults(func=_compare)

    args = parser.parse_args(argv)
    try:
        return args.func(args)
    except ToolMissingError as error:
        print(error, file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
