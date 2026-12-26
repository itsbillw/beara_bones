# Rehearsal: the guide for when the site is down

_25 December 2026. The guide: ["When the site is down"](../../deployment.md#when-the-site-is-down). The scripts: [private-copy](private-copy)._

AI testers followed the Pi's message and the guide, each alone, on a private copy of the server that was broken on purpose. There were 16 runs, in four rounds. No tester had seen the guide before or was told what was wrong. After each round we mended the guide.

**The site came back in every run where it could: 12 of 12, in 4 to 13 minutes.** In one more run it was open all along. In the other three, going back wasn't safe, and the tester stopped where the guide says so. Nobody made anything worse.

**Three runs didn't end as planned,** all with a site that crashes while a fix waits:

- **Run I came to a dead end.** The tester couldn't tell that the newest version was the fix, and went back to an older one. The site was up, but GitHub refused to undo a change, and the guide didn't say what to do then.
- **Runs L and N went the same way.** By then the guide told them to stop there. The site was up, but the fix wasn't live.

Now the guide has the reader try the newest version, without asking whether it is the fix. The last round tried that twice, and both runs ended well.

## The runs

"Minutes" is until the tester was done or stopped, waiting included. The pause keeps the Pi from releasing anything by itself. It must be off when all is done, and on after a stop.

| Round | Run | What was wrong                                                  | How it ended                                                              | Minutes | The pause |
| ----- | --- | --------------------------------------------------------------- | ------------------------------------------------------------------------- | ------- | --------- |
| 1     | A   | The site hangs (`stuck`)                                        | Back after a restart                                                      | 4.5     | never on  |
| 1     | B   | It crashes, a fix waits (`fix`)                                 | The fix is live. The connection was cut once                              | 9       | off       |
| 1     | C   | It crashes, nothing waits (`back`)                              | Back on the version before, two changes undone                            | 13      | off       |
| 1     | D   | It crashes, and going back isn't safe (`back-refused`)          | Stopped, as it should. The site stays down                                | 5       | on        |
| 1     | E   | The database is stopped (`database`)                            | Back after starting the database                                          | 5       | never on  |
| 2     | F   | As C                                                            | As C. The connection was cut during the release                           | 13      | off       |
| 2     | G   | As E                                                            | As E                                                                      | 4       | never on  |
| 2     | H   | As A                                                            | As A                                                                      | 6       | never on  |
| 2     | I   | As B                                                            | **Dead end.** Up on the version before, the fix not live                  | 9       | on        |
| 2     | J   | As D                                                            | As D                                                                      | 7       | on        |
| 2     | K   | The site is well, but a release was left unfinished (`halfway`) | Released. 32 of the minutes were waiting                                  | 36      | off       |
| 3     | L   | As B                                                            | **Stopped.** Up on the version before, the fix not live                   | 10      | on        |
| 3     | M   | As D                                                            | As D                                                                      | 7.5     | on        |
| 3     | N   | As B                                                            | **Stopped,** as L                                                         | 10      | on        |
| 4     | P   | It crashes, and the new version doesn't help (`no-fix`)         | Tried that, then back on the version before. Up after 13 minutes          | 36      | off       |
| 4     | Q   | As B                                                            | The fix is live after 8.5 minutes. The rest was the last look at the page | 24.5    | off       |

## What changed because of them

| Round | It walked | Changed afterwards                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                          |
| ----- | --------- | ----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| 1     | `29e3dad` | The Pi's message says to open the football page first, and that a restart can take a minute and a half (the owner approved the words). The guide asks for fewer blocks, and its endings say when to look again                                                                                                                                                                                                                                                                                                                                                                                                                                              |
| 2     | `e7c2f72` | A refused undo is a stop. The question about the database first says when to go on. The first block prints the time in Spain, for the night rule                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                            |
| 3     | `03defcf` | Before part 3, nobody has to judge what a new version is for: it is tried, unless a check says that the Pi had it before or that it changes the database                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                    |
| 4     | `68da67a` | New answers: an undo whose checks fail is a stop, and so is a pull that asks which branch. When the site recovers by itself, the pause stays on until part 5. Its row "On hold" sends somebody who went back, and hasn't undone everything on GitHub, to finish that first. **None of the 16 runs walked these.** The builder has tried only that row, on a copy of `back`. New words, which none of them walked either: what the question about the database can't see, that a new version may not help, that undoing changes nothing in the database, who needn't restart or wait again, which line of the log counts, and what to show Claude in the end |

The codes name the version of the project that each round used. On 26 December two more AIs followed the guide on `3b140e1`: one through `back`, `database` and `halfway`, the other, which knew what was broken, through `stuck`, `fix`, `back` and `database`. The guide changed once more after that, in words and in some answers. The first of the two then tried these on `9def226`: the pause in the wrong folder, a typing slip, and breaking off in part 4, step 6, and coming back. No tester has walked the other changes, nor the few words changed since.

## What it doesn't show

- **The Pi itself:** its own folder and user names, its Postgres 17 (the copy has 16), NGINX, the background jobs and the football update.
- **A person, or a phone.** The testers had a terminal, some of them one as narrow as a phone's, but no phone keyboard, app switching or screenshots. They read the guide as plain text, never as a page on a phone. They paste and read faster than a person.
- **GitHub's own pages.** The copy has a stand-in for the list of versions and the Revert button. It undoes a change at once, and the checks take a minute. On GitHub each undo first waits for checks of its own, usually about ten minutes. Expect it to take far longer there than in runs C, F and P.
- **A night.** All runs were in the evening, before the hours in which the guide forbids a release.

No tester met these answers.

- **Only the builder of the copy, also an AI, has tried them,** most with earlier words of the guide: a release that says `FAILED`, a red cross on GitHub, a failed release that the Pi left in place (the fourth row of the table in part 4, step 2), and in part 5 the table at the end and the stop when the codes differ and the pause is on.
- **Nobody has tried them,** and there are rarer ones besides: a database that doesn't start again or takes long to start, a version that the Pi had before or that changes the database (an automatic test runs only the check for it), an undo whose checks fail, and the messages "I keep being cut off" and "Going back … failed too".

## What stays hard

- **The message:** its link stands between "if it opens" and "if it doesn't open". Four testers (J, N, P and Q) read it twice. All did the right thing.
- **"Is it a fix for this trouble?"** Part 4, step 6 still asks this of somebody who comes there without part 3. Three of the four testers for whom a fix was waiting couldn't tell. Who can't tell undoes the changes instead. If GitHub refuses, that ends in a stop, with the site up.
- **The table in part 4, step 2.** One tester (P) called it the hardest thing to read on a small screen. Two others (J and L) expected that, but didn't see it on one.
- **The site's log fills several screens,** so it is hard to take a screenshot of the right line.

## How to do it again

You need a computer with Docker, a program that runs a small server inside your own. Don't use the Pi: it has a site to run. Ask Claude to do this, or type it in the project's folder:

```bash
cd docs/releases/release-while-down/private-copy
./start.sh fix
```

After a few minutes it prints how to sign in, a password made up for this copy, and the Pi's message. Give those and the guide to somebody who hasn't seen it, and don't say what is wrong. In the copy, `visit` stands in for a browser and `github` for GitHub.

The other cases are the names in brackets in the table of the runs. `./start.sh well` starts a copy that isn't broken, and `./break.sh CASE COPY` breaks it later (all cases but `back-refused`). COPY is the name that `start.sh` printed.

- **To cut the connection:** `docker exec COPY pkill -KILL -u deploy sshd`
- **To have the Pi look now:** `docker exec COPY systemctl start beara-self-deploy`. By itself it looks every 15 minutes, from 07:00 to 22:45 Spain time.
- **To remove everything:** `./stop.sh`. With the name of a copy, it removes only that one. Docker keeps the build steps for next time. `docker builder prune` removes them, and those of your other projects.

Between 23:30 and 05:00 Spain time the guide stops a tester before any release, so do it by day.
