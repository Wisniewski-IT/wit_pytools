"""Preflight checks on publishable content (local scan, no API calls)."""

import re
from pathlib import Path

from .config import PayloadConfigError
from .meta import extract_meta, strip_front_matter
from .scan import scan_repo

# fenced code blocks: ``` or ~~~ marker with up to 3 leading spaces
FENCE_RE = re.compile(r"^[ \t]{0,3}(`{3,}|~{3,})")

# inline code spans: `x` or ``x`y`` — matched backtick pairs
INLINE_CODE_RE = re.compile(r"(`+)(.+?)\1")

# standard html element names — custom elements like <witSpace/>
# (payload block modules) are not html and never flag
HTML_TAGS = frozenset(
    "a abbr address area article aside audio b base bdi bdo blockquote "
    "body br button canvas caption cite code col colgroup data datalist "
    "dd del details dfn dialog div dl dt em embed fieldset figcaption "
    "figure footer form h1 h2 h3 h4 h5 h6 head header hgroup hr html i "
    "iframe input ins kbd label legend li link main map mark math "
    "menu meta meter nav noscript object ol optgroup option output p "
    "picture pre progress q rp rt ruby s samp script search section "
    "select slot small span strong style sub summary sup svg "
    "table tbody td template textarea tfoot th thead time title tr "
    "track u ul var video wbr".split()
)

# tag candidates, comments and named entities (autolinks excluded)
TAG_RE = re.compile(r"</?([a-zA-Z][a-zA-Z0-9-]*)(?:\s[^<>]*)?/?>")
COMMENT_RE = re.compile(r"<!--")
ENTITY_RE = re.compile(r"&[a-zA-Z][a-zA-Z0-9]+;")

# image tags are owned by the image input pipeline: payloadtools validates
# local/external references, uploads arr-managed bytes and arr sanitizes or
# normalizes the markup. Keeping them here would reject the sanctioned image
# path before that pipeline can produce its actionable file/line errors.
IMAGE_PIPELINE_TAGS = frozenset({"img", "picture", "source"})

# git conflict markers at column zero; leading whitespace means literal text
MERGE_MARKER_RE = re.compile(r"^(?:<{7}|\|{7}|={7}|>{7})(?:\s.*)?$")
SKIP_DIRS = frozenset({".git", "__pycache__", "node_modules"})


def find_merge_markers(text):
    """Return (lineno, line) for each unresolved merge marker line."""
    return [
        (lineno, line.strip())
        for lineno, line in enumerate(text.split("\n"), start=1)
        if MERGE_MARKER_RE.match(line)
    ]


def _input_files(root):
    """Yield explicit files or candidate files below a directory root."""
    if root.is_symlink():
        return
    if root.is_file():
        yield root
        return
    for path in sorted(root.rglob("*")):
        if not path.is_file() or path.is_symlink():
            continue
        relparts = path.relative_to(root).parts
        if any(part in SKIP_DIRS for part in relparts):
            continue
        yield path


def _merge_marker_file_findings(path):
    """Read one non-binary file and return its merge marker findings."""
    try:
        with path.open("rb") as file:
            if b"\0" in file.read(4096):
                return []
        text = path.read_text(encoding="utf-8", errors="replace")
    except OSError as error:
        raise PayloadConfigError(f"Cannot read {path.name}: {error}") from error
    return find_merge_markers(text)


def check_merge_markers(config, extra_roots=()):
    """(display path, lineno, line) findings in content and extra inputs."""
    findings = []
    for path in _input_files(config.repo):
        relpath = path.relative_to(config.repo).as_posix()
        findings += [
            (relpath, lineno, line)
            for lineno, line in _merge_marker_file_findings(path)
        ]
    for root_text in extra_roots or ():
        root = Path(root_text)
        if not root.exists():
            raise PayloadConfigError(f"Missing preflight input: {root_text}")
        prefix = root.as_posix().rstrip("/")
        for path in _input_files(root):
            if root.is_file():
                display = prefix
            else:
                display = (
                    f"{prefix}/{path.relative_to(root).as_posix()}"
                )
            findings += [
                (display, lineno, line)
                for lineno, line in _merge_marker_file_findings(path)
            ]
    return findings


def line_has_html(line):
    """True when the line contains a real html tag, comment or entity."""
    if COMMENT_RE.search(line) or ENTITY_RE.search(line):
        return True
    return any(
        match.group(1).lower() in HTML_TAGS - IMAGE_PIPELINE_TAGS
        for match in TAG_RE.finditer(line)
    )


def find_html_outside_code(text):
    """Return (lineno, line) for each line with HTML outside code blocks."""
    findings = []
    fence = None
    for lineno, line in enumerate(text.split("\n"), start=1):
        marker = FENCE_RE.match(line)
        if marker:
            marker = marker.group(1)
            if fence is None:
                fence = marker
            elif marker[0] == fence[0] and len(marker) >= len(fence):
                fence = None
            continue
        if fence is not None:
            continue
        if line_has_html(INLINE_CODE_RE.sub("", line)):
            findings.append((lineno, line.strip()))
    return findings


def check_publishable_html(config):
    """(relpath, lineno, line) findings across publishable webtext files."""
    findings = []
    for entry in scan_repo(config):
        if not entry.publishable:
            continue
        try:
            text = entry.path.read_text(encoding="utf-8")
        except OSError as error:
            raise PayloadConfigError(
                f"Cannot read {entry.relpath}: {error}"
            ) from error
        if extract_meta(text, entry.path.parent).get("template") == "slide":
            continue  # slide decks (reveal.js) legitimately embed html
        stripped = strip_front_matter(text)
        offset = text.count("\n") - stripped.count("\n")
        findings += [
            (entry.relpath, lineno + offset, line)
            for lineno, line in find_html_outside_code(stripped)
        ]
    return findings
