# Evidence: the correct table and shared ratings

Release check of 28 December 2026, on the branch `claude/kind-bohr-iinfi2`, compared with `main` at `01c375a`. **Exact version tested: `29b20ed`,** which includes the package update that went live the same day (`cf458b1`). Only papers in `docs/` have changed since.

**No reviewer blocked the release.** UX passes it. QA, security and platform pass it with conditions, listed below. The product-advisor supports it.

**The owner approved this evidence on 28 December 2026** and asked for the pull request. The version then was `d5526f8`. GitHub's checks on the pull request found one fault, the owner asked for it to be fixed, and `c63615c` is that fix: see "What changed after the approval".

## The conditions, and where each stands

| Condition                                                                                                                        | Who raised it          | Where it stands                                                                                                              |
| -------------------------------------------------------------------------------------------------------------------------------- | ---------------------- | ---------------------------------------------------------------------------------------------------------------------------- |
| The owner reads the nine lines about named clubs in [`deductions.md`](deductions.md), opens their sources, and accepts the words | Security, platform, QA | Done. The owner said yes on 28 December 2026                                                                                 |
| The owner is happy with how far some projected chances move: [`ratings.md`](ratings.md)                                          | Product-advisor        | Done. The owner said yes on 28 December 2026                                                                                 |
| GitHub's checks are green on the pull request, and its text holds the plan's steps and a lasting link to the plan                | Platform               | Open until the pull request exists                                                                                           |
| A stakeholder summary exists                                                                                                     | QA                     | Done after its report: [`stakeholder-summary.md`](stakeholder-summary.md)                                                    |
| The deployment plan names the version that was checked last                                                                      | QA                     | Done after its report                                                                                                        |
| The owner confirms "Top two", the Nîmes and Napoli words, and a script limit above 95 KB                                         | QA                     | Done. The owner asked for the first three on 28 December 2026, and allowed up to 100 KB in [the plan review](plan-review.md) |
| The deployment guide points to the plan instead of holding a second copy                                                         | Platform               | Done in `dd73da2`                                                                                                            |
| "Go up" becomes "Top two" in the Championship's projected finish                                                                 | UX                     | Done in `d5526f8`, and the reviewer has cleared it                                                                           |
| The owner reads the update's "Total" seconds                                                                                     | QA                     | After the release: it is in the plan                                                                                         |

## The product-advisor's position, word for word

**POSITION: SUPPORT**

I would change nothing on the page before the release. Two things are still yours to do first:

1. **Read the nine lines about named clubs and open their sources.** Are you happy for the site to say these things in public?
2. **Decide on the changed chances.** Are you happy with how far a few clubs move? I recommend yes, for the reasons below.

**Does it deliver what the design promised?** On the tests' evidence, yes. The table takes points off, the six wrong Championship seasons are right, finished seasons show who won, went up and went down, and Leeds have one line. Whether it is useful to anyone but you is still unknown.

**STRONGEST ARGUMENT AGAINST**

The site will make serious statements about named clubs, and nobody has opened the reports behind them. One person must keep that list right for years, and nothing notices a new ruling during a season. The shared ratings also move some public chances a lot without predicting any better.

I still support it, because the table on the site today is wrong, and says nothing about it.

**DECISIONS THAT DESERVE YOUR ATTENTION**

- **The changed chances.** The design said they "may shift a little". West Ham's chance of the top two goes from 9.5% to 17.2%, and Burnley's of going down from 46.9% to 38.8%.
  - Before the build, I said that a large change could be a reason to split the ratings from the table. I don't recommend that now. The clubs that move most have just changed league. They now bring their own rating, where before every newcomer started level. That is easier to explain, though no more accurate.
  - If you say no, the ratings have to come out, and the rest needs checking again.
- **Juventus.** The page says "inflated transfer values", where the sources say "false accounting". It is the plainer and milder form. From January to April 2023 the footnote also says "later given back". It doesn't say there that 10 points were taken off again in May. That is true, but incomplete.
- **Napoli.** Your words, "points deduction overturned on appeal", are better than "cleared". They claim only what the source says about the points. A search summary also mentioned a smaller fine that stayed, but I couldn't tie it to a page.
- **Almería and Wigan 2022/23.** Sources print different totals, and the build chose one for each. `deductions.md` gives the reasons, and I find them sound.
- **When a season counts as over.** If you load a new season while a deciding game is still to be played, the table can name a champion too early. The guide says to check first.
- **The project map** now calls browser testing "Good". A builder decided that, so change it if you disagree.

**ASSUMPTIONS**

| Assumption                                                                     | Evidence                                                                                                                 | Risk if wrong                                               | Cheapest test                                                      |
| ------------------------------------------------------------------------------ | ------------------------------------------------------------------------------------------------------------------------ | ----------------------------------------------------------- | ------------------------------------------------------------------ |
| The nine lines are true and fair                                               | Search summaries only. Two more searches today agreed on the four 2012/13 match-fixing lines and on Juventus's 10 points | A wrong or unfair public statement about a club             | Open the sources: you, before the merge                            |
| The list is complete                                                           | It matches published tables for every club on it. That can't show a club that is missing                                 | A wrong table that looks sure of itself                     | The comparison with the supplier, after the release                |
| You will notice new rulings                                                    | None                                                                                                                     | The table is wrong for weeks or months                      | If the comparison works, repeat it monthly for the current seasons |
| People understand the letters, the asterisk and the lower Championship ratings | None from real people                                                                                                    | They think the table is wrong, or that their club got worse | The test with three people                                         |

**ALTERNATIVES**

- **Release it all (my choice).** You gain the right table now, after one round of checks. You give up the chance to undo one part alone: going back removes all three.
- **Release the table and the card, and hold the ratings.** No chances move because of ratings. You give up the unbroken line for now, and need another round of checks.
- **Leave out the match-fixing and accounting reasons, and show only the points.** This lowers the risk of an unfair statement. You give up the "why", which is much of the point. It is a sensible fallback for any line whose source you can't open.
- **Don't release.** There is nothing new to keep up, but the site goes on showing tables that are known to be wrong.

**STAKEHOLDERS**

I haven't met any of these people. `STAKEHOLDERS.md` marks most of what it says about visitors as a guess, so these are likely reactions.

