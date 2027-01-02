# Deployment plan: links and previews on the football page

**Version being released (commit):** \_\_\_\_ (NEW: write it down at step 5). A "commit" is a saved version of the project. Its "code" is the seven characters that name it.
**Version to go back to (commit):** `4d4cbc9` (OLD: step 1 checks it)
**Planned date and time:** any time the checks are green. A morning, Spain time, is advised, as it leaves the day to go back in. After 22:45 the Pi releases from 07:00
**Person releasing:** the owner, alone. No step rests on asking somebody else.

"Tell Claude" means: change nothing more, open a Claude Code session on this project, and paste in what you see. Never paste passwords, keys or the `.env` file.

## In plain English

**What changes**

- Each card on the football page, and each of the three charts on the Team tab, gets a **Share** button. It shows how the link will look and copies it. On devices that can, it also hands the link to another app.
- The link opens on that card.
- Apps such as WhatsApp show it with a picture and a headline, which the site draws itself.
- Any address that opens the Team tab on a club now lands on the club's card.
- Search engines are asked not to list addresses that name a card.

**The worst that could realistically happen:** a picture names the wrong leader and stays in somebody's chat, or drawing pictures slows the site. If a picture can't be drawn, apps get the mascot, which is what links show today.

No stored data changes. No new settings, keys, services or costs. Nothing changes on the web server.

**Not known until it is live:** how WhatsApp and Mastodon show the pictures, and how long the Pi takes to draw one.

## Before

- [ ] All automated checks are green
- [ ] Evidence approved by the person releasing
- [ ] Tried on staging by the person releasing: there is no staging
- [ ] Rollback rehearsed on staging. Date: \_\_\_\_ Time taken: \_\_\_\_ (there is no staging)
- [ ] Backup taken and restore tested (if data changes): not needed, no data changes
- [ ] New settings and keys added to live: there are none
- [ ] Anyone affected has been told, using stakeholder-summary.md
- [ ] Claude has listed the headlines of the live site's seasons, and you have read the odd ones. Claude's half is done (2 January 2027, 08:05 UTC: 119 lines, 10 without games, as expected). Yours isn't yet

## Release steps

A "pull request" is the page on GitHub that holds the change until you merge it (add it to the live code).

