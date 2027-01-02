# No lost data: summary for stakeholders

The work came in two pull requests. (A pull request is a set of changes that the owner approves before it goes live.)

- [Pull request 2, cut-short football downloads](#pull-request-2-cut-short-football-downloads): written on 2 January 2027, before its release.
- [Pull request 1, the guide for restoring a backup](#pull-request-1-the-restore-guide): written on 30 December 2026, before its release. It is live now.

## Pull request 2: cut-short football downloads

### In short

The football data comes from an outside supplier, one **download** for each league's season. A download that has clearly lost games or results is now **refused**: it isn't used, and the site keeps the copy it had. Before, a made-up answer of 12 games replaced a season of 380.

### What changes for you, the owner

- **You get a Telegram message** that names the league, says what is missing and what to do. Usually that is nothing: the nightly update tries again. One more message says when the league is updating again.
- **The Refresh button and its panel** on the football page say what was refused, and why.
- **If a drop is real,** because the league says so, you can look first (`make compare-download`) and then accept it, by typing the numbers that you accept.
- **The 90-day tidy-up** now always keeps the fullest copy of each season.
- **The small faults in the restore guide,** named further down this page, are mended.

Visitors see nothing of a refusal, except that the league's results stand still, and the "How this works" page counts it.

### What a message looks like

Made-up numbers:

> Premier League 2026/27 wasn't updated. The other 6 leagues are fine.
>
> The new download has 12 games, and ours has 380. 158 games with a result are missing. The site still shows ours.
>
> Nothing to do tonight: it tries again tomorrow. If a club has really left the league, or this goes on for three nights: (a link to the guide)

### What it doesn't do yet

- **It can't check the first download of a season.** There is nothing to compare it with.
- **Nor a season whose copy the file store has lost.** A short download would be let in.
- **Small losses can add up.** Each download is compared with the one before: 380 games, then 361, then 343.
- **A changed score, or a few withdrawn results, gets through,** as the supplier may be correcting a mistake.
- **If the Pi loses its football data file,** past seasons leave the site until somebody types `make rebuild-football`. A league that fails for another reason that night leaves it too. Both were so before this work.
- **It can't put an earlier download back** if you accept one by mistake.
- **It makes no new backups,** and doesn't protect against a dead disk.

Nobody has seen it work on the Pi yet. [The release plan](deployment-plan-2-download.md) says how to check, and how to go back.

## Pull request 1: the restore guide

### In short

The site keeps its accounts, its settings and the history of its football updates in a **database**. A **backup** is a copy of it. The guide for putting a backup back no longer begins by deleting the database that the site is using.

The new steps worked on private copies. Nobody has tried them on the Pi, the small computer that runs the site.

### What changed, and for whom

- **The owner,** who is the only one who restores backups, has a new guide. It checks the backup, loads it beside the database in use, compares the two, and only then swaps them. Until the swap you can give up. After it, you can swap back.
- **Visitors** will notice nothing, except that the site restarts once, as with every release.
- **Anyone who reads or reuses the project** can see the guide, how it was tried and what went wrong.

### Why it matters

The old steps deleted the database first and never checked the backup. A bad backup could have cost the owner everything in it. As far as we know, that never happened.

The owner chose written steps over a new tool, because a restore is rare and a tool is one more thing to look after.

### What was tried

AI testers did this on private copies, with a made-up league:

- **With a good backup,** a deleted account came back and the football page was right. Swapping back undid it.
- **With a cut-short, damaged, half-complete or missing backup,** the check said "BAD", and the database in use stayed as it was.
- **When the swap couldn't be done,** nothing changed.

The project's automatic tests passed, but for one group that hasn't run yet. GitHub runs that one when the pull request is open.

### What it didn't do

- **It makes no new backups.** If the Pi's disk fails, only a copy kept somewhere else helps. The project's own backup to another place isn't set up yet.
- **The automatic backup test isn't at work.** It can now notice a backup that was cut short, but it isn't set up on the Pi either.
- **It can't undo a release that removed something from the database.** The guide says to stop and ask for help.
- **It doesn't protect football results from a cut-short download.** That is pull request 2.

### Known limits

- We don't know whether the real backups load on the Pi, or how long a restore takes there. The site is down for the last part of it.
- A restore loses the changes to accounts and settings made since the backup. Football results are built again.
- Old passwords and closed accounts come back with a backup. The guide says what to do about them.
- The check shows that a backup is complete, not that nobody has tampered with it.
- The guide is long, and sends the reader to Claude, an AI assistant, when something unusual happens. The part about losing the whole Pi was only partly tried.
- Some small faults in the guide are known, most of which need a wrong step or an unusual name. They wait for pull request 2.

### What was to happen next

1. The owner reads [the evidence](evidence.md) and decides.
2. If the answer is yes, the pull request is opened. When its checks pass, the owner merges it, and it goes live by itself. It can be undone without losing data, but that brings the old, unsafe steps back.
3. We recommend [a rehearsal on the Pi](deployment-plan-1-restore.md#rehearsal-on-the-pi-if-you-want-it) soon afterwards. It loads a real backup and then gives up on purpose. The site stays up, and the database in use isn't changed.
4. Pull request 2 follows. It is meant to stop a cut-short football download from replacing a full season.
