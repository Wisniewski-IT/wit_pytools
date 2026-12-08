import json
import os
import sys
from pathlib import Path

import pytest

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "../..")))

from wit_pytools.webtests import (
    compare_summaries,
    extract_metrics,
    load_urls,
    summarize_runs,
    url_slug,
)
from wit_pytools.webtests.__main__ import main
from wit_pytools.webtests.report import build_summary, write_summary
from wit_pytools.webtests.runner import (
    ToolMissingError,
    build_lighthouse_command,
    build_sitespeed_command,
    find_npx,
    find_sitespeed,
    format_command,
)

FIXTURE = Path(__file__).parent / "webtests" / "lh_sample.json"


def test_load_urls_absolute_and_relative(tmp_path):
    urls_file = tmp_path / "urls.txt"
    urls_file.write_text(
        "# comment\n\n/\n/article/one\nhttps://other.test/x\n",
        encoding="utf-8",
    )
    urls = load_urls(urls_file, "http://localhost:3000")
    assert urls == [
        "http://localhost:3000/",
        "http://localhost:3000/article/one",
        "https://other.test/x",
    ]


def test_load_urls_base_path_prefix(tmp_path):
    urls_file = tmp_path / "urls.txt"
    urls_file.write_text("search?q=1\n", encoding="utf-8")
    urls = load_urls(urls_file, "http://localhost:3000/cms")
    assert urls == ["http://localhost:3000/cms/search?q=1"]


def test_load_urls_rejects_bad_base(tmp_path):
    urls_file = tmp_path / "urls.txt"
    urls_file.write_text("/\n", encoding="utf-8")
    with pytest.raises(ValueError):
        load_urls(urls_file, "localhost:3000")


def test_load_urls_empty(tmp_path):
    urls_file = tmp_path / "urls.txt"
    urls_file.write_text("# only comments\n\n", encoding="utf-8")
    with pytest.raises(ValueError):
        load_urls(urls_file, "http://localhost:3000")


def test_url_slug():
    assert url_slug("http://localhost:3000/") == "http_localhost_3000"
    assert url_slug("http://localhost:3000/a b/") == "http_localhost_3000_a_b"
    assert url_slug("") == "index"


def test_extract_metrics_fixture():
    metrics = extract_metrics(FIXTURE)
    assert metrics["performance_score"] == pytest.approx(0.87)
    assert metrics["lcp_ms"] == pytest.approx(2100.5)
    assert metrics["cls"] == pytest.approx(0.05)
    assert metrics["requests"] == 3.0
    assert "fcp_ms" in metrics and "tbt_ms" in metrics and "ttfb_ms" in metrics
    assert "page_weight_bytes" in metrics


def test_summarize_runs_median():
    runs = [
        {"lcp_ms": 100.0, "cls": 0.1},
        {"lcp_ms": 300.0, "cls": 0.3},
        {"lcp_ms": 200.0},
    ]
    summary = summarize_runs(runs)
    assert summary["lcp_ms"]["median"] == 200.0
    assert summary["lcp_ms"]["values"] == [100.0, 300.0, 200.0]
    assert summary["cls"]["median"] == pytest.approx(0.2)
    assert "tbt_ms" not in summary


def test_compare_summaries():
    def page(url, lcp):
        return {"url": url, "runs": 1, "metrics": {"lcp_ms": {"median": lcp, "values": [lcp]}}}

    summary_a = build_summary(
        label="baseline", base_url="http://x", runs=5, profile="cable",
        engine="throttle", pages={"p": page("http://x/", 2000.0)},
    )
    summary_b = build_summary(
        label="after", base_url="http://x", runs=5, profile="cable",
        engine="throttle", pages={"p": page("http://x/", 1000.0)},
    )
    text, rows = compare_summaries(summary_a, summary_b)
    assert "lcp_ms" in text and "-50.0%" in text
    assert rows[0]["delta_pct"] == pytest.approx(-50.0)


