# Rehearsal: the site without its file store

_24 December 2026. Design: [2026-12-23-file-store-outage-design.md](../../superpowers/specs/2026-12-23-file-store-outage-design.md). Script: [rehearse.py](rehearse.py)._

We ran the whole site on a private computer, took its file store away in several ways, and timed the football page. First with the code that is live today, then with the new code.

**It does what it is for.** With the store stuck, a football page hadn't come after two minutes; now it takes half a second. With the store switched off, it took 36 seconds; now it is as quick as ever.

**Three things to know before approving:**

1. **Each Telegram message can come twice.** The plan promised one. In 4 of the 12 outages we rehearsed, the owner would have been told twice.
2. **The first page after an outage still shows initials,** even when the store has been back for two minutes: 2 of 20 badges were real. The next page had all 20. A browser keeps the initials for a minute, so a visitor has to come back or reload after that.
3. **With a store that needs 0.3 seconds for each answer, the new code shows fewer badges at first:** 4 of 20, where today's code shows all of them. The owner accepted this on 23 December, because pages stay quick and the badges fill in. The Pi's store answered within 0.09 seconds in every one of 44,160 tries.

## How it was done

- The site ran as on the Pi: the same web server, with two processes of four threads, and the production settings. It showed the demo league: 20 teams, with made-up badges in a real Garage.
- A small relay between the site and Garage held the answers back. "Stuck" is Garage paused, so that it takes a question and never answers. "Off" is Garage stopped, with nobody at its address.
- Before each condition the site forgot its badges, except for "Badges seen before". Then 20 badges were asked for at once, with the football page right behind them, for four visitors. The time is that of the slowest of the four. As soon as all had their answers, everything was asked for again.
- "Real badges" leaves out the round ones with the team's initials, and any that never came.
- **"Over 120 s" is where the rehearsal gave up, not a measurement.** By its settings, today's code can wait up to 30 minutes.
- "As fast as healthy" means under 1 second. A quiet page takes about 0.015 seconds here.

## Today's code (`main`, commit `afde050`)

| The store is                              | `/data`    | Real badges | `/data` again | Real badges | Messages | Also                                                                            | As it should be |
| ----------------------------------------- | ---------- | ----------- | ------------- | ----------- | -------- | ------------------------------------------------------------------------------- | --------------- |
| Healthy, with an upload under way         | 0.23 s     | 20 of 20    | 0.05 s        | 20 of 20    | none     | uploads of 25 MB: 2, saved, and the same when opened again                      | yes             |
| Rather slow: 0.15 s for each answer       | 0.62 s     | 20 of 20    | 0.06 s        | 20 of 20    | none     |                                                                                 | yes             |
| Slower: 0.3 s                             | 1.89 s     | 20 of 20    | 0.03 s        | 20 of 20    | none     |                                                                                 | yes             |
| Slow: 2.5 s                               | 10.04 s    | 20 of 20    | 0.04 s        | 20 of 20    | none     |                                                                                 | **no**          |
| Upload of 25 MB, 10 s more for each piece | 0.12 s     | 20 of 20    | 0.04 s        | 20 of 20    | none     | 5 pieces, 21 s, saved, and the same when opened again                           | yes             |
| Badges seen before, then stuck            | 0.04 s     | 20 of 20    | 0.04 s        | 20 of 20    | none     | 0 questions to the store                                                        | yes             |
| Stuck for over a minute                   | over 120 s | 0 of 20     | not reached   | not reached | none     |                                                                                 | **no**          |
| The vault, while stuck                    | -          | -           | -             | -           | none     | no answer in 30 s                                                               | **no**          |
| Back, 2 minutes later                     | 0.11 s     | 20 of 20    | 0.05 s        | 20 of 20    | none     |                                                                                 | **no**          |
| The vault, once it is back                | -          | -           | -             | -           | none     | open: the same in 0.0 s; delete: "Document deleted." in 0.1 s, no longer listed | yes             |
| Off                                       | 36.00 s    | 0 of 20     | 0.03 s        | 0 of 20     | none     | slowest page in the 75 s after: 0.05 s                                          | **no**          |

"Back" is a "no" only because nobody was told. The site came round by itself once the store did.

## The new code (commit `f5d5fdf`)

