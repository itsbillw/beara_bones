# Trio review: a stuck file store, and releasing while down

_23 December 2026. One review covered two designs: [when the file store doesn't answer](../../superpowers/specs/2026-12-23-file-store-outage-design.md) and [when the site is down and the Pi won't release](../../superpowers/specs/2026-12-23-release-while-down-design.md). It looked at the first drafts, in commit `ba91927`, so some goals it names have since changed._

## What was decided

By the owner, on 23 December 2026, after a summary of the three reports:

| #   | Decision                                                                                                    | Reason                                                                                                           |
| --- | ----------------------------------------------------------------------------------------------------------- | ---------------------------------------------------------------------------------------------------------------- |
| 1   | File store: build the football part first. The vault's messages come before anyone is invited to the vault. | The owner agreed with the recommendation: the vault's messages cost the most and help one account.               |
| 2   | Releasing while down: only a better message for now.                                                        | The owner agreed with the recommendation: the first draft could undo a repair made by hand, and it isn't urgent. |
| 3   | Time the file store on the Pi with a read-only script.                                                      | Nobody has measured whether 3 seconds is enough.                                                                 |

The owner overruled none of the reviewers' concerns. Where the reviewers disagreed:

- **Vault messages:** usability wanted them from the start. Product and technical would do them separately. Decision 1 follows the second view and keeps usability's list for part 2.
- **Releasing:** usability supported approach A with clearer messages. Product would only improve the message. Technical blocked A as written. Decision 2 follows product.

What changed in the designs because of the review: longer limits for sending files, a cap on how many requests can wait for the store, badges kept for good, honest deleting, a message when the store is back, and steps for bringing the site back by hand.

Not done: there is no `docs/STAKEHOLDERS.md`, so nobody could check the designs against what people have been promised.

## The reports

Word for word, with their headings moved down two levels. One line about the owner's privacy is left out of the first.

### Product

### Product review: two draft designs

I read the designs, project map and code; I ran nothing. Neither problem has been seen on the live site.

**Which matters more: the file store.** It prevents an outage for visitors. The release change only shortens one the owner can already end by hand.

**Gap:** no stakeholder list, roadmap or user research. I need to know who uses each part, what they were promised, and how long an outage is acceptable. Reactions below are guesses.

#### 1. File store outage

**POSITION: SUPPORT WITH CHANGES**

**STRONGEST ARGUMENT AGAINST:** Nobody has seen this happen live, and the logs are too short to say how likely it is. Several goals protect a vault with one account and six documents. A limit set too tight would cause faults on a healthy site.

**ASSUMPTIONS**

| Assumption                               | Evidence                       | Risk if wrong                                 | Cheapest test                                                           |
| ---------------------------------------- | ------------------------------ | --------------------------------------------- | ----------------------------------------------------------------------- |
| A healthy store answers within 3 seconds | None from the Pi               | Good badges become initials; vault pages fail | Before approval, time reads during the nightly refresh and 04:00 backup |
| That backup leaves the store running     | Unknown; it stops the database | False alarms at night                         | Read the backup's set-up                                                |
| 25 MB uploads work today (goal 7)        | Project map doubts it          | Goal 7 can't be met live                      | Upload one large PDF                                                    |

**Changes needed**

- **Deleting is missing.** Today the vault says "Document deleted" even when the store didn't answer and the file remains. It should say the delete failed and keep the document listed.
- **Goal 6 is too certain.** No answer doesn't prove nothing was saved. Say "We couldn't confirm that this was saved".

**ALTERNATIVES**

- **Don't build it.** Costs nothing. A stuck store could still freeze every page.
- **Smallest version.** Use the limits, stop after a badge's first "no answer", keep real badges 30 days and trouble initials one minute. By my arithmetic, 20 missing badges then cost about 9 seconds, not 20, and far fewer go missing. Gives up the 5-second goal, the alert and clear vault messages.
- **B, in two steps (my pick).** First the football goals, the alert, limits everywhere and honest deletes. Then the other vault messages. Gives up kinder vault errors for a while.

