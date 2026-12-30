# No lost data, pull request 1: decisions made during the build

This is the record of what Claude, as the lead, decided while the restore guide was being built and checked for release, without asking the owner first. Each ruling ends with what it costs if it was wrong. Any of them can be changed.

A1 to A3 are the three tasks of [the plan](../../superpowers/plans/2026-12-29-no-lost-data.md). "The wave" is the one round of mends after the review of the whole branch, before the release check. The `task-…` files that some lines name are the build's working papers, which aren't in the repository.

**The ones most worth a look:**

- **Ruling 20:** if the chosen backup is no longer among the Pi's ten, "Give up" keeps the guide's copy of it and says where. The plan said that it always deletes the copy. So a file with personal data can stay on the Pi for longer.
- **Ruling 6:** after losing the Pi, the new Pi's database user must have the old one's name. The plan had missed that.
- **Rulings 15 and 17:** the release plan recommends switching on the snapshots of Garage, the store of the football files, but gives no steps. That is for the owner to decide.
- **Ruling 18:** the final review ran on the same model as the earlier reviews. The stronger one needs paid credits.
- **Ruling 21 (a):** a backup file that somebody has tampered with could run commands on the Pi as the site's own user, though not as its administrator. The guide says to use only a file that has always been in your own hands. The security reviewer asks for the owner's yes to this one.
- **Rulings 32 and 33:** the last small faults that the release check found wait for pull request 2. One of them could mislead somebody who takes two wrong steps after a swap.

## Rulings I made

Word for word, in the order they were made.