- **You, as owner and main user:** likely to like the honest table and the Leeds line. Likely to ask how much work the list will be.
- **Someone looking at your work:** likely to like that a wrong table was found, corrected and explained, and that the limits are stated. Likely to ask, "How do you know the list is complete?" The honest answer today is that you don't.
- **Someone who wants to learn from it or reuse it:** likely to like the open list with a source on each line. Likely to find it hard to use, because it shows league numbers instead of names.
- **A football follower, often on a phone:** likely to like the right order and the plain footnotes. Likely to ask why their Championship club's rating fell by about 200, and when Leeds were at their best.
- **A supporter of a punished club:** likely to check the wording first, and to object if it says more than the source does.

**WHAT CAN WAIT**

1. **Before the test with three people:** add a line under the rating chart that gives a club's best rating and its month. One question is "When were Leeds at their strongest?", and the UX expert found that a phone can't answer it. Without that line, the test will only tell you what you already know.
2. **Soon after the release:** correct the overlap with much larger text, and the old fault that could write the supplier's key to a log.
3. **Later:** link each footnote to its own source, tidy the repeated words in Napoli's footnote, and complete Juventus's.
4. **Before next summer:** explain P and R while a season waits for its letters.

**Set a date for the test now.** The fixtures card was to have a similar test, and I found no date or result for it. Do both together, about two weeks after the release.

**WHAT WOULD CHANGE MY MIND**

- **Hold a line back:** its source doesn't say what the page says. Take that line's reason out before the merge.
- **Split the release:** you aren't happy with the changed chances.
- **Rethink the hand-kept list:** the comparison finds several differences that nobody can explain.

**NOT CHECKED**