**STAKEHOLDERS**

- Visitors: likely won't notice success, but may think initials are a fault.
- Vault member: likely asks first, "Is my note safe?"
- Owner: likely welcomes the alert, unless it cries wolf.

**OUTCOME:** It worked if a staged outage meets goal 1 and two healthy weeks bring no alerts. It failed if initials replace real badges while the store is well.

**WHAT WOULD CHANGE MY MIND:** Healthy reads near 3 seconds would move me to RETHINK, and towards C. A real freeze would justify doing everything at once.

#### 2. Releasing while down

**POSITION: RETHINK.** Do the smallest version now.

**STRONGEST ARGUMENT AGAINST:** It changes the part that delivers every other fix, to save signing in and running two commands. Its own undo plan relies on those same commands. The draft rejects automatic restarts because design 1 removes the only known cause of a stuck site, but that weakens the case for this too.

**ASSUMPTIONS**

| Assumption                          | Evidence                                       | Risk if wrong                                          | Cheapest test                         |
| ----------------------------------- | ---------------------------------------------- | ------------------------------------------------------ | ------------------------------------- |
| New code would end the outage       | None; a stuck site likely needs only a restart | Built for a rare case                                  | List past outages and what ended them |
| The next merge is the fix           | The Pi can't tell; it takes the newest version | An unrelated change goes out, fails and gets the blame | Ask the owner if that is acceptable   |
| Releasing by hand isn't good enough | The draft says it works                        | If it isn't, this matters much more                    | Practise it once                      |

**ALTERNATIVES**

- **Don't build it.** No new risk. The alert still doesn't say what to do.
- **Smallest version (my pick).** Today's message covers a half-finished manual update or a wrong address, not a site that is really down. Add the steps to restart it or release a fix. Gives up hands-free recovery.
- **A (proposed).** Hands-free, but gives up some of today's caution. Goals 2, 7 and 8 are already true.
- **B (restart by itself).** Likely helps in more outages than A, but can hide the cause.

**STAKEHOLDERS**

- Owner: likely wants hands-free recovery, and asks first, "What if the release script breaks?"
- Visitors and vault member: likely care only how long an outage lasts.

**OUTCOME:** It worked if the owner can recover a rehearsed outage from the message alone. It failed if they must look anything up.

**WHAT WOULD CHANGE MY MIND:** Signing in proves unreliable, or a real outage needed new code. If A is built, install it when someone can reach the Pi in person.

### Usability

**VERDICT: PASS WITH CONDITIONS, both designs.** Add the must-haves before approval. I prefer B for the store, A for releases.

"Tried" means on a private copy, store switched off, phone-sized screen.

#### 1. File store outage

**FINDINGS: must have** (each affects the one vault account)

1. **Delete is missing.** Tried: "Document deleted." appears although the store never answered. Keep the document and say: "Not deleted. The vault can't reach its files right now. Try again in a few minutes."
2. **The PDF reader stays blank.** The page loads before it fetches the file, so goal 5's message never shows. Tried: an empty box, nothing to read aloud. Show the message there, announced, with "Try again".
3. **Failed uploads look finished.** Tried with the draft's message: the list is headed "1 upload complete", a pop-up covers it, Retry is off the screen's edge, and everything goes after five seconds. A zip import shows only the pop-up. Head it "1 upload failed", wrap the text, keep failures until dismissed.
4. **"Wasn't saved" may be untrue.** The store can finish after the site stops waiting. Above the editor, say: "Your note may not have been saved. Your text is still here. Wait a few minutes, then press Save again." Move the focus there. The design's "one place" can't keep typed text; the editor needs its own handling.
5. **New note and export are missing.** Tried: both give the general error page. Say "Note not created." or "Nothing was exported.", then the usual sentence. Never hand over an incomplete zip.
6. **The Telegram message has no wording and no all-clear.** Silence could mean "fixed" or "nobody visited". Suggested:
   - "The file store isn't answering (14:05, Spain time). Football pages work, but some badges show initials. Vault files can't be opened or saved. I'll tell you when it's back."
   - "The file store is answering again."

   Zip import's own alert must stop, or goal 8 fails.

