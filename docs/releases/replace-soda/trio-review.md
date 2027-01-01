# Trio review: replace Soda with dbt

1 January 2027. The product advisor, UX expert and solution architect each reviewed the [design](../../superpowers/specs/2027-01-01-replace-soda-with-dbt-design.md) without seeing each other's reports. The owner then decided the questions below, and the design was updated.

**The result:** all three support moving the rules into dbt, and all three wanted changes first.

## The owner's decisions

The owner replied "yes, update the design with your picks", with their own view on questions 4 and 5. The other reasons are the ones given with each recommendation.

| #   | Question                                                                | Decision                                         | Reason                                                                                                     |
| --- | ----------------------------------------------------------------------- | ------------------------------------------------ | ---------------------------------------------------------------------------------------------------------- |
| 1   | One release or two?                                                     | Two: add the rules beside Soda, then remove Soda | Real data is tried before the old tool goes                                                                |
| 2   | Reword the rules for visitors?                                          | Yes, under the label "Stopped by these checks:"  | Today's names read like findings, and use column names                                                     |
| 3   | Add an automatic check that refuses packages that aren't open source?   | Yes, in the second release                       | The same thing could happen again, with dbt version 2 among others                                         |
| 4   | Look into Netdata's licence separately?                                 | No                                               | The owner: it is an edge case. The site doesn't run on it. It is used to monitor the site and nothing else |
| 5   | Make "refuse a download with far fewer matches" the next piece of work? | Already being built                              | The owner: it is on the `claude/funny-cerf-qu01zc` branch, and they expect to deploy it on 2 January 2027  |

**Overruled:** the product advisor and the UX expert wanted the licence of Netdata's dashboard looked at. The product advisor preferred one release, with the check on real data the same day.

## What happened to each finding

"My call" marks details that weren't in the summary the owner answered, so they need the owner's eye.

| Finding                                                                  | Result                                                                                     |
| ------------------------------------------------------------------------ | ------------------------------------------------------------------------------------------ |
| Product 1, Architect 1: real data can't be checked before a release      | Decided by the owner: two releases. At least three nightly updates between them is my call |
| Product 2, UX 9: Netdata                                                 | Overruled by the owner                                                                     |
| Product 3, Architect 2: dbt version 2 has a proprietary package          | Added, with the automatic check                                                            |
| Product 4, Architect 3: one rule can't fail on a real download           | Said plainly, and tested straight on the table                                             |
| Product 5: the checks stay level, not stronger                           | Said plainly                                                                               |
| Product 6, Architect 6: the alert changes, and says less                 | Added to what changes and what we give up                                                  |
| Product 7, UX 3, Architect 7: leftover words and a gap on the About page | Added. The UX expert's words                                                               |
| Product 8, UX 5 (optional): link to the rules                            | Not taken up, to keep this small. My call                                                  |
| Product 9: measure the nightly time                                      | Not added as a step. Each run's times already show on "How this works". My call            |
| UX 1, Architect 4 and 5: rules that weren't checked look broken          | Added: "not checked", and only when nothing else explains the block                        |
| UX 2: reasons read as the opposite                                       | Decided by the owner. The exact new words are my call                                      |
| UX 4: the refresh page, Dagster and the commands' help                   | Added                                                                                      |
| UX 5: the words of the Test step                                         | Added. The UX expert's words                                                               |
| UX 6: notes on older decision records                                    | Added                                                                                      |
| UX 7: old runs name a tool that the page no longer explains              | Added                                                                                      |
| UX 8: the command should say when it passed                              | Added                                                                                      |

## Found after the reviews

The no-lost-data branch changes the same pipeline step, tests and guides. So this work starts once that is on main.

The three reports follow, word for word.

---

# Report: product advisor

**POSITION: SUPPORT WITH CHANGES**

The choice is sound. It fits the project's stated values, adds no package, keeps every rule and can be undone with a revert. Three things need changing before approval: the real-data check (finding 1), the claims about being open source (findings 2 and 3), and what is said about rule strength (findings 4 and 5).

I read the code and documents but ran nothing. Web facts are linked. I couldn't open Soda's or dbt's own sites from here, so those facts come from search summaries.

**STRONGEST ARGUMENT AGAINST:** No visitor is harmed by Soda today, and nothing shows that its licence limits what this project does. The work swaps one working set of checks for an identical one, while a known hole stays open: a cut-short answer of 12 matches once replaced a season of 380 (project map, risk 5). It also removes the independent second checker and the most visible "data contract" from a site meant to show data skills.

I still support it. "We run on open-source software" is a public promise and a core value, so keeping it is a fair reason to act.

## Findings, most important first

**1. The real-data check can't be done as described.**

- The design says that the owner can run the check-only rebuild on the Pi "before the release". It also says there is "nothing to do by hand".
- The Pi gets new code only after a merge. Checking first would mean putting an unmerged version on the live Pi, and the design gives no steps for that.
- A simpler order:
  1. Merge in the morning.
  2. Wait for the release to finish.
  3. Run the check-only rebuild the same day.
  4. Compare the result with a run made just before the merge. If a season that passed before is now blocked, revert well before the 22:45 cut-off.
- The new checks first matter at the 23:45 update. If they wrongly block a pull, visitors keep the last good data.
- This run only re-checks pulls that already passed. It can show that good data still passes, not that bad data is stopped. The made-up bad cases must prove that.
- **Change:** make this a named release step, with the exact command and what a good result looks like.

**2. Removing Soda doesn't make "Everything here runs on FOSS" true.**

