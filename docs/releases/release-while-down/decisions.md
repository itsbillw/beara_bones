# Decisions made while building: when the site is down

_25 December 2026. Design: [2026-12-23-release-while-down-design.md](../../superpowers/specs/2026-12-23-release-while-down-design.md). Plan: [2026-12-24-release-while-down.md](../../superpowers/plans/2026-12-24-release-while-down.md)._

The lead made these decisions during the build, without stopping to ask. The two lists are copied word for word from the build's own record. "Task" means a step of the plan, "the copy" is the private copy of the server, and "followers" are the AI testers who followed the guide on it.

**What the owner decided during the build:** the message's new words, on 25 December. The testers showed that it has to say to open the football page first, and that a restart can take a minute and a half.

**The ones that the owner should look at:**

- **Ruling 32** changes how the guide chooses. It no longer asks whether the newest version was made for this trouble, as three of four testers couldn't tell. If a check shows that the Pi hasn't had that version and that it leaves the database alone, the guide tries it. If it doesn't help, that costs some minutes, and the guide goes back to the version before.
- **A fix that changes the database** isn't tried by the guide (the last of the deferred minors). The reader goes back to the version before instead. If that isn't safe either, the site stays down until Claude has been asked.
- **Rulings 28 and 36** make a refused or failed undo on GitHub a stop. The site is up then, but nothing new is released until Claude has been asked.
- **Rulings 13, 18 and 21** leave three rare cases that end in a stop while the site is down: a crash that comes later, after a release by hand; two failed releases in a row; and an update by hand that didn't follow part 3.
- **The message's link** stands between its two cases, "if it opens" and "if it doesn't open". Four testers read it twice, and all did the right thing. The owner approved these words, so they stayed.

## Rulings I made

