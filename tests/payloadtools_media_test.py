#!/usr/bin/env python3
# -*- coding: utf-8 -*-

import os
import sys
from pathlib import Path

import pytest

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '../..')))

from wit_pytools.payloadtools.config import load_config
from wit_pytools.payloadtools.media import rewrite_image_refs, sha256_file
from wit_pytools.payloadtools.scan import scan_repo
from wit_pytools.payloadtools.sync import sync_media_dir

from wit_pytools.tests.payloadtools_fakes import FakeClient

REPO = Path(__file__).parent / "payloadtools" / "witrepo"


def _entry(relpath):
    config = load_config(REPO)
    entries = {e.relpath: e for e in scan_repo(config)}
    return config, entries[relpath]


def test_upload_new_image():
    config, entry = _entry("kategorie_products/prod_webtext_locked.md")
    client = FakeClient()
    text = entry.path.read_text(encoding="utf-8")
    rewritten, uploads = rewrite_image_refs(text, entry, config, client)
    assert uploads == 1
    assert "![media:media-1]()" in rewritten
    assert client.uploads[0]["alt"] == "prod pic"
    assert client.uploads[0]["source_path"] == (
        "kategorie_products/img/pic.png"
    )


def test_dedup_existing_source_hash():
    config, entry = _entry("kategorie_products/prod_webtext_locked.md")
    digest = sha256_file(REPO / "kategorie_products" / "img" / "pic.png")
    client = FakeClient(media={digest: {"id": "existing-9", "sourceRepo": "witrepo"}})
    text = entry.path.read_text(encoding="utf-8")
    rewritten, uploads = rewrite_image_refs(text, entry, config, client)
    assert uploads == 0
    assert client.uploads == []
    assert "![media:existing-9]()" in rewritten


def test_dedup_ignores_same_hash_from_another_source_repo():
    config, entry = _entry("kategorie_products/prod_webtext_locked.md")
    digest = sha256_file(REPO / "kategorie_products" / "img" / "pic.png")
    client = FakeClient(media={
        digest: {"id": "foreign-1", "sourceRepo": "otherrepo"},
    })
    text = entry.path.read_text(encoding="utf-8")
    rewritten, uploads = rewrite_image_refs(text, entry, config, client)
    assert uploads == 1
    assert client.uploads[0]["source_hash"] == digest
    assert "![media:media-1]()" in rewritten
    assert "foreign-1" not in rewritten


def test_dedup_across_files_same_run():
    config, entry = _entry("kategorie_products/prod_webtext_locked.md")
    client = FakeClient()
    text = entry.path.read_text(encoding="utf-8")
    rewrite_image_refs(text, entry, config, client)
    rewritten, uploads = rewrite_image_refs(text, entry, config, client)
    assert uploads == 0
    assert "![media:media-1]()" in rewritten


def test_renamed_unchanged_image_reuses_doc_and_updates_provenance():
    config, entry = _entry("kategorie_products/prod_webtext_locked.md")
    digest = sha256_file(REPO / "kategorie_products" / "img" / "pic.png")
    client = FakeClient(media={
        digest: {"id": "existing-9", "sourceRepo": "witrepo",
                 "sourcePath": "media/renamed-away.png"},
    })
    rewritten, uploads = rewrite_image_refs(
        "![pic](img/pic.png)", entry, config, client
    )
    assert uploads == 0
    assert "![media:existing-9]()" in rewritten
    assert client.updated == [
        ("media", "existing-9",
         {"sourcePath": "kategorie_products/img/pic.png"})
    ]


def test_duplicate_image_path_reuses_doc_without_rewriting_live_provenance():
    config, entry = _entry("plain_webtext.md")
    digest = sha256_file(REPO / "media" / "shared.png")
    client = FakeClient(media={
        digest: {"id": "existing-9", "sourceRepo": "witrepo",
                 "sourcePath": "kategorie_products/img/pic.png"},
    })
    rewritten, uploads = rewrite_image_refs(
        "![shared](media/shared.png)", entry, config, client
    )
    assert uploads == 0
    assert "![media:existing-9]()" in rewritten
    assert client.updated == []


def test_dry_run_uses_hash_placeholder():
    config, entry = _entry("kategorie_products/prod_webtext_locked.md")
    client = FakeClient(fail_writes=True)
    text = entry.path.read_text(encoding="utf-8")
    digest = sha256_file(REPO / "kategorie_products" / "img" / "pic.png")
    rewritten, uploads = rewrite_image_refs(
        text, entry, config, client, dry_run=True
    )
    assert uploads == 0
    assert f"![media:{digest}]()" in rewritten
    assert client.uploads == []


def test_repo_root_media_fallback():
    # media/<file> resolves at the repo root from any page depth
    config, entry = _entry("kategorie_products/prod_webtext_locked.md")
    client = FakeClient()
    rewritten, uploads = rewrite_image_refs(
        "![hero](media/shared.png)", entry, config, client
    )
    assert uploads == 1
    assert client.uploads[0]["source_path"] == "media/shared.png"
    assert "![media:media-1]()" in rewritten


