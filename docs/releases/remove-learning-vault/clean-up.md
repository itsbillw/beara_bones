# Clean up after the learning vault

The release took the learning vault off the site and dropped its tables. Its files are still in three places: the off-site copy, the store on the Pi and the site's saved copies. This list deletes them. You do it once, on the Pi, in about half an hour.

**This can't be undone.** The release can: press **Revert** on its pull request. So if you have any doubt about the release, go back first, and don't begin this list.

## Before you begin

- **Wait until the release has been live for a day,** with a night in between. Step 3 checks that a good backup from after the release is off the Pi.
- **Begin between 08:00 and 20:00 Spain time,** and finish the same day. The football update and the backups run at night, and the numbers you compare would change.
- **Type every command as the site's own user,** in the project's folder. The guide calls them `deploy` and `/srv/beara_bones`. Yours have other names: step 2 takes you to your folder and shows your user.
- **`offsite:beara` is the guide's name for the off-site copy.** If step 2 shows another one after `BACKUP_REMOTE=`, put yours in its place in every command.
- **Looking changes nothing.** Only the steps with **Delete** in them do. Each one names one thing, and a step before it shows what is in there.
- **If you see an error, or the name of a file or folder, that the table doesn't expect, stop.** Extra lines are normal if they are sizes, dates, a menu of choices, a "NOTICE" that rclone goes on without asking, or the command itself.
- **"Stop" means:** change nothing more, open a Claude Code session on this project, and show it the last lines on your screen. Leave out passwords, keys and the `.env` file. The site works meanwhile, and nothing gets worse by waiting.
- **If the connection drops,** sign in, do step 2 again, and go back to the step you were at. If it was a **Delete**, do the look before it first. For step 10, that means going back to step 8.

## The list

The boxes A to F are below the table. Write the three numbers down as you go:

Football off-site, step 4: \_\_\_\_ Backups off-site, step 4: \_\_\_\_ Football on the Pi, step 12: \_\_\_\_

