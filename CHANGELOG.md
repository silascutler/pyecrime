# Changelog

## 0.2.0 - 2026-12-24

- Add incremental event synchronization with `--updated-since`, `--until`, `--limit`, and `--cursor`.
- Add repeatable event-list filters for sector, actor, domain, country, and employee range.
- Add request timeouts, clearer API error handling, nonzero exits on failed commands, and safe URL path encoding.
- Modernize package metadata and build configuration; include the README and Apache-2.0 license in distribution metadata.
- Declare Python 3.10+ and explicit runtime dependency versions.
- Add focused CLI/API-client tests.
