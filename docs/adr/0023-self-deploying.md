# ADR-0023: The server deploys itself from green main

**Status:** Accepted, 22 December 2026.

## Context

Deploying meant signing in to the Pi and running `git pull` and `make deploy`, so merged work waited, and the 04:00 backup, which stops Postgres, could break a late one. Deploying from GitHub would need a way in to the Pi, or a runner on it that a public repo's pull requests could reach.

## Decision

- **The Pi pulls.** A systemd timer runs `scripts/self_deploy.py` every 15 minutes from 07:00 to 22:45, clear of the nightly refresh and the backup. Nothing outside can start it, and the Pi holds no GitHub key.
- **Only green commits.** It takes `main`'s newest commit when every workflow run of that push has passed, CI among them. The daily audit doesn't count: its failing must not hold up the fix.
- **Going back.** A deploy counts once `make deploy` has finished, `/healthz` answers with the new commit and the worker has stayed up. If not, the script goes back to the commit before, but only if no migration ran: old code on a changed database could do more harm than a site that is down. Then it says so and leaves it.
- **Cut off.** It notes each step on disk before taking it. After a power cut it finishes the deploy; cut off twice, it goes back. `/healthz` alone can't tell: after a reboot the site answers as whatever is checked out.
- **Once each.** A commit that failed isn't tried again. Each problem is one Telegram message, kept until it can be sent. Only a disk too full to write on makes it repeat itself.
- **Never by force.** Changed files, another branch, commits of its own or a file in the way stop it, and so does a site that isn't running what is checked out.
- **No deploy tags.** They would need a key that can write to GitHub on the Pi. `deploys.log` keeps the record there, and the footer and `/healthz` name the running commit.

## Consequences

- Merging puts code live within minutes. GitHub must require the checks before a merge, and whoever can merge can run code on the Pi.
- A change that needs a step on the Pi first, such as a new setting, needs `.deploy-hold` there before it is merged.
- A commit that skips CI (`[skip ci]`) is never deployed; the next one takes it along.
- The deploy user may restart the two services without a password, and nothing more.
- A migration that isn't atomic (`atomic = False`) and fails halfway leaves no record, so the script would go back. None is like that today; hold the deploy for one that is.
- The script imports all it needs before it moves the checkout, and doesn't use Django: it must be able to undo a commit whose settings don't load.