- **I ran nothing and didn't open the finished pages.** I read the design, evidence, decisions and plan, the ratings and deductions papers, both hand-kept lists and the code that writes the footnotes. The figures come from those papers.
- **This view isn't fully independent.** The evidence file already held the other reviewers' reports, and I read them.
- **The news sources.** I tried three of the pages and this network blocked them. Search summaries agreed that [Napoli's penalty was overturned](https://amp.foxsports.com/stories/soccer/napolis-two-point-penalty-overturned), that [Juventus lost 10 points in May 2023](https://figc.it/en/figc/news/capital-gains-investigation-judgements-published), that [Siena, Atalanta, Sampdoria and Torino lost points in 2012/13](https://en.wikipedia.com/wiki/2012-13_Serie_A), and that [Nîmes stayed up](https://www.90min.com/posts/psg-confirmed-as-ligue-1-champions-toulouse-amiens-relegated). I didn't search again for Atalanta 2011/12, Chievo or Southampton.
- **Whether any wording is a legal risk.** If you are in doubt, ask somebody qualified in media law.
- **What real visitors think.** Nobody has been asked.

## What changed during the release check

The four reviewers began on `2c2320e`. Then the owner decided three things, and each was built with a test that failed first:

- `83d60a0` and `7455c41`: Napoli's footnote for 2012/13 says "points deduction overturned on appeal", and the note on Ligue 1 2019/20 says that the play-off was called off, so Nîmes stayed up.
- `d5526f8`: the heading "Go up" is now "Top two".

The other commits changed only papers. QA ran the main, browser and JavaScript tests again on `d5526f8`.

## What changed after the approval

GitHub's browser tests failed on the pull request. Its computer has a wider font than the one used here, and in that font the short code "WOL" was cut to "W…" on phones 390, 381 and 320 pixels wide. It happened only in the fullest possible row: a champion that went up and has an asterisk. The same fault was then produced here with the same kind of font.

`c63615c` lets the small gaps beside the code give way instead. It changes the page's styling and the test, nothing else. The test is as strict as before, and now tries a wide font on any computer. In an ordinary font, pictures of the table before and after are identical. The UX expert looked at it and passes it. QA, security and platform didn't look at it again.

The same day, a small package update (pull request #98, PyYAML 6.0.4 to 6.0.5) went live on its own. `29b20ed` brings it into this branch. All the tests were run again with it, and the plan now names `cf458b1` as the version to go back to. The rehearsal with real seasons was done before that update.

The live site also showed that the last nightly update took 89.6 seconds, not about 82. With this release, between 86 and 94 seconds is expected. The design says that going over 90 is no reason to undo the release: it means that speeding up the update comes next.

## Tests

Run by the lead on `29b20ed`, with nothing uncommitted.

| Command                                                       | Closing lines                                                                             |
| ------------------------------------------------------------- | ----------------------------------------------------------------------------------------- |
| `make coverage` (every test but the browser's)                | `1524 passed, 153 skipped, 48 warnings`; 94% of the code covered                          |
| `make test-site` (the site without the pipeline's packages)   | `423 passed, 2 skipped`                                                                   |
| `make test-js`                                                | `pass 76`, `fail 0`                                                                       |
| `make test-e2e` (browser tests)                               | `135 passed, 1 skipped`                                                                   |
| `make dbt-checks`                                             | `PASS=78 WARN=0 ERROR=0`, with local copies of two packages that can't be downloaded here |
| `make typecheck`                                              | `Success: no issues found in 213 source files`                                            |
| `uv run pre-commit run --all-files`, `makemigrations --check` | Clean                                                                                     |
| `make lighthouse` (speed limits)                              | Within every limit. Football page 244.8 KB of 260, scripts 98.0 KB of 99                  |

The skipped tests are the browser tests, which run separately, and those that need a storage server. An earlier run the same morning failed because this computer's database had stopped after a restart. It was started again, and the whole suite was run again from the beginning.

## Every criterion

The QA engineer's own results, word for word. The findings it numbers are in its report below.

"Slider" means the one under the season race. Addresses start `itsbillw.eu/data`, and can be checked after the release and the first update.

| #   | Criterion in short                                                            | Result                                                      | Proof                                                                                                                                                                                                                                                          | How you can check it                                                                                             |
| --- | ----------------------------------------------------------------------------- | ----------------------------------------------------------- | -------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | ---------------------------------------------------------------------------------------------------------------- |
| 1   | Each deduction gives the published final points and place                     | Pass for the arithmetic. Published tables not checked by me | All 109 real seasons, live version against new: every club's points are the old points minus the list, and the order is right. The list matches the design's table. Matching to published tables rests on `deductions.md`                                      | `?league=39&season=2023`: Everton 15th on 40. Compare with a published table                                     |
| 2   | Bottom three are the clubs that went down, six Championship seasons           | Pass                                                        | In every finished Championship season the bottom three are the clubs marked R. In the six, the live version is wrong and the new one right                                                                                                                     | `?league=40&season=2021`: bottom three are Peterborough, Derby, Barnsley                                         |
| 3   | Full points before the date, lower after                                      | Pass (see finding 4)                                        | Every matchweek of every season with a deduction matched the dates, including Everton's three steps, Napoli 2012/13 and Wigan 2019/20                                                                                                                          | `?league=39&season=2023`, move the slider to 12, 13, 26 and 29: Everton's footnote goes from none to 10, 6 and 8 |
| 4   | Asterisk and footnote in Overall only; words on Team tab and Projected finish | Pass                                                        | Browser tests, which failed when broken. Seen on real pages                                                                                                                                                                                                    | `?league=40&season=2026`: press Home (no asterisk), then Southampton                                             |
| 5   | A club below zero shows correctly                                             | Pass. Projection proved by made-up data only                | Derby's line dips below zero on the real 2021/22 race. Sheffield Wednesday is below zero at matchweeks 12 to 45 of 2025/26. No real season being played has a club below zero, so the projection rests on its tests. Pace and points per game checked by tests | `?league=40&season=2025`, slider to the middle                                                                   |
| 6   | One champion; P and R match the fixtures card; waiting message                | Pass. The level-on-points case by test only                 | 103 finished seasons: one C each, on the top club; P and R match the card. 6 unfinished: no letters. League of Ireland 2026 shows the waiting message                                                                                                          | `?league=40&season=2024`: Leeds C and P                                                                          |
| 7   | Coloured places and key numbers                                               | Pass                                                        | First and last season of each row read from the real pages; all match. Clubs marked R sit in the red or play-off places, except the two Spanish cases the notes explain                                                                                        | `?league=61&season=2022`: 17 to 20 are red                                                                       |
| 8   | Unexplained difference warns, update still finishes                           | Pass. Not seen on Dagster's own screen                      | Tests for the warning and for a table note silencing it. A test confirms it is attached to a table Dagster shows                                                                                                                                               | Dagster (the tool that runs the nightly update): no warning on `fct_standings_by_round`                          |
| 9   | Wrong club warns; bad or repeated line fails checks                           | Pass                                                        | I published a line with a made-up club number: one warning, and the update finished. A bad date and a repeated line failed the checks                                                                                                                          | Not needed unless you edit the list                                                                              |
| 10  | Play-off note and table note each in its own place                            | Pass, made-up data only                                     | The data tests give one season both notes and check each lands in its own place. No real season has both                                                                                                                                                       | No real page shows both                                                                                          |
| 11  | Other seasons unchanged                                                       | Pass                                                        | All 109 seasons compared. Without a deduction, results, table, race and statistics are identical. The only other differences are the new facts, the new coloured places and the order of names in seven fixtures cards                                         | `?league=39&season=2018` looks as it did, plus letters                                                           |
| 12  | One unbroken Leeds line from either league                                    | Pass                                                        | Same answer from both leagues, every season from 2011/12, drawn as one line                                                                                                                                                                                    | `?league=40&season=2019`, press Leeds                                                                            |
| 13  | A club starts its new league from where it ended, after the summer rule       | Pass                                                        | All 724 season openings in the two leagues are within 1 point of the rule (rounding)                                                                                                                                                                           | Leeds' line has no jump in 2020 or 2023                                                                          |
| 14  | Other five leagues' ratings unchanged                                         | Pass                                                        | Identical for all five                                                                                                                                                                                                                                         | Their rating lists look as before                                                                                |
| 15  | Slow or failed line shows today's chart and says so                           | Pass                                                        | I held and then broke the request: the chart showed with "are loading" and "couldn't be loaded just now"                                                                                                                                                       | Hard to force yourself                                                                                           |
| 16  | Each card change has a test; keyboard only                                    | Pass                                                        | Tests found for all six, and they passed. Removing the keyboard move made 19 fail. Back returned to the Leeds link on real pages                                                                                                                               | Tab to a club, press Enter, then Back                                                                            |
| 17  | Irish pace counts all games; none once over                                   | Pass, the first half by a general test                      | No pace on finished Irish seasons. A test shows the pace counts the games scheduled, on made-up clubs. No real Irish season is under way                                                                                                                       | `?league=357&season=2025`, press Shamrock Rovers: no "On pace for"                                               |
| 18  | Nothing new before the first update; same after undo and re-release           | Pass                                                        | I ran old version, new on old data, new update, undo, old update, re-release, new update, on made-up seasons. Every page opened; new facts stayed hidden until each new update                                                                                 | Plan steps 5 to 7                                                                                                |
| 19  | Accessibility checks pass; fits at 360 and 320 wide                           | Pass. Not heard in a screen reader                          | Automatic checks and the fit test passed. I saw no sideways scroll or overlap on real seasons at either width                                                                                                                                                  | Open a Championship table on your phone                                                                          |
| 20  | Size limits met; update at most 5% slower                                     | Pass, but thin                                              | Size budgets passed, against 99 KB of scripts (was 95). On a copy of the real data, 11 runs each: middle time 16.0 s before, 16.5 s after, 3.1% longer. My first three runs alone gave 8% (finding 1)                                                          | "Total" at `/how-it-works` after the first update                                                                |
| 21  | Compare with the supplier's tables                                            | Not due until after release                                 | The command's tests pass. It has never read a real answer                                                                                                                                                                                                      | Plan, second morning                                                                                             |
| 22  | Three people answer three questions                                           | Not due until two weeks after                               | None yet                                                                                                                                                                                                                                                       | Ask them                                                                                                         |

## Not checked

Gathered from all the reports.

- **Anything on the real Pi:** the release, going back, how long they take, disk space, memory, its web server settings and its logs. Whether a backup can be restored there.
- **GitHub:** its checks on this version, its Revert button and its rules for merging.
- **The time of the nightly update on the Pi.** On this computer it was 4.8% longer in the build's own check and 3.1% longer in QA's 11 runs, but 8% in QA's first three.
- **The news sources and published final tables.** Nobody opened an article. The deductions rest on what web searches said.
- **Whether any wording about a club is a legal risk.**
- **The supplier's real answers,** and so the command that compares our points with theirs.
- **A real phone, Safari, Firefox and a real screen reader.** Only Chromium was used.
- **The real club crests,** and games in play.
- **Telegram's messages and Dagster's own screen.**
- **An update that fails halfway,** and a release that can't start. Both were only read in the code this time.
- **Heavy traffic** on the new address.
- **The test against a real file store** (`make test-store`) and **the check for known faults in packages** (`make audit`). This release changes no package and no storage code. The audit passed on GitHub for `main` on 27 December 2026. GitHub lists five known faults in two packages: [ADR-0021](../../adr/0021-dependency-audit.md) says why each can wait.

## Needs a human

- **The owner:** the nine lines about named clubs, and their sources. If in doubt about naming a club beside "match-fixing" or "false accounting", ask somebody qualified in media law.
- **The owner:** the first real run of the comparison command, for one season.
- **To try with real people,** in the UX expert's order:
  1. Show the Championship's projected finish and ask, "What is Birmingham's chance of promotion?"
  2. On a phone, ask, "When were Leeds at their strongest?"
  3. Ask, "Why did Wigan go down in 2020?"
  4. Ask, "Which clubs went up from the Championship in 2025?"
  5. Do people understand "1500: where Premier League clubs started in 2010/11"?
  6. Ask a screen reader user to listen to a row of the table with an asterisk and a letter.

## The verdicts, word for word

Each reviewer worked alone, without the others' views. Their reports are copied as they came. File paths in them that begin with `/home/user` are on the computer that ran the check.

### QA engineer

VERDICT: PASS WITH CONDITIONS

I tried to break this release and found no fault that shows a wrong table, wrong letters or wrong ratings. The conditions are about the release papers, the thin speed margin and claims I could not check from here.

**Which version.** I began on `2c2320e`. The branch moved to `d5526f8` while I was checking (five commits: some wording and the release plan). On `d5526f8` I ran the main tests, browser tests and JavaScript tests again, and all passed. The real-season pages I browsed were built from `2c2320e`.

**Conditions before merging**

1. Read the nine lines about named clubs, and open some of their sources. Nobody has opened them from these sessions.
2. Write the stakeholder summary, or take the line that mentions it out of the deployment plan (finding 2).
3. Confirm three things the papers say you decided: the heading "Top two", the two added sentences (Nîmes and Napoli), and a page-script limit above 95 KB.
4. Fill in the plan's "last version of it that was checked" with `d5526f8`, or whatever is checked last. Its first tick box still names `2c2320e`.
5. After the first update on the Pi, read the "Total" seconds.

**Tests I ran myself**

| Check                                                                                      | Version   | Result                                                                                                   |
| ------------------------------------------------------------------------------------------ | --------- | -------------------------------------------------------------------------------------------------------- |
| Main tests                                                                                 | `d5526f8` | 1524 passed, 153 skipped (the browser tests, run separately)                                             |
| Browser tests                                                                              | `d5526f8` | 135 passed, 1 skipped                                                                                    |
| JavaScript tests                                                                           | `d5526f8` | 76 passed                                                                                                |
| Test coverage (share of code the tests run)                                                | `d5526f8` | 94%, passes                                                                                              |
| Automatic code checks                                                                      | `d5526f8` | All passed but one file-size check. It flagged `uv.lock` only because my copy was a brand-new repository |
| Site without the data-loading packages; page speed and size budgets; database change check | `2c2320e` | All passed                                                                                               |

To see whether the tests notice a broken feature, I broke it on purpose in a copy. Each time, tests failed:

- points never taken off, or taken off one matchweek late
- a champion named with games left
- ratings not following a club
- new facts or joined ratings shown before the update
- asterisks in every view
- "On pace for" ignoring a deduction
- the keyboard not moving to the club's name
- a bad date, repeated line or wrong amount in the points list

CRITERIA

_The table of criteria is in "Every criterion", above._

FINDINGS, worst first

1. **The speed margin is too small to measure with confidence.**
   - Steps: build and publish the real data, old and new versions in turn.
   - Result: by the design's own method (middle of three), my first three runs were 8.0% longer, which fails. Over 11 runs it was 3.1% longer. Other work was running on the computer. The builder measured 4.8%.
   - Effect: no visitor sees it. On the Pi the update may near or pass 90 seconds.

2. **The plan points to a paper that does not exist.**
   - Steps: open `deployment-plan.md`, under "Before": "Anyone affected has been told, using stakeholder-summary.md". There is no such file in `docs/releases/table-and-ratings/`.
   - Effect: you cannot tick that line, and the project's "done" rules ask for a plain summary for stakeholders. The plan's "In plain English" section covers much of it.

3. **Public statements about named clubs rest on sources nobody has opened.**
   - I checked that the site applies the list exactly. I could not check that the list is true.
   - Effect: a wrong line would publish a wrong accusation or wrong points.

4. **At the newest matchweek, a deduction can show before its date.**
   - Steps: Ligue 1 2026/27. Marseille's point is dated 17 December, but shows at matchweek 14, which ended on 13 December. It will move when matchweek 15 is played.
   - This is what the design asks for. It does not fit a strict reading of criterion 3.

5. **Napoli's footnote says the same thing twice.**
   - Steps: Serie A 2012/13, matchweeks 18 to 20.
   - It reads "(match-fixing case, points deduction overturned on appeal), later given back".
   - Effect: clumsy wording only.

The builder's own list of small faults is in `decisions.md`. Two are worth remembering: an old season can name its champion early in rare cases (items 29 and 30), and an older fault could write the supplier's key to a log in unusual settings (item 28).

NOT CHECKED

- The Pi, the live site, Telegram, the Pi's release script and GitHub's Revert button: none can be reached or tried from here.
- Published final tables and news sources: the web is blocked here.
- A real screen reader, a real phone, Safari and Firefox: only Chromium was available.
- The structure checks for the data models (`make dbt-checks`): they need a blocked address. I did not rerun them.
- The real file store test and the check for known faults in packages: not run.
- The comparison command against the real supplier.
- On `d5526f8`: the page speed budgets and the site-only tests (I ran them on `2c2320e`), and the new wording on screen in a browser. I checked the Nîmes and Napoli words in the page's data.
- Changing league from the drop-down on the real-season copy, which offered only the Premier League. The browser tests cover changing league.
- How much the projected chances moved (the figures in `ratings.md`).

I changed no project files. All my copies and test databases were outside the project.

### Security reviewer

#### Security and misuse review: table and ratings

Version reviewed: `2c2320e` on `claude/kind-bohr-iinfi2`, compared with `origin/main` (`01c375a`). Everything ran on local copies with made-up keys. The live site was not touched.

**In short:** I found no way for a visitor to use this release to see private data, change anything, or run their own code. The one condition is about what the site says in public about named clubs. The other three findings are small.

"Tried" means I ran it. "Read" means I followed it in the code only.

#### VERDICT: PASS WITH CONDITIONS

**Condition, before the merge:** the owner settles finding 1.

#### FINDINGS, worst first

#### 1. The site will make serious statements about named clubs, from sources nobody has opened (medium)

- **Where:** `data_modelling/seeds/points_deductions.csv`. The text goes unchanged through `fct_points_deductions` and `serving_payload.py` to the footnotes under the league table.
- **What I saw (tried):** in Serie A 2012/13, with the slider at matchweeks 18 and 20, the page says "Napoli: 2 points taken off (match-fixing case), later given back." At matchweek 21 the line is gone. It never says that Napoli won their appeal. "Given back" could be read as a reduced penalty.
- **Other lines of this kind:** "match-fixing case" for Atalanta, Siena, Sampdoria and Torino, "false accounting" for Chievo, "inflated transfer values" for Juventus, and "spied on opponents' training" for Southampton.
- **What could happen:** a club or a reader could complain that a statement is wrong or unfair. The project's own record says that nobody could open the articles, and that each line rests on what web searches said about them.
- **How sure:** sure about what the page shows. I can't judge whether it is a legal risk.
- **Fix:** the owner opens the sources for the nine lines in `docs/releases/table-and-ratings/deductions.md`. For Napoli in 2012/13, either say plainly that the penalty was cancelled on appeal, or accept today's wording knowingly. The release guide already asks the owner to read these lines before merging.

#### 2. The nightly download can write the football data key to a log (low, older than this release)

- **Where:** `pull_fixtures` in `football/extract.py`.
- **What happens (tried with a made-up key):** if the key has a stray space or line end, and `LOG_LEVEL=DEBUG` is set, the key appears in the log. At the normal log level it did not. It was still inside the full error details, but the update's own failure handling prints only the short message, which doesn't hold the key (read).
- **What could happen:** somebody who can read the server's logs could use the key and spend the football data allowance.
- **How sure:** sure. Both conditions are unusual. The project recorded this as deferred minor 28, and its description is accurate.
- **Fix:** give `pull_fixtures` the check that the new comparison command has, which refuses such a key before sending it. Do it soon after the release. Until then, don't turn on `DEBUG` on the server.

#### 3. The new comparison command can block the nightly update (low)

- **Where:** `compare_points.py` holds the pipeline lock (only one football job at a time) for its whole run, about 110 requests.
- **What could happen:** if it is started late in the evening, the nightly update is refused and visitors see day-old results. Only somebody signed in to the server can start it. No web address reaches it.
- **How sure:** sure that the lock is held and that an update is refused meanwhile (read). The guide says never to run it between 23:30 and 05:00, but nothing in the command enforces that.
- **Fix:** have the command refuse to start in those hours. It can wait.
- **Already in place:** it makes one try for each season, stops after three failures in a row, and keeps 50 requests spare.

#### 4. The new public address has no limit on repeated requests (low)

- **Where:** `/data/api/elo/club`. The documented web server settings limit only the login pages and the club badges, so the other football addresses are the same.
- **What could happen:** somebody could keep a small home server busy with many requests.
- **How sure:** the missing limit is read from the documented settings. I didn't load-test it. Single requests took 10 to 31 milliseconds here. An unknown club gets a short "not found", which is never saved, so made-up numbers can't fill the store of saved answers through this address.
- **Fix:** a general limit for `/data/api/` in the web server, as separate work. It isn't a reason to hold this release.

#### What I checked and found sound

- **Permissions:** the release adds one web address. It is read-only and returns only football facts that are already public. A request to change something (POST) was refused (tried). It adds no page or address for members or the admin.
- **Input:** letters, database commands, empty characters, negative numbers and enormous numbers all gave a clean 400 or 404, never a server error (tried). The one changed database query passes its value separately from the command.
- **Harmful text:** I put script code into the reasons, notes, coloured-place labels and club rating text, and switched off the browser's second line of defence, the content security policy. It showed as plain text and nothing ran (tried in Chromium).
- **The key in the new command:** I tried 11 cases, including a supplier that repeats the key back, a redirect, a refused connection and badly typed keys, with full logging on. The key never appeared in an error or a log.
- **Secrets:** a pattern search of every line added in the branch's 46 commits found only setting names and test code that uses made-up keys.
- **Personal data:** the release collects none. The lists name clubs, not people.
- **Logins:** sign-in, sessions, password resets and lockout are unchanged.
- **Packages:** none added or changed. The check of JavaScript packages found no known faults.
- **Tests:** the 95 tests for the comparison command, the supplier's tables and the shared ratings passed on a database of my own.

#### NEEDS A HUMAN

- **The owner:** the wording and sources in finding 1. If in doubt about naming a club beside "match-fixing" or "false accounting", ask somebody qualified in media law. I can't give a legal view.
- **The owner:** the first real run of the comparison command, for one season as the guide says. It has never read a real answer from the supplier.

#### NOT CHECKED

- **Known faults in the Python packages:** the service that lists them is blocked here. The release changes no package, but look at the "Dependency audit" result on GitHub.
- **The live server:** its real web server settings, file permissions, logs and key. I read only the documented settings.
- **The news sources:** I didn't open any of them, so I can't confirm any deduction.
- **Behaviour under heavy traffic:** the local sites are shared and run in debug mode.
- **The supplier's real answers:** I used stand-ins only.
- **The vault and the admin area:** this release doesn't change them, so I didn't review them again.
- **Going back from this release:** I didn't rehearse it.

#### Second look, after the owner's change

**Second look at finding 1, on commit `83d60a0` (28 December 2026)**

- **The Napoli gap I raised is closed.** I ran the page's own wording code on the new list. At matchweeks 18 and 20 it gives "2 points taken off (match-fixing case, cleared on appeal), later given back", and from matchweek 21 nothing. I didn't reload the page in a browser.
- **One choice is left on that line, and it doesn't block the release.** Some reports say that the club still paid a fine. If so, "cleared" says too much, and "penalty overturned on appeal" is safer. I recommend that wording.
- **The Nîmes sentence raises no security concern.** I didn't check it against a source.
- **Nothing else changed that affects my review.** The commit touches two lists, two documents and one test file. The 108 tests of the lists pass.
- **What is left of the condition:** before the merge, the owner says that they have read the nine lines in `deductions.md`, opened their sources, and accept the words. Asking for the Napoli change doesn't show that the other eight were read. No source has been opened in full yet.

**VERDICT: still PASS WITH CONDITIONS,** with that one condition. Once the owner confirms it, my verdict is PASS. Findings 2 to 4 are small and can wait until after the release.

**Not checked:** the news sources themselves, and whether any of the wording is a legal risk.

### Platform engineer

#### Release check: the correct table and shared ratings

**Outcome: this can go live once three conditions are met.** It can be undone without losing anything that members saved. I rehearsed the release, the way back and a second release with 109 real seasons on a private copy, and they worked. Nobody has done any of it on the Pi.

The deployment plan is written: `/home/user/beara_bones/docs/releases/table-and-ratings/deployment-plan.md`. It passes prettier and the other file checks, and is not committed.

#### Where the steps live

**The deployment plan holds the steps, and the deployment guide should point to it.** The last release worked that way. Today the guide has a full copy of its own. The two agree on times, numbers, order and reasons to go back, except for the points in findings 1 to 3. I did not edit the guide.

#### What I tried

I used a private copy with the real seasons, a real database and one project folder updated in place, as on the Pi. At each step I asked for about 340 addresses: the homepage, "How this works", and every season's page and data.

| Step                                      | Result                                                                                        |
| ----------------------------------------- | --------------------------------------------------------------------------------------------- |
| New version, before the football update   | Every page opened. The season data was as before, with empty places for the new facts         |
| Football update                           | 17 tables. All 109 seasons have the new facts                                                 |
| Release taken out, before the next update | Every page opened. On the six pages I viewed in a browser there was no empty box and no error |
| Next football update                      | 15 tables. All 228 data answers were exactly as before the release                            |
| Release merged again                      | It worked. The data was the same as the first time                                            |

- **Undoing it in git:** this gave exactly today's files, with no conflict.
- **The version we would go back to:** its tests still pass today, 1,276 of 1,277, browser tests left out. The one failure came from a password setting in my own test window. That test passed when I ran it again without the setting.

#### The five questions

1. **Can it go live on its own?** Yes. The new version works with the old data, and the old version works with the new data.
2. **Can it be undone?** Yes. It takes about 35 minutes plus the Pi's own time on GitHub, by day, or some minutes on the Pi. What goes is the new features only. The Pi can't go back by itself this time.
3. **Add first, remove later?** Yes for the live database: two entries are added to its list of changes, and no existing table changes. Three hand-kept lists are replaced by new ones, and going back brings the old ones back.
4. **New settings, keys, services or costs?** None. The optional comparison command uses requests from the existing football data allowance.
5. **How will anyone know it is broken?** Telegram reports a failed release, a failed update or a failed page. Nothing reports wrong points, a missing deduction or a fault on a visitor's own screen. The plan's live checks cover what they can of that.

VERDICT: **PASS WITH CONDITIONS**

1. The deployment guide's section for this release becomes a short pointer to the plan. If it stays as a full copy, findings 1 to 3 are corrected in it.
2. The owner has read the nine lines about named clubs in `deductions.md` and is happy for the site to say them in public.
3. All of GitHub's checks are green on the pull request. Its text holds the plan's steps and a lasting link to the plan, because going back removes the plan from the project.

FINDINGS

1. **Medium: step 6 of the deployment guide could make the owner undo a good release.** It says to move the slider and look for Derby's points below zero "for a part of the season", and to go back if they aren't there. In the real data Derby are below zero at one matchweek of 46, the ninth, so it is easy to miss. _Fix:_ the plan uses Sheffield Wednesday in 2025/26 for this check. They are below zero at every matchweek from 12 to 45. For Derby it names matchweek 9 on the chart.

2. **Medium: the way back on GitHub can get stuck, and the guide doesn't say so.** This branch repairs an older test that can sometimes wait for ever. Undoing the release brings the old test back, and the check could then sit for up to 30 minutes before GitHub stops it. I read this in the branch's own note. It didn't happen in my one run of the old tests. _Effect:_ a slower way back while users see the fault. _Fix:_ the plan says what to do after 20 minutes. _Better, and optional:_ release that one-file test repair by itself first. If you do, the code to go back to is no longer `01c375a`, and the plan must be changed.

3. **Low: smaller gaps in the guide's copy of the steps.**
   - It doesn't check whether releases are paused on the Pi. If they are, nothing goes live and the owner waits an hour.
   - It says to expect a total "near 82 seconds". About 86 is expected, by the project's own estimate.
   - It says the trial used made-up seasons only. That is now out of date.
   - _Fix:_ all three are right in the plan.

4. **Low: the update's time is close to its limit.** It took about 82 seconds on the Pi on 27 December, and the limit is 90. The builder measured 4.8% more on another computer. Users would notice nothing. The plan has the owner read the real number, and going over 90 is no reason to go back.

5. **Low: one speed limit was raised.** The football page's scripts may now be 99 KB, up from 95. The reason is written down in ADR-0022, and the build record says the owner allowed up to 100. I looked through the removed test lines and found no other check made weaker.

6. **Low: item 8 of `decisions.md` is out of date.** It says that the pull request takes its steps from the deployment guide. It should now name the plan.

**For the owner to decide, not a condition:** in France's 2019/20 season, 18th place is marked "Relegation play-off", though that play-off was called off. One more sentence in that season's note would explain it. It can be added at any time.

THE WAY BACK

If the football page opens, press **Revert** on the pull request, merge the new one when its checks are green, and then press **Refresh pipeline** on the site. If the page doesn't open, or Telegram says "It needs you", sign in to the Pi and follow part 4 of "When the site is down", then press **Refresh pipeline**.

NOT CHECKED

- **Anything on the real Pi:** the release, going back, how long they take, free disk space and memory.
- **GitHub:** its checks on this branch, its Revert button and its rules for merging. I made the undo with git on this computer.
- **A release that can't start, and the Pi's release script.** The script hasn't changed since the last release. That release's plan says both were tried on a private copy.
- **An update that fails halfway.** I read in the code that the old data stays, but didn't try it this time.
- **Telegram messages, and the "Refresh pipeline" button.** I ran the publishing step by hand, without downloading games from the supplier.
- **The comparison with the supplier's tables.** It has never read a real answer from the supplier.
- **The sources of the points deductions.** I didn't open the articles.
- **The test against a real file store, and the check for known faults in packages.** I found no result for either. No package changes in this release.
- **Dagster's page and its warnings.** I only read the code and the guide.
- **Whether a restored backup works on the Pi.** No step in the plan needs one.
- **A real phone.** I used a browser window of phone size.
- **Each small wording change in the guide's list "New at once".** I saw four of them: the minus signs, the link to the play-offs, the three results under Form and the scroll hint.

#### After its own conditions were acted on

**Done and pushed: `dd73da2`, "Give the release one set of steps".** My condition 1 and finding 6 are met.

- **Guide:** the section is now a short pointer, like the last release's. Its heading stays, so links to it still work. No link in the docs or README pointed to its sub-heading.
- **Moved into the plan, so nothing is lost:** the lists of what is new at once and what comes only after the update, why going back by hand is safe, the `/healthz` name, the code to expect after going back, the renamed lists, and what to do if the comparison stops. I left out the Derby check on purpose, because it could have undone a good release.
- **`decisions.md` point 8 and the build plan's pointer** now name the deployment plan.
- **`83d60a0`:** I ran the release and the update again on it with the real seasons: 17 tables, every address opened, and both new wordings are in the page's data. The plan has a new live check for the Nîmes sentence.
- **Checks:** pre-commit passes, `tests/test_self_deploy.py` (it reads the guide) passes with 126 tests, and there are no broken links between our own files in the four files.

**For you to fill in:** "The last version of it that was checked" at the top of the plan, and "Your link to this page". The plan says the full checks passed on `2c2320e`; update that line if you run them on the final version.
**Out of date, not changed:** `decisions.md` points 1 and 2 still describe Napoli and Nîmes as they were before `83d60a0`.
**Needs a look before the merge:** on my push, GitHub reported 5 known package faults on `main` (1 critical, 2 high, 2 moderate). This release changes no packages, so it didn't cause them. I couldn't see which they are.

**Releasing the test repair first: I don't recommend it.** It would cost the owner an extra merge and release, and a new code to go back to, to avoid a stall that is only possible and that my one full run of the old tests didn't hit. The plan says what to do if it happens, and going back on the Pi brings the site back without waiting for GitHub's checks.

### UX expert

**VERDICT: PASS WITH CONDITIONS**

One condition before release: change the "Go up" heading in the Championship's Projected finish (finding 1). Everything else can follow later. I found nothing that stops people finishing a task or loses their work.

I used the finished pages in a real browser (Chromium only) on the real seasons, beside the version that is live now. "Live" below means the local copy of that version.

#### FINDINGS, worst first

**1. "Go up" shows a smaller chance than a club really has.** (Projected finish, Championship 2026/27)

- **What a user would experience:** Birmingham's row says "Go up 17%, Play-offs 63%". Most people will read that as a 17% chance of promotion. It is really the chance of finishing in the top two. One play-off club also goes up, so the true chance is higher. The fixtures card on the same page uses "Went up" for all three clubs, play-off winner included. Nothing explains the heading, not even when you point at it.
- **How many:** everyone who reads the chances for this season's Championship. It matters most for clubs in 3rd to 8th.
- **Smallest fix:** change the heading to "Top two". One word changes, and it is no wider.
- **Note:** the approved design has "Go up", and the design-stage review's list of fixes suggested it. Seeing it with real numbers changed my mind. The wording is the owner's decision.

**2. With much larger text, the new marks cover the goal difference.** (League table)

- **What a user would experience:** with text at 150% on a 390-pixel phone, or 200% on a 1280-pixel computer, the asterisk and the letters print over the goal difference. This hit 7 rows in the Championship 2025/26. The live version already loses the club names at these sizes, but its goal difference can still be read. At 115% on a phone, the new version is better: 19 of 24 codes fit, against 6.
- **How many:** few people, but they are the ones who need large text. I enlarged the text with a style rule, so real phones may behave a little differently.
- **Smallest fix:** give the Team column a minimum width that grows with the text, so the table scrolls sideways instead of overlapping. The design left larger text on phones for later. I would do this soon after release.

**3. On a phone, the rating chart can't tell you when a club was strongest.** (Team tab)

- **What a user would experience:** the season labels are about 5 pixels high at 390 pixels wide. "Peak 1578" is marked, but not when it happened. One tap on the chart showed nothing, while a mouse on a computer does show the date. The small labels are in the live version too. But "When were Leeds at their strongest?" is one of the three questions the owner will use to judge this work.
- **How many:** most phone visitors who open a club's rating.
- **Smallest fix:** a line of words under the chart with the peak and its month. It would also help screen reader users, who hear only "Leeds Elo rating by date".

**4. A season waiting for its letters doesn't say what they mean.** (Line under the table, next summer)

- **What a user would experience:** "C champion · P and R will show once next season's fixtures are in". P and R aren't explained. The wording is also the same for every league, and P is only used where clubs go up from the league. I saw this by changing the page's data in my browser, because no real season is waiting now.
- **How many:** every visitor between a season's end and the next fixtures.
- **Smallest fix:** "Promoted (P) and relegated (R) clubs will show once next season's fixtures are in", without the P part where nobody goes up. This has until next summer.

**5. Ligue 1 2019/20 marks a play-off that never happened.**

- **What a user would experience:** Nîmes, 18th, carry the "Relegation play-off" colour and no R. The note says that the season was stopped, but not that the play-off was called off. The decisions file already raises this with the owner.
- **How many:** readers of one old season.
- **Smallest fix:** add "The relegation play-off was called off, so Nîmes stayed up" to that note.

**6. "Sources" opens a technical list.**

- **What a user would experience:** the link goes to a data file on GitHub covering every league, with league numbers instead of names. Someone asking about one club must search it. It opens a new tab without saying so. I read the file but couldn't open the GitHub page.
- **How many:** the few who check, though openness is part of what this site is for.
- **Smallest fix:** link each footnote to its own source. The list already holds the addresses.

**Already in the live version, not caused by this work:**

- At 320 pixels wide, the "Half time" button runs off the screen.
- The last two season labels under the rating chart touch.

#### WORKS WELL

- **The table explains itself.** Letters, asterisks, numbered places and plain footnotes sit together, and "Final table" replaces "As it stands". In the Championship 2025/26 the red places are now the three clubs that went down. The live version shows Blackburn there instead of Leicester.
- **Moving back through a season is honest.** Everton's note goes from 10 points off, to 6, to 8, at the right matchweeks. Derby and Sheffield Wednesday show correctly below zero.
- **Narrow phones are better.** At 320 pixels the live table shows no club codes. The new one shows every code with its marks. Nothing overlapped at 360 or 320 pixels in the five seasons I measured.
- **The keyboard keeps its place.** Opening Leicester moved to the club's name, and Back returned to Leicester's row. The Team drop-down kept the keyboard, and "See the play-offs" worked.
- **Leeds have one unbroken line,** with the Championship seasons marked and named in words. When I blocked that request, the page said "Championship seasons couldn't be loaded just now".
- **Accessibility:** automatic checks (WCAG A and AA) found no faults on the Overview and Team tabs, in four seasons, light and dark, phone and computer widths. The new text I measured has enough contrast: 5.5 to 1 or better, where 4.5 is needed.
- **Irish clubs no longer get a wrong pace.** The live version says that Shamrock Rovers are "On pace for 33 pts" after finishing on 66.
- **It fits what the site promises:** plain English, open sources, and clear about where a table may differ from the official one.

#### TEST WITH REAL PEOPLE

I can predict problems, but I haven't watched anyone use this. In order of importance:

1. Show the Championship's Projected finish and ask, "What is Birmingham's chance of promotion?" This tests finding 1.
2. On a phone, ask, "When were Leeds at their strongest?" I expect people to struggle.
3. Ask, "Why did Wigan go down in 2020?" Do people connect the asterisk to a note 24 rows below it on a phone?
4. Ask, "Which clubs went up from the Championship in 2025?" Do people understand P without help, although the P column heading on a computer means "played"?
5. Do people understand "1500: where Premier League clubs started in 2010/11"?
6. Ask a screen reader user to listen to a row such as "Leicester, points taken off, see the note under the table, relegated". Is it clear, or too long?

#### NOT CHECKED

- **The live website and the Pi.** I used local copies in debug mode, so I can't judge real speed.
- **Real phones, Safari, Firefox and real screen readers.** Phone sizes were imitated in Chromium. I read what a screen reader would be given but didn't hear it.
- **Real club crests.** The copies show coloured circles with codes.
- **The hours between the release and the first nightly update.** I only removed the new table facts from one page. It showed no letters or footnotes and still worked. I didn't try last night's real tables, or an undo.
- **Games in play.** I read the "Scores aren't live" wording in the code but didn't see it on screen.
- **Whether the deductions, reasons and sources are true.** I checked how they are shown, not the facts. The owner still has the lines about named clubs to read.
- **All 109 seasons.** I opened the seven suggested and eight others.
- **Dragging a finger along the rating chart,** a slow connection, and the owner's admin and comparison tools.

#### Second look, after the owner's changes

**VERDICT NOW: PASS.** I looked at the three changes in the final version on the real seasons, at 1280, 390 and 320 pixels wide (Chromium only).

- **My condition is met.** The Championship 2026/27 heading now says "Top two", and "Go up" is gone from the Overview. Birmingham's row reads "Top two 17%, Play-offs 63%", which is true. The heading fits at 1280 and 390 pixels.
- **Finding 5 is closed.** The note for Ligue 1 2019/20 now ends: "The relegation play-off was called off, so Nîmes, in 18th, stayed up."
- **Napoli 2012/13 is clear and fair.** At matchweeks 18 and 20 the note reads: "2 points taken off (match-fixing case, points deduction overturned on appeal), later given back." It is gone by matchweek 21. "Later given back" now partly repeats the words before it, but it misleads nobody and needn't change.
- **Still open, for after the release:** findings 2, 3, 4 and 6. "Top two" still needs testing with real people: ask, "What is Birmingham's chance of promotion?"
- **Not checked again:** the rest of the page. My earlier "Not checked" list still applies.

#### Third look, at the fix for wide fonts

**VERDICT NOW: PASS.** I read the change, looked at the before and after pictures, and measured the table in the wide font on made-up data, in Chromium only.

1. **The tight row at 320 pixels is clear enough.** "WOL*CP" is cramped, with under 2 pixels either side of the asterisk, but every character shows and nothing overlaps. "WOL" is far better than "W…", which didn't name the club. Of the rows with marks, only this fullest one gets tighter.
2. **Keyboard focus and touch are no worse.** The club button is as tall as before (about 22 pixels, in rows 44 pixels apart). In the tight row it is 7 pixels wider, because the code is whole. The focus outline still shows all round it, though it touches the asterisk there.
3. **The last tab can wait, but not for long.** In the wide font, "Half time" can be tapped at 390, 381 and 360 pixels, though it is partly cut off at 360. At 320 only 7 of its 60 pixels show and the page doesn't scroll sideways, so in practice touch users can't reach it. A keyboard can, but the tab stays out of sight. This change didn't cause it, and the live version has a milder form in ordinary fonts. Smallest fix, soon after release: let the row of tabs wrap or scroll.
4. **Not checked:** real phones, Safari, Firefox, screen readers, dark mode, larger text with this change, the real seasons, and the full test suite (the one layout test I ran passed). That ordinary fonts look the same rests on the pictures and the engineer's report.
