# Trial of the restore steps

**Date:** 30 December 2026. **Guide:** [Restore a database backup](../../deployment.md#restore-a-database-backup). First as it was at `2a553bf`. The parts that went wrong were then done again with the mended text, `8f8c6dc`, but for four where only words had changed, and the box for a drive (7) once more at `bd69616`.
**Who:** an AI tester who hadn't written the guide, following it word for word. **Where:** on a private copy, never on the Pi.

## In short

**The steps work.** A whole restore ended with the right football page, and the account that had been deleted was back. The site was down for 20 seconds. On the Pi it will be longer: nobody has timed it there.

**In an ordinary restore, nothing that went wrong could harm the live database.** Bad backups, wrong names, dropped connections and steps typed twice all left it exactly as it was.

**Ten things in the guide were mended.** The two that mattered most:

- A load that went well could end with the words `LOAD FAILED` on the screen.
- After losing the Pi, step 9 would have led to deleting the restored database. It now says that it isn't for a new Pi.

**The guide has changed since.** Three reviewers of the release check followed it again as it was at `d82f041`. An ordinary restore worked, but "Give up" after a swap deleted the backup's copy and took the pause off, two boxes gave a wrong answer in another folder, the load box typed twice said `LOAD FAILED`, closed accounts came back without a word, and a folder's name on a drive could act as a command. So these boxes are no longer the ones of this trial: the first block, step 0 (item 2), step 1 (item 2), step 3 (create and load), step 5, step 6 (item 1), "Give up" (item 2), and the search on a drive. Tests type the new ones, and an AI followed them by hand on throwaway databases.

**Not checked:** anything on a real Pi. The [list at the end](#what-was-not-checked) says what that means.

## What it was tried on

| Part         | In the trial                                                                                                                                                                 |
| ------------ | ---------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Two servers  | An "old Pi" and a "new Pi", as containers on another computer. Each ran the real site with its worker, Postgres 17.12 and the Garage file store. The old one ran Dagster too |
| The user     | An ordinary one, whose `sudo` asks for a password                                                                                                                            |
| The phone    | A terminal 48 letters wide, over a real `ssh` connection. The boxes were pasted whole, and also line by line, as some apps do                                                |
| The data     | A made-up league: 2 seasons, 762 games. The names of the database and its user were others than the guide's                                                                  |
| The trouble  | After the backup, an account was deleted, the league's name was spoiled and the owner's password was changed                                                                 |
| Untouched?   | Before and after each part, a count of all tables and rows, and a checksum (a number that changes if anything in them does) of the live database                             |
| The internet | None, so that nothing could reach a real server                                                                                                                              |
| The clock    | The guide's hours were ignored                                                                                                                                               |

## What went wrong, and what was mended

| #   | What happened                                                                                                                                     | Now                                                                                                                 |
| --- | ------------------------------------------------------------------------------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------- |
| 1   | Step 3: after a quick load, the terminal printed the whole box again, with `LOAD FAILED` in it, under `LOADED`                                    | The box starts the load in a way that the terminal doesn't comment on. A test checks it                             |
| 2   | After losing the Pi, step 8 led on to step 9. There the "old" database is the empty one, and the steps end with deleting the restored one         | Step 9 says that it isn't for a new Pi. A test checks it                                                            |
| 3   | Step 0: on a phone, each file's name broke over two lines                                                                                         | The list shows only the names, and each fits on one line. A test checks it                                          |
| 4   | After three wrong passwords, `sudo` stops asking. The guide then said to give up or stop, although nothing had been done                          | "Type the same box again", in "Good to know" and in step 7                                                          |
| 5   | Step 8, on a Pi without Dagster: "Unit … not found" had no answer, and the football part of the box didn't run                                    | Leave that name out, and type the box again                                                                         |
| 6   | Step 9: after swapping back, the football page showed the rejected copy's results for some minutes                                                | The step says so: up to ten minutes                                                                                 |
| 7   | After losing the Pi: "copy them from there" had no command for a drive                                                                            | A box finds the backups, also in a backup of the whole disk, where some folders are closed to you. A test checks it |
| 8   | After losing the Pi: step 0 said to stop if the files begin with another name, which is normal there                                              | It says to go on                                                                                                    |
| 9   | Setting up the database: pasted line by line, the second line of a box became the password of the database's user                                 | The second line waits for the first. A test checks it                                                               |
| 10  | An off-site folder with a space in its name broke three boxes. And "item 8 if that one sent you here" couldn't be answered after signing in again | The name is in quotes, and a test checks it. The answer asks whether step 7 is done                                 |

Each part was done again after its mend, but for 2, 6, 8 and the answer in 10. Only words changed there.

Two smaller ones: the off-site logs opened in a reader that a phone can't easily leave, and step 0 had a sentence about a date that is no longer shown.

## An ordinary restore

Done twice from start to end: once with whole boxes pasted, and with `sudo` made to forget the password before each box that uses it, and once line by line.

| Step                   | What came back                                                                                       | Where I hesitated                                                                                                  |
| ---------------------- | ---------------------------------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------ |
| 0. Choose the backup   | The live name, `NOTHING LEFT`, the list of files. The copy prints nothing                            | The names broke over two lines (3)                                                                                 |
| 1. Pause               | `deploys.log`, `inactive`, `FREE`                                                                    | No                                                                                                                 |
| 2. Check               | `WHOLE` and the file's name                                                                          | No                                                                                                                 |
| 3. Load                | The room on the disk, `CREATED`, `LOADED`                                                            | Is it `LOADED` or `LOAD FAILED`? (1). Once I typed the box that deletes in place of the load. The answers led back |
| 4. Make ready          | "No migrations to apply.", `READY`, "Password changed successfully". A weak password: it asked again | No                                                                                                                 |
| 5. Compare             | The same number of tables, the league, and the deleted account back in the list                      | No                                                                                                                 |
| 6. Stop the site       | `FREE`, three times `active`, then none                                                              | No                                                                                                                 |
| 7. Swap                | `SWAPPED`                                                                                            | No                                                                                                                 |
| 8. Start, and look     | "published 17 tables". The football page showed the right table, and signing in worked               | No                                                                                                                 |
| 9. Swap back           | `SWAPPED BACK`, then `GIVEN UP`. The live database was exactly as before the restore                 | The football page still showed the rejected copy (6)                                                               |
| 10. Take the pause off | `deploys.log`, and no `.deploy-hold`                                                                 | No                                                                                                                 |
| Later: delete          | "Backed up the database to …", `DELETED`, nothing left behind                                        | Item 3 asks for a football update that says "Passed". Without the internet there was none                          |

The football page was looked at in a real browser, at the size of a computer and of a phone. The picture isn't in the project.

**The old password and the old browser.** A browser that was signed in on the day of the backup was sent to the sign-in page. The password from that day no longer worked after step 4, item 3. Without that item it does, as the guide warns.

## Bad backups

The live database had 36 tables and 8,565 rows before all of these, and the same rows after them.

| The file                                    | Step 2 | If you load it all the same                                                                   |
| ------------------------------------------- | ------ | --------------------------------------------------------------------------------------------- |
| Cut short at 97%                            | `BAD`  | `LOAD FAILED`                                                                                 |
| Damaged in the middle                       | `BAD`  | `LOAD FAILED`                                                                                 |
| Empty                                       | `BAD`  | `LOAD FAILED`                                                                                 |
| Missing                                     | `BAD`  | `LOAD FAILED`                                                                                 |
| Half a backup, packed again as a sound file | `BAD`  | **`LOADED`, and steps 4 and 5 look normal.** Only step 2 finds it, so never go on after `BAD` |

## When something gets in the way

| What was tried                                                             | What came back                                           | The live database |
| -------------------------------------------------------------------------- | -------------------------------------------------------- | ----------------- |
| The phone switched off during a long load, and a connection that went dead | The load went on to `LOADED`                             | Unchanged         |
| The load pasted again while it ran                                         | No harm: 2,500,001 rows, each of them once               | Unchanged         |
| Giving up during the load                                                  | `NOT GIVEN UP`                                           | Unchanged         |
| Swapping while a window was open, for more than ten seconds, twice         | `NOT SWAPPED`. The second box named the window's program | Unchanged         |
| Swapping without step 6                                                    | `NOT SWAPPED`                                            | Unchanged         |
| Swapping with a mistyped name, or with nothing loaded                      | "does not exist", `NOT SWAPPED`                          | Unchanged         |
| Swapping twice, and swapping back twice                                    | The second time `NOT SWAPPED`, or `NOT SWAPPED BACK`     | Unchanged         |
| Every box for the database after a new sign-in, without the first block    | "type the first block again"                             | Unchanged         |
| Giving up before the swap, also with the site stopped                      | `GIVEN UP`, and nothing left behind                      | Unchanged         |
| "Where am I?", at several points along the way                             | The right row of its table                               | Unchanged         |

## After losing the Pi

A new, empty server was set up from the guide. All nine items were followed, but for self-deploying.

| Part                  | What came back                                                                                                                                                                                                 |
| --------------------- | -------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| The database backups  | Fetched from an encrypted off-site copy, and with the new box from a folder that stood in for a drive, with a space in its name. The name of the old database user was found, although some files were damaged |
| The football files    | `COPIED` from both places, 46 files. With a wrong name, or the store stopped: `NOT COPIED`                                                                                                                     |
| Steps 2 to 7          | As above                                                                                                                                                                                                       |
| Building the football | "0 failed; published 17 tables", after 19 seconds                                                                                                                                                              |
| The site              | The right football page, and signing in worked                                                                                                                                                                 |
| The database          | The same as the old one, but for the notes of newer football updates                                                                                                                                           |
| The off-site backup   | Set up again as the guide says. Its restore test passed                                                                                                                                                        |

## Releasing this change, and going back

Tried on the same copy, for the [deployment plan](deployment-plan-1-restore.md): today's version (`ffbdfb3`), then this one (`8f8c6dc`), then back again. Each release took about 6 seconds there. The football page opened each time, with the right version at its bottom, and the database was the same before and after. The buttons on GitHub weren't tried.

- **The rehearsal that the plan offers** (steps 0 to 5, then giving up): every answer was as the plan says. The live database was the same before and after, and nothing was left behind.
- **The new steps on the version before,** as after going back: a whole restore worked. Only one box doesn't, the one that brings the football files to a new Pi. It needs this release, and says `NOT COPIED` without it.

## What was not checked

- **A real Pi:** its processor, its speed, its version of Linux (the trial had Ubuntu 24.04), and the server's own settings. So there are no times for the Pi.
- **The real database,** its size and its backups.
- **A real phone app.** The terminal was as narrow as a phone's, but was a computer's.
- **A real drive.** It was a folder on the same computer, already open, so `lsblk` listed it. What the guide says about a drive that the Pi hasn't opened wasn't tried.
- **A real off-site company.** The encrypted copy was in a folder on the same computer.
- **A football update from the internet after a restore,** and so item 3 of "Later".
- **On the new Pi:** installing programs from the internet, fetching the project from GitHub, Dagster, self-deploying, and a new Pi whose football files are lost.
- **A connection that drops while the football tables are built again.**
- **Garage's own folders** from a backup of the whole disk, which is the kind of copy that you have on your drive. They were tried in an earlier round, on throwaway stores. The guide sends you to Claude for them.
- **A backup that belongs to another database user.** Only the automatic tests try that.
