# First deploy of the pipeline gates (Project A)

_Archived from `docs/deployment.md` on 21 December 2026: a one-off rollout that has been done. Kept as a record; don't run it again._

1. Deploy (`git pull && make deploy`). `uv sync` installs dbt and Soda.
2. Run `cd beara_bones && uv run --no-dev python manage.py rebuild_football_from_storage --check-only`. Every league-season with a passed pull must pass; a run that prints "No League or Season" checked nothing. If real history fails a check, change the rule in a follow-up commit, with the failing data in view (for example, exclude awarded matches, AWD and WO, from a score rule). There is no allowlist: a rule that real data breaks is the wrong rule.
3. Set `TELEGRAM_BOT_TOKEN` and `TELEGRAM_CHAT_ID` in `.env` (see Alerts), and restart the worker.
4. Trigger one refresh from the admin, and confirm it succeeds and the site is unchanged.
