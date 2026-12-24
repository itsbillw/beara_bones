# Rehearsal: the site without its file store

_24 December 2026. Design: [2026-12-23-file-store-outage-design.md](../../superpowers/specs/2026-12-23-file-store-outage-design.md). Script: [rehearse.py](rehearse.py)._

We ran the whole site on a private computer, took its file store away in several ways, and timed the football page. First with the code that is live today, then with the new code.

**It does what it is for.** With the store stuck, a football page hadn't come after two minutes; now it takes half a second. With the store switched off, it took 36 seconds; now it is as quick as ever.

**Two things to know before approving:**

1. **With a store that needs 0.3 seconds for each answer, the new code shows fewer badges at first:** 4 of 20, where today's code shows all of them. The owner accepted this on 23 December, because pages stay quick and the badges fill in. The Pi's store answered within 0.09 seconds in every one of 44,160 tries.
2. **The first page after an outage has its badges only if the store is quick again.** Here it was, and all 20 were there. The limit is about a quarter of a second for each answer: the badge that tries asks the store two questions, and the others wait half a second for both. We tried it apart from the table below. With 0.2 seconds for each answer, all 20 were there; with 0.3 seconds, only 2, and 6 on the next page. A browser keeps initials for a minute, so the visitor has to come back or reload after that.

An earlier rehearsal found two faults. Both are fixed, and this one was done afresh on the fixed code: see "What the first rehearsal found".

## How it was done

- The site ran as on the Pi: the same web server, with two processes of four threads, and the production settings. It showed the demo league: 20 teams, with made-up badges in a real Garage.
- A small relay between the site and Garage held the answers back. "Stuck" is Garage paused, so that it takes a question and never answers. "Off" is Garage stopped, with nobody at its address.
- Each condition began without notes of an earlier outage. The site also forgot its badges, except for "Badges seen before". Then 20 badges were asked for at once, with the football page right behind them, for four visitors. The time is that of the slowest of the four. As soon as all had their answers, everything was asked for again.
- "Real badges" leaves out the round ones with the team's initials, and any that never came.
- **"Over 120 s" is where the rehearsal gave up, not a measurement.** By its settings, today's code can wait up to 30 minutes.
- "As fast as healthy" means under 1 second. In an outage, every page after the first visit has to be that fast. A quiet page takes about 0.015 seconds here.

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

"Back" is a "no" only because nobody was told. The site came round by itself once the store did. This table is from the first rehearsal: neither this code nor what the script does with it has changed since.

## The new code (commit `18fbff0`)

| The store is                                              | `/data` | Real badges | `/data` again | Real badges | Messages | Also                                                                                                               | As it should be |
| --------------------------------------------------------- | ------- | ----------- | ------------- | ----------- | -------- | ------------------------------------------------------------------------------------------------------------------ | --------------- |
| Healthy, with an upload under way                         | 0.28 s  | 20 of 20    | 0.03 s        | 20 of 20    | none     | uploads of 25 MB: 1, saved, and the same when opened again                                                         | yes             |
| Rather slow: 0.15 s for each answer                       | 1.34 s  | 20 of 20    | 0.03 s        | 20 of 20    | none     |                                                                                                                    | yes             |
| Slower: 0.3 s                                             | 0.46 s  | 4 of 20     | 0.04 s        | 8 of 20     | none     |                                                                                                                    | yes             |
| Slow: 2.5 s                                               | 0.46 s  | 4 of 20     | 0.04 s        | 8 of 20     | none     |                                                                                                                    | yes             |
| Upload of 25 MB, 10 s more for each piece                 | 0.30 s  | 20 of 20    | 0.03 s        | 20 of 20    | none     | 5 pieces, 21 s, saved, and the same when opened again                                                              | yes             |
| Badges seen before, then stuck                            | 0.05 s  | 20 of 20    | 0.03 s        | 20 of 20    | none     | 0 questions to the store                                                                                           | yes             |
| Stuck for over a minute                                   | 0.44 s  | 0 of 20     | 0.05 s        | 0 of 20     | 1 outage | slowest page in the 75 s after: 0.43 s                                                                             | yes             |
| The vault, while stuck                                    | -       | -           | -             | -           | none     | open: error 500 in 0.0 s; delete: "Not deleted. The vault can't reach its files right now." in 0.0 s, still listed | yes             |
| Back, 2 minutes later                                     | 0.09 s  | 20 of 20    | 0.02 s        | 20 of 20    | 1 back   |                                                                                                                    | yes             |
| The vault, once it is back                                | -       | -           | -             | -           | none     | open: the same in 0.0 s; delete: "Document deleted." in 0.0 s, no longer listed                                    | yes             |
| Off                                                       | 0.03 s  | 0 of 20     | 0.03 s        | 0 of 20     | 1 outage | slowest page in the 75 s after: 0.04 s                                                                             | yes             |
| Going back: the old code with the new code's saved badges | 0.13 s  | 20 of 20    | 0.03 s        | 20 of 20    | none     | 0 questions to the store; the same pictures                                                                        | yes             |