**Nice to have**

- Football visitors: large and small badges are kept separately, so a team's spotlight could show initials while the table shows its badge. Use the small one.
- Show the PDF icon when a thumbnail fails.

#### 2. Release while down

**FINDINGS: must have** (each affects only the owner)

1. **The promise isn't always true.** A fix won't go out at night, or if the database is down. Use two messages:
   - "The site isn't answering. Merge a fix on GitHub and I'll release it once its checks pass, between 07:00 and 22:45 Spain time. If the site opens for you, check the health-check address."
   - "The site's database isn't answering. Merging a fix won't help. Sign in to the Pi."
2. **Silent waits.** With `.deploy-hold` present, or a pipeline run under way, today's script says nothing and reports "all well". That breaks goal 7. Say once: "The site is down. Releases are paused by .deploy-hold", or "…are waiting for the football update".
3. **Repeats.** The script remembers only its last message. "Site down" and "checks failed" would alternate, two messages every 15 minutes (simulated). Combine them.
4. **A failed fix sounds like new damage:** "Going back to def5678 failed too… The site may be down." Say: "The fix abc1234 didn't bring the site back. I put back def5678, which was already down. Merge another fix, or sign in to the Pi."
5. **Undoing by phone is untested.** The steps omit `.deploy-hold`, which the deployment guide requires, and a dropped connection could stop `make deploy` halfway. Write copy-and-paste steps that survive that. Try them first.

**Nice to have**

- Goal 4: "The site is answering again, on abc1234. Open it to check the pages."
- Say so if it recovers by itself.
- Goal 2: "The site is running X, but Y is checked out."

#### Both

**WORKS WELL:** Initials are a calm fallback.

**TEST WITH REAL PEOPLE:** Do members trust "may not have been saved"? Can the owner act on each message from a phone?

**NOT CHECKED:** the live site, a stuck store, football pages, a screen reader, Telegram messages. New screens are predictions.

**GAPS** (STAKEHOLDERS, ROADMAP, docs/ux): promises about saving and deleting, acceptable outage length, who gets alerts, planned vault changes, agreed wording.

### Technical

**Which first:** the badge half of the file store design. It removes the one known way the site gets stuck, and **Revert** undoes it. Then a smaller release design, then the vault half. File paths are from the repository root.

#### 1. File store outage

**VERDICT: PASS WITH CONDITIONS.** Approach B works. In a miniature (two processes of four threads, the real store client, a store that never answers, 20 badges), the slowest page took 2.8 seconds and later ones were normal.

**FINDINGS**