- Ruling 1: in the private copy, origin keeps a github.com address and git is told inside the container to fetch it from a local folder (url.insteadOf), if `git remote get-url` still gives the github.com address; otherwise the wrapper that stands in for GitHub also gives the repository's name. Never a change to scripts/self_deploy.py. — The plan leaves the way open and forbids changing the script. — If wrong: Task 3 is adjusted; nothing that is released changes.
- Ruling 2: part 5's row "is the newest: nothing to do" holds only when the page's code equals the checkout's; otherwise row 2's steps. — `_look` logs "is the newest" for a release that it left in place half-way, so the plan's row gave a false all-clear. — If wrong: one table row.
- Ruling 3: `git rev-parse --short=7` instead of `--short`. — The footer and deploys.log always show 7; git's own length grows with the repository (at 16,384 objects; now about 5,700). — If wrong: nothing.
- Ruling 4: "No migration ran" and the project map's risk 2 are corrected too, though the plan doesn't list them. — CLAUDE.md: documentation matches the new behaviour. — If wrong: two sentences.
- Ruling 5: part 4's two grep commands stand in a block each, and the answers the brief left open end in a stop. — Global Constraints ask for both. — If wrong: wording.
- Ruling 6: part 5 compares the page's code with the checkout's before its table, and the table holds only when they are equal. — Three rows hung on that question, and two of the plan's rows gave a false all-clear without it. — If wrong: the order of part 5.
- Ruling 7: part 5 first sends a reader whose message says that something other than the site didn't stay up to a stop. — The page can't show that background jobs are down. — If wrong: one line.
- Ruling 8: under the two messages at the start: after a message 'Deploying … failed', bring the site back, then show Claude the message, also when all seems well. — A restart makes a half-finished release look well, and the Pi forgets it (reproduced by the implementer). — If wrong: one sentence too many.
- Ruling 9: the Minor findings go into this round too, though the method defers them. — Task 4 has the guide followed; known stumbles would waste followers. — If wrong: a longer round.
- Ruling 10: `git --no-pager` in the guide's lists, and in the test line that pinned the plan's command. — A pager waits for a key on a phone's small screen (reviewer tried it). — If wrong: one word more to type.
- Ruling 11: held until Task 3 reports, and fixed together with what Task 3 finds in the guide (fix round 3, agent a0ebe5e46ff912b40), before any follower starts. — One implementer works at a time. — If wrong: Task 3's builder walks a branch that changes afterwards; the followers walk the final text.
- Ruling 12: G1, part 4 row 4 asks git's own log for the version before LIVE (oldest entry), not deploys.log. — A release by hand leaves no line there, and the plan's command named a version that crashed (seen on the copy). — If wrong: the reader ends in a stop.
- Ruling 13: G2 stays a stop: no line for LIVE after a release by hand. — Git knows the version before, not whether it worked. — If wrong: a site stays down longer after a release by hand.
- Ruling 14: G5 (a needless release after a red cross) stays. — Harmless, and shorter to read. — If wrong: ten minutes.
- Ruling 15: Task 3's builder mends the guide this time (fix round 3 of Task 2, with the held finding), not Task 2's writer. — It has the copy to prove each change, and the plan gives this job to the platform-engineer in Task 4. — If wrong: nothing.
- Ruling 16: stop.sh without a name removes the image too; with a name only that copy. — The brief says "removes everything". — If wrong: a two-minute rebuild.
- Ruling 17: the Minor ones too, as five followers use the copy next. — If wrong: a longer round.
- Ruling 18: after two failed releases in a row, part 4 can name a version that never worked, and ends in a stop. That stays. — Rare and safe; the cure costs every reader of those rows a command. — If wrong: the site stays down until Claude is asked.
- Ruling 19: the list's sentence looks for `revert-12`, as merge commits carry the branch's name. — GitHub names revert branches so. Not checked here: this repository has none yet.
- Ruling 20: the guide says "AI testers", "this part has changed nothing yet", "may have removed", and names the night rule at the start of parts 3 and 4 (the builder's changes to my words). — Each is truer. — If wrong: nothing.
- Ruling 21: somebody who updates by hand without part 3 and whose page goes down ends in a stop in part 4. That stays. — Safe, and part 3 is the written way to update by hand. — If wrong: the site stays down until Claude is asked.
- Ruling 22: a repository without an address on GitHub gives a message whose "link above" is a phrase. That stays. — The Pi has the address. — If wrong: an odd sentence.
- Ruling 23: round 2 gets a sixth follower, for part 5 (somebody pulled and never released: page opens, codes differ). — Part 5 was only walked by its builder. — If wrong: one follower more.
- Ruling 24: the Minor ones too. — Followers walk the final text next. — If wrong: a longer round.
- Ruling 25: `ls .deploy-hold` goes out of the first block of parts 3 and 4 again, with its test line back to `touch` first. — Since the page is always reloaded, its answer decides nothing, and it shows an error message. — If wrong: Claude can't see on a screenshot whether the pause was on before.
- Ruling 26: the lead put that one sentence in, not the implementer. — Exact words, six followers waiting. — If wrong: nothing.
- Ruling 27: only `fix` and `back-refused` are followed again. — The other cases ended well; their stumbles were words. — If wrong: a new sentence misleads somebody; the reviewer walks each changed branch.
- Ruling 28: in step 6, a refused revert is a stop, not a further way on. — The site works, and which of two changes to undo by hand is Claude's work. — If wrong: releases wait until Claude is asked.
- Ruling 29: the block at the start prints the time in Spain. — Four of eleven had to guess it. — If wrong: one line more to type.
- Ruling 30: the builder's three changes to my words stand (the site "stays as it is"; LIVE is "usually" the message's code; "though not every answer"). — Each is truer. — If wrong: nothing.
- Ruling 31: 3,824 words, 23 over the limit that I set. — The words are the reviewer's, and each closes a gap. — If wrong: nothing.
- Ruling 32: the guide no longer asks whether the newest version was made for this trouble. With a green tick and nothing printed by the check, part 3 tries it. — Three of four testers couldn't answer it. — If wrong: one release for nothing, some minutes longer down.
- Ruling 33: a fourth round, two fresh followers (`fix`, and `no-fix`: a newer version waits that doesn't mend it), though the plan caps it at two repeats for each case. — The rule is new, and an untried rule is what the followers are for. — If wrong: half an hour.
- Ruling 34: `halfway` and `no-fix` become cases of the private copy. — Otherwise two of the walks can't be done again. — If wrong: a few lines too many.
- Ruling 35: the warning that `systemctl is-active postgresql` can say `active` while the database is stopped is cut, though Task 2's brief asked for it. — The guide never uses that command. — If wrong: somebody who types it of their own accord is misled.
- Ruling 36: in part 4, step 6, a revert whose checks fail is a stop too, like a refused one. For the final fix round. — The builder found that a newer version with a change of the database can keep its checks from turning green. — If wrong: releases wait until Claude is asked.
- Ruling 37: what the final review set aside as outside the design stays outside, line by line. — Each is as it was before, or rare and safe, or decided by the owner (the link's place in the message, no link in the other messages). — If wrong: the list in decisions.md shows what to take up again.
- Ruling 38: the deployment plan's list of harmless commands for the real Pi gets two more: `git status -sb | head -n 1` (must begin with `## main...origin/main`) and part 2's three-line check, which only fetches and reads. — The final review asks for them. — If wrong: two commands more to type.
- Ruling 39: when the site recovers by itself in part 3 or 4, the pause stays on until part 5 says so. — Taking it off first could bring a bad version back for somebody who had gone back and not undone everything on GitHub. — If wrong: the pause is on for one look longer, and a release that the Pi left half-way ends in a stop, with the site up.
- Ruling 40: the guide's 3,896 words stand, over the limit of 3,800 that I set. — Each word added closes a gap that a tester or a reviewer found. — If wrong: a longer page to read.
- Ruling 41: the lead put that last sentence in, not the implementer, without another review. — The reviewer gave the exact words and asked for no further look. — If wrong: one sentence.

## Deferred minors

Small findings that didn't hold up the build. After each, what became of it.

- Task 2: minor (deferred): if the site recovers by itself during the wait in part 3 or 4, nothing says that the reader may leave it at that. **Done: step 1 of both parts now says so.**
- Task 3: minor (deferred): break.sh:20 kills its own shell if the site isn't running (MainPID 0) and says nothing. Only on a second run by hand. Mend it with the guide in Task 4. **Done: it says so when no site runs.**
- Task 2: minor (deferred): a revert of a revert in the list of part 4, step 6. Very rare; the reviewer wouldn't spend words on it. **Left. Read either way, the rule ends in a right state.**
- Task 4: minor (deferred): the printed time can be old: who typed the block at 23:15 isn't asked again at 23:35. Parts 2, 3 and 4 each name the hours at their start. **Left. Parts 2, 3 and 4 name the hours themselves.**
- Task 4: minor (deferred): a real fix that changes the database is never tried by the guide; if part 4 then stops at step 3, the pause also keeps the Pi from releasing it. Rare; Claude has to be asked. **Left. It is among the ones to look at, above.**

## Asked during the build

- To the solution-architect, after round 3 of the testing: "Leave the question 'was it made for this trouble', or try the newest version without judgement?" Answer: try it, after one block that prints nothing unless the Pi has had that version before or it changes the database. Then it is part 4. What it costs: a real fix that changes the database goes to part 4 too.

## Set aside by the final review

The final review looked at these and left them, as outside the design. The lead agreed with each.

- A release by hand doesn't wait for a football update that somebody started in the admin by day, so it can cut that off. It was always so.
- Somebody updates by hand, breaks off before releasing, and the site then goes down by chance: a restart runs a half-installed version, and the guide says "done". It takes two rare events, and the message warns whoever is updating by hand.
- The messages about a failed release have no link to the guide yet, and no message comes while the pause is on.
- The page about the file store release has its "Afterwards" in this change. Undoing this change would remove that record too.
- The private copy takes its Docker images by name, not by an exact fingerprint. That is enough for a copy that is thrown away. **Done after all: the release check of 26 December asked for the fingerprints.**
- When the backup of 04:00 really ends isn't known. The project map has it as an open question.

## At the release check

26 December 2026. No reviewer blocked the release. The lead decided this about what they found:

- **Done:** all their conditions for the guide, the tests and the private copy. The largest: a mistyped code in part 4 is no longer a reason to stop; the deployment page points to the guide in its first line; and tests now hold the guide's riskiest rules: every answer that must be a stop, and which changes of the database are safe to go back from.
- **Decided by the owner:** the guide's "stop" has the owner set a reminder on the phone when the pause is on, as the product advisor asked. The owner also approved the evidence and the deployment plan.
- **Not taken:** `stop.sh` without a name goes on removing every copy, as one person uses the computer. The sentence about packages in part 4, step 3 stays, as the plan asks for it.

**Follow-up work, not in this release:**

- **A pause that is forgotten.** Nothing reminds the owner that automatic releases are off, so later security fixes wouldn't go live. A message once a day would do.
- **A site that is down for another reason that the Pi notices first.** If a new version waits and, for instance, the disk is full, the message is about that, without the restart command and without a link. It was so before.
- **How far a fault in the site could reach into the Pi.** The guide no longer says that the password rule protects the whole Pi. Somebody who knows Linux servers should look at how the site's programs are kept apart from the rest.
- **A version that failed before can be tried once more,** if it is still on GitHub when a later trouble makes the owner go back. It should fail again, and the Pi should go back by itself: a second, short outage. Rare, and found by reading only.
- **A line in the guide about messages:** what the Pi never asks for, so that a false message stands out.
