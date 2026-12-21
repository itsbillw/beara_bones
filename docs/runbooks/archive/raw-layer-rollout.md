# Rolling out the raw layer (Project C)

_Archived from `docs/deployment.md` on 21 December 2026: a one-off rollout that has been done. Kept as a record; don't run it again._

On the Pi (`deploy@example.com`, repo `/srv/beara_bones`):

```bash
cd /srv/beara_bones && git pull && make deploy
cd beara_bones
uv run --no-dev python manage.py import_legacy_raw
uv run --no-dev python manage.py rebuild_football_from_storage --check-only   # summary: 0 differ, 0 failed (empty is fine)
uv run --no-dev python manage.py rebuild_football_from_storage
cd .. && make prune-raw DRY_RUN=1                                     # expect nothing to delete
```

Then trigger one refresh from the admin. A new pull with a `passed` outcome appears, and the site is unchanged.

Each command ends with a one-line summary and prints detail only for problems; add `-v 2` for every line. `import_legacy_raw` leaves the old objects alone. The old `raw/league_*_season_*.json`, `raw/_pending/` and `processed/` objects stay in the bucket, and removing them is a later decision. Remove `FOOTBALL_INGEST_SOURCE` from `.env` if it is set; nothing reads it now.
