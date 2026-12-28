# ADR-0015: Off-site backups copy, never sync, and are test-restored twice a month

**Status:** Accepted, 21 December 2026.

**Note, 28 December 2026:** the learning vault has been removed ([ADR-0030](0030-the-learning-vault-is-removed.md)), so only the football bucket is copied now, not both. The vault's files stay off-site until the owner deletes them by hand.

## Context

Dumps, the vault uploads and the raw pulls all lived on the Pi's one disk, and no restore had ever been rehearsed automatically (repo review, 21 December 2026, §5.8).

## Decision

A nightly `offsite_backup` dumps the database and copies `backups/*.sql.gz` and both buckets to an rclone remote (an rclone `crypt` remote in the docs, so the copy is encrypted). It uses `rclone copy`, never `sync`, so a bucket emptied by mistake can't empty its backup; files that change are kept under `replaced/<time>/`. Off-site dumps older than 90 days are pruned, and so are files replaced more than 90 days ago (judged by the time in their folder's name, since a replaced file keeps its old modification time). Twice a month `restore_test` loads the newest off-site dump into a scratch database, checks it, and empties it; it refuses a database not marked as scratch. (Twice a month, not monthly, because Uptime Kuma's push interval tops out below a month.) Both alert on failure and report to Uptime Kuma.

rclone rather than restic: it streams straight from the object store's S3 API to the destination, with no local staging copy of the buckets.

## Consequences

- Files deleted on the Pi stay off-site (vault deletions included) until removed by hand.
- The destination and its encryption keys are configured on the Pi, outside the repo; losing the crypt passwords makes the backup unreadable, so they are kept elsewhere.
- A dump older than 36 hours fails the restore test, which also catches a nightly copy that has stopped.
