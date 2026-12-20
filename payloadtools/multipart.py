"""Deterministic multipart helpers for Payload media uploads."""

import json
import mimetypes
from pathlib import Path

from urllib3.filepost import encode_multipart_formdata

# 8 MiB end-to-end multipart request-body boundary (arr/images A-FR-007).
IMAGE_UPLOAD_REQUEST_LIMIT_BYTES = 8 * 1024 * 1024


def media_payload_json(*, alt="", caption="", source_hash="", source_path="",
                       source_repo=""):
    """Serialize the media metadata exactly as upload_media sends it."""
    return json.dumps({
        "alt": alt,
        "caption": caption,
        "sourceHash": source_hash,
        "sourcePath": source_path,
        "sourceRepo": source_repo,
    })


def encode_media_multipart(path, payload_json, mime=None):
    """Encode one Payload media upload; returns (body, content_type)."""
    path = Path(path)
    mime = mime or mimetypes.guess_type(path.name)[0] or "application/octet-stream"
    fields = [
        ("_payload", payload_json),
        ("file", (path.name, path.read_bytes(), mime)),
    ]
    return encode_multipart_formdata(fields)


def media_multipart_size(path, payload_json, mime=None):
    """Exact encoded multipart body size for one media upload."""
    path = Path(path)
    if path.stat().st_size > IMAGE_UPLOAD_REQUEST_LIMIT_BYTES:
        return path.stat().st_size + 1
    body, _content_type = encode_media_multipart(path, payload_json, mime)
    return len(body)
