# Deployment plan: links and previews on the football page

**Version being released (commit):** \_\_\_\_ (NEW: write it down at step 5). A "commit" is a saved version of the project. Its "code" is the seven characters that name it.
**Version to go back to (commit):** `cbd070b` (OLD: step 1 checks it)
**Planned date and time:** a morning, Spain time, which leaves the day to go back in
**Person releasing:** the owner, alone. No step rests on asking somebody else.

"Tell Claude" means: change nothing more, open a Claude Code session on this project, and paste in what you see. Never paste passwords, keys or the `.env` file.

## In plain English

**What changes**

- Each card on the football page gets a **Share** button, which copies a link to that card.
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
- [ ] Claude has listed the headlines of the live site's seasons, and you have read the odd ones

## Release steps

A "pull request" is the page on GitHub that holds the change until you merge it (add it to the live code).

| #   | Do exactly this                                                                                                                                                       | You should see                                            | If you don't                                                                                                                                                                                                                                                                                                                             |
| --- | --------------------------------------------------------------------------------------------------------------------------------------------------------------------- | --------------------------------------------------------- | ---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| 1   | Open `itsbillw.eu/data`. Scroll to the very bottom and read the code after "Version". Write it down as OLD                                                            | `cbd070b`                                                 | Don't merge. Tell Claude                                                                                                                                                                                                                                                                                                                 |
| 2   | Sign in to the Pi and type the grey box under ["Start here"](https://github.com/itsbillw/beara_bones/blob/main/docs/deployment.md#start-here) in the deployment guide | The answers that the guide describes                      | Don't merge until you can sign in                                                                                                                                                                                                                                                                                                        |
| 3   | Open the pull request on GitHub and read its description                                                                                                              | The headings "Live checks", "Roll back if" and "Rollback" | Ask Claude to copy them in. Going back removes this file from the project, so the pull request must hold them                                                                                                                                                                                                                            |
| 4   | Look at the time, and at the checks near the bottom of the pull request                                                                                               | Morning in Spain, and every check green                   | Yellow: wait. Red: don't merge, tell Claude. Later in the day: wait for tomorrow                                                                                                                                                                                                                                                         |
| 5   | Press **Merge pull request**, then **Confirm merge**. Write down the time, and the code in the line "merged commit ... into main" as NEW                              | "Pull request successfully merged and closed"             | Tell Claude                                                                                                                                                                                                                                                                                                                              |
| 6   | Wait 30 minutes, then reload the football page and look at the code at the bottom. The Pi looks for new versions every 15 minutes, from 07:00 to 22:45 Spain time     | NEW                                                       | Wait until an hour after the merge. Then read Telegram. "The site is back on …": the Pi has undone the release. Do "Rollback" below all the same, and tell Claude. "It needs you": follow ["When the site is down"](https://github.com/itsbillw/beara_bones/blob/main/docs/deployment.md#when-the-site-is-down). No message: tell Claude |

**Point of no return:** none for the site. **From step 9 on, a picture that is already in a chat or a post can't be taken back.**

## Live checks, straight after

Do them in this order, once step 6 shows NEW.

**Step 7, before any chat app.** This tells "the site can't draw" from "WhatsApp didn't show it". Open:

```text
https://itsbillw.eu/data/preview.jpg?league=39&season=2026&show=race
```

- A football picture is healthy. Write down the date at its bottom left.
- The mascot: wait a minute and reload. The mascot twice means that the site can't draw. **Don't go back for that.** Do step 11 and tell Claude.
- "Page not found": check step 6 again, then tell Claude.

**Step 8.** On your phone, open the football page. Press the Share button on a card (on a phone it may be only an icon), then **Copy link**, and paste the link into a new tab. Do this for "The season race", for "Attack vs defence", and, on the Team tab, for the club's own card. Each must open with that card's title just under the top bar.

**Step 9.** Paste the season race's link into a WhatsApp chat with yourself. Wait for the picture to appear, then send it. Keep the link.

**Step 10.** Post the same link on Mastodon. Anyone who can see your posts will see it.

In steps 9 and 10, the picture's leader must be the club at the top of the "League table" card.

**Step 11.** Sign in to the Pi, type the grey box under ["Start here"](https://github.com/itsbillw/beara_bones/blob/main/docs/deployment.md#start-here), then this. It shows the site's record of the pictures it drew today. It may ask for your password.

```bash
sudo journalctl -u beara-web --since today | grep "Link preview"
```

- Healthy: lines such as `Link preview: drew race in 1.8 s`, each under 3 seconds.
- A line with `stand-in` and `(failed)`, a slower drawing, or no lines at all: tell Claude.

**Step 12, the next morning.** Take the link you kept in step 9. Change `/data?` in it to `/data/preview.jpg?` and open it. The date on the picture should be newer than the one from step 7. If it isn't, tell Claude. It is no reason to go back, and nothing else waits for this.

| Check                  | Healthy                                       | Actual |
| ---------------------- | --------------------------------------------- | ------ |
| 7. The picture address | A football picture, not the mascot            |        |
| 8. Three copied links  | Each opens on its card                        |        |
| 9. WhatsApp            | The right card, and today's leader            |        |
| 10. Mastodon           | The right card, and today's leader            |        |
| 11. Drawing time       | Under 3 seconds                               |        |
| 12. Next morning       | Yesterday's link, a picture with a newer date |        |

## Watch for

How long: until step 12. Where to look: the football page, and Telegram.

| Number                                                                        | Normal             | Roll back if                          |
| ----------------------------------------------------------------------------- | ------------------ | ------------------------------------- |
| The football page opens                                                       | Yes                | It doesn't, twice, five minutes apart |
| The leader or champion in a picture or its title, against the league table    | The same           | A wrong name                          |
| The card that a copied link opens                                             | The one you shared | A wrong card, twice                   |
| Telegram messages "a page of the site failed" with the line `Page: GET /data` | None               | A second one in a day                 |

A "title" is the line of words an app shows with the picture. A picture in an old chat shows the figures from when it was made. That is expected: judge by a link copied today.

**Don't go back for the mascot alone**, nor for a message whose line reads `Page: GET /data/preview.jpg`, which means a picture couldn't be drawn. It is what links show today. Tell Claude.

## Rollback

Do this as soon as a "roll back if" is reached. Don't try to fix it first.

**If the football page doesn't open,** don't start here. Follow ["When the site is down"](https://github.com/itsbillw/beara_bones/blob/main/docs/deployment.md#when-the-site-is-down). It pauses automatic releases; without that, the Pi puts the bad version back.

It takes about 20 to 40 minutes, and then the Pi's own time. After 22:45 Spain time, the Pi does nothing until 07:00.

**Code**

1. If a later release of this work is live (reading, or enlarge and save), undo the newest first, with these same steps.
2. Open this release's pull request on GitHub. Press **Revert** near the bottom, then **Create pull request**. If GitHub says it can't revert: tell Claude.
3. Wait until every check on the new pull request is green. Press **Merge pull request**, then **Confirm merge**. A red check: tell Claude.
4. Wait for the Pi, and reload the football page now and then until the code at the bottom is no longer NEW.

**Settings**

1. Nothing to undo.

**Data**

1. Nothing to undo. The drawn pictures left on the Pi's disk do no harm.

**How you know the rollback worked:** the football page opens, the code at the bottom is no longer NEW, the cards have no Share button, and the address in step 7 says "Page not found".

**What is lost by rolling back:** the Share buttons, opening on a card, and the pictures. No stored data. Links already sent still open the football page on the right league and season. A picture that is already in somebody's chat can't be taken back.

## Afterwards

Result, times, surprises, and one thing to improve:
