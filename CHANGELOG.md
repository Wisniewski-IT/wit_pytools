# Changelog

All notable changes to this project are documented here. Format: [Keep a Changelog](https://keepachangelog.com/en/1.1.0/) (`+wit/common/conventions/changelog.md`); versions follow [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

### Added

- `webtests` package: local page-speed measurement via sitespeed.io and
  Lighthouse (`python -m wit_pytools.webtests run|compare`) with
  versioned result folders, per-page metric medians and run comparison;
  `runners/webtests_runner.bat` batch wrapper.

### Fixed

- `payloadtools theme` appends generated font-face and `--font-var` CSS
  after the compiled theme CSS, so typeface overrides win over the token
  defaults instead of being reset by them.

### Added

- `payloadtools site` pushes `site.yml` `lang:` to `theme.meta.lang` —
  the default content-tree language driving `<html lang>` and hreflang
  on arr sites.
- Front matter `noindex: true` (also `meta.noindex`/`meta_noindex`) maps
  to `meta.noindex` on synced pages/posts; always pushed, so removing
  the flag clears a previously pushed noindex.

### Fixed

- `itsaplantools export` now recognizes `exports/` changes when run from a platform domain subdirectory of a multi-platform IaC repository, while still treating files outside that domain mirror as dirty.

## [<version>] - <YYYY-MM-DD>

### Added

### Changed

### Deprecated

### Removed

### Fixed

### Security