def test_leading_slash_anchors_repo_root():
    config, entry = _entry("kategorie_products/prod_webtext_locked.md")
    client = FakeClient()
    rewritten, uploads = rewrite_image_refs(
        "![hero](/media/shared.png)", entry, config, client
    )
    assert uploads == 1
    assert client.uploads[0]["source_path"] == "media/shared.png"


def test_page_relative_wins_over_repo_root():
    # kategorie_products/img/pic.png exists; no img/pic.png at repo root
    config, entry = _entry("kategorie_products/prod_webtext_locked.md")
    client = FakeClient()
    rewritten, uploads = rewrite_image_refs(
        "![pic](img/pic.png)", entry, config, client
    )
    assert uploads == 1
    assert client.uploads[0]["source_path"] == (
        "kategorie_products/img/pic.png"
    )


def test_media_dir_uploads_new_files():
    config = load_config(REPO)
    client = FakeClient()
    results = sync_media_dir(config, client)
    assert [(r.relpath, r.status) for r in results] == [
        ("media/notes.txt", "skipped"),
        ("media/shared.png", "created"),
    ]
    assert client.uploads[0]["source_path"] == "media/shared.png"


def test_media_dir_unchanged_when_doc_exists():
    config = load_config(REPO)
    digest = sha256_file(REPO / "media" / "shared.png")
    client = FakeClient(media={digest: {"id": "m-1", "sourceHash": digest,
                                        "sourcePath": "media/shared.png", "sourceRepo": "witrepo"}})
    results = sync_media_dir(config, client)
    assert [(r.relpath, r.status) for r in results] == [
        ("media/notes.txt", "skipped"),
        ("media/shared.png", "unchanged"),
    ]
    assert client.deleted == []


def test_media_dir_deletes_remote_for_excluded_type():
    # a .txt file on disk is excluded -> its remote doc is cleaned up
    config = load_config(REPO)
    client = FakeClient(media={
        "txthash": {"id": "m-4", "sourceHash": "txthash",
                    "sourcePath": "media/notes.txt", "sourceRepo": "witrepo"},
    })
    results = sync_media_dir(config, client)
    assert client.deleted == [("media", "m-4")]
    assert ("media/notes.txt", "deleted") in [
        (r.relpath, r.status) for r in results
    ]


def test_media_dir_deletes_missing_remote():
    config = load_config(REPO)
    client = FakeClient(media={
        "oldhash": {"id": "m-9", "sourceHash": "oldhash",
                    "sourcePath": "media/old.png", "sourceRepo": "witrepo"},
    })
    results = sync_media_dir(config, client)
    assert client.deleted == [("media", "m-9")]
    assert ("media/old.png", "deleted") in [
        (r.relpath, r.status) for r in results
    ]


def test_media_dir_keeps_docs_outside_prefix():
    config = load_config(REPO)
    client = FakeClient(media={
        "h1": {"id": "m-5", "sourceHash": "h1",
               "sourcePath": "kategorie_products/img/pic.png"},
    })
    sync_media_dir(config, client)
    assert client.deleted == []


def test_media_dir_keeps_doc_when_hash_still_present():
    # media/old.png is gone but an identical file exists under media/
    config = load_config(REPO)
    digest = sha256_file(REPO / "media" / "shared.png")
    client = FakeClient(media={
        digest: {"id": "m-7", "sourceHash": digest,
                 "sourcePath": "media/old.png", "sourceRepo": "witrepo"},
    })
    sync_media_dir(config, client)
    assert client.deleted == []


def test_media_dir_dry_run_reports_only():
    config = load_config(REPO)
    client = FakeClient(
        media={"oldhash": {"id": "m-9", "sourceHash": "oldhash",
                           "sourcePath": "media/old.png", "sourceRepo": "witrepo"}},
        fail_writes=True,
    )
    results = sync_media_dir(config, client, dry_run=True)
    statuses = {(r.relpath, r.status) for r in results}
    assert ("media/shared.png", "created") in statuses
    assert ("media/old.png", "deleted") in statuses
    assert client.uploads == [] and client.deleted == []


def test_missing_image_raises():
    config, entry = _entry("kategorie_products/broken_webtext_locked.md")
    text = entry.path.read_text(encoding="utf-8")
    with pytest.raises(FileNotFoundError):
        rewrite_image_refs(text, entry, config, FakeClient())


def test_external_image_refs_are_rejected_with_file_and_line():
    config, entry = _entry("plain_webtext.md")
    with pytest.raises(ValueError, match=r"plain_webtext\.md:1: external"):
        rewrite_image_refs(
            "![a](https://x/y.png)\n", entry, config, FakeClient()
        )


def test_numeric_media_placeholder_untouched():
    config, entry = _entry("plain_webtext.md")
    text = "![media:123]()\n"
    rewritten, uploads = rewrite_image_refs(
        text, entry, config, FakeClient()
    )
    assert rewritten == text
    assert uploads == 0