def test_write_summary_roundtrip(tmp_path):
    summary = build_summary(
        label="l", base_url="http://x", runs=1, profile="cable",
        engine="throttle", pages={},
    )
    path = write_summary(summary, tmp_path)
    assert json.loads(path.read_text(encoding="utf-8"))["label"] == "l"
    assert (tmp_path / "summary.md").exists()


def test_build_commands():
    ss = build_sitespeed_command(
        ["npx", "sitespeed.io"], "urls.txt", "out/sitespeed",
        runs=5, profile="cable", engine="throttle",
    )
    assert "sitespeed.io" in ss and "--browsertime.iterations" in ss
    assert "throttle" in ss and "cable" in ss

    lh = build_lighthouse_command("npx", "http://x/", "out/lh.json")
    assert "lighthouse" in lh and "--only-categories=performance" in lh
    assert any(a.startswith("--output-path=") for a in lh)


def test_format_command_quotes_url():
    out = format_command(["npx", "lighthouse", "http://x/?a=1&b=2"])
    assert "http://x/?a=1&b=2" in out
    assert ("'" in out) or ('"' in out)  # quoted for shell safety


def test_find_npx_missing(monkeypatch):
    monkeypatch.setattr("shutil.which", lambda name: None)
    with pytest.raises(ToolMissingError):
        find_npx()


def test_find_sitespeed_prefers_path(monkeypatch):
    monkeypatch.setattr("shutil.which", lambda name: "C:/bin/sitespeed.io.cmd" if "sitespeed" in name else None)
    monkeypatch.setattr("wit_pytools.webtests.runner._npx_bin_dirs", lambda: [])
    assert find_sitespeed() == ["C:/bin/sitespeed.io.cmd"]


def test_find_sitespeed_npx_cache_fallback(monkeypatch, tmp_path):
    monkeypatch.setattr("shutil.which", lambda name: None)
    bin_dir = tmp_path / "hash" / "node_modules" / ".bin"
    bin_dir.mkdir(parents=True)
    shim = bin_dir / ("sitespeed.io.cmd" if os.name == "nt" else "sitespeed.io")
    shim.write_text("shim", encoding="utf-8")
    monkeypatch.setattr("wit_pytools.webtests.runner._npx_bin_dirs", lambda: [bin_dir])
    assert find_sitespeed() == [str(shim)]


def test_find_sitespeed_none(monkeypatch):
    monkeypatch.setattr("shutil.which", lambda name: None)
    monkeypatch.setattr("wit_pytools.webtests.runner._npx_bin_dirs", lambda: [])
    assert find_sitespeed() is None


def test_check_urls_filters_unreachable(monkeypatch):
    import urllib.error

    from wit_pytools.webtests.urls import check_urls

    class FakeResponse:
        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False

        def read(self, n):
            return b"x"

    def fake_urlopen(url, timeout=0):
        if "bad" in url:
            raise urllib.error.HTTPError(url, 404, "nf", {}, None)
        return FakeResponse()

    monkeypatch.setattr("urllib.request.urlopen", fake_urlopen)
    reachable, unreachable = check_urls(["http://x/ok", "http://x/bad"])
    assert reachable == ["http://x/ok"]
    assert unreachable == [("http://x/bad", 404)]


def _fake_run_command(cmd, **kwargs):
    """Write a lighthouse JSON for each lighthouse invocation."""
    if "lighthouse" in cmd:
        out_arg = [a.split("=", 1)[1] for a in cmd if a.startswith("--output-path=")][0]
        out = Path(out_arg)
        out.parent.mkdir(parents=True, exist_ok=True)
        data = json.loads(FIXTURE.read_text(encoding="utf-8"))
        # vary lcp per run index for median check: 1000, 1500, 2000, ...
        run_index = int(out.stem.rsplit("-", 1)[1])
        data["audits"]["largest-contentful-paint"]["numericValue"] = (
            1000.0 + (run_index - 1) * 500.0
        )
        out.write_text(json.dumps(data), encoding="utf-8")
    return 0


def test_run_end_to_end(monkeypatch, tmp_path):
    urls_file = tmp_path / "urls.txt"
    urls_file.write_text("/\n/a\n", encoding="utf-8")
    out_root = tmp_path / "results"

    monkeypatch.setattr("wit_pytools.webtests.__main__.run_command", _fake_run_command)
    monkeypatch.setattr("wit_pytools.webtests.__main__.find_npx", lambda: "npx")
    monkeypatch.setattr(
        "wit_pytools.webtests.__main__.check_urls", lambda urls: (urls, [])
    )

    rc = main([
        "run",
        "--urls", str(urls_file),
        "--base-url", "http://localhost:3000",
        "--label", "test",
        "--results-dir", str(out_root),
        "--runs", "3",
        "--skip-sitespeed",
    ])
    assert rc == 0

    summary_path = out_root / "test" / "summary.json"
    summary = json.loads(summary_path.read_text(encoding="utf-8"))
    assert set(summary["pages"]) == {"http_localhost_3000", "http_localhost_3000_a"}
    page = summary["pages"]["http_localhost_3000"]
    assert page["runs"] == 3
    assert page["metrics"]["lcp_ms"]["median"] == pytest.approx(1500.0)
    assert page["metrics"]["requests"]["median"] == 3.0
    assert (out_root / "test" / "summary.md").exists()
    # normalized urls file was written for sitespeed even when skipped
    assert (out_root / "test" / "urls.txt").exists()
    # aggregate across runs was regenerated at the results root
    agg = (out_root / "summary.md").read_text(encoding="utf-8")
    assert "| test | avg |" in agg
    assert "http_localhost_3000" in agg


def test_run_dry_run(monkeypatch, tmp_path):
    urls_file = tmp_path / "urls.txt"
    urls_file.write_text("/\n", encoding="utf-8")

    # dry-run still calls run_command with dry_run=True; spy on it instead
    calls = []
    monkeypatch.setattr(
        "wit_pytools.webtests.__main__.run_command",
        lambda cmd, **kw: calls.append(cmd) or 0,
    )
    rc = main([
        "run", "--urls", str(urls_file), "--base-url", "http://localhost:3000",
        "--label", "dry", "--results-dir", str(tmp_path / "r"),
        "--runs", "2", "--dry-run",
    ])
    assert rc == 0
    assert calls  # sitespeed + 2 lighthouse commands printed via run_command
    assert not (tmp_path / "r").exists()


def test_aggregate_runs_multiple_labels(tmp_path):
    from wit_pytools.webtests.report import aggregate_runs

    for label, lcp in (("baseline", 2000.0), ("after", 1000.0)):
        run_dir = tmp_path / label
        run_dir.mkdir()
        summary = build_summary(
            label=label, base_url="http://x", runs=1, profile="cable",
            engine="throttle",
            pages={"p": {"url": "http://x/", "runs": 1,
                         "metrics": {"lcp_ms": {"median": lcp, "values": [lcp]}}}},
        )
        (run_dir / "summary.json").write_text(json.dumps(summary), encoding="utf-8")

    aggregate = aggregate_runs(tmp_path)
    # same-second timestamps tie -> deterministic label order
    assert [r["label"] for r in aggregate["runs"]] == ["after", "baseline"]
    metrics = aggregate["pages"]["p"]["metrics"]["lcp_ms"]
    assert metrics["runs"] == {"baseline": 2000.0, "after": 1000.0}
    assert metrics["avg"] == pytest.approx(1500.0)

    md = (tmp_path / "summary.md").read_text(encoding="utf-8")
    assert "| after | baseline | avg |" in md
    assert "2000" in md and "1000" in md and "1500" in md


def test_run_requires_base_url(tmp_path):
    urls_file = tmp_path / "urls.txt"
    urls_file.write_text("/\n", encoding="utf-8")
    monkeypatch_env = pytest.MonkeyPatch()
    monkeypatch_env.delenv("BASE_URL", raising=False)
    try:
        rc = main(["run", "--urls", str(urls_file), "--results-dir", str(tmp_path / "r")])
        assert rc == 2
    finally:
        monkeypatch_env.undo()