- Ruling 1: the lead asks the ux-expert, on the written draft, beside A2's task review; what comes back goes into the same fix round — an implementer can't dispatch agents — cost if wrong: one more fix round.
- Ruling 2: the tests also put a stand-in `systemctl` on PATH — or a test would ask the real one — cost if wrong: none for users.
- Ruling 3: the tests run the commands with UV_NO_SYNC=1 and swap the settings module for the test one — so that parallel tests can't change the shared environment — cost if wrong: a test differs from the guide in two words.
- Ruling 4: A3's implementer stops after its step 6 checks; the lead runs the final review, then asks the owner — the skill's order — cost if wrong: none.
- Ruling 5: the ux-expert was asked "can somebody follow the draft from a phone?" and answered "yes, with small changes" (task-A2-ux-answer.md). All twelve word changes go into A2's fix round; the explanations of `~`, `G`/`M` and "migration" stay — the reader isn't an engineer, and the project says to explain each technical term the first time — cost if wrong: three short sentences too many.
- Ruling 6: Important 3 is partly plan-mandated (the plan says that steps 0 and 2 to 8 "work as they stand" on a new Pi). The guide changes, not the plan's aim: the new Pi's database user must have the old one's name, read from a backup before the user is made — the design wants a guide that works after losing the Pi, and the loading must stay with the site's own user — cost if wrong: one more item to type after losing the Pi.
- Ruling 7: A2's six minors go into the same fix round, not to the final review — they are single sentences in paragraphs that change anyway, Minor 2 could undo a good restore, and A3 follows the guide by hand next — cost if wrong: a slightly bigger re-review.
- Ruling 8: on a new Pi the off-site timers wait until the restore is done, as self-deploying does: "After losing the Pi", items 3 and 9 — or a copy of the still empty database goes off-site as the newest backup, and the next person takes the newest one — cost if wrong: the off-site copy starts some hours later. To be done by A3, which walks through that part anyway.
- Ruling 9 (replaces the "done by A3" of ruling 8): "After losing the Pi" leaves out the whole part "Off-site backups and the restore test" until the restore is done, in this fix round — the set-up runs that backup once by hand, so waiting only with the timers isn't enough — cost if wrong: the off-site copy starts some hours later. The two new minors go into this round too, for the reasons in ruling 7.
- Ruling 10: for the football files on a new Pi, the guide gives one box that hands rclone the store's settings through its environment, as offsite.py does, in place of making a remote by hand — no key is typed or left behind, and the hand-made one failed with the guide's own endpoint — cost if wrong: a longer box to keep right. Round 3 dispatched.
- Ruling 11: round 4 goes to a fresh implementer, as the skill says, but on the same model tier: the earlier one wasn't stuck, each round's own findings were mended, and the reviewer has tried the fix — cost if wrong: one more round.
- Ruling 12: "football files on a drive" (After losing the Pi, item 5) is mended in round 4, not left to A3 — it needs a real Garage, and A3 can then follow the finished words by hand. Two cases: plain files, and a copy of the store's own folders — cost if wrong: a longer item 5.
- Ruling 13: round 5 resumes round 4's implementer: they came fresh one round ago, they know the store trials, and what is left is five sentences — cost if wrong: an open point is parked at the cap and A3 meets it by hand. Nothing new may be added to the guide in this round.
- Ruling 14: decisions.md is written by the lead after the final review, not by A3's implementer — the final review can still add rulings and minors, and they must be saved word for word — cost if wrong: none for users.
- Ruling 15: the deployment plan names Garage's snapshots only as an open question for the owner, without steps — it is a live setting and the owner hasn't answered yet — cost if wrong: one paragraph to add after the answer.
- Ruling 16: A3's seven minors go into the same fix round, as in ruling 7: single sentences in papers that the owner follows alone — cost if wrong: a slightly bigger re-review.
- Ruling 17: the plan recommends switching on Garage's snapshots, and still gives no steps — the project asks for a recommendation with every decision, and the trials rescued 5 of 5 — cost if wrong: none, the owner decides.
- Ruling 18: the final review runs on the same model tier as the other reviews: the more capable one needs usage credits that this plan lacks (HTTP 429), and buying them is not the lead's call — cost if wrong: a fault that a stronger reviewer would have seen; /release-check still follows.
- Ruling 19: the one fix wave takes all eight findings and four deferred minors (:1675, restore-trial.md:3, the plan's line 3 and links, the readable .env) — nearly all are a sentence, and the guide changes anyway — cost if wrong: a bigger re-review.
- Ruling 20: "Give up" must never delete the last copy of a backup without saying so. The box itself keeps the copy when the original is gone from backups/, somewhere that step 0 doesn't clear on the next try — a reader on a phone may skip a check in words — cost if wrong: one file with personal data stays on the Pi longer, and the guide says where. This goes beyond the plan, which has "Give up" delete the copy in every case.
- Ruling 21: left as they are, from what the final review set aside: (a) a tampered backup could run psql's own commands as the site's user: the backups come from the Pi itself, and the administrator's rights are guarded; (b) settings made on the database itself aren't in a backup: the guide never makes any; (c) DB_NAME set elsewhere than in .env ends in "stop"; (d) Uptime Kuma may report the site down in steps 6 to 8: true, and the site is down then; (e) no decision record for "load beside, then swap": the guide says why, and the design asks for a record only for the download rule; (f) the guide's length: the ux-expert judged it; (g) the retry steps removed from the archived guide: the plan orders it — cost if wrong: small, each can be added later without harm.
- Ruling 22: after a plain "GIVEN UP" the chosen file can still be the oldest of the ten, and the next release then removes it: left as it is — it is the state from before the restore, and step 0 says that the Pi keeps only ten — cost if wrong: a reader who gives up and wants that same backup a day later must have an off-site or drive copy.
- Ruling 23: one more small mend for that Important, with its own re-review, although the build skill allows only one fix wave: the owner's standing rule is that important findings are fixed before the pull request, and it is one sentence. It goes into step 1's own answer to "No such file or directory", where the reader is stuck, and not into item 6, so that it also helps on any other Pi that has never released — cost if wrong: one more short round.
- Ruling 24: the three new Minors stay as they are. `mv` and `cp` overwrite a file of the same name only if one of the two is damaged or has no `name` file, as names hold the time to the second; "no longer in backups/" isn't exact in those same cases and errs on the safe side — cost if wrong: a damaged copy takes the place of another one of the same name.
- Ruling 25: the test picks the line by its beginning, `site()`, not by its place; no check in it changes. The plan's line 3 then names that commit, as "anything but papers" changed; the lasting links keep naming the guide's version, c54e610 — cost if wrong: none for users.
- Ruling 26: the optional mend that this re-review offers for step 1 stays undone — a Minor doesn't start another round, and each change to the guide moves its lasting links — cost if wrong: somebody who carries on after a failed first block could put the pause in the wrong folder and believe that it is on; a release in the middle can't harm the data, as the swap refuses while the site is connected.
- Ruling 27: the lead read this last diff (one line of a test chosen by its beginning, one word in the plan) in place of sending a reviewer, and runs every check again on the final version — cost if wrong: a slip in five lines; /release-check still follows.
- Ruling 28: the release check's conditions and its cheap findings are mended in one round before the pull request: "Give up" refuses after a swap; an intruder's way in; a stolen Pi; closed accounts that come back; the football check from another folder; the load box typed twice; press Enter; the plan's last column on a phone; the oldest-of-ten warning moves to "Later"; rclone's file to keep; a date for kept copies; a folder's name that acts as a command; what `WHOLE` doesn't say; and the open minors about "Give up" and step 1. The guide changes anyway, so its links move once — cost if wrong: a longer re-check.
- Ruling 29: the reviewers' two other proposals stay undone: moving step 3's box that deletes to the end of the step (many answers point at it by its place, and the trial's answers led back), and naming 17.6 as the lowest version of the database tools (it guards against a harmful administrator of the old server, who is the owner) — cost if wrong: one more wrong box typed in step 3, with a way back in the guide.
- Ruling 30: the implementer's two mends beyond the brief stay (the load box typed in another folder; the warning against closing your own account): both are one sentence and follow from the brief's own points — cost if wrong: two sentences too many.
- Ruling 31: "swapped" means that `before_restore_…` is there and `restored_…` isn't, so somebody who swaps and then makes a new `restored_…` can still "give up" that second one: it deletes only that copy — cost if wrong: the pause comes off while the first restore isn't finished.
- Ruling 32: the small points of the second look go into pull request 2, which changes this guide's file anyway, and not into another round now: every reviewer says that they can wait, and each change to the guide means new links and a new check of everything — cost if wrong: until then, the guide has a few sentences that could be better; none can cost data.
- Ruling 33 (corrects ruling 32): "none can cost data" was too strong. After a swap, somebody who types step 3's box again by mistake and then gives up is told GIVEN UP, and only the question in "Where am I?" and the four checks in "Later" keep them from deleting the original. It still waits for pull request 2, where "Give up" gets a safer look: nothing in the guide sends a reader that way, and it takes two wrong steps and a passed-over warning — cost if wrong: the changes made since the backup are gone for good.
- Ruling 34: one sentence of stakeholder-summary.md is the qa-engineer's, not the product-advisor's: "a few sentences could be clearer" said too little — cost if wrong: none.
- Ruling 35: after the owner approved the evidence, one test was mended (`332b272`), because it failed on GitHub: it looked for a configuration file in a place that GitHub's machines move. The guide and everything that runs on the Pi stayed the same, so the approval was not asked for again; the owner was told — cost if wrong: none for the site.

## Deferred minors

Word for word. Line numbers are those of the day on which each was written.

### Still open

- Task A3: minor (deferred): a restore test in a database server without UTF-8 says that the scratch database "isn't marked as one", which misleads (older code, not from this work).
- Final review: minor (deferred): `keep` (first block) overwrites a kept file of the same name; two copies without a `name` file are both kept as backup.sql.gz.
- Final review: minor (deferred): step 0, item 3's `cp ~/kept-backups/* backups/` overwrites a file of the same name in backups/.
- Final review: minor (deferred): "Give up" says "no longer in `backups/`" also when a file of that name is there with other contents.
- Final review: minor (deferred): the guide's "An AI tester has followed these steps" speaks of the boxes before three of them changed.
- Final review: minor (deferred): parts "Start here" and 3 of "When the site is down" also look for `deploys.log`; on a new Pi before its first release "Start here" ends in "stop" (older text, not from this work).
- Release check: minor (deferred): step 3's box that deletes stands between "make" and "load".
- Release check: minor (deferred): "Requirements" names no lowest version of the database tools.
- Release check: minor (deferred): "Where am I?" typed in another folder, with the first block typed earlier, says "Pause: off" also when it is on.
- Release check: minor (deferred): a backup's own file name, copied from a drive and typed after `F=`, could act as a command.
- Release check: minor (deferred): the first error line of a failed load can still show one bad value of a row.
- Release check: minor (deferred): "Is a restore what you need?" has two answers that fit somebody who doesn't know how the accounts were lost: "yes" first, "not yet" second. The "not yet" line should come first.
- Release check: minor (deferred): step 2's "only use a file that has always been in your own hands" belongs in step 0, item 3, where a file from somewhere else comes in.
- Release check: minor (deferred): step 5's box for closing an account also closes the reader's own (the guide says "not yours"), `CLOSED` doesn't name the account, and a second `NOT CLOSED` has no way on.
- Release check: minor (deferred): `(administrator)` in step 5 isn't explained.
- Release check: minor (deferred): an account's name with an apostrophe, typed in step 5, could act as a command. The site refuses such names.
- Release check: minor (deferred): after a theft, "Object storage" still says to copy the file store's old keys, the saved rclone configuration holds the old key of the off-site storage, and the list doesn't say to tell Claude what else ran on the Pi.
- Release check: minor (deferred): after a swap, somebody who types step 3's box again by mistake makes a new `restored_…`, and "Give up" then says GIVEN UP although the first swap still stands (see ruling 31).
- Release check: minor (deferred): the advice to cut out anything personal from a failed load's lines names only a name and an e-mail address, not a long row of letters and signs.

### Mended since

- Task A2: minor (deferred): docs/deployment.md:576 "item 8 if that one sent you here" -> "or item 8 if you have already done step 7". To A3, which mends the guide.
- Task A2: minor (deferred): docs/deployment.md:565 `R=offsite:beara` has no quotes, so a folder name with a space breaks it. To A3.
- Task A3: minor (deferred): docs/deployment.md:1675 "on the same line or one just below" can point at the Pi's own disk. Proposed: "on the same line, or on one below it that begins with the same name, such as `sda1` under `sda`".
- Task A3: minor (deferred): docs/releases/no-lost-data/restore-trial.md:3 says "The parts that went wrong were then done again with the mended text", without the exception that :47 makes.
- Task A3: minor (deferred): the plan's line 3 calls 5f5c716 "checked"; the full suite last ran on ed29b35. The lead runs everything on the final version before asking for /release-check.
- Task A3: minor (deferred): `cp .env.example .env` in the set-up leaves the file readable by other users of the Pi (older text, not from this work).
- Final review: minor (deferred): "Give up", item 1 (`systemctl start`) has no "what you should see".
- Final review: minor (deferred): "Give up" typed from another folder after the first block would say GIVEN UP and leave the pause on (from reading, not tried). Step 10 guards against that with `ls`, "Give up" doesn't.
- Final review: minor (deferred): the trial's record doesn't say that three boxes changed after the trial; the deployment plan does.
- Final review: minor (deferred): step 1's new answer doesn't say that the first block must have printed a name before `touch deploys.log`. Proposed: "If the first block printed a name, and this box still says so: this Pi has never released anything by itself yet."
