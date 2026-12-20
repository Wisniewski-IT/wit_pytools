"""Media reference rewriting: sha256 dedup and upload via the Payload API."""

import hashlib
import mimetypes
import re
from pathlib import Path

from .links import split_target
from .multipart import (
    IMAGE_UPLOAD_REQUEST_LIMIT_BYTES,
    media_multipart_size,
    media_payload_json,
)

IMAGE_RE = re.compile(r"!\[([^\]]*)\]\(([^)]+)\)")
HTML_TAG_RE = re.compile(
    r"<(img|picture|source|video|section|div)\b[^>]*>", re.IGNORECASE
)
HTML_IMAGE_ATTR_RE = re.compile(
    r"(?:^|\s)(src|srcset|poster|data-background-image|"
    r"data-background-video)\s*=\s*(\"([^\"]*)\"|'([^']*)'|([^\s>]+))",
    re.IGNORECASE,
)
CSS_URL_RE = re.compile(
    r"url\(\s*(?:\"([^\"]*)\"|'([^']*)'|([^)\"'\s]+))\s*\)",
    re.IGNORECASE,
)
SCHEME_RE = re.compile(r"^[a-zA-Z][a-zA-Z0-9+.-]*:")

CONTENT_IMAGE_EXTENSIONS = {
    ".avif", ".gif", ".jpeg", ".jpg", ".png", ".svg", ".webp",
}
IMAGE_EXTENSIONS = CONTENT_IMAGE_EXTENSIONS | {".ico"}
IMAGE_MIME_BY_EXTENSION = {
    ".avif": "image/avif",
    ".gif": "image/gif",
    ".ico": "image/x-icon",
    ".jpeg": "image/jpeg",
    ".jpg": "image/jpeg",
    ".png": "image/png",
    ".svg": "image/svg+xml",
    ".webp": "image/webp",
}


