# ADR-0003: Raw API pulls are written once and never changed

**Status:** Accepted (Project C, December 2026; backfilled). The design is in git: `git show f9398f3:docs/superpowers/specs/2026-12-19-raw-layer-design.md`.

## Context

API-Football's answers change over time and its quota is small. Rebuilding the warehouse, or re-checking a pull with new gates, should not need the API again, and a bad pull should stay inspectable.

## Decision

Each pull is stored byte for byte in S3 under `raw/api_football/fixtures/league=…/season=…/pulled_at=…/`: its pages, a `_manifest.json` written after the last page, and an `_outcome.json` written once when the gates decide. `football/raw_store.py` is the only module that knows the layout. No key is written twice (`write_once`, which fails closed when S3's answer is ambiguous); only retention deletes, and only whole pulls. It never deletes the newest or the fullest accepted copy of a league-season ([ADR-0033](0033-a-shrunken-download-is-refused.md)).

dlt can also fetch from an API by itself. That was ruled out, because the project wanted a downloader of its own as well as dlt. No other reason was written down.

## Consequences

- The warehouse can be rebuilt from storage at any time (`rebuild_football_from_storage`).
- A pull without a manifest is unfinished, one without an outcome unchecked; both are ignored when looking for the newest passed pull.
- The bucket is backed up off-site by copying, never syncing ([ADR-0015](0015-offsite-backups-copy-never-sync.md)).
