# No lost data: summary for stakeholders

**This page is about pull request 1 of 2,** the new guide for restoring a backup. (A pull request is a set of changes that the owner approves before it goes live.) Pull request 2 isn't built yet, and will add its own part here. Written on 30 December 2026, before the release.

## In short

The site keeps its accounts, its settings and the history of its football updates in a **database**. A **backup** is a copy of it. The guide for putting a backup back no longer begins by deleting the database that the site is using.

The new steps worked on private copies. Nobody has tried them on the Pi, the small computer that runs the site.

## What changed, and for whom

- **The owner,** who is the only one who restores backups, has a new guide. It checks the backup, loads it beside the database in use, compares the two, and only then swaps them. Until the swap you can give up. After it, you can swap back.
- **Visitors** will notice nothing, except that the site restarts once, as with every release.
- **Anyone who reads or reuses the project** can see the guide, how it was tried and what went wrong.

## Why it matters

The old steps deleted the database first and never checked the backup. A bad backup could have cost the owner everything in it. As far as we know, that never happened.

The owner chose written steps over a new tool, because a restore is rare and a tool is one more thing to look after.

## What was tried

AI testers did this on private copies, with a made-up league:

- **With a good backup,** a deleted account came back and the football page was right. Swapping back undid it.
- **With a cut-short, damaged, half-complete or missing backup,** the check said "BAD", and the database in use stayed as it was.
- **When the swap couldn't be done,** nothing changed.

The project's automatic tests passed, but for one group that hasn't run yet. GitHub runs that one when the pull request is open.

## What it doesn't do yet

- **It makes no new backups.** If the Pi's disk fails, only a copy kept somewhere else helps. The project's own backup to another place isn't set up yet.
- **The automatic backup test isn't at work.** It can now notice a backup that was cut short, but it isn't set up on the Pi either.
- **It can't undo a release that removed something from the database.** The guide says to stop and ask for help.
- **It doesn't protect football results from a cut-short download.** That is pull request 2.

## Known limits

- We don't know whether the real backups load on the Pi, or how long a restore takes there. The site is down for the last part of it.
- A restore loses the changes to accounts and settings made since the backup. Football results are built again.
- Old passwords and closed accounts come back with a backup. The guide says what to do about them.
- The check shows that a backup is complete, not that nobody has tampered with it.
- The guide is long, and sends the reader to Claude, an AI assistant, when something unusual happens. The part about losing the whole Pi was only partly tried.
- Some small faults in the guide are known, most of which need a wrong step or an unusual name. They wait for pull request 2.

## What happens next

1. The owner reads [the evidence](evidence.md) and decides.
2. If the answer is yes, the pull request is opened. When its checks pass, the owner merges it, and it goes live by itself. It can be undone without losing data, but that brings the old, unsafe steps back.
3. We recommend [a rehearsal on the Pi](deployment-plan-1-restore.md#rehearsal-on-the-pi-if-you-want-it) soon afterwards. It loads a real backup and then gives up on purpose. The site stays up, and the database in use isn't changed.
4. Pull request 2 follows. It is meant to stop a cut-short football download from replacing a full season.