def sha256_file(path):
    """SHA-256 hex digest of a file, used as media dedup key."""
    digest = hashlib.sha256()
    with open(path, "rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def sniff_image_mime(path):
    """Detect supported image bytes without trusting extension or MIME."""
    data = Path(path).open("rb").read(512)
    if data.startswith(b"\x89PNG\r\n\x1a\n"):
        return "image/png"
    if data.startswith(b"\xff\xd8\xff"):
        return "image/jpeg"
    if data.startswith((b"GIF87a", b"GIF89a")):
        return "image/gif"
    if len(data) >= 12 and data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        return "image/webp"
    if len(data) >= 16 and data[4:8] == b"ftyp" and (
            b"avif" in data[8:64] or b"avis" in data[8:64]):
        return "image/avif"
    if data.startswith(b"\x00\x00\x01\x00"):
        return "image/x-icon"
    text = data.decode("utf-8", errors="ignore").lstrip("\ufeff \t\r\n")
    if text.startswith("<svg") or (
            text.startswith("<?xml") and "<svg" in text[:512]):
        return "image/svg+xml"
    return None


def validate_image_file(path, payload_json, *, content_reference=False):
    """Validate type identity and the exact multipart upload boundary."""
    path = Path(path)
    extension = path.suffix.lower()
    if extension not in IMAGE_EXTENSIONS:
        raise ValueError(
            f"unsupported image type '{extension or '(none)'}' for {path.name}; "
            "supported content types are AVIF, GIF, JPEG, PNG, SVG and WebP"
        )
    if content_reference and extension == ".ico":
        raise ValueError(
            f"ICO image '{path.name}' is favicon-only and cannot be used "
            "as a content image"
        )
    expected = IMAGE_MIME_BY_EXTENSION[extension]
    actual = sniff_image_mime(path)
    if actual != expected:
        raise ValueError(
            f"image '{path.name}' is mislabeled or unsupported: extension "
            f"{extension} expects {expected}, bytes look like "
            f"{actual or 'no supported image type'}"
        )
    size = media_multipart_size(path, payload_json)
    if size > IMAGE_UPLOAD_REQUEST_LIMIT_BYTES:
        raise ValueError(
            f"image '{path.name}' exceeds the exact 8 MiB multipart "
            f"request-body limit ({size} bytes); reduce the source image"
        )


def scoped_hash_params(source_repo):
    """Payload REST filters isolating media dedupe to one source repo."""
    return {"where[sourceRepo][equals]": source_repo}


def resolve_image_path(target, entry, repo):
    """Resolve an image ref to a file path.

    Page-relative first; falls back to repo-root relative so a shared
    `media/` directory works from any page depth. A leading '/' anchors
    at the repo root. Returns the first hit, else the root-relative
    candidate for error reporting. Paths resolving outside the repo are
    never probed (prevents UNC/SMB access on Windows before the
    containment check downstream).
    """
    root = repo.resolve()

    def inside(path):
        resolved = path.resolve()
        try:
            resolved.relative_to(root)
        except ValueError:
            return None
        return resolved

    if target.startswith("/"):
        return inside(root / target.lstrip("/")) or root / "__missing__"
    page_path = inside(entry.path.parent / target)
    if page_path is not None and page_path.is_file():
        return page_path
    return inside(root / target) or root / "__missing__"


def _repo_path_exists(config, source_path):
    """True when source_path still names a file inside the content repo."""
    try:
        path = (config.repo / source_path).resolve()
        path.relative_to(config.repo.resolve())
    except (OSError, ValueError):
        return False
    return path.is_file()


def ensure_media_doc_record(image_path, config, client, *, dry_run=False,
                            alt="", need_url=False):
    """Return (media doc, uploaded) for a local file inside the repo."""
    source_path = image_path.relative_to(config.repo.resolve()).as_posix()
    digest = sha256_file(image_path)
    payload_json = media_payload_json(
        alt=alt,
        source_hash=digest,
        source_path=source_path,
        source_repo=config.source_repo,
    )
    validate_image_file(
        image_path,
        payload_json,
        content_reference=True,
    )
    existing = client.find_doc(
        config.media_collection,
        "sourceHash",
        digest,
        extra_params=scoped_hash_params(config.source_repo),
    )
    if existing is not None:
        old_source_path = existing.get("sourcePath") or ""
        if (
                old_source_path
                and old_source_path != source_path
                and not _repo_path_exists(config, old_source_path)):
            if not dry_run:
                client.update_doc(
                    config.media_collection,
                    existing["id"],
                    {"sourcePath": source_path},
                )
            existing = dict(existing, sourcePath=source_path)
        return existing, False
    if dry_run:
        return {"id": digest}, False
    media_id = client.upload_media(
        image_path,
        collection=config.media_collection,
        alt=alt,
        source_hash=digest,
        source_path=source_path,
        source_repo=config.source_repo,
    )
    if need_url:
        uploaded = client.find_doc(
            config.media_collection,
            "sourceHash",
            digest,
            extra_params=scoped_hash_params(config.source_repo),
        )
        if uploaded is not None:
            return uploaded, True
    return {"id": media_id}, True


def ensure_media_doc(image_path, config, client, *, dry_run=False, alt=""):
    """Return (media_id, uploaded) for a local file inside the repo.

    Dedup key is the file's sha256; in dry-run the digest stands in as
    deterministic id and nothing is uploaded.
    """
    doc, uploaded = ensure_media_doc_record(
        image_path, config, client, dry_run=dry_run, alt=alt
    )
    return str(doc.get("id")), uploaded


def _line_number(text, index, line_offset=0):
    return line_offset + text[:index].count("\n") + 1


def _arr_managed_reference(target):
    return bool(re.fullmatch(r"media:\d+", target)) or target.startswith(
        "/api/media/file/"
    )

def _html_attr_alt(markup):
    match = re.search(
        r"(?:^|\s)alt\s*=\s*(?:\"([^\"]*)\"|'([^']*)'|([^\s>]+))",
        markup,
        re.IGNORECASE,
    )
    if not match:
        return ""
    return match.group(1) or match.group(2) or match.group(3) or ""


def _embedded_arr_target(target, entry, config, client, *, dry_run, alt,
                         line_offset, text, index, stats):
    """Resolve one embedded local image target to its arr original URL."""
    if _arr_managed_reference(target):
        return target
    line = _line_number(text, index, line_offset)
    if target.startswith("//") or SCHEME_RE.match(target):
        # Validation reports external/data targets with their transport-
        # specific line-numbered error after this upload pass.
        return target
    image_path = resolve_image_path(target, entry, config.repo)
    if not image_path.is_file():
        raise FileNotFoundError(
            f"{entry.relpath}:{line}: missing image '{target}'"
        )
    try:
        doc, uploaded = ensure_media_doc_record(
            image_path,
            config,
            client,
            dry_run=dry_run,
            alt=alt,
            need_url=True,
        )
    except ValueError as error:
        raise ValueError(f"{entry.relpath}:{line}: {error}") from error
    if uploaded:
        stats["uploads"] += 1
    url = doc.get("url")
    if url:
        return url
    # Dry-run has no server document; the deterministic placeholder URL is
    # never pushed, but keeps the rewritten shape inspectable.
    return f"/api/media/file/{image_path.name}"


def rewrite_embedded_image_refs(text, entry, config, client, *, dry_run=False,
                                line_offset=0):
    """Upload/rewrite local image references inside raw HTML and CSS url().

    arr-managed `/api/media/file/...` references pass through. Local image
    files are uploaded/deduped like markdown images and rewritten to the
    original arr resource URL; arr then normalizes HTML `<img>` fallbacks
    into its responsive contract while non-`img` transports remain
    original-only.
    """

    stats = {"uploads": 0}

    def rewrite_srcset(value, base_index, alt):
        candidates = []
        for candidate in value.split(","):
            parts = candidate.strip().split(None, 1)
            if not parts or not parts[0]:
                continue
            target = _embedded_arr_target(
                parts[0], entry, config, client, dry_run=dry_run,
                alt=alt, line_offset=line_offset, text=text,
                index=base_index, stats=stats,
            )
            candidates.append(
                target + (f" {parts[1]}" if len(parts) > 1 else "")
            )
        return ", ".join(candidates)

    def rewrite_tag(match):
        markup = match.group(0)
        alt = _html_attr_alt(markup) or entry.slug

        def rewrite_attr(attr):
            whole_value = attr.group(2) or ""
            value = attr.group(3) or attr.group(4) or attr.group(5) or ""
            if not value:
                return attr.group(0)
            index = match.start() + attr.start()
            if attr.group(1).lower() == "srcset":
                rewritten = rewrite_srcset(value, index, alt)
            else:
                rewritten = _embedded_arr_target(
                    value, entry, config, client, dry_run=dry_run,
                    alt=alt, line_offset=line_offset, text=text,
                    index=index, stats=stats,
                )
            quote = whole_value[:1] if whole_value[:1] in "\"'" else ""
            replacement = f"{quote}{rewritten}{quote}"
            return attr.group(0).replace(whole_value, replacement, 1)

        return HTML_IMAGE_ATTR_RE.sub(rewrite_attr, markup)

    rewritten = HTML_TAG_RE.sub(rewrite_tag, text)

    def rewrite_css_url(match):
        target = match.group(1) or match.group(2) or match.group(3) or ""
        if not target:
            return match.group(0)
        rewritten = _embedded_arr_target(
            target, entry, config, client, dry_run=dry_run,
            alt=entry.slug, line_offset=line_offset, text=text,
            index=match.start(), stats=stats,
        )
        quote = '"' if match.group(1) is not None else (
            "'" if match.group(2) is not None else ""
        )
        return f"url({quote}{rewritten}{quote})"

    return CSS_URL_RE.sub(rewrite_css_url, rewritten), stats["uploads"]


def validate_embedded_image_refs(text, entry, *, line_offset=0):
    """Reject external/non-local image transports in raw HTML/CSS."""
    def fail(target, index, transport):
        if not target or _arr_managed_reference(target):
            return
        line = _line_number(text, index, line_offset)
        raise ValueError(
            f"{entry.relpath}:{line}: {transport} image reference "
            f"'{target}' is external or not arr-managed; use a local "
            "repository image or arr media reference"
        )

    for tag in HTML_TAG_RE.finditer(text):
        markup = tag.group(0)
        for attr in HTML_IMAGE_ATTR_RE.finditer(markup):
            value = attr.group(3) or attr.group(4) or attr.group(5) or ""
            if attr.group(1).lower() == "srcset":
                for candidate in value.split(","):
                    target = candidate.strip().split(None, 1)[0]
                    fail(target, tag.start() + attr.start(), "HTML srcset")
            else:
                fail(value, tag.start() + attr.start(), "HTML")
    for match in CSS_URL_RE.finditer(text):
        target = match.group(1) or match.group(2) or match.group(3) or ""
        fail(target, match.start(), "CSS url()")


def rewrite_image_refs(text, entry, config, client, *, dry_run=False,
                       line_offset=0):
    """Rewrite ![alt](relpath) to ![media:<docId>]() placeholders.

    Uploads the image when no Media doc matches its sha256; in dry-run no
    upload happens and the hash itself is used as deterministic placeholder.
    line_offset shifts reported line numbers (stripped front matter).
    Returns (rewritten_text, upload_count).
    """
    uploads = 0

    def replace(match):
        nonlocal uploads
        alt, raw_target = match.group(1), match.group(2)
        target, _extra = split_target(raw_target)
        line = _line_number(text, match.start(), line_offset)
        if re.fullmatch(r"media:\d+", target):
            return match.group(0)
        if target.startswith("//") or SCHEME_RE.match(target):
            raise ValueError(
                f"{entry.relpath}:{line}: external or non-local image "
                f"'{target}' is not supported; use a local repository image"
            )
        image_path = resolve_image_path(target, entry, config.repo)
        if not image_path.is_file():
            try:
                expected = image_path.relative_to(
                    config.repo.resolve()
                ).as_posix()
            except ValueError:
                expected = str(image_path)
            raise FileNotFoundError(
                f"{entry.relpath}:{line}: missing image '{target}' "
                f"(expected at {expected})"
            )
        try:
            media_id, uploaded = ensure_media_doc(
                image_path, config, client, dry_run=dry_run, alt=alt
            )
        except ValueError as error:
            raise ValueError(f"{entry.relpath}:{line}: {error}") from error
        uploads += int(uploaded)
        return f"![media:{media_id}]()"

    rewritten = IMAGE_RE.sub(replace, text)
    rewritten, embedded_uploads = rewrite_embedded_image_refs(
        rewritten, entry, config, client, dry_run=dry_run,
        line_offset=line_offset,
    )
    uploads += embedded_uploads
    validate_embedded_image_refs(
        rewritten, entry, line_offset=line_offset
    )
    return rewritten, uploads