| #   | Do exactly this                                                                                                                  | You should see                                                                                                                                                                                                                                                                                                     | If you don't                                                                                                                                                                                                                                                                                              |
| --- | -------------------------------------------------------------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------ | --------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
|     | **First, make sure that all is well**                                                                                            |                                                                                                                                                                                                                                                                                                                    |                                                                                                                                                                                                                                                                                                           |
| 1   | On your phone or computer, open `itsbillw.eu/data`, and then `itsbillw.eu/learning/login/`.                                      | The league table. Then "This page wandered off."                                                                                                                                                                                                                                                                   | Stop.                                                                                                                                                                                                                                                                                                     |
| 2   | Sign in to the Pi and paste box A.                                                                                               | `deploys.log`. The same name twice. The time in Spain. The last release, such as "2026-12-29T11:05:33+00:00 Deployed abc1234". Then `BACKUP_REMOTE=` with a name, `S3_FOOTBALL_BUCKET=football` and `S3_LEARNING_BUCKET=learning`. The last two may be missing: that means the same names.                         | The line of the last release says `failed`, such as "Deploying abc1234 failed: …": stop. Two different users: sign in as the second one, and paste it again. No `BACKUP_REMOTE=`, or another bucket name: stop.                                                                                           |
| 3   | `make restore-test`                                                                                                              | After a minute or two, a line such as "Restored beara_bones-20261230t033000z.sql.gz (5h old): 17 tables, 1 users, 60 publishes". The name holds the backup's date and time: here 30 December 2026, 03:30. **It must be later than the release that step 2 showed.** Both are an hour or two behind Spain's clocks. | An older time: come back tomorrow. An error: stop.                                                                                                                                                                                                                                                        |
|     | **The off-site copy**                                                                                                            |                                                                                                                                                                                                                                                                                                                    |                                                                                                                                                                                                                                                                                                           |
| 4   | `rclone size offsite:beara/football` and then `rclone size offsite:beara/db`                                                     | "Total objects" and a number, twice. Write both down.                                                                                                                                                                                                                                                              | Stop.                                                                                                                                                                                                                                                                                                     |
| 5   | Look: paste box B.                                                                                                               | Lines with a size and a name. Every name begins with `users/` or `thumbnails/`. The very last line names the folder `offsite:beara/learning` and says "Skipped purge directory as --dry-run is set". That line shows even when nothing is there or the copy can't be reached, so go by the lines above it.         | "directory not found": there is nothing here, so go to step 8. No names and no error: type `rclone lsd offsite:beara`. If it shows `db` and `football` but no `learning`, there is nothing here either, so go to step 8. Otherwise stop. Any other error, or a name that begins with anything else: stop. |
| 6   | **From here on there is no way back.** **Delete** the vault's files off-site: `rclone purge -i offsite:beara/learning`           | A question, such as `purge directory "Encrypted drive 'offsite:beara/learning'"?` **Read the name.** If it ends in `/learning`, type `y` and Enter. If it then asks about a file with a long scrambled name, type `!` and Enter: that means all the files in this folder.                                          | Another name in the question: type `q` and Enter, and stop. Enter alone counts as yes.                                                                                                                                                                                                                    |
| 7   | `rclone size offsite:beara/football` and then `rclone lsd offsite:beara`                                                         | The number of step 4. Then `db`, `football` and perhaps `replaced`, but no `learning`.                                                                                                                                                                                                                             | Stop.                                                                                                                                                                                                                                                                                                     |
| 8   | Look for the vault's older versions: paste box C.                                                                                | Lines such as `20261224T033000Z/learning/`. Or `NO OLDER VERSIONS`: then go to step 11. "directory not found" may show above it.                                                                                                                                                                                   | `STOP`, or no answer at all: stop.                                                                                                                                                                                                                                                                        |
| 9   | Look: take the first line, and type its time in this command: `rclone ls offsite:beara/replaced/20261224T033000Z/learning`       | Names that begin with `users/` or `thumbnails/`.                                                                                                                                                                                                                                                                   | "directory not found", or nothing at all: check the time against the line of step 8, and try once more. The same again, any other error, or a name that begins with anything else: stop.                                                                                                                  |
| 10  | **Delete** these: `rclone purge -i offsite:beara/replaced/20261224T033000Z/learning` with the same time. Then go back to step 8. | The question of step 6, with this time and `/learning` at the end. Answer in the same way. Back at step 8, the line is gone.                                                                                                                                                                                       | Another name in the question: type `q` and Enter, and stop. The same line is still there at step 8: stop.                                                                                                                                                                                                 |
| 11  | `rclone size offsite:beara/football` and then `rclone size offsite:beara/db`                                                     | The two numbers of step 4.                                                                                                                                                                                                                                                                                         | Stop.                                                                                                                                                                                                                                                                                                     |
|     | **The store on the Pi**                                                                                                          |                                                                                                                                                                                                                                                                                                                    |                                                                                                                                                                                                                                                                                                           |
| 12  | `garage bucket list` and then `garage bucket info football`                                                                      | A list with `football` and `learning`. Then, among other lines, "Objects:" and a number. Write it down. Every `garage` command may first print lines marked "INFO": they are normal.                                                                                                                               | "Permission denied": put `sudo` and a space in front of this and every `garage` command below. "command not found": stop. No `learning` in the list: go to step 17.                                                                                                                                       |
| 13  | Look: `garage bucket info learning`                                                                                              | "Global alias: learning" and "Objects: 0". There may be a line "Unfinished uploads".                                                                                                                                                                                                                               | "Objects:" with another number: some files stayed behind. Do box D, and then this step again.                                                                                                                                                                                                             |
| 14  | **Delete** what is left of broken-off uploads: `garage bucket cleanup-incomplete-uploads --older-than 1d learning`               | "no uploads deleted", or a number of them.                                                                                                                                                                                                                                                                         | Stop.                                                                                                                                                                                                                                                                                                     |
| 15  | **Delete** the empty bucket: `garage bucket delete --yes learning`                                                               | "Bucket … has been deleted."                                                                                                                                                                                                                                                                                       | "Tried to delete a non-empty bucket": nothing has happened. Go back to step 13. Anything else: stop.                                                                                                                                                                                                      |
| 16  | `garage bucket list` and then `garage bucket info football`                                                                      | `football`, but no `learning`. "Objects:" with the number of step 12.                                                                                                                                                                                                                                              | Stop.                                                                                                                                                                                                                                                                                                     |
|     | **The site's saved copies**                                                                                                      |                                                                                                                                                                                                                                                                                                                    |                                                                                                                                                                                                                                                                                                           |
| 17  | Look: `ls beara_bones/cache`                                                                                                     | Names that end in `.djcache`, and two folders, `crests` and `file_store_notes`.                                                                                                                                                                                                                                    | "No such file": do step 2 again.                                                                                                                                                                                                                                                                          |
| 18  | **Delete** the files, but not the two folders: paste box E.                                                                      | `cleared` on the last line.                                                                                                                                                                                                                                                                                        | Stop.                                                                                                                                                                                                                                                                                                     |
| 19  | `ls beara_bones/cache`, and then open `itsbillw.eu/data`.                                                                        | `crests` and `file_store_notes`, and perhaps a few new names, as the site makes new copies at once. The league table, with its badges.                                                                                                                                                                             | Reload the page after a minute. Still wrong: stop.                                                                                                                                                                                                                                                        |
| 20  | Look: `ls beara_bones/media`                                                                                                     | "No such file or directory". Or nothing at all, which means an empty folder: that is fine too.                                                                                                                                                                                                                     | It lists something: the site once kept uploads there. Delete nothing, and stop.                                                                                                                                                                                                                           |
|     | **The settings that nobody reads**                                                                                               |                                                                                                                                                                                                                                                                                                                    |                                                                                                                                                                                                                                                                                                           |
| 21  | Look: paste the first command of box F.                                                                                          | Up to three lines, which begin with `S3_LEARNING_BUCKET=`, `LEARNING_MAX_UPLOAD_MB=` and `LEARNING_INVITE_EXPIRY_DAYS=`.                                                                                                                                                                                           | Nothing: go to step 23.                                                                                                                                                                                                                                                                                   |
| 22  | **Delete** these three lines: paste the second command of box F. Then paste the first one again.                                 | Nothing, both times.                                                                                                                                                                                                                                                                                               | Stop.                                                                                                                                                                                                                                                                                                     |
| 23  | `.venv/bin/python beara_bones/manage.py check`                                                                                   | "System check identified no issues".                                                                                                                                                                                                                                                                               | Stop, and don't restart anything: the site goes on as it is.                                                                                                                                                                                                                                              |
|     | **The next morning**                                                                                                             |                                                                                                                                                                                                                                                                                                                    |                                                                                                                                                                                                                                                                                                           |
| 24  | Do step 2, and then `rclone lsd offsite:beara` and `rclone lsf offsite:beara/db`                                                 | No `learning`. In the second list, a name with last night's date. No message in Telegram that the off-site backup failed.                                                                                                                                                                                          | Stop.                                                                                                                                                                                                                                                                                                     |

