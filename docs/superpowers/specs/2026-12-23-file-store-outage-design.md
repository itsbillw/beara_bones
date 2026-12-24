# When the file store doesn't answer

_Design, 23 December 2026, revised after the [product trio's review](../../releases/file-store-outage/trio-review.md). Approved by the owner on 23 December 2026, and two changes on 24 December. Lane: standard._

## Intent

The file store (Garage) holds the team badges and the vault's files. The football tables come from the database, so a football page needs the store only for its badges. Yet when the store stops answering, requests for badges wait so long that they use up the site's eight request slots, and every page waits behind them. Someone who came for the league table shouldn't lose it because of a badge.

## Today

Tried on private copies, 22 and 23 December 2026:

| The store is                          | One question to it waits                          | A badge asks  |
| ------------------------------------- | ------------------------------------------------- | ------------- |
| Stuck (takes the call, never answers) | Up to 30 minutes by its settings; stopped at 45 s | Up to 3 times |
| Switched off                          | 6 seconds                                         | Up to 3 times |

- The site keeps each badge for a day, so the trouble starts as those copies run out.
- When a badge can't be fetched, the site draws a round one with the team's initials. It keeps that for a day too, even if the store was back a minute later.
- Deleting a vault document says "Document deleted" even if the store never answered and the file is still there.

There is no record of a freeze on the live site. Its logs only go back to the last restart, so that proves little.

## Two parts

The owner decided on 23 December 2026 to build the football part first, and the vault's messages before anyone is invited to the vault.

- **Part 1, this design:** football pages stay up, waits are short everywhere, the owner is told, and deleting is honest.
- **Part 2, a later design:** clear messages in the vault. What the review asked for is listed at the end.

## Goals of part 1

Each is an acceptance criterion.

1. With the store stuck and 20 badges asked for at once, a football page answers within 5 seconds. For the next minute, pages answer as fast as usual. The same holds with the store switched off.
2. With a store that is only slow, 2.5 seconds for each answer, and 20 badges asked for at once, a football page also answers within 5 seconds.
3. A badge that the site has fetched once still shows, however long the store is away. Any other shows the team's initials.
4. Initials shown because of store trouble give way to the real badge within 5 minutes of the store coming back.
5. A team that has no badge in the store shows its initials, kept for a day, as now.
6. If the store doesn't answer, a vault document isn't deleted. It stays in the list, and the page says "Not deleted. The vault can't reach its files right now. Try again in a few minutes."
7. A 25 MB upload still works when the store is slow but alive: with a pause of 10 seconds for each piece.
8. A vault page that can't reach its file gives up quickly. It shows the general error page, as now. If only some notes could be read, that half-read set isn't kept for an hour, as it is now.
9. Trouble that lasts more than a minute sends the owner a Telegram message, and another says when the store answers again. Each of the site's two processes may send its own, so there can be two of each. The general "a page of the site failed" message isn't sent for store trouble, except when a file can't be saved.
10. With a healthy store, nothing changes: every badge shows, and no message is sent.

The messages:

> The file store isn't answering (14:05, Spain time). Football pages work, but some badges may show initials. Vault files can't be opened or saved. I'll tell you when the site next gets an answer from it.

> The file store is answering again.

## Not goals

- Finding out why Garage might get stuck, or restarting it.
- The nightly refresh. It keeps its long waits, because nobody is watching a page. A stuck store can still hold up that night's refresh, and releases wait while one runs.
- Clearing up after a failed upload. If a big upload fails partway, hidden pieces can stay in the store. That can happen today too. Part 2 plans a clean-up.

## Approaches

- **A. Give up after 3 seconds.** The smallest change. A page full of badges could still slow the site for about 20 seconds, again and again.
- **B. Give up after 3 seconds, then leave the store alone for a minute (chosen by the owner).** One short pause, then normal pages. The site has to remember that the store is in trouble, and notice when it is back.
- **C. Keep badges out of the store,** as files that the web server sends itself. Football pages would then never depend on the store. It touches the nightly refresh and the Pi's web server set-up, and the vault would still need A.

The review tried B in a small model: two processes of four slots, a stuck store and 20 badges. The slowest page took 2.8 seconds and later ones were normal.

## Design

- **Limits, for the website only.** One second to connect and three to answer, with no second try. The pipeline keeps the limits it has.
- **Longer for sending files:** 30 seconds to connect and 30 to answer, for each 5 MB piece. Both matter, because the store's software uses the first limit for sending as well.
- **A cap.** Questions to the store hold at most two of each process's four slots, so a slow store can't take them all. A badge waits up to half a second for its turn, then shows initials. A vault page waits up to three seconds.
- **"No such file" is an answer. Anything else is trouble.** Today the badge code treats both the same. Only "no such file" means that a team has no badge.
- **Remembering.** After trouble, the site doesn't ask for 60 seconds. Then one request tries again, and the rest still get the quick reply until it succeeds. Each process remembers for itself.
- **Badges.** The server keeps real ones for good. That is safe, because the pipeline never replaces a badge it already has. The site's limit of 2,000 stored badges fits about 1,000 teams. Someone who changes a badge in the store by hand must also clear the site's copies; the guide will say how. Visitors' browsers still keep them for a day. Initials shown because of trouble aren't kept on the server, and browsers keep them for a minute.
- **Telling.** The message goes out when the store still doesn't answer at the next try, a minute or more later, so one slow moment doesn't send one. The site only notices when someone asks for something from the store.

## Changes from the plan review

The [plan review](../../releases/file-store-outage/plan-review.md) of 23 December found better ways to do three things. They keep to the goals above:

- A badge gives up its turn when the store has let nobody through for half a second, or when badges have been queuing for 4 seconds on end. So a busy but healthy store loses no badges, and no queue of badges holds a page for over 5 seconds.
- The two processes share their notes, so each outage sends one message and one all-clear, not two of each. If the trouble began on another day, the message gives the date too.
- Clearing up after a failed upload doesn't wait for the pause to end.

The owner answered three questions on 23 December 2026:

1. **Saving fails while reading works,** as with a full disk. The outage message would never come, so a file that can't be saved still sends the general "a page of the site failed" message. This narrows goal 9.
2. **A store that answers, but slowly:** more than about 0.1 seconds for each answer, again and again. Pages stay quick, and some badges show initials at first and fill in over later visits. Showing every badge would make pages wait over 5 seconds. By day, the Pi usually answered in 0.006 to 0.025 seconds, and 0.08 was the slowest.
3. **A deleted note's text can stay among the site's saved copies on the server.** That happens today, and members can't see it. It is fixed in part 2, before anyone is invited.

## Changes during the build

The lead decided two things while part 1 was being built. The owner sees them at the release check.

- **Badges wait for the request that tries the store again,** half a second at most. The design above gives them the quick reply until it succeeds, as vault pages still get. But the [rehearsal](../../releases/file-store-outage/rehearsal.md) found that the first page after an outage then had only 2 of its 20 badges. Now it has all 20. The price: during an outage, a page can take about half a second longer, about once a minute.
- **A question that the store calls bad,** as with a wrong region in the settings, sends the general "a page of the site failed" message, as it did before this change. It starts no pause and no outage message, so otherwise nobody would hear of it. This narrows goal 9 a little further.

## Changes at the release check

The reviewers found two cases that this design got wrong. The owner approved both changes on 24 December 2026. They narrow goal 9 and the rule that anything but "no such file" is trouble:

- **A damaged file affects only itself.** If the store has lost part of a file, it breaks its answer off midway. That no longer pauses the store for everybody. A vault page that fails on it sends the general "a page of the site failed" message; a badge shows initials, as today. The price: a store that breaks off every answer sends that message, not the outage message. The limit: this holds for a file's data. If the store's own database is damaged, even for one file, it answers with an error like any other, and that still counts as trouble with the whole store.
- **Failures more than an hour apart are separate.** Before, two short failures with no question in between counted as one outage, even days apart, and the owner was told that a healthy store was down. The price: in a real outage, the message comes only once two tries have failed within an hour. On a very quiet day that can be later than before.

## What this rests on

- **A healthy store on the Pi answers well within 3 seconds,** even during the nightly refresh. It does: [a read-only timing script](../../releases/file-store-outage/store_timing.py) made 44,160 reads on the Pi from 14:35 on 23 December to 06:00 the next day. Eight ran at a time. The slowest took 0.09 seconds and none failed, also during the 23:45 refresh and the 04:00 backup.
- **The 04:00 backup leaves the store running,** or the site is down then anyway. Otherwise a message could go out each night. The same script shows this if left running overnight.

## Undoing it

Revert the pull request on GitHub. There is no database change and no new setting.

## Left to the builder

Where the memory of trouble lives, names, and how the tests fake a stuck store. A new decision record (ADR) covers the limits, the cap and the pause.

## For part 2

Not approved, and to be designed before anyone is invited to the vault. The review's must-haves:

- A page that needs a file says "The vault can't reach its files right now. Try again in a few minutes."
- The PDF reader shows that message instead of an empty box, reads it aloud to people who use a screen reader, and offers "Try again".
- A failed save keeps the typed text and says "Your note may not have been saved", because the store can finish after the site stops waiting.
- A failed upload or import is headed as failed, and stays on screen until dismissed.
- New note and export say what didn't happen. An incomplete export is never handed over.
- Hidden pieces of failed uploads are cleared up.
- From the plan review: deleting a note also removes its text from the site's saved copies on the server.
- From the final review: a vault folder's preview pictures no longer hold up other pages when the store is slow. Behind ten of them, a page now waits up to twice as long as before part 1 ([ADR-0026](../../adr/0026-the-site-gives-up-on-the-file-store.md)). This is to be settled before anyone is invited.
- From the release check:
  - A note whose file is missing says so on its page, and can still be deleted there.
  - A PDF whose preview can't load shows the PDF icon, not a broken picture.
  - "Not deleted" is marked as an alert, for the eye and for screen readers.
  - A failed save says that the text can be saved again in a minute.
  - The owner is also told of a damaged note when it is skipped on the pages of the member's other notes, not only once somebody opens it.
  - The guide has steps to put a single file back from the off-site copy.
  - A zip with a folder name that is too long, or a note with a very long title, is refused with a clear sentence.
