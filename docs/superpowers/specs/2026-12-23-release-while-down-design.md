# Releasing a fix while the site is down

_Draft design, 23 December 2026. Not approved. Lane: high care, because it changes the part that delivers every other fix._

## Intent

The Pi releases what is merged to `main` by itself ([ADR-0023](../../adr/0023-self-deploying.md)). Before each release it checks that the site is answering as the version it already has. If the site is down, it releases nothing until someone signs in to the Pi. So a fix for the very thing that took the site down is refused. The owner is often away from the Pi, with only a phone.

## Today

- **A release that fails its first check** (two minutes for the site to answer) is handled. The Pi goes back to the version before, or leaves the new one if the database changed, and accepts the next fix either way.
- **A site that passes that check and goes down later** is the gap. Every newer version is refused, with one Telegram message.
- **The refusal is deliberate.** ADR-0023 says that a site which isn't running what is checked out stops a release. It guards against two things: someone halfway through a manual update, and a wrong health-check address, which would make every good release look failed.

Read from the code and its tests, 23 December 2026. It hasn't happened on the live site: its log held 5 releases when last checked, none failed.

## Goals

Each is an acceptance criterion.

1. The site hasn't answered for two minutes, and a newer version has passed every check on GitHub: the Pi releases it, with the same steps as any release.
2. The site is up but answers as a different version: nothing is released, and the owner gets today's message.
3. The site is down and there is no newer version, or its checks haven't all passed: the owner is told once. The message says that a fix merged to `main` will be released by itself.
4. The owner is told when a release brings the site back.
5. The fix fails too: as today, the Pi goes back unless the database changed, says that it needs a person, and still accepts the next fix.
6. The database isn't answering: nothing is changed, and the owner is told.
7. While the site is down, the Pi doesn't report "all well" to Uptime Kuma.
8. Every other reason to refuse stays: changed files, another branch, a nearly full disk, failed checks, the `.deploy-hold` file, and a pipeline run under way.

## Not goals

- Restarting a stuck site, or going back to an older version when the site goes down later.
- Working at night. The Pi looks from 07:00 to 22:45, so a fix merged at midnight waits for the morning.
- A forgotten `.deploy-hold` file.

## Approaches

- **A. Release the fix if the site isn't answering, but not if it answers as another version (proposed).** It closes the gap, and still protects someone halfway through a manual update.
- **B. A, and the Pi restarts a stuck site by itself.** It helps while the owner is away, but it can hide the real cause, and it is more to get right in the riskiest script. The design for [the file store](2026-12-23-file-store-outage-design.md) removes the one cause of a stuck site that we know of.
- **C. Keep the rule, and add a manual override set over SSH.** Simple, but it still needs the owner.

## Design

- The health check gives three answers instead of two: running this version, running another version, or not answering. A page that isn't the health check, or one that says the database is down, counts as not answering.
- "Running another version" is refused, as now. "Not answering" is reported once, then the Pi looks for a newer version as usual.
- Everything after that is the release as it is today, including going back.
- The existing test for "answers as something else" stays and must still pass. A new decision record replaces that one line of ADR-0023 and says why.

## What this costs

If the health-check address were ever wrong, each new release would go out, look failed and be undone. That means two short interruptions and a message, where today there is only a message. The set-up guide tests the address before self-releasing is turned on, and it has worked for every release so far.

## Undoing it

Revert the pull request, and the Pi releases the old script again. If the new script is itself broken, the Pi can't do that. The way back is then by hand over SSH: `git pull`, then `make deploy`. That works from a phone.

## Still to decide

**When to release it:** now, with SSH from a phone as the only way in, or once the owner is home.

## Left to the builder

Names, message wording within the goals above, and how the tests fake each answer.