**The point of no return is step 6.** From there on, the vault's files are gone.

**Box A,** for step 2, and after every new sign-in:

```bash
cd "$(systemctl show -p WorkingDirectory --value beara-self-deploy)" && ls deploys.log
id -un && systemctl show -p User --value beara-self-deploy
TZ=Europe/Madrid date +%H:%M
tail -n 1 deploys.log
grep -E '^(BACKUP_REMOTE|S3_FOOTBALL_BUCKET|S3_LEARNING_BUCKET)=' .env
```

**Box B,** for step 5. It only looks:

```bash
rclone ls offsite:beara/learning
rclone purge --dry-run offsite:beara/learning
```

**Box C,** for step 8. It only looks:

```bash
found="$(rclone lsf -R --dirs-only --max-depth 2 offsite:beara/replaced)"; result=$?
case $result in
  0|3) grep '/learning/$' <<< "$found" || echo "NO OLDER VERSIONS" ;;
  *) echo "STOP: the list failed" ;;
esac
```

**Box D,** only if step 13 says so. The first command lists the files that stayed behind. Every name must begin with `users/` or `thumbnails/`. If one doesn't, stop:

```bash
.venv/bin/python beara_bones/manage.py shell -v 0 -c "from football.object_store import get_s3_client as store
for f in store().list_objects('learning', recursive=True): print(f.object_name)"
```

The second one **deletes** them, and names each:

```bash
.venv/bin/python beara_bones/manage.py shell -v 0 -c "from football.object_store import get_s3_client as store
for f in store().list_objects('learning', recursive=True): store().remove_object('learning', f.object_name); print('deleted', f.object_name)"
```