1. **Uploads would fail (goal 7).** The client library applies the _connect_ limit to sending as well, so each 5 MB piece gets 1 second. Tried with a store that paused 2.5 seconds per piece: it failed after 1.0 second. With 30 seconds for both limits, it saved. Fix: 30 seconds for both when uploading.
2. **A slow store still freezes the site.** Answers just under 3 seconds never trigger the pause. Tried at 2.5 seconds, one call per badge: pages waited 12 seconds. The real code makes two calls (`football/crests.py:57-58`). Opening a note can read every note (`beara_bones/learning/markdown_utils.py:266`); exporting reads every file (`beara_bones/learning/zip_utils.py:148-150`). Fix: let store calls hold at most two of each process's four threads.
3. **Deleting gets less safe.** `delete_file` hides errors, then the page says "Document deleted" (`beara_bones/learning/storage.py:134-138`, `views/documents.py:303-307`). During a pause, every delete would leave the private file behind. Fix: refuse, with the "can't reach its files" message.
4. **Goal 2 fails as worded.** Copies expire 30 days after being _fetched_, not last shown (`beara_bones/data/views.py:221`). Fix: never expire real badges. The 2,000-file limit fits about 1,000 teams at two sizes; past that, a random third goes.
5. **Error answers are forgotten.** "Internal error" isn't "no answer", so initials could stick for a day. In the vault, a partial set of notes is kept for an hour (`markdown_utils.py:269-271`; tried: 1 of 3 notes, even after recovery). Fix: only "no such file" means missing; anything else is trouble.
6. **Failed uploads leave hidden files.** The library tries once to cancel a multi-piece upload. If that fails, the pieces stay, and ordinary deletion can't remove them. During a pause the site's own clean-up gives up at once (`storage.py:107-113`). Fix: say so in the design, and plan a later sweep.
7. **"Wasn't saved" may be untrue.** The store can finish a save after the site stops waiting. Fix: "We couldn't confirm the save. Try again."
8. **One place can't show every message.** The upload screen expects data, not a page, and would say only "Upload failed" (`static/learning/js/learning.js:453-457`). Zip import catches all errors itself (`views/directories.py:120`). Fix: handle these separately.
9. **Two Telegram messages, not one (goal 8).** Processes share what they sent only after sending (`beara_bones/home/error_alerts.py:29-31`, `90`). Fix: accept one per process.

**Cheap:** limits, pause, lasting badges. **Dearer:** the vault messages, for one account and six documents; make them a separate change. **Commits you to:** a 3-second limit nobody has measured on the Pi. Time some store calls there first.

#### 2. Releasing while down

**VERDICT: BLOCK as written.** The safety claim behind approach A is wrong, though the fixes are small. I added the draft's rule to a copy of the script and ran it on test repositories.

**FINDINGS**

1. **It can undo a person's repair.** Someone going back by hand while the site is down looks like "not answering". Tried: the Pi put the bad version back; today it refuses. The draft's own way back (`git pull`, `make deploy`) omits the pause file. Fix: correct the claim, and start manual steps with `touch .deploy-hold`, in a session that survives a dropped connection.
2. **Repeated messages (goal 3).** The script remembers only its last message (`scripts/self_deploy.py:492-496`). Tried: site down plus failed checks gave eight messages in four looks.
3. **"All well" while down (goal 7).** Waiting for a pipeline run counts as success (`self_deploy.py:122-125`, `104-107`). Tried: four looks, four "up" reports, four messages. The hold file reports "up" too (`86-89`). Fix: report nothing while down.
4. **A stopped database gets a false promise (goal 6).** Nothing changes, because reading the migrations fails first (`236`). But the owner hears that a fix will release itself. Fix: a separate "database isn't answering" result.
5. **A wrong health address costs more than stated.** Going back uses the same address, so it looks failed too; a release that changed the database stays (`303-311`, `325-327`). Fix: treat silence as "down" only if that address has worked before.
6. **"Another version" needs a rule.** It can be an older commit, or "dev" if git failed at start-up (`beara_bones/beara_bones/release.py:31-33`). Fix: any such answer within the two minutes means refuse.

**Simpler:** reuse the script's `broken` note (`139-145`). Tried: it cures finding 2. It also survives a power cut, which goal 4 needs.

**Held when tried:** an interrupted release, with and without a reboot; a commit that failed before; a fix that fails too, then a good one.

**Not urgent:** restarting the site over SSH should bring a stuck site back long enough to release. Ship this when the owner can watch one full look afterwards: a broken script can't report itself.

#### Both

**CHECKED:** both drafts, project map, AGENTS.md, ADRs 0023 and 0025, deployment guide, the named code.

**NOT CHECKED:** the Pi's store speed, team count and health address; real Garage; the full site under load.

**Gaps:** no stakeholder list (promises made), roadmap (does this outrank proving the backups, which the map calls most urgent?) or UX notes (wording).
