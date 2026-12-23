# When the file store doesn't answer

_Draft design, 23 December 2026. Not approved. Lane: standard._

## Intent

The file store (Garage) holds the team badges and the vault's files. The football tables come from the database, so a football page needs the store only for its badges. Yet when the store stops answering, requests for badges wait so long that they use up the site's eight request slots, and every page waits behind them. Someone who came for the league table shouldn't lose it because of a badge.

## Today

Tried on a private copy, 22 and 23 December 2026:

| The store is                          | One question to it waits                          | A badge asks  |
| ------------------------------------- | ------------------------------------------------- | ------------- |
| Stuck (takes the call, never answers) | Up to 30 minutes by its settings; stopped at 45 s | Up to 3 times |
| Switched off                          | 6 seconds                                         | Up to 3 times |

- The site keeps each badge for a day, so the trouble starts as those copies run out.
- When a badge can't be fetched, the site draws a round one with the team's initials. It keeps that for a day too, even if the store was back a minute later.
- A vault page that can't reach its file shows the general "Something broke on the Pi" page. Someone saving a note then may lose what they typed.

There is no record of this happening on the live site. Its logs only go back to the last restart, so that proves little.

## Goals

Each is an acceptance criterion.

1. With the store stuck and 20 badges asked for at once, a football page answers within 5 seconds. For the next minute, pages answer as fast as usual. The same holds with the store switched off.
2. A badge that the site has shown in the last 30 days still shows. Any other shows the team's initials.
3. Initials shown because of store trouble give way to the real badge within 5 minutes of the store coming back.
4. A team that has no badge in the store shows its initials, kept for a day, as now.
5. A vault page that needs a file says "The vault can't reach its files right now. Try again in a few minutes." Folders, search and sign-in still work.
6. Saving a note while the store is down says that it wasn't saved, and keeps the typed text on the screen. An upload or import says that it wasn't saved, and leaves nothing half-saved in the list.
7. A 25 MB upload still works when the store is slow but alive.
8. The owner gets one Telegram message when the site finds the store in trouble, and no more than one an hour.

## Not goals

- Finding out why Garage might get stuck, or restarting it.
- The nightly refresh. It keeps its long waits, because nobody is watching a page. A stuck store can still hold up that night's refresh, and releases wait while one runs.
- Changing what the vault shows when the store is well.

## Approaches

- **A. Give up after 3 seconds.** The smallest change. A page full of badges could still slow the site for about 20 seconds, again and again.
- **B. Give up after 3 seconds, then leave the store alone for a minute (proposed).** One short pause, then normal pages. It has a little more to get right: the site has to remember that the store is in trouble, and notice when it is back.
- **C. Keep badges out of the store,** as files that the web server sends itself. Football pages would then never depend on the store. It touches the nightly refresh and the Pi's web server set-up, and the vault would still need A.

## Design

- **Limits, for the website only.** One second to connect and three to answer, with no second try. The pipeline keeps the limits it has.
- **Longer for sending files.** Up to 30 seconds for each 5 MB piece. In a test, the 3-second limit made an upload fail when the store took 4 seconds to confirm a piece.
- **Three answers, not two.** Today "no such file" and "no answer" look the same to the badge code. The site must tell them apart: only "no answer" counts as trouble.
- **Remembering.** After one "no answer", the site doesn't ask for 60 seconds. Then one request tries again, and the rest still get the quick reply until it succeeds. Each of the site's two processes remembers for itself.
- **Badges.** Real ones are kept for 30 days on the server. That is safe, because the pipeline never replaces a badge it already has. Visitors' browsers still keep them for a day. Initials shown because of trouble are not kept on the server, and browsers keep them for a minute.
- **Vault.** One place turns "no answer" into the message, with the status that means "try later" (503), rather than each page doing it.

## What this rests on

- A healthy store on the Pi answers well within 3 seconds, even during the nightly refresh or the 04:00 backup. **Not checked on the Pi.**
- Initials are good enough for a visitor for a short time. They are already what a team without a badge shows.

## Undoing it

Revert the pull request on GitHub. There is no database change and no new setting.

## Left to the builder

Where the memory of trouble lives, names, and how the tests fake a stuck store. A new decision record (ADR) covers the limits and the pause.