**Box E,** for step 18. It **deletes** the site's saved pages. The site makes them again when somebody visits:

```bash
.venv/bin/python beara_bones/manage.py shell -v 0 -c "from django.core.cache import cache; cache.clear(); print('cleared')"
```

**Box F,** for steps 21 and 22. The first command only looks:

```bash
grep -E '^(S3_LEARNING_BUCKET|LEARNING_MAX_UPLOAD_MB|LEARNING_INVITE_EXPIRY_DAYS)=' .env
```

The second one **deletes** the three lines:

```bash
sed -i -E '/^(S3_LEARNING_BUCKET|LEARNING_MAX_UPLOAD_MB|LEARNING_INVITE_EXPIRY_DAYS)=/d' .env
```

## Good to know

- **Why step 6 matters most.** The off-site copy never deletes. The files that you deleted in the vault are still there, and nothing takes them away by itself.
- **The older versions of steps 8 to 10 would go by themselves,** 90 days after each was replaced. These steps only make it sooner.
- **Steps 21 and 22 are for tidiness.** Leaving the three settings does no harm. Nor does the vault's address in the web server's settings: leave that alone.
- **Just before the clean-up, did you change a league's calendar in the admin?** Then save that league once more after step 18 ([why](../../deployment.md#operations)).

## What this list doesn't reach

- **Copies of the database from before the release** still hold the titles, tags and file names of your notes, and the e-mail addresses you invited, but no note's text. They go by themselves: the ten on the Pi as new ones take their place, those off-site after 90 days.
- **The Pi's own backup at 04:00,** if it copies the store or the whole disk. This project doesn't know where that goes or how long it is kept. Look there yourself.
- **Storage that keeps deleted files for a while.** Some providers call it "versions", "snapshots" or a bin. Look on your provider's page, and empty it there if you want them gone sooner.
- **The site's log** can name a file whose upload failed. The Pi drops old lines by itself.
- **An old copy of the project on your own computer** can hold files from the vault, in `beara_bones/media/`.

## If you have to undo the release after this

The vault comes back empty, and the nightly backup fails until it has an empty bucket again. [The guide has the commands](../../deployment.md#the-learning-vaults-removal-once-after-the-release-that-removes-it).

## What was tried

On 28 December 2026 an AI followed this list from step 2 to step 24 on another computer, with every command as it was written then. It used a made-up project folder with the site's production settings, a real database, a real Garage (version 2.6.0) and rclone 1.60.1. The version before this release had filled the store and the off-site copy, football's files included. One vault file and a broken-off upload had stayed behind.

- **Football's files and the backups were all still there afterwards,** with the same numbers at each step. The next off-site backup worked, and so had the restore test.
- **Two kinds of off-site storage were tried,** both encrypted: a plain folder, and storage like Amazon's S3. The second one asks about the scrambled name in step 6.
- **The version before was put back afterwards.** Its nightly backup failed until it had an empty bucket, as described above.

**The wording changed after that trial:**

- A rule under "Before you begin" says which surprises mean stop, and which extra lines are normal.
- Step 2 says what to do if the last release failed.
- Steps 5, 8 and 9 no longer take a silent or failed look to mean that there is nothing there, and step 10 says when to stop. Box C now says which of the two it was.
- Step 12 says that `garage` prints lines marked "INFO", which are normal.
- Step 20 covers an empty folder.
- Box F is now two commands, a look and a delete, and steps 21 and 22 say which to paste.

**Tried again, the same day,** with rclone 1.60.1 and made-up folders: boxes B and C, and the command of step 9, against encrypted storage of both kinds. Each had files to find, or had none. Storage reached over the network was also tried with the connection cut. Both commands of box F ran on a made-up settings file. The whole list was not followed again.

On storage like Amazon's S3, a folder that isn't there prints nothing, not "directory not found". So step 5 then has you look at the list of folders.

**Not checked:**

- Anything on the Pi, by a person or from a phone.
- Your own kind of off-site storage, if it is another one, and whether it keeps deleted files for a while.
- Whether your `garage` command needs `sudo`, or is there at all. That depends on how Garage was installed.
- Step 14 with an upload that is more than a day old. With a newer one and a shorter time, the same command took it away.
- Steps 1 and 19 in a browser on the live site.