| The store is                                              | `/data` | Real badges | `/data` again | Real badges | Messages | Also                                                                                                               | As it should be |
| --------------------------------------------------------- | ------- | ----------- | ------------- | ----------- | -------- | ------------------------------------------------------------------------------------------------------------------ | --------------- |
| Healthy, with an upload under way                         | 0.24 s  | 20 of 20    | 0.04 s        | 20 of 20    | none     | uploads of 25 MB: 1, saved, and the same when opened again                                                         | yes             |
| Rather slow: 0.15 s for each answer                       | 2.02 s  | 20 of 20    | 0.03 s        | 20 of 20    | none     |                                                                                                                    | yes             |
| Slower: 0.3 s                                             | 0.46 s  | 4 of 20     | 0.05 s        | 8 of 20     | none     |                                                                                                                    | yes             |
| Slow: 2.5 s                                               | 0.48 s  | 4 of 20     | 0.03 s        | 8 of 20     | none     |                                                                                                                    | yes             |
| Upload of 25 MB, 10 s more for each piece                 | 0.42 s  | 20 of 20    | 0.05 s        | 20 of 20    | none     | 5 pieces, 21 s, saved, and the same when opened again                                                              | yes             |
| Badges seen before, then stuck                            | 0.04 s  | 20 of 20    | 0.03 s        | 20 of 20    | none     | 0 questions to the store                                                                                           | yes             |
| Stuck for over a minute                                   | 0.44 s  | 0 of 20     | 0.05 s        | 0 of 20     | 2 outage | slowest page in the 75 s after: 0.06 s                                                                             | **no**          |
| The vault, while stuck                                    | -       | -           | -             | -           | none     | open: error 500 in 0.0 s; delete: "Not deleted. The vault can't reach its files right now." in 0.0 s, still listed | yes             |
| Back, 2 minutes later                                     | 0.04 s  | 2 of 20     | 0.20 s        | 20 of 20    | 1 back   |                                                                                                                    | **no**          |
| The vault, once it is back                                | -       | -           | -             | -           | none     | open: the same in 0.0 s; delete: "Document deleted." in 0.1 s, no longer listed                                    | yes             |
| Off                                                       | 0.04 s  | 0 of 20     | 0.03 s        | 0 of 20     | 1 outage | slowest page in the 75 s after: 0.05 s                                                                             | yes             |
| Going back: the old code with the new code's saved badges | 0.10 s  | 20 of 20    | 0.04 s        | 20 of 20    | none     | 0 questions to the store; the same pictures                                                                        | yes             |

"Outage" is the message that the store isn't answering, "back" the one that it is answering again. "Other" would be the general "a page of the site failed"; none was sent.

## What didn't come out as planned

**Messages that come twice.** The two processes agree through a note on disk who sends a message. Writing that note takes two steps, so if both look within about half a thousandth of a second, both find no note and both send. That sounds rare, but one page full of badges makes both processes try the store at the same moment, and both then give up after exactly three seconds. The design allows two of each message; the plan meant to prevent it. These are all our runs together, five of them in a row with a small variation of the script:

| Outages rehearsed with the new code | Told once | Told twice |
| ----------------------------------- | --------- | ---------- |
| 9 with a stuck store                | 5         | 4          |
| 3 with the store off                | 3         | 0          |

The all-clear came twice after 3 of the 9.

**Initials on the first page after an outage.** When the minute's pause is over, one badge in each process tries the store. The others at that moment don't wait to see how it goes, and show initials. So two badges are real, whether the store came back two minutes or two days ago. The design promises real badges within five minutes of the store's return. That holds for somebody who had the page open or comes back to it, but the first visitor after a quiet spell gets initials for a minute first.

## Which goals this shows

| Goal of the design                                                             | Shown here?                                                                                                                                |
| ------------------------------------------------------------------------------ | ------------------------------------------------------------------------------------------------------------------------------------------ |
| 1. Football pages within 5 seconds, then as usual, with the store stuck or off | Yes                                                                                                                                        |
| 2. The same with a slow store                                                  | Yes                                                                                                                                        |
| 3. A badge seen once still shows                                               | Yes. Today's code does this too, but only for a day, and the rehearsal doesn't wait that long                                              |
| 4. Initials give way within 5 minutes                                          | Partly, as explained above                                                                                                                 |
| 5. A team without a badge shows its initials                                   | Not rehearsed; automated tests cover it                                                                                                    |
| 6. A document isn't deleted if the store doesn't answer                        | Yes                                                                                                                                        |
| 7. A 25 MB upload works with 10 seconds more for each piece                    | Yes                                                                                                                                        |
| 8. A vault page gives up quickly                                               | Yes: at once in the minute's pause, and by its limits within seconds when it does ask. Half-read notes are only covered by automated tests |
| 9. The owner is told, and told again when it is over                           | Yes, sometimes twice. The exception for a file that can't be saved is only covered by automated tests                                      |
| 10. Nothing changes with a healthy store                                       | Yes                                                                                                                                        |

"Going back" shows only that today's code can read the badges that the new code saved. It isn't a rehearsal of undoing the release.

## Not checked

- **The Pi itself.** It is slower than the computer used here, so its times will differ. The limits are the same.
- **Real Telegram.** The messages were counted in the site's log.
- **Whether the live web server (NGINX) lets a 25 MB upload through.** The rehearsal has no NGINX.
- **A store that sends its answers in a trickle,** or one that can be read but not written to.
- **Undoing the release** on a live or staging server.

## Doing it again

It needs Docker and the local database (`make db-up`), and takes about ten minutes for each version. It refuses to run where there is a `.env`, so it can't be started on the live site by mistake.

```bash
mkdir /tmp/before && git archive afde050 | tar -x -C /tmp/before
scripts/with_garage.sh uv run python docs/releases/file-store-outage/rehearse.py /tmp/before
scripts/with_garage.sh uv run python docs/releases/file-store-outage/rehearse.py .
scripts/with_garage.sh uv run python docs/releases/file-store-outage/rehearse.py . --old /tmp/before going-back
```

Conditions can be named, to run only some: `healthy`, `rather-slow`, `slower`, `slow`, `upload`, `stuck` and `off`. The times vary a little from run to run, and which processes the visitors meet is chance.