| #   | Do exactly this                                                                                                                                                                                                     | You should see                                            | If you don't                                                                                                                                                                                                                                                                                                                                                                                                                                                      |
| --- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | --------------------------------------------------------- | ----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| 1   | Open `itsbillw.eu/data`. Scroll to the very bottom and read the code after "Version". Write it down as OLD                                                                                                          | `4d4cbc9`                                                 | Don't merge. Tell Claude                                                                                                                                                                                                                                                                                                                                                                                                                                          |
| 2   | Sign in to the Pi and type only the first grey box under ["Start here"](https://github.com/itsbillw/beara_bones/blob/main/docs/deployment.md#start-here) in the deployment guide, then come back here               | The answers that the guide describes                      | Don't merge until you can sign in                                                                                                                                                                                                                                                                                                                                                                                                                                 |
| 3   | Open the pull request on GitHub and read its description                                                                                                                                                            | The headings "Live checks", "Roll back if" and "Rollback" | Ask Claude to copy them in. Going back removes this file from the project, so the pull request must hold them                                                                                                                                                                                                                                                                                                                                                     |
| 4   | Look at the checks near the bottom of the pull request. A morning in Spain is the best time, as it leaves the day to go back in. It is only advice: merging later is fine                                           | Every check green                                         | Yellow: wait. Red: don't merge, tell Claude                                                                                                                                                                                                                                                                                                                                                                                                                       |
| 5   | Press **Merge pull request**, then **Confirm merge**. Write down the time, and the code in the line "merged commit ... into main" as NEW                                                                            | "Pull request successfully merged and closed"             | Tell Claude                                                                                                                                                                                                                                                                                                                                                                                                                                                       |
| 6   | Wait 30 minutes, then reload the football page and look at the code at the bottom. The Pi looks for new versions every 15 minutes, from 07:00 to 22:45 Spain time. If you merge after about 22:30, wait until 07:30 | NEW                                                       | Wait until an hour after the merge, or until 08:00 if you merged late. Then read Telegram. "The site is back on …": the Pi has undone the release. Do "Rollback" below all the same, and tell Claude. "It needs you": follow ["When the site is down"](https://github.com/itsbillw/beara_bones/blob/main/docs/deployment.md#when-the-site-is-down). Any other message, such as "… is not deployed" or "The site isn't answering as …", or no message: tell Claude |

**Point of no return:** none for the site. **From step 9 on, a picture that is already in a chat or a post can't be taken back.**

## Live checks, straight after

Do them in this order, once step 6 shows NEW.

**Step 7, before any chat app.** This tells "the site can't draw" from "WhatsApp didn't show it". Open:

```text
https://itsbillw.eu/data/preview.jpg?league=39&season=2026&show=race
```

- A football picture is healthy. Write down the date at its bottom left.
- The mascot: wait a minute and reload before you judge.
- **If you still don't see a football picture:** skip steps 9 and 10, so that nothing is posted. Still do step 8. Without step 9 there is no kept link, so leave out step 12. Do step 11 and tell Claude. The mascot twice means that the site can't draw: **don't go back for that.**
- "This page wandered off" means that the new version isn't live: check step 6 again. "There is no such picture" means that the site has no figures for that league and season: tell Claude.

**Step 8.** On your phone, open the football page. Press the Share button on a card (on a phone it may be only an icon). Then press **Copy link**, and paste the link into a new tab. Do this for "The season race", for "Attack vs defence", and, on the Team tab, for the club's own card. Each must open with that card's title just under the top bar.

**If you don't see that:** press Share and try once more. A wrong card twice: do "Rollback". Anything else, such as no Share button or a title in the wrong place: tell Claude, and skip steps 9 and 10. Step 12 then has no link to use, so leave it out too.

**Step 9.** Paste the season race's link into a WhatsApp chat with yourself. Wait for the picture to appear. Check that it is the season race, and that its leader is the club at the top of the "League table" card. Only then send it. Keep the link.

**If you don't see that:** don't send it. A wrong name: do "Rollback". No picture, or the mascot: it is no reason to go back, as step 7 showed that the site can draw. Tell Claude. With nothing sent, step 12 has no link to use, so leave it out.

**Step 10.** Do this only if the picture in step 9 was right, as a post can't be taken back once it has been seen. Post the same link on Mastodon, where anyone who can see your posts will see it. Then check the picture in the same way.

**If you don't see that:** delete the post. A wrong name: do "Rollback". No picture, or the mascot: it is no reason to go back. Tell Claude.

**Step 11.** Sign in to the Pi, type only the first grey box under ["Start here"](https://github.com/itsbillw/beara_bones/blob/main/docs/deployment.md#start-here), then come back here and type this. It shows the site's record of the pictures it drew today. It may ask for your password.

```bash
sudo journalctl -u beara-web --since today | grep "Link preview"
```

- Healthy: lines such as `Link preview: drew race in 1.8 s`, each under 3 seconds.
- A line with `stand-in` means that whoever asked, an app or the Share menu, got the mascot. Ending in `(busy)`, `(slow)` or `(limit)`, it is normal when many pictures are asked for at once. Ending in `(failed)`, the site couldn't draw: tell Claude.
- `Link preview: could not make the picture for league …` comes before each `(failed)` line, and belongs to it.
- `Link preview: could not read a stored picture` means that a stored file is damaged. The site draws the picture again: nothing to do.
- A slower drawing, or no lines at all: tell Claude.

**Step 12, the next morning.** Take the link you kept in step 9. Change `/data?` in it to `/data/preview.jpg?`. Open it, then reload the page: your phone may have kept yesterday's picture, as it does for 24 hours. The date on the picture should then be newer than the one from step 7. If it isn't, tell Claude. It is no reason to go back, and nothing else waits for this.

| Check                  | Healthy                                     | Actual |
| ---------------------- | ------------------------------------------- | ------ |
| 7. The picture address | A football picture, not the mascot          |        |
| 8. Three copied links  | Each opens on its card                      |        |
| 9. WhatsApp            | The right card, and today's leader          |        |
| 10. Mastodon           | The right card, and today's leader          |        |
| 11. Drawing time       | Under 3 seconds                             |        |
| 12. Next morning       | After a reload, a picture with a newer date |        |

## Watch for

How long: until step 12. Where to look: the football page, and Telegram.

| Number                                                                                     | Normal             | Roll back if                          |
| ------------------------------------------------------------------------------------------ | ------------------ | ------------------------------------- |
| The football page opens                                                                    | Yes                | It doesn't, twice, five minutes apart |
| The leader or champion in a picture or its title, against the league table                 | The same           | A wrong name                          |
| The card that a copied link opens                                                          | The one you shared | A wrong card, twice                   |
| Telegram messages "a page of the site failed" whose second line names a file under `data/` | None               | A second one in a day                 |

A "title" is the line of words an app shows with the picture. A picture in an old chat shows the figures from when it was made. That is expected: judge by a link copied today.

Here is an example of a whole message. The second line names the file, here `beara_bones/data/headlines.py`. Yours will differ in the words, numbers and times.

```text
beara_bones: a page of the site failed
TypeError in beara_bones/data/headlines.py, line 76 (ordinal)
Page: GET /data
Version: 50d6d9c6e353

To see the error: sudo journalctl -u beara-web --since "2027-01-01 21:00:49 UTC" | head -80
The same fault is not sent again for an hour.
```

The third line, "Page:", can also read `?, address not known`. That one counts too.

**Don't go back for the mascot alone**, which is what links show today. So a message whose third line reads `Page: GET /data/preview.jpg` doesn't count: it means a picture couldn't be drawn. Tell Claude.

## Rollback

Do this as soon as a "roll back if" is reached. Don't try to fix it first.

**If the football page doesn't open,** don't start here. Follow ["When the site is down"](https://github.com/itsbillw/beara_bones/blob/main/docs/deployment.md#when-the-site-is-down). It pauses automatic releases; without that, the Pi puts the bad version back.

It takes about 20 to 40 minutes, and then the Pi's own time. After 22:45 Spain time, the Pi does nothing until 07:00.

**Code**

1. If a later release of this work is live (reading, or enlarge and save), undo the newest first, with these same steps.
2. Open this release's pull request on GitHub. Press **Revert** near the bottom, then **Create pull request**. If GitHub says it can't revert: tell Claude.
3. Wait until every check on the new pull request is green. Press **Merge pull request**, then **Confirm merge**. A red check: tell Claude.
4. Wait for the Pi, and reload the football page now and then until the code at the bottom is no longer NEW. If the code is still NEW an hour after your merge (or at 08:00, if you merged late), read Telegram and tell Claude.

**Settings**

1. Nothing to undo.

**Data**

1. Nothing to undo. The drawn pictures left on the Pi's disk do no harm.

**How you know the rollback worked:** the football page opens, the code at the bottom is no longer NEW, the cards have no Share button, and the address in step 7 says "This page wandered off". Your phone may keep the old picture for five minutes: wait, then reload.

**What is lost by rolling back:** the Share buttons, opening on a card, and the pictures. No stored data. Links already sent still open the football page on the right league and season. A picture that is already in somebody's chat can't be taken back.

Going back also takes out the rule in `CLAUDE.md` that lets Claude's helpers build several tasks side by side, as it came with this release. Tell Claude: "Put back the rule about building side by side in CLAUDE.md."

## Afterwards

Result, times, surprises, and one thing to improve:
