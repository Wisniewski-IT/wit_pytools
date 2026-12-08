"""Local web performance testing via sitespeed.io and Lighthouse."""

from .report import compare_summaries, extract_metrics, summarize_runs
from .urls import load_urls, url_slug

__all__ = [
    "compare_summaries",
    "extract_metrics",
    "load_urls",
    "summarize_runs",
    "url_slug",
]