- The About page also lists Netdata. [Netdata's README](https://github.com/netdata/netdata) says its agent is open source, but its dashboard is "Closed-source but free to use".
- The site reads figures from Netdata. I don't know whether the closed dashboard is installed or used on the Pi.
- The design limits its claim to "the data checks", which is fair. The release summary must do the same.
- **Owner's decision:** check the other tools later, or soften the sentence now. I recommend a small separate check of every named tool. Don't add it to this work.

**3. dbt needs a licence guard too.**

- The version in use, dbt Core 1.12.8, is reported as Apache 2.0, a true open-source licence.
- For version 2, [dbt's licensing FAQ](https://www.getdbt.com/licenses-faq) is reported to describe two products: an open-source one, and a fuller one called simply "dbt" under the company's own licence. Choosing the wrong one later would repeat the Soda problem.
- dbt already brings in a version 2 component, `dbt-core-experimental-parser`. [Its page](https://pypi.org/project/dbt-core-experimental-parser/) lists Apache 2.0, so it isn't a blocker. The page doesn't say whether installing it downloads anything else.
- **Change:** have the decision record name the exact open-source packages allowed, and say that a move to version 2 needs a licence check first. An automatic licence check is a good later idea.

**4. One of the 17 rules can't fail on a real pull.**

- "No missing fixture_id" can't be broken, because the cleaning step (`stg_fixtures.sql`) drops rows without an id before any check sees them. This is already true with Soda.
- So success test 1, "each of the 17 rules blocks a pull that breaks it", can't be met through the full chain.
- **Change:** say so plainly. Test that rule directly on the table, and record that such rows are dropped silently. Whether to count or block them is a separate decision.

**5. This keeps quality controls level. It doesn't strengthen them.**

- The owner wants "strong, ideally cutting-edge" tooling. dbt tests are solid and widely used, but not cutting edge. The owner chose this with other options in view, so that is a fair trade if it is said openly.
- Keeping new rules out is right, because "same rules, new tool" is easy to prove.
- **Suggestion:** name the next piece of work now: a rule that stops a pull with far fewer matches than the last good one. It would do more for data quality than any change of tool.

**6. The owner's Telegram alert is missing from "What changes for people".**

- A blocked run sends the rule's name plus a detail, and that detail will now be dbt's wording instead of Soda's.
- **Change:** show a before and after example, and check that it reads clearly on a phone.

**7. Some public words are missed.**

- The sentence under the About page's data flow says that the pull is checked "against data contracts". The design changes the step above it, but not this sentence.
- Suggested words: "checks them against a written list of rules".
- The admin page, the README and the 30-day "blocked by" count also name Soda. For about a month that count can show both tools, which is correct.

**8. Turn the loss into something to show.**

- Without Soda's rules file, a visitor has no single place to see the rules.
- The 17 plain-English descriptions could appear in the public dbt guide. Confirm that they do, and link to them from "How this works" if it is cheap.

**9. Measure the nightly time.**

- The last recorded update took 89.6 seconds, and the guide calls under 90 good. Removing Soda may save time and 15 more dbt tests may add some. Nobody has measured it.
- Record one before and after figure. It shouldn't block the release.

## ASSUMPTIONS

The first three are the riskiest.

| Assumption                         | Evidence                                                                                            | Risk if wrong                                                      | Cheapest test                                                                 |
| ---------------------------------- | --------------------------------------------------------------------------------------------------- | ------------------------------------------------------------------ | ----------------------------------------------------------------------------- |
| The dbt rules match Soda's exactly | Four of 17 tried, on made-up data                                                                   | Bad data gets through, or good data is blocked                     | The planned side-by-side run of all 17, with empty values and awarded results |
| Real stored seasons still pass     | None yet; the design admits it                                                                      | The nightly update stops for some leagues and tables go stale      | Check-only run before and after the merge (finding 1)                         |
| dbt stays open source              | Version 1 and the open version 2 are reported as Apache 2.0; a company-licensed version also exists | The same problem returns, in a tool that is much harder to replace | Read the licence of the exact packages, and record the rule                   |
| One tool is enough                 | dlt checks the data's shape first; crashes block the pull                                           | A dbt fault hides a bad pull                                       | Keep the "skipped or missing rule blocks" safeguard, and test it              |
| Visitors care about the licence    | None; no visitor has been asked                                                                     | Little harm: the owner's values justify it                         | Not worth testing                                                             |

## ALTERNATIVES

- **Keep Soda and be honest about it.** Change the About sentence to name the exception. Gains: almost no work or risk, and two tools remain. Gives up: the open-source promise. This is the "don't build it" option, and it clashes with what the owner cares about most.
- **Smallest trial: run both for a week.** Add the dbt rules, keep Soda, and remove it in a second release. Gains: proof on real nightly pulls. Gives up: speed, and a little tidiness. Worth choosing if the before and after check can't be done on the Pi.
- **Data Contract CLI.** Gains: a visible contract in an open standard, and a second tool. Gives up: simplicity. The design says that it is young and would hold DuckDB back; I didn't check that.
- **dbt only, as designed.** Gains: one tool fewer, and rules beside the data. Gives up: independence, and some novelty. **My recommendation.**

## STAKEHOLDERS

These are likely reactions. Only the owner's stated aims are known.

- **The owner:** likely to welcome a kept promise and less upkeep. Likely to ask first, "Is everything open source now?" The honest answer is "the data checks are; Netdata needs a look". May be disappointed if this is described as stronger checking.
- **Someone looking at the owner's work:** likely to value the reasoning more than the tool. A clear decision record shows product judgement. They may ask why the second check went.
- **Someone learning from it or reusing it:** likely to like having fewer tools and a plainly open licence. They will want to find the rules easily.
- **A football follower:** should notice nothing. They would object only if tables went stale.

## SCOPE

- **Could go:** nothing large. The work is already tight.
- **Must stay:** the side-by-side comparison, the list that stops a rule from vanishing, and the "skipped rule blocks" safeguard.
- **Must be added:** a workable real-data step, the dbt licence guard, the note on the rule that can't fail, and the missed wording.

## WHAT WOULD CHANGE MY MIND

- **To RETHINK:** a rule that dbt can't match exactly, or an installed dbt package that proves not to be open source.
- **To "run both for a week":** the check-only run can't be done on the Pi the same day, or it blocks a stored season that passes today.
- **To full SUPPORT:** findings 1, 3, 4, 6 and 7 are written into the design, and the release summary claims only that the data checks are open source.

Main files checked:

- `/home/user/beara_bones/docs/superpowers/specs/2027-01-01-replace-soda-with-dbt-design.md`
- `/home/user/beara_bones/football/gates.py`
- `/home/user/beara_bones/football/stages.py`
- `/home/user/beara_bones/football/soda/contracts/fixtures.yaml`
- `/home/user/beara_bones/data_modelling/models/staging/stg_fixtures.sql`
- `/home/user/beara_bones/beara_bones/home/templates/home/about.html`
- `/home/user/beara_bones/beara_bones/data/how_it_works.py`

`docs/ROADMAP.md` doesn't exist. `docs/STAKEHOLDERS.md` is good enough for this review, though most of what it says about visitors is marked as a guess.

---

# Report: UX expert

VERDICT: PASS WITH CONDITIONS

The approach is good for users: one tool fewer to explain, and the last good data stays up as today. Findings 1 to 4 need settling in the design before approval. All are small.

**How I checked.** I ran today's site in a private copy with made-up runs and looked at "How this works" (1200 and 375 pixels wide), About and the staff refresh page. I previewed the "after" state by feeding the page the rows the design describes and by removing the Soda box in the browser. The new code doesn't exist yet, so I haven't seen it. No repository file was changed.

## FINDINGS

**1. A broken table could be shown as 15 or more broken rules ("How this works", a blocked run).**

- **Cause:** The design says a skipped rule now blocks the pull, and that a broken table leaves its rules skipped. It doesn't say what the page shows then. I ran today's dbt check on a warehouse with no data: one real error, nine items skipped. Today only the real error is listed.
- **What people would see:** If each skipped rule is listed as a failure, the page shows `dbt: stg_fixtures`, then "goals_home is not negative", "No missing date" and so on. A visitor would think the data broke every rule, when none was checked. The owner's Telegram alert shows only three lines per league and season, so two could be false leads.
- **Who:** Everybody who sees such a run. It should be rare, but it is when the page matters most.
- **Smallest fix:** Add to the design: "If a table or dbt itself fails, show only that. If a rule was skipped and nothing else failed, block the pull and say 'not checked: [rule]'." Test both. Today's Soda code already hides unchecked rules when there is an error.

**2. The reason for a block reads as the opposite of what happened ("How this works", a blocked run).**

- **What people see:** Under "Blocked", the page says "goals_home is not negative" or "No missing date". These are the rules, but they read like findings: the goals are fine, no date is missing. The problem exists today, and the design keeps it ("worded as today").
- **Why now:** Goal 3 promises "why in plain English". `goals_home`, `league_id` and `status_short` are column names, not plain English. All the descriptions are being written anyway, so this is the cheapest time to fix them.
- **Who:** Most visitors who don't read code, whenever a run is blocked.
- **Smallest fix:** Put a short label above the list, such as "Stopped by these checks:". It also works for old runs and crashes.
- **Better:** Also reword the rules, for example "Home goals can't be negative", "Every fixture has a date", "Every fixture belongs to the league being loaded". Keep a list matching old wording to new, so the "no rule dropped" check still works. If the owner prefers today's wording, goal 3 should say "the same wording as today".

**3. The About page change is incomplete.**

- **The caption:** The text under the diagram says the run "checks them against data contracts and models them with dbt". The design's table doesn't mention it. "Data contract" was the Soda file, so the claim would be out of date. Suggested: "Each run pulls fixtures from API-Football, stores the raw responses, then cleans, checks and models them with dbt before loading the results into Postgres for the football page."
- **The layout:** On wide screens the diagram is fixed at six columns (`about.css`, line 697). With five boxes, my preview left an empty gap on the right. Change it to five.
- **The box:** "checks, models and marts" uses "marts", which a stranger won't know. Suggested: "cleans, checks and models".
- **Who:** Everybody who reads that section. None of it stops them.

**4. The staff refresh page is missing from the design.**

- **What people would see:** It names Soda twice: "dbt and Soda checks" and "check the latest passed raw pull with dbt and Soda, and load it only if both pass". Left alone, it describes a tool that has gone.
- **Who:** The owner, each time they use that page.
- **Smallest fix:** Add a row to "What changes for people". Suggested: "warehouse → dbt checks →" and "check the latest passed raw pull with dbt, and load it only if every check passes."
- **Also:** Dagster's page (the nightly-run tool) labels the pulls "soda" and describes "every dbt and Soda check". The command help names Soda too. The design should list these, and say that the staff activity panel keeps "soda" in its step order for old runs.

**5. The new "Test" step has no agreed wording, and could lose its most important sentence.**

- **What people would lose:** Today the Check step says "One failure in either gate and the pull stops here". That is the clearest statement of the project's quality controls, and it goes when the step goes. The owner wants those controls to be noticed.
- **Smallest fix:** Put the exact text in the design. Suggested: "The pull is cleaned into a fixtures table, then checked against 17 rules: no missing teams, no negative scores, the right league and season. If one fails, the pull stops here." A test should keep the number true.
- **Optional:** Link "17 rules" to the rules file on GitHub.

**6. "Why" would lead to a decision record that still names Soda.**

- **What people would see:** The Test step links to ADR-0004, titled "dlt, dbt and Soda are blocking gates that fail closed". The design has that record point to the new one, but not where.
- **Who:** People who want to learn from or reuse the work.
- **Smallest fix:** Put the note at the very top: "Soda was removed in January 2027, see ADR-00NN. The rest still stands." ADR-0016's example also uses "soda:", so add a short note there.

**7. Old runs will mention a step and a tool that the page no longer explains.**

- **What people would see:** I agree with not rewriting history. But an old run will say "check 2.2s" when no step is called Check, and "1 blocked by soda" with nothing to say what that is. The 30-day count clears itself. An old season's last run may stay much longer.
- **Smallest fix:** Show that timing as "check (Soda) 2.2s". While any old run is showing, add one line: "Soda is a checking tool this site used until January 2027."

**8. The new command should say when it has passed.**

- **What people would see:** The dbt half of today's `make soda-check` prints only failures. If `make check-pull` is built from it, a good pull prints nothing, and the owner can't tell "passed" from "did nothing".
- **Smallest fix:** Print "Passed: all 17 rules" or the list of failures. `make check-pull` is a clearer name than the old one.

**9. Removing Soda may not make "Everything here runs on FOSS" fully true.**

- **What I found:** The design carefully claims this only for the data checks, which is right. But the About page also names Netdata. Several sources say its agent is open source while its dashboard is under a separate licence that isn't. I didn't check which version is on the Pi, or whether its dashboard is used.
- **Smallest fix:** Not part of this work. Don't say in the release summary that the whole promise is now met. Note Netdata as a separate question for the owner.

## WORKS WELL

Keep the honest history, the single entry for a repeated fixture, all broken rules reported at once, private error details, and the plain statement of what is given up. The staff buttons and the public page's structure don't change, so nobody has to relearn anything.

## Against docs/STAKEHOLDERS.md

It supports the free and open-source promise, and the last good data still shows. "Plain English that a stranger can follow" is only met once finding 2 is dealt with.

## TEST WITH REAL PEOPLE

1. Show a non-engineer a blocked run and ask: "What went wrong?" This is the most important one. Finding 2 is my prediction, not something I have watched happen.
2. After reading the steps, can someone say what happens to bad data?
3. Does someone judging the owner's work see one tool with 17 rules as strong quality control?

## NOT CHECKED

- The new screens, tests and command: they aren't built.
- The live site, the Pi and a real Telegram message.
- The staff activity panel and Dagster's page on screen: I read their code only.
- A screen reader, keyboard use and measured contrast. Nothing proposed changes these. On a phone the reasons for a block already run off the right edge until you scroll sideways. That isn't caused by this design, but longer wording would make it slightly worse.
- Whether the 17 rules are equally strict in dbt: that is for the solution-architect.

**Sources for finding 9:** [Is it really FOSS: Netdata](https://isitreallyfoss.com/projects/netdata), [ScanCode licence database: NCUL1](https://scancode-licensedb.aboutcode.org/netdata-ncul1.html), [Wikipedia: Netdata](https://en.wikipedia.org/wiki/Netdata). I read search summaries of these, not the full pages.

---

# Report: solution architect

VERDICT: PASS WITH CONDITIONS

The approach is sound, cheap and fits the project. I built all 17 rules as dbt tests in a throwaway copy, using dbt's own tests plus two small ones, as the design says. I ran 33 made-up cases through both Soda and dbt. Both tools named exactly the same failed rules every time.

Settle findings 1 to 3 before approval. The rest are small wording or build notes.

## FINDINGS

**1. The real-data check can't be done as written.**

- **Where:** "Risks", second point.
- **What is wrong:** The design says the owner can run the rebuild command in check-only mode on the Pi before the release. The Pi only holds the released code, and there is no rehearsal copy (PROJECT_MAP, "Staging"). Merging is the release. Run before merging, the command would test the old Soda version. Putting the branch on the Pi makes the self-deploy stop and send a message (deployment.md, "When a deploy fails").
- **What it means for users:** The first real data through the new rules would be the live nightly run. If a rule were wrong, visitors would keep seeing older results.
- **Smallest fix:** Release in two pull requests.
  - The first adds the 15 dbt rules and leaves Soda running. After it is live, the owner runs the check-only rebuild on the Pi, so both tools check every stored season. A few nightly runs follow.
  - The second removes Soda.
  - This reuses the "both tools agree" stage the design already has. The cost is one more release, and for a few days a blocked run lists its reasons twice.
- **If the owner prefers one pull request:** Say plainly that the real-data check happens after release, and have the undo ready.
- **Also correct "changes nothing":** Check-only doesn't change the site or record a result. It does rewrite the working table in the warehouse, may load missing pulls into it, and holds the pipeline's lock, so it must not overlap the nightly run.

**2. dbt has a licence trap of its own, and the design doesn't mention it.**

- **Where:** "Goals" 2 and "Not part of this".
- **What is wrong:** The version in use is fine: dbt-core 1.12.8 is Apache 2.0. Version 2 comes as two packages. On PyPI, `dbt`, the one dbt recommends, is marked proprietary. `dbt-oss` is Apache 2.0. dbt also says the `dbt-core` package name will be retired in the long term.
- **What it means for users:** A later routine upgrade could break the "everything here runs on FOSS" promise again, for the same reason Soda did.
- **Smallest fix:** Put one paragraph in the new decision record: stay on `dbt-core` 1.x for now, and if the project moves to version 2, use only `dbt-oss`. Consider a small automated check that fails if a proprietary package enters the lockfile. In the installed pipeline environment, only the two Soda packages declared themselves proprietary.
- **What this commits the project to:** Checks and football logic would both depend on dbt, so leaving dbt later gets harder. That is acceptable, because the football logic already depends on it.

**3. One success measure can't be met as worded.**

- **Where:** "How we know that it works", 1: each of the 17 rules blocks a pull that breaks it.
- **What is wrong:** No pull can break "No missing fixture_id". `stg_fixtures.sql` drops rows without an id before any rule sees them. I loaded a pull with one such row and one good row: both tools passed it, and one row remained. This is how it works today, not a loosening.
- **What it means for users:** Nothing changes, but the release evidence would claim something untrue.
- **Smallest fix:** Say that this rule is a safety net, tested by putting a bad row straight into the checked table. The same method works for comparing the two tools.

**4. "A skipped rule blocks the pull" is already true, and could add noise if built carelessly.**

- **Where:** "How it works", "It still fails closed", and `run_dbt` in `football/gates.py`.
- **What is wrong:** dbt already reports an unsuccessful build when anything is skipped, and `run_dbt` already blocks on that. What is missing is the skipped rule's name. When I broke the table on purpose, all 17 rules were skipped.
- **What it means for users:** If each skipped rule were listed, the public page would name 17 rules as reasons, though none was checked.
- **Smallest fix:** Report skipped rules only when nothing else failed, and word it as "not checked". Call this a clearer message, not a new safeguard.

**5. A rule that crashes would look like a rule that was broken.**

- **Where:** "Names".
- **What is wrong:** Soda reports its own faults as "soda error". With the new naming, a dbt test that fails to run would show "dbt: goals_home is not negative", as if the data were bad.
- **What it means for users:** Visitors would be told something untrue about the data, and the owner would look in the wrong place.
- **Smallest fix:** Use the plain description only when the rule ran and found bad rows. For an error, show something like "could not check: goals_home is not negative".

**6. The owner's private failure message gets less helpful.**

- **Where:** not mentioned in the design.
- **What is wrong:** Soda's message says how many rows failed, what share, and out of how many. dbt's says "Got 1 result, configured to fail if != 0". For the status rule, dbt counts different bad values, not fixtures.
- **What it means for users:** Visitors see no change. The owner gets less to go on when a pull is blocked.
- **Smallest fix:** Accept it and add it to "what we give up".

**7. The About page would still mention data contracts.**

- **Where:** `beara_bones/home/templates/home/about.html`, line 317. The design's table covers only the Soda box at line 311.
- **What is wrong:** The caption says the pipeline "checks them against data contracts". That was Soda's term for its rules file.
- **Smallest fix:** Change it to "checks them against 17 rules" or similar. The ux-expert should choose the words.

## Cheap, expensive and risky

- **Cheap:** the rules, the two reusable tests, and removing the packages. Removing Soda also drops 11 packages that only it brought in. No project code I searched imports the ones I looked for (ruamel, opentelemetry, wcwidth).
- **Most of the work:** tests, page wording and documents. Soda is named in about 35 files.
- **Risky:** only the switch on real data, which finding 1 deals with.
- **Speed:** the 15 extra rules added roughly 0.3 seconds per league-season here. Soda's check took about 0.1 seconds. The Pi will be slower, but I don't expect this to matter.
- **Growth:** the rules read only one pull at a time, so more stored seasons don't slow each check.
- **Outside services:** none added. Removing Soda doesn't touch how the pipeline handles a slow or failed supplier.
- **Way back:** reverting the pull request is enough, as there is no database change.

## CHECKED

- **Read:** the design, STAKEHOLDERS, PROJECT_MAP (in part), AGENTS, ADRs 0004, 0016 and 0018, `football/gates.py`, `football/stages.py` (in part), `football/warehouse.py` (in part), the Soda contract, the staging models, the gate and stage tests, the "How this works" code, and the Makefile, deployment and update settings where relevant. `docs/ROADMAP.md` doesn't exist.
- **Rule strictness:** all 17 match in the 33 cases. These included empty values, a missing status, blank team names, wrong letter case, awarded results and several broken rules at once.
- **League and season:** comparing against the pull's own columns is as strict as today. The loader doesn't allow them to be empty.
- **Whole dbt step:** a good pull of 380 games passed, a build without a pull passed, and a broken table blocked the pull.
- **Existing tests, with the rules added and Soda still in:** `tests/test_gates.py` and `tests/test_stages.py` gave 61 passed and 2 failed. Both failures are tests that expect Soda alone to object, so they need rewriting as planned. `tests/test_dbt_staging.py` gave 11 passed.
- **Licences and limits:** package details in the installed environment and on PyPI. Soda is what caps DuckDB below 2 and requests below 2.34.

No repository file was changed. The experiment is in `/tmp/claude-0/s/854765302773/scratchpad/architect`.

## NOT CHECKED

- **Real data and speed on the Pi:** I have no access to either.
- **The dbt structure checks (`make dbt-checks`):** they need `hub.getdbt.com`, which is blocked here. The build must run them, as the new tests could break a structure rule.
- **`tests/test_dbt_marts.py`:** my run hit the time limit before it finished. The full suite, the site's tests and the browser tests were not run.
- **Whether `dbt-oss` 2 can run this project:** I looked only at its licence.
- **Data Contract CLI and Pointblank:** I didn't check the design's claims about them, as the owner has already chosen.
