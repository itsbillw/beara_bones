# When the site is down and the Pi won't release

_Design, 23 December 2026, revised after the [product trio's review](../../releases/file-store-outage/trio-review.md). Approved by the owner on 23 December 2026. The message's words in two places were changed with the owner's approval on 25 December 2026. Lane: standard. It was high care while it changed how releases work; now it changes one message and the guide._

## Intent

The Pi releases what is merged to `main` by itself ([ADR-0023](../../adr/0023-self-deploying.md)). Before each release it checks that the site is answering as the version it already has. If the site has gone down, it releases nothing until someone signs in, even if the newest version is the fix. The message it sends doesn't say what to do about a site that is down. The owner should be able to bring the site back from that message alone, on a phone.

## Today

- **A release that fails its first check** (two minutes for the site to answer) is handled. The Pi goes back to the version before, or leaves the new one if the database changed, and accepts the next fix either way.
- **A site that passes that check and goes down later** is the gap. Every newer version is refused, with one Telegram message: "The site isn't answering as abc1234, which is checked out, at (address), so nothing new is deployed. If you pulled by hand, run `make deploy`. If the site is fine, check DEPLOY_HEALTH_URL."
- **Restarting the site often solves it.** A stuck site should answer again after a restart, and then the Pi accepts new versions as usual.

It hasn't happened on the live site: its log held 5 releases when last checked, none failed.

## Goals

Each is an acceptance criterion.

1. The message says that the site is down, gives the one command that restarts it, says what the Pi will do once the site answers, and links to the full steps.
2. The guide has a section, "When the site is down", with steps to copy and paste: restart the site; find out whether the site or its database is the trouble; release a fix by hand; go back to an earlier version by hand.
3. The steps that change the version start by pausing the Pi's own releases and end by letting them run again. A dropped connection doesn't stop them halfway.
4. Someone follows the message and the guide on a private copy, and brings back a site that is stuck, one that crashes as it starts, and one whose database is stopped.
5. The message is still sent once for each problem. When the Pi releases, refuses and goes back doesn't change, and the existing tests still pass.

The message:

> The site isn't answering as abc1234, so I'm not releasing anything new.
>
> First open the football page. If it opens, or you're updating by hand, don't restart anything. Follow the steps here: (link)
>
> If it doesn't open, sign in to the Pi and restart the site. This can take a minute and a half, with nothing on the screen:
>
> sudo systemctl restart beara-web
>
> If the football page then opens within two minutes, I'll release what is waiting at my next look, between 07:00 and 22:45 Spain time. If it doesn't, follow the steps at the link above.

It says "the football page" because the homepage still opens when the database is stopped ([plan review](../../releases/release-while-down/plan-review.md)). It says to look at that page first, and that the restart can be silent for a while, because AI testers who followed it on a private copy stumbled there. The owner approved these words on 25 December 2026.

## Not goals

- Releasing a fix without anyone signing in. See "Later" below.
- The `.deploy-hold` file. While it is there, the Pi doesn't look at the site at all, and says nothing if it is down.

## Approaches

- **Better message only (chosen by the owner, 23 December 2026).** It leaves the riskiest script's decisions alone. Someone still has to sign in.
- **A. Release the fix anyway if the site isn't answering.** Nobody has to sign in. The review found that, as first written, it could undo a repair being made by hand, and could send a message every few minutes.
- **B. A, and the Pi restarts a stuck site by itself.** It likely helps in more outages than A, but it can hide the real cause.
- **C. A manual override set over SSH.** It still needs someone to sign in, and saves little over the steps above.

## What this rests on

- Someone can sign in to the Pi when the site is down.
- The steps work on the real Pi. They will be tried on a private copy, not on the Pi, so the guide will say so.

## Undoing it

Revert the pull request. If the script itself is broken, the Pi can't release that by itself, so the way back is the new guide's own steps.

## Later: releasing without signing in

Put off by the owner until someone can watch the first full look on the Pi. Approach A would then need these corrections from the review:

- The pause file comes first in every step done by hand, and the design says plainly that A can't recognise a repair under way without it.
- Silence counts as "down" only if the health address has worked before.
- Any answer as another version within the two minutes means refuse, including an older one or "dev".
- A stopped database gets its own message, because a fix won't help.
- One message for each problem, by reusing the script's own note of a broken version.
- No "all well" to Uptime Kuma while the site is down, including during a football update or a pause.
