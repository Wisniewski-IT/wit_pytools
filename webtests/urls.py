"""URL list handling for web performance tests."""

import re
import sys
import urllib.error
import urllib.request
from pathlib import Path
from urllib.parse import urlparse


_HTTP_SCHEMES = ("http", "https")
_URL_PREFIXES = ("http://", "https://")


def load_urls(path, base_url):
    """Read one URL or path per line; return absolute URLs.

    Blank lines and lines starting with '#' are skipped. Entries that are
    already absolute (http/https) are kept as-is; all other entries are
    appended to ``base_url``.
    """
    base = base_url.rstrip("/")
    parsed = urlparse(base)
    if parsed.scheme not in _HTTP_SCHEMES or not parsed.netloc:
        raise ValueError(f"base_url must be an absolute http(s) URL: {base_url!r}")

    urls = []
    for raw in Path(path).read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        if line.startswith(_URL_PREFIXES):
            urls.append(line)
        else:
            urls.append(f"{base}/{line.lstrip('/')}")
    if not urls:
        raise ValueError(f"no URLs found in {path}")
    return urls


def url_slug(url, max_length=60):
    """Deterministic filesystem-safe slug for a URL."""
    slug = re.sub(r"[^a-zA-Z0-9]+", "_", url).strip("_")
    return (slug[:max_length].strip("_")) or "index"


def check_urls(urls, timeout=10):
    """Probe each URL; return (reachable, unreachable).

    Redirects are followed; the final HTTP status decides. Unreachable
    entries are reported on stderr so they can be fixed before a run.
    """
    reachable, unreachable = [], []
    for url in urls:
        try:
            with urllib.request.urlopen(url, timeout=timeout) as response:
                response.read(1)
            reachable.append(url)
        except urllib.error.HTTPError as error:
            unreachable.append((url, error.code))
        except (urllib.error.URLError, OSError) as error:
            unreachable.append((url, getattr(error, "reason", error)))
    for url, reason in unreachable:
        print(f"warning: skipping {url} (preflight: {reason})", file=sys.stderr)
    return reachable, unreachable
