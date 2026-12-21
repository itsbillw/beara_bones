# Rolling out the marts (Project D, part 2)

_Archived from `docs/deployment.md` on 21 December 2026: a one-off rollout that has been done. Kept as a record; don't run it again._

Part 1 added the marts and proved them against the old code with a parity check; that check and Node are gone. Part 2 switches the site to `serving.*`, drops the old table and deletes the old Python and JavaScript football logic. Migration 0009 drops `data_fixture` and two old views (`data_fixture_result`, `data_team_game`); the backup `make deploy` takes first is the way back. The order below (pull, install, publish with the new code, then deploy) fills the new `serving.fct_matches` before the migration runs, so the Fixture admin never meets the part 1 table. One short gap remains: the few seconds inside `make deploy` between `migrate` (which drops `data_fixture`) and the service restart, while the old processes still run, when a page or the Fixture admin can error. Don't start an admin refresh until `make deploy` has finished.

Run the block one line at a time and check each line's "good" before the next. The `# STOP` line is the rule for the publish: don't deploy past a bad one.

```bash
ssh deploy@example.com                                               # good: a shell prompt on the Pi
cd /srv/beara_bones && git pull                                      # good: fast-forwards to the part 2 commit with no conflicts; the new code is on disk, nothing running uses it yet
uv sync --locked --no-dev                                            # good: ends without an error; the lockfile matches pyproject.toml, so the publish below runs the new code
cd beara_bones && uv run --no-dev python manage.py publish_marts     # good: "published 12 tables, N rows in Xs (dbt Ys, copy Zs)", N about 427,453 (part 1's count; a little more if new games were pulled since), X under 90: serving.* is complete before anything reads it
# STOP: if that printed "not published: ...", said another run holds the lock ("Another pipeline run is in progress"), or X is 90 or more, paste that line and don't run make deploy
cd .. && make deploy                                                 # good: ends without an error: check --deploy passes, backup taken, migrate applies 0009 (data_fixture dropped), services restarted
# now trigger one refresh from the admin and wait for it to finish (a few minutes), then:
journalctl -u beara-worker --since "30 min ago" --no-pager | grep -E "published 12 tables|not published"   # good: one "... 0 failed; published 12 tables, N rows in Xs (dbt Ys, copy Zs)" line, N about 427,453 or a little more: a passed pull reached the site through the publish
```

If the last line prints `not published: ...` or nothing at all, paste the output of `journalctl -u beara-worker -n 30 --no-pager`. Then open `/data` and the landing page: good is that they look exactly as before.