def test_non_local_image_schemes_are_rejected():
    config, entry = _entry("plain_webtext.md")
    for scheme in ("data:image/png;base64,x", "blob:https://x/y", "//x/y.png"):
        with pytest.raises(ValueError, match="external or non-local"):
            rewrite_image_refs(
                f"![a]({scheme})", entry, config, FakeClient()
            )


def test_raw_html_external_image_refs_are_rejected_with_file_and_line():
    config, entry = _entry("plain_webtext.md")
    with pytest.raises(ValueError, match=r"plain_webtext\.md:2: HTML"):
        rewrite_image_refs(
            'text\n<img src="https://x/y.png">', entry, config, FakeClient()
        )


def test_non_img_external_transports_are_rejected():
    config, entry = _entry("plain_webtext.md")
    with pytest.raises(ValueError, match="poster.jpg"):
        rewrite_image_refs(
            '<video poster="https://x/poster.jpg"></video>',
            entry,
            config,
            FakeClient(),
        )


def test_image_type_mismatch_is_rejected(tmp_path):
    from wit_pytools.payloadtools.media import validate_image_file

    path = tmp_path / "mislabeled.jpg"
    path.write_bytes(
        b"\x89PNG\r\n\x1a\n" + b"\0" * 32
    )
    with pytest.raises(ValueError, match="mislabeled"):
        validate_image_file(path, "{}")


def test_exact_multipart_boundary_is_enforced(tmp_path):
    from wit_pytools.payloadtools.media import validate_image_file
    from wit_pytools.payloadtools.multipart import (
        IMAGE_UPLOAD_REQUEST_LIMIT_BYTES,
        media_multipart_size,
    )

    path = tmp_path / "boundary.png"
    payload = '{"alt":"x"}'
    path.write_bytes(b"\x89PNG\r\n\x1a\n")
    overhead = media_multipart_size(path, payload) - path.stat().st_size
    exact_file_size = IMAGE_UPLOAD_REQUEST_LIMIT_BYTES - overhead
    path.write_bytes(
        b"\x89PNG\r\n\x1a\n" + b"\0" * (exact_file_size - 8)
    )
    assert media_multipart_size(path, payload) == IMAGE_UPLOAD_REQUEST_LIMIT_BYTES
    validate_image_file(path, payload)
    path.write_bytes(
        b"\x89PNG\r\n\x1a\n" + b"\0" * (exact_file_size - 7)
    )
    with pytest.raises(ValueError, match="exact 8 MiB multipart"):
        validate_image_file(path, payload)


def test_media_dir_referenced_image_deletion_is_protected():
    config = load_config(REPO)
    client = FakeClient(media={
        "oldhash": {
            "id": "m-10",
            "mediaKind": "image",
            "mimeType": "image/png",
            "referenceState": "published-visible",
            "sourceHash": "oldhash",
            "sourcePath": "media/old.png",
            "sourceRepo": "witrepo",
        },
    })
    results = sync_media_dir(config, client)
    assert client.deleted == []
    assert ("media/old.png", "protected") in [
        (r.relpath, r.status) for r in results
    ]


def test_media_dir_non_image_lifecycle_is_not_narrowed():
    config = load_config(REPO)
    client = FakeClient(media={
        "oldhash": {
            "id": "m-11",
            "mediaKind": "non-image",
            "mimeType": "application/pdf",
            "referenceState": "published-visible",
            "sourceHash": "oldhash",
            "sourcePath": "media/old.pdf",
            "sourceRepo": "witrepo",
        },
    })
    results = sync_media_dir(config, client)
    assert client.deleted == [("media", "m-11")]
    assert ("media/old.pdf", "deleted") in [
        (r.relpath, r.status) for r in results
    ]


def test_raw_html_local_img_is_uploaded_and_rewritten_to_arr_original():
    config, entry = _entry("plain_webtext.md")
    client = FakeClient()
    rewritten, uploads = rewrite_image_refs(
        '<img src="media/shared.png" alt="Shared">',
        entry,
        config,
        client,
    )
    assert uploads == 1
    assert rewritten == '<img src="/api/media/file/shared.png" alt="Shared">'
    assert client.uploads[0]["alt"] == "Shared"


def test_raw_html_srcset_and_css_urls_are_rewritten():
    config, entry = _entry("plain_webtext.md")
    client = FakeClient()
    rewritten, uploads = rewrite_image_refs(
        '<source srcset="media/shared.png 640w, media/shared.png 1280w">\n'
        '<section data-background-image="media/shared.png" '
        'style="background:url(\'media/shared.png\')"></section>',
        entry,
        config,
        client,
    )
    assert uploads == 1
    assert 'srcset="/api/media/file/shared.png 640w, /api/media/file/shared.png 1280w"' in rewritten
    assert 'data-background-image="/api/media/file/shared.png"' in rewritten
    assert "url('/api/media/file/shared.png')" in rewritten


def test_arr_managed_embedded_refs_are_not_rewritten():
    config, entry = _entry("plain_webtext.md")
    text = '<img src="/api/media/file/shared.png">'
    rewritten, uploads = rewrite_image_refs(
        text, entry, config, FakeClient()
    )
    assert rewritten == text
    assert uploads == 0