The code changed again after that commit, above all at the release check. So all of it was rehearsed once more on `48e6ead`, the version that the release check tested. Every line was a "yes" again, with the same badges and messages. The slowest page took 0.44 s with the store stuck, 0.02 s with it off and 1.69 s with 0.15 s for each answer.

"Outage" is the message that the store isn't answering, "back" the one that it is answering again. "Other" would be the general "a page of the site failed"; none was sent.

## What the first rehearsal found

The new code was first rehearsed at commit `f5d5fdf`, with 12 outages. Two things didn't come out as planned:

- **Messages came twice.** In 4 of the 12 outages the owner would have been told twice, and after 3 of the 9 that ended, the all-clear came twice. The site's two processes agree through a note on disk who sends a message, but both could look for the note in the same instant and find none. Now only the one that holds a lock may write it.
- **The first page after an outage still showed initials.** Only 2 of its 20 badges were real, though the store had been back for two minutes. One badge in each process tried the store, and the others didn't wait to see how it went. Now they wait, half a second at most.

These are the outages rehearsed with the fixed code, the ones in the table above among them:

| Outages              | Told once | Told twice | All-clear once | All-clear twice | Real badges on the first page after |
| -------------------- | --------- | ---------- | -------------- | --------------- | ----------------------------------- |
| 5 with a stuck store | 5         | 0          | 5              | 0               | 20 of 20, each time                 |
| 3 with the store off | 3         | 0          | -              | -               | -                                   |

A few more, run only to test the script itself or the point about a slow store above, brought one message each too. The repeats ran two at a time, so they count messages and badges but say nothing about speed. Eight outages are too few to rule out something rare. So an automated test also lets two processes ask at the same moment.

## Which goals this shows

| Goal of the design                                                             | Shown here?                                                                                                                                |
| ------------------------------------------------------------------------------ | ------------------------------------------------------------------------------------------------------------------------------------------ |
| 1. Football pages within 5 seconds, then as usual, with the store stuck or off | Yes                                                                                                                                        |
| 2. The same with a slow store                                                  | Yes                                                                                                                                        |
| 3. A badge seen once still shows                                               | Yes. Today's code does this too, but only for a day, and the rehearsal doesn't wait that long                                              |
| 4. Initials give way within 5 minutes                                          | Yes: two minutes after the store's return, the first page has them. For a slow store, see the second point at the top                      |
| 5. A team without a badge shows its initials                                   | Not rehearsed; automated tests cover it                                                                                                    |
| 6. A document isn't deleted if the store doesn't answer                        | Yes                                                                                                                                        |
| 7. A 25 MB upload works with 10 seconds more for each piece                    | Yes                                                                                                                                        |
| 8. A vault page gives up quickly                                               | Yes: at once in the minute's pause, and by its limits within seconds when it does ask. Half-read notes are only covered by automated tests |
| 9. The owner is told, and told again when it is over                           | Yes. The exception for a file that can't be saved is only covered by automated tests                                                       |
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
