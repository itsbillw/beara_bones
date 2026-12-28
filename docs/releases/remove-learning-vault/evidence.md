# Evidence: the learning vault is removed

Release check of 28 December 2026, on the branch `claude/magical-einstein-clvkie`, compared with `main` at `d15bb25`. **Exact version tested: `78f2546`.** Only documents have changed since.

**No reviewer blocked the release.** UX passes it. QA, security and platform pass it with conditions, listed below. The product-advisor supports it with changes to the release, not to what was built.

**The owner approved the release on 29 December 2026,** after reading a summary of this evidence, and decided not to wait for the league table's release to be watched to its end. The reviewers' and the product-advisor's words below are from before that.

## The conditions, and where each stands

| Condition                                                                                                                | Who raised it          | Where it stands                                                                                                            |
| ------------------------------------------------------------------------------------------------------------------------ | ---------------------- | -------------------------------------------------------------------------------------------------------------------------- |
| The owner accepts that a second removal, after going back, needs a new file name first (criterion 6)                     | QA                     | The question was put to the owner, who approved the release without answering it separately. It matters only after an undo |
| Wait with the merge until the league table's release (#102) has been watched to its end, the morning of 30 December 2026 | Platform               | **Declined by the owner,** 29 December 2026                                                                                |
| The owner signs in at `itsbillw.eu/admin/` in a private window before the merge                                          | Platform, QA           | Open: step 2 of the deployment plan                                                                                        |
| `audit` and all other checks are green on the pull request                                                               | Security, platform, QA | Open until the pull request exists. GitHub lets you merge when `audit` has failed, but the Pi then refuses the version     |
| The pull request's description holds the steps for going back                                                            | Platform, QA           | The text is ready in the deployment plan. Open until the pull request exists                                               |
| The owner approves the deployment plan and the way back                                                                  | QA                     | Approved, 29 December 2026, without the wait                                                                               |
| The restore test is run on the Pi once before the merge                                                                  | Product-advisor        | Recommended to the owner, not a condition for the merge. Step 3 of the clean-up does it in any case                        |
| The clean-up has a date before the merge                                                                                 | Product-advisor        | No date set. It can start after the first nightly backup that follows the release                                          |
| The clean-up is really done after the release                                                                            | Security               | Open. Until then, the deleted private files are still off-site                                                             |

## The product-advisor's position, word for word

**POSITION: SUPPORT WITH CHANGES**

The changes are about the release, not about what was built. I'd release this version as it is, on three conditions:

1. **Wait until the morning of 30 December 2026** (question 2 below).
2. **Write a date for the clean-up into the deployment plan before the merge.** The second morning after a merge on 30 December is 1 January 2027. I'd pick a day within a week of the release.
3. **Run the restore test once before the merge.** It is `make restore-test`, and the owner is signed in to the Pi at step 3 of the plan anyway. The design says that the release has failed if backups work less well than before, but nobody has recorded how well they work today. A bad result needn't stop the merge, but the clean-up can't start until it is solved.

**Does it deliver the outcome, or only the list?** Mostly the outcome, with one part still to come.

- **Goal 1, the vault is gone:** met in the tests.
- **Goal 2, the owner can sign in, see Refresh pipeline and open the admin:** met in the tests. Not checked on the live site.
- **Goal 3, no copy of the old files stays behind:** not met by the merge. It rests on the owner doing the clean-up by hand. None of the ten criteria covers it, so all ten can pass while this goal is still open.

**The two questions**

**1. Is it acceptable that a second removal, after going back, needs a new file name? Yes, accept it.**

- It matters only if the release is undone and the vault is then removed again. Visitors would see no difference.
- The other ways are worse: permanent code that deletes tables, or one more command to type on the Pi.
- The warning is in the file itself, the guide, the decision record, the deployment plan and the text for the pull request.
- **One condition:** after going back, put nothing private in the vault. The tables left by a second removal are harmless only while they are empty.
- It does change an approved criterion ("Going forward again works too"). So it needs the owner's own yes, and the evidence should record it as an accepted exception, not as a plain pass.

**2. Should the merge wait until the morning of 30 December? Yes, wait.**

- Waiting costs little. Nobody is waiting for this release. The one real cost is that old private copies, if there are any, stay in the off-site backup a day or two longer.
- Merging early means watching two releases at once. The last one changed the league table and the ratings, and this one removes tables. If something broke, the owner couldn't easily tell which was at fault.
- The last release's own plan says to merge nothing else until then. The footer fix (#103) was merged anyway. That was a small change, and this one isn't.
- **The date stands for a condition: the last release was watched to its end, and all was well.** The date assumes that it went live on 28 December, which nobody has checked on the site. If it went live later, or had trouble, wait longer.

**STRONGEST ARGUMENT AGAINST:** The part that can't be undone, and that matters most for privacy, isn't in this release: it is a job of 24 steps that one person does later, alone, and it is easy to put off. Until then the site says that the vault is gone, while its deleted files may still be in the off-site backup. Visitors gain little, and people who come to see the owner's work find one product fewer, before the "About me" page is there to fill the space.

It doesn't change my position. The owner was the vault's only user, has decided, and has nothing in it to save. Keeping it would keep the upkeep and the risk of a private area.

**ASSUMPTIONS**

The first three are the riskiest.

| Assumption                                               | Evidence                                                                                           | Risk if wrong                                                                                                                  | Cheapest test                                                                                                                                         |
| -------------------------------------------------------- | -------------------------------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------ | ----------------------------------------------------------------------------------------------------------------------------------------------------- |
| The owner will really do the clean-up                    | It is planned, tried by an AI on another computer, and on the project's to-do list. It has no date | Private files stay off-site with no end date, and goal 3 fails without anybody noticing                                        | Write a date into the deployment plan before the merge                                                                                                |
| The off-site backup is set up and works                  | None. The evidence lists it as not checked                                                         | If it isn't set up, there are no old files there, but no safety copy of the site either, and the clean-up list stops at step 2 | `make restore-test` on the Pi before the merge                                                                                                        |
| The owner can sign in at the admin page on the live site | It works on test copies. Nobody has tried the live page for this release                           | The owner is locked out of the only way in                                                                                     | Step 2 of the deployment plan: a private window, before the merge                                                                                     |
| Nobody else ever used the vault                          | The owner's word                                                                                   | Somebody's e-mail address stays in older database copies for up to 90 days                                                     | The restore test prints the number of users. The owner can also look under Users in the admin. Neither shows people who were invited but never joined |
| Nothing in the vault is still needed                     | The owner's word, on 28 December 2026                                                              | The merge deletes titles, tags and invitations. Only older database copies keep them                                           | One last look before the merge                                                                                                                        |
| Visitors won't be puzzled by "Owner sign-in"             | None. No visitor has been asked                                                                    | A few land on an admin page with no way back to the site                                                                       | Ask two or three people what they think the link is                                                                                                   |

**ALTERNATIVES**

- **Merge today.** Gains a day or two. Gives up knowing which release is at fault if something breaks.
- **Hide the links and keep the code.** This is the smallest version, and it can be undone completely. It gives up the point of the work: all the upkeep and the risk of a private area stay.
- **Don't remove the vault.** Costs nothing today and keeps one more piece of work to show. It keeps a private area that nobody uses, on a site that is meant to be open.
- **Leave out the public "Owner sign-in" link, and use a bookmark.** Gains a cleaner page for visitors. Gives up the return to the same football page after signing in, which the owner approved. Not worth changing now. Look at it again if visitors press it by mistake.

**STAKEHOLDERS**

These are likely reactions, with my reasons. Nobody but the owner has been asked anything.

- **The owner:** likely to accept. It is their decision, and it means less upkeep. Likely to push back on the length of the papers and the clean-up, for a site with one user. Likely to ask first: "Is everything really gone after the merge?" The honest answer is no, not until the clean-up is done.
- **Someone looking at the owner's work:** likely to find the site clearer. The decision record shows that the owner can stop something and say why, which is product work worth showing. But the site itself still doesn't say that the owner is a product manager. That makes "About me" the right next step.
- **Someone who wants to learn from it or reuse it:** likely to like having less code to read. The code of the vault stays in the project's history.
- **A football follower:** likely to notice nothing but a wider card on the homepage and a shorter menu.

**Decisions during the build that the owner should know about**

None is a reason to stop.

- **The word "notes" left the homepage's opening and the page description, and the picture for shared links changed.** The design didn't list these. They follow from it, as they advertised the vault. Some apps may show the old picture for a while.
- **Only the owner's kind of account can sign in or out now.** If the site ever gets other accounts, it needs sign-in and sign-out pages of its own.
- **The "something went wrong" page has no "Owner sign-in",** although the decision record says that the link is at the bottom of every page. It is a small difference, and a sensible one.
- **Three papers say to begin the clean-up after "a day":** the deployment guide, the decision record and the project map. The clean-up list and the deployment plan say the second morning. The later time is right. The list says so before its first step, so nothing goes wrong. Put the words right when those papers are next changed.

**WHAT WOULD CHANGE MY MIND**

- **To "don't merge yet":** the owner can't sign in at the live admin page, the last release shows a fault before its watch is over, or `audit` fails on the pull request.
- **To "rethink":** somebody else did use the vault, or something in it is still needed.
- **To "merge sooner":** a security fault in the vault as it runs today. None is reported.
- **To changing the build for question 1:** a real plan to bring the vault back for a time. I know of none.

**The stakeholder summary** is written: `docs/releases/remove-learning-vault/stakeholder-summary.md`. It says that the release isn't live or approved yet, and that the vault is really gone only after the clean-up. If the owner decides the two questions before it is published, its first line and "What happens next" need updating.

## What changed during the release check

Only words in the [clean-up list](clean-up.md), after points from UX, security and platform: do it on a computer, wait until the second morning after the release, what more than one user means, and a warning about the Enter key before the first command that can't be undone. No code changed.

**Raised, and left as it is.** None holds the release, by the reviewers' own words:

- Signing in from an old vault address leads back to "page not found". Replace such a bookmark with `itsbillw.eu/admin/`.
- The sign-in page says "Django administration", has no way back to the site, and says wrongly that the username's capitals may matter.
- The page for a locked account is cramped, as before, and shows "Owner sign-in" although it can't help yet.
- Signing out in a second, out-of-date tab leads to the admin's sign-in page, not the homepage.
- No guide gives the command for a forgotten password.
- Nothing sends a message if the sign-in page breaks. The deployment plan's live checks cover it.
- The deployment guide doesn't link to this release's plan. The pull request does.

## Tests

All on `78f2546`, on 28 December 2026, in a cloud computer with Postgres 16 (the Pi has 17):

| Command                      | What it checks                                    | Result                                                                                    |
| ---------------------------- | ------------------------------------------------- | ----------------------------------------------------------------------------------------- |
| `make coverage`              | The main tests                                    | 1359 passed, 153 skipped, 95% of the code covered, exit 0                                 |
| `make test-site`             | The site without the football pipeline's packages | 258 passed, 2 skipped, exit 0                                                             |
| `make test-e2e`              | The site in a browser, with accessibility         | 136 passed, 1 skipped, exit 0                                                             |
| `make test-store`            | A real file store                                 | 23 passed, exit 0                                                                         |
| `make test-js`               | The site's JavaScript                             | 76 passed, exit 0                                                                         |
| `make lighthouse`            | The speed limits                                  | All met on 3 pages, 3 runs each, exit 0                                                   |
| `make typecheck`             | Mismatched kinds of data                          | No issues in 181 files, exit 0                                                            |
| `pre-commit run --all-files` | Style, common mistakes, secrets                   | All passed, exit 0                                                                        |
| `makemigrations --check`     | A forgotten database change                       | No changes detected, exit 0                                                               |
| `make audit`                 | Known faults in outside packages                  | **Not run: the network here blocks it.** GitHub runs it on the pull request               |
| `make dbt-checks`            | The structure of the football calculations        | **Not run: the network here blocks it.** This release doesn't change them. GitHub runs it |

Most of the 153 skipped tests are the browser and file store tests, which ran on their own.

## Every criterion

The ten points under "How we know that it works" in [the design](../../superpowers/specs/2026-12-28-remove-learning-vault-design.md).

| Criterion                                                                                                                  | Result                          | Proof                                                                                                                                                                       | How you can check it                                               |
| -------------------------------------------------------------------------------------------------------------------------- | ------------------------------- | --------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | ------------------------------------------------------------------ |
| 1. No page links to the vault, old addresses say "page not found"                                                          | Pass                            | QA tried ten old addresses on a trial site. Tests: `test_vault_removed.py`, `test_pages.py`                                                                                 | Open `itsbillw.eu/learning/login/`: "This page wandered off."      |
| 2. Signed out: no **Sign in** at the top, **Owner sign-in** at the bottom                                                  | Pass                            | QA and UX looked at every kind of page. The "something went wrong" page has no link, by a recorded decision                                                                 | Any page, in a private window                                      |
| 3. Football page, **Owner sign-in**, the same page again with **Refresh pipeline**, then out to the homepage               | Pass                            | QA and UX did it in a browser, also by keyboard, and after a change of season or team without a reload                                                                      | Live checks 4 to 6 of the deployment plan                          |
| 4. Five wrong passwords lock the sign-in for 15 minutes                                                                    | Pass                            | QA was locked out at the fifth try, also with the right password afterwards. That it lifts after 15 minutes is shown by a test only                                         | Optional: type a wrong one five times. You are then locked out too |
| 5. No gap on the homepage at 1280, 390 and 320 pixels, light and dark                                                      | Pass                            | Pictures by QA and UX at all six, and a browser test                                                                                                                        | The homepage on your phone and computer                            |
| 6. The update removes every vault table and nothing else. Going back works, with an empty vault. Going forward again works | **Pass, but for the last part** | QA, security and platform each tried it on a database with vault data. **A second removal after going back leaves the seven tables,** unless one file gets a new name first | Not visible to you. **It needs your yes:** see the conditions      |
| 7. The update works on an empty database                                                                                   | Pass                            | `test_the_update_works_where_there_never_was_a_vault`                                                                                                                       | Not needed                                                         |
| 8. Without the vault's bucket, the off-site copy and the restore test pass                                                 | Pass                            | QA deleted the bucket in a real Garage store, and both worked                                                                                                               | Steps 3 and 24 of the clean-up list                                |
| 9. Nothing of the vault is left                                                                                            | Pass                            | Searches by QA and in the build. The words stay only where they explain or test the removal: guides, decision records, tests and one comment                                | Nothing to do                                                      |
| 10. All tests, speed limits and accessibility checks pass                                                                  | Pass                            | See "Tests". Two checks can't run on this computer, and GitHub runs them                                                                                                    | Green ticks on the pull request                                    |

## Not checked

Gathered from all the reports.

- **Anything live:** the site, which version runs, the Pi, its web server's rules, its database, the real accounts, how long a release takes there, and whether off-site backups are set up or a restore ever passed.
- **GitHub's Revert button,** and its checks on this version.
- **Going back, by a person.** An AI tried it on a private copy only.
- **Known faults in packages, and the structure of the football calculations:** blocked here.
- **The clean-up list as a whole after its last changes of wording,** on the Pi, by a person, or with the owner's own kind of off-site storage.
- **The background worker, Dagster and the nightly off-site backup** during or after the release.
- **A real phone, a real screen reader, Safari and Firefox.** Only Chromium was used. Nor text at 200%, slow connections, or the admin's inner pages on small screens.
- **How apps show the new picture for shared links.** Some may keep the old one for a while.
- **Pressing Refresh pipeline** on the new version. The reviewers only saw the button. It is live check 5.
- **Secrets in the older history of the project.** Only what this branch adds was searched.

## Needs a human

- **The clean-up deletes for good.** Read each folder's name before you answer.
- **Backups outside this project,** such as the Pi's own at 04:00, and storage that keeps deleted files for a while. Only the owner can look there.
- **If anyone else was ever invited to the vault,** their address stays in older copies of the database for up to 90 days. Then somebody qualified should say whether that is acceptable. The owner said that nobody else used it.
- **A second step at sign-in,** such as a code from a phone: worth a thought later. It doesn't hold the release.
- **To test with real people,** says UX: whether the owner can follow the clean-up list alone, finds "Owner sign-in" without being told, and has a password manager that fills in the new page. And whether visitors press the link by mistake.

## The verdicts, word for word

Each reviewer worked alone, without the others' views. Their reports are copied as they came, with three exceptions: folder names are shortened, notes on their own working files are left out, and two findings by security are held back, as it says there. "The lead" in them means the AI session that ran this check.

### QA engineer

VERDICT: PASS WITH CONDITIONS

I tried to break it on commit 78f2546 and found no defect that should stop the release.

**Conditions before the merge**

1. **The owner accepts a gap in criterion 6 (needs a decision).** After an undo, releasing the removal again under the same file name leaves the seven vault tables behind. The design promised "Going forward again works too".
   - Question for the owner: "If we ever undo this and later remove the vault again, a Claude session has to rename one file first. Is that all right?"
   - Option A, accept: visitors see no difference, and it only matters after an undo. I recommend this.
   - Option B, change the build: a second removal would then work by itself, at the cost of more code that deletes tables, or a command typed on the Pi.
2. **The pull request's checks pass**, including the dependency audit and `dbt-checks`, which could not run here (network blocked).
3. **The owner approves the release and undo steps.** Put the undo steps from `docs/deployment.md` into the pull request description, because a Revert removes that section.

CRITERIA

| #   | Criterion                                                                                   | Result                             | Proof I saw                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                         | How the owner can check                                                                    |
| --- | ------------------------------------------------------------------------------------------- | ---------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------ |
| 1   | No page links to the vault; old addresses say "page not found"                              | PASS                               | On a trial site with production-style settings: `/learning`, `/learning/`, login, logout, search, a document address, `/media/...` and the old script all gave 404. No vault link on six pages. The only "learning" link was the sign-in link on the `/learning/` not-found page itself, which carries that address as the way back.                                                                                                                                                                                | After release, open `itsbillw.eu/learning/login/`. It should say "This page wandered off." |
| 2   | Signed out: no Sign in at the top, Owner sign-in in the bottom line                         | PASS                               | Header read "Home, Data, Services, About" and one bottom-line link on each page tried. The "something went wrong" page has no link (recorded ruling; read, not triggered).                                                                                                                                                                                                                                                                                                                                          | In a private window, look at the top and bottom of any page.                               |
| 3   | Football page, sign in, return, Refresh pipeline, sign out to homepage                      | PASS                               | In Chromium: changed season and tab, signed in (one wrong password first), came back to the identical address with Refresh pipeline showing, signed out to `/`. Back button showed no signed-in state. Also worked by keyboard and with JavaScript off. An outside "return to" address was ignored. Sign-in lasts 14 days.                                                                                                                                                                                          | Do exactly that on the live site, on phone and computer.                                   |
| 4   | Five wrong passwords lock the admin sign-in for 15 minutes                                  | PASS                               | Fifth try locked. The right password was then refused, also with other capitals, or spaces or tabs around the name. When I set the limit to 6 in a copy, 5 tests failed. The 15-minute lifting is proved by test only.                                                                                                                                                                                                                                                                                              | Type a wrong password five times. You are then locked out for 15 minutes. Optional.        |
| 5   | No gap on the homepage at 1280, 390, 320, light and dark                                    | PASS                               | My screenshots at all six combinations: football card full width, no sideways scroll. `test_the_homepage_cards_leave_no_gap` covers the three widths.                                                                                                                                                                                                                                                                                                                                                               | Look at the homepage on phone and computer, in both themes.                                |
| 6   | Update removes only vault tables; going back works with an empty vault; going forward works | PASS WITH CONDITION                | Database made by the old code, with a folder, notes, tag, star, invite, permissions and admin history. A full before/after comparison showed only vault items removed, plus one row recording the change. The old code then recreated the vault, which opened and accepted a new folder. **Forward again: "No migrations to apply", all 7 tables stayed.** With the file renamed, they were removed. Tests catch a forgotten table or a forgotten record. The go-back half has no automated test; I ran it by hand. | Not checkable by you. Accept the answer to condition 1.                                    |
| 7   | Update works on an empty database                                                           | PASS                               | `test_the_update_works_where_there_never_was_a_vault` passed. The tests build their database from nothing.                                                                                                                                                                                                                                                                                                                                                                                                          | Not needed on the live site.                                                               |
| 8   | Vault bucket deleted: off-site copy and restore test pass                                   | PASS                               | Real Garage store (the kind the Pi uses), local folder as the off-site copy: deleted the vault bucket, then backup and restore test both succeeded ("17 tables, 1 users, 1 publishes").                                                                                                                                                                                                                                                                                                                             | Steps 3 and 24 of the clean-up list.                                                       |
| 9   | No vault code, setting or package left                                                      | PASS, but not as literally written | Searched the whole project. No vault code, setting or vault-only package remains. Pillow stays because badges use it. The words also appear in the deployment guide, project map, older decision records, old runbook, `.gitignore` comment and tests, all on purpose. Better wording: "No vault code, setting or package is left; the words appear only where they explain or test the removal."                                                                                                                   | Read this row; nothing to do on the site.                                                  |
| 10  | All tests, speed limits and accessibility pass                                              | PASS, subject to condition 2       | Read the logs for this commit: 1359 passed with 153 skipped; 136 browser tests passed with 1 skipped; 23 real-store; 76 JavaScript; speed, types and pre-commit exit 0. I re-ran 199 focused tests and the sign-in browser tests: all passed. Audit and `dbt-checks` did not run.                                                                                                                                                                                                                                   | All ticks on the pull request should be green.                                             |

FINDINGS (worst first)

1. **A second removal after an undo does not happen by itself** (criterion 6).
   - Steps: update, go back to the old version, update again. The tables remain.
   - Effect: none for visitors; seven tables stay, with anything added in between.
   - It is documented in `decisions.md` and the guide. It changes an acceptance criterion, so it needs the owner's yes rather than a builder's ruling.
   - Related, read but not run: `beara_bones/home/tests/test_vault_removed.py` loads the change by its old file name, and part 4 of "When the site is down" in the guide names it too. Whoever renames it must update both.
2. **Minor: signing out from an out-of-date tab does not lead to the homepage.**
   - Steps: sign in, open two tabs, sign out in one, then in the other. The second lands on the admin's sign-in page.
   - Effect: the owner only, and harmless. An expired session would likely do the same (not tried).
3. **Trivial:** using Owner sign-in on a "page not found" returns you to that not-found page.

**What else I tried**

- **Footer link:** removing its "way back", or the script that keeps it current, made tests fail.
- **Clean-up list, partly:** on made-up encrypted folders, the looks in steps 5 and 8, the deletes in steps 6 and 10, and box F behaved as written. Football and database files survived. The Garage commands of steps 14 and 15 worked, and the `file_store_notes` folder of step 17 appears on a healthy site.
- **Undo after the clean-up:** the old nightly backup failed without the vault bucket and worked with an empty one, as the guide says. The old restore test failed until a newer backup, also as the guide says.

NOT CHECKED

- The live site, the Pi, its web server (NGINX) and its real database. I touched none of them.
- The automatic release on the Pi, and pressing Revert on GitHub.
- The full suites: I relied on the logs, as instructed.
- The dependency audit and `dbt-checks`.
- The clean-up list from start to finish, its wording on the Pi, and storage like Amazon's S3.
- Browsers other than Chromium, a real phone, and a screen reader.

NEEDS A HUMAN

- The decision in condition 1.
- **Before merging, sign in at `itsbillw.eu/admin/login/`** from the devices you use. It becomes the only way in, and the repo cannot show whether the live web server treats that address differently. "Site admin" in your account menu shows your account has the access, not that this page works for you.
- After the release, check criteria 1, 2, 3 and 5 on the live site, then wait a day before the clean-up. The clean-up cannot be undone.

### Security reviewer

**VERDICT: PASS WITH CONDITIONS**

I found nothing in this change that opens a new way in, exposes anyone's data or deletes the wrong thing. It removes the site's only private area and one package that is no longer maintained.

Conditions:

1. **Before merging:** the "Dependency audit" check on the pull request must be green. It couldn't run here because the network blocks it. It should start by itself, as the change touches `uv.lock` and `Makefile`.
2. **After release:** the owner's clean-up must actually be done. Until then the deleted private files are still in the off-site copy (finding 1).

Reviewed: `claude/magical-einstein-clvkie` at 78f2546 against `origin/main` (d15bb25).

#### FINDINGS, worst first

**1. Deleted private files stay off-site until the owner does the clean-up. Medium, known and documented.**

- **Where:** `beara_bones/home/offsite.py` copies and never deletes. After this release it no longer looks at the vault's folder at all, so nothing will ever remove that folder.
- **What could happen:** the owner believes the notes are gone, but anyone who gets into the off-site storage with its key could still read them. No web address reaches them.
- **How sure:** sure from the code. I can't see the real storage.
- **Fix:** follow `docs/releases/remove-learning-vault/clean-up.md` about a day after release, and give it a date. `docs/PROJECT_MAP.md` already lists it as a to-do.

_(Findings 2 and 3 are left out of this public file. Both are rated low, both are about the sign-in lock, and both are on `main` already, unchanged by this release. The owner has them directly.)_

**4. Accounts of any former members would stay. Low, "possible".**

- **Where:** the database change (`beara_bones/home/migrations/0002_drop_learning_vault.py`) deliberately leaves accounts alone. In my trial a made-up "guest" account and its e-mail address were kept.
- **What could happen:** a name and e-mail address kept for no reason. Such an account can't do anything: every staff page and action I tried refused it.
- **How sure:** the owner says theirs is the only account. The clean-up's step 3 prints "1 users", but doesn't say what to do with another number.
- **Fix:** add to step 3: "More than 1 user: look under Users in the admin, and delete those you don't need."

**5. The way back in after a forgotten password isn't written down. Low.**

- **Where:** `docs/PROJECT_MAP.md` says that it "takes a command on the Pi". I found no guide that gives the command.
- **What could happen:** the only user is locked out until somebody works it out.
- **Fix:** add Django's `changepassword` command, with the production settings, to `docs/deployment.md`.

#### What I checked and found sound

**Sign-in and permissions (my own hostile tests, on a local copy)**

- Ten hostile "return to" addresses all failed to lead to another site.
- Script code in page addresses is made harmless in the new "Owner sign-in" link. By reading, its JavaScript only ever changes the `next` part of the site's own link.
- Sign-out needs a genuine form from the site (403 without it, 405 for a plain link), and the old cookie stops working afterwards.
- The session number changes at sign-in, and the sign-in page is never cached.
- Visitors and non-staff accounts are refused on the server for all pipeline pages and actions I tried.
- The lock tests moved to the admin page. The one dropped test covered the lock being shared by two sign-in pages, and only one is left. My focused run: 110 passed.

**The database change**

- I built a database with the old version, with made-up notes, an invite, two accounts, permissions and history, and then updated it.
- The only new row was the record of the change itself. A search found no note title, invited address or other trace of the vault.
- The lines removed that I looked at all belonged to the vault. I cut that list off at 60 lines; the project's own test compares every table.
- An owner signed in before the update stayed signed in, with "Site admin" showing.
- Going back worked, with an empty vault. Going forward again leaves the seven tables, as the documents warn.

**The clean-up commands**

- I ran boxes B and C, the deletes of steps 6 and 10, and the settings edit on made-up folders and a made-up settings file, with rclone 1.60.1 and encrypted local storage.
- Football's files, the backup and other dates' older versions were untouched. A slip that puts a space in the folder name is refused. The settings file kept its private permissions.
- By reading, box E clears only the main cache, which is where the old vault kept note text.

**Packages, secrets and the public repo**

- Nothing new is installed. Packages only go, including `bleach`, which is no longer maintained. `pyyaml` moves to the test tools, and only tests import it.
- I found no key, password, real server path, private address or personal e-mail in the added lines. The secret scan in the supplied log passed.
- The public documents say that the vault's files are still off-site, but not where or with which provider. I see nothing that must come out.

**Abuse**

- Uploads, zip import and invite sign-ups are gone, so there is less to misuse. The browser's security rules became stricter.

#### NEEDS A HUMAN

- **The clean-up deletes for good.** The owner must read each folder name before answering. In step 6, Enter alone means yes. After its last wording changes the list was only partly tried again.
- **Any backup outside this project,** such as the Pi's own 04:00 backup, and storage that keeps deleted files for a while. Only the owner can look there.
- **Data protection:** if anyone else was ever invited, their address stays in older database copies, off-site for up to 90 days. If so, ask someone qualified whether that is acceptable. If nobody was, there is nothing to do.
- **Should the owner's sign-in have a second step, such as a code from a phone?** A password alone now guards the only way in, and a sign-in lasts two weeks. This isn't a reason to hold the release.

#### NOT CHECKED

- **Known faults in packages:** the audit was blocked here. Five known faults are already accepted in `Makefile` (reasons in ADR-0021). This change doesn't add to them, and I didn't review them again.
- **Anything live:** the site, the Pi, its settings, its web server's rules, the real accounts and the real off-site storage.
- **The `garage` steps (12 to 16) and box D:** read only. I also didn't try rclone against network storage. For both I rely on the trial described in the clean-up list.
- **The full test suites:** not run again, as you asked. I read the ends of the supplied logs. All passed except `audit.log`; I didn't open `dbtchecks.log`, which your notes say couldn't run.
- **Browser behaviour of the sign-in link:** read, not run by me. The supplied browser log shows 136 passed and 1 skipped.
- **Secrets in the older git history:** I looked only at what this branch adds.

### Platform engineer

**VERDICT: PASS WITH CONDITIONS**

I found no fault in the code for release. The deployment plan is written, and pre-commit passes on it: `docs/releases/remove-learning-vault/deployment-plan.md`. It isn't committed.

**Conditions before the merge**

1. **Wait for the league-table release (#102) to finish its "Watch for".** That ends on the morning of Wednesday 30 December 2026. Its own plan says to merge nothing else until then. (#103, the footer fix, was merged anyway.)
2. **`audit` must be green on the pull request.** See finding 1.
3. **The owner signs in at `itsbillw.eu/admin/` in a private window first.** After this release there is no other way to sign in. This is step 2 of the plan.
4. **The pull request's description holds the going-back text.** It is ready to copy, under "Text for the pull request" in the plan.

#### FINDINGS, worst first

1. **Medium: the pull request can be merged while `audit` has failed, and the Pi then refuses the version.**
   - `audit` isn't among GitHub's required checks (I read the rule on GitHub). The Pi's script refuses a version if any check of the merge failed.
   - It runs this time because `uv.lock` changes. It couldn't run here.
   - _Effect:_ nothing breaks, but nothing goes live. The same can block the way back on GitHub, because going back returns four packages.
   - _Fix:_ in the plan, at step 4 and in the rollback. `audit` last passed on `main` at `cf458b1`, on 28 December. This branch only removes packages compared with `main`.
2. **Medium: two releases would be under watch at once if this is merged before 30 December.**
   - _Effect:_ the owner couldn't tell which release is at fault. The guide's part 4 goes back only one version. From here to before #102, its database question ends in "stop" (I ran the comparison).
   - _Fix:_ condition 1, also in the plan.
3. **Medium, accepted in the design: the Pi can't go back by itself.**
   - _Effect:_ if the new version doesn't start, the site stays down until the owner signs in to the Pi.
   - _Fix:_ the plan has the owner test that sign-in first and merge between 08:00 and 12:00. I tried this failure and the way out: both went as the guide says.
4. **Low: nothing reports a broken sign-in page.** `/healthz` only asks whether the site and its database answer. The live checks cover signing in and out.
5. **Low: `docs/deployment.md` has no link to this deployment plan** in its section on the vault. The two earlier releases have one there. _Fix:_ one line, optional.
6. **Low: in the few seconds between the database change and the restart, an opened vault page fails** and sends one Telegram message. I saw this. The plan says that it is expected.

#### The five questions

1. **Can it go live on its own?** Yes. During the release, the old version went on serving the homepage, football and "How this works" pages after the tables had gone.
2. **Can it be undone?** Yes, in two ways, and both worked on a private copy. On GitHub: 15 to 35 minutes plus the Pi's own time. On the Pi: some minutes. What was in the vault is lost, and the owner has said that nothing in it is needed.
3. **Add first, remove later?** No: it removes tables in one step. The owner approved that design. It is acceptable because the version before makes its tables again, and nobody else uses the vault.
4. **New settings, keys, services or costs?** None.
5. **How will anyone know it is broken?** By Telegram for a failed release, page, update or backup. By the plan's live checks for the rest.

#### THE WAY BACK

Press **Revert** on the pull request, merge the new one when its checks are green, and the site is as before, with an empty vault. If the site is down, sign in to the Pi and follow part 4 of "When the site is down", which recognises this release as safe to go back from.

#### What I tried

I used a private copy: the Pi's real release script and `make deploy`, production settings, a real database, vault data and a made-up league. GitHub, Telegram and systemd were stand-ins.

| Tried                                                 | Result                                                                                                                                          |
| ----------------------------------------------------- | ----------------------------------------------------------------------------------------------------------------------------------------------- |
| Release from `d15bb25`                                | Worked in 14 seconds, with the site away for under 3. Only the vault's tables and Django's records of them went. Football tables were unchanged |
| Signing in and out                                    | An earlier sign-in still worked. "Owner sign-in" led back to the same league and season. Five wrong passwords locked the page                   |
| Publishing the football tables afterwards             | 17 tables, from made-up data                                                                                                                    |
| Undo by a revert merge                                | Worked in 15 seconds. The files are identical to `d15bb25`, and the vault is empty                                                              |
| A new version that can't start                        | "It needs you", and the site stayed down                                                                                                        |
| The guide's part 4 from there                         | Its version to go back to came out as `d15bb25`. It listed the new change and six files in `learning/`. The site came back                      |
| Revert on the revert                                  | Seven empty tables stayed, as the guide warns                                                                                                   |
| Loading the copy made just before the database change | Worked, with the vault's rows in it                                                                                                             |

I also ran 187 focused tests on `78f2546` (vault removal, sign-in, backups, self-deploy): all passed. In the full-suite logs, every suite that could run ended with exit code 0. The coverage floor, speed limits and GitHub workflows are unchanged.

**The version to go back to is `d15bb25`.** It is the newest on `main`, and its checks finished at 20:33 Spain time on 28 December, while the Pi was still looking for new versions. So it should be live. Step 1 has the owner confirm it by the code after "Version" at the bottom of any page.

#### NOT CHECKED

- **The live site and the Pi:** which version runs, how long a release takes there, whether NGINX limits tries on the admin's sign-in page, whether off-site backups are set up, and whether a restore test ever passed.
- **`make audit` and `make dbt-checks`:** blocked here. GitHub runs both.
- **GitHub's own Revert button.** I used git's equivalent.
- **The background worker, Dagster and the nightly off-site backup** during or after the release. I relied on the passing store tests and the clean-up list's own notes.
- **The clean-up list.** I read it but didn't run it. By its own notes, it wasn't followed again as a whole after its last changes.
- **A real phone, and how the pages look.** I checked answers and contents, not layout.
- **No person has rehearsed a rollback.** The plan leaves those boxes blank and says so.

#### Needs a human, or the lead

**The lead**

- Commit the plan. Then put that commit's full code in place of `PLAN-CODE` in the pull-request text, and give the owner the lasting link.
- The guide's lasting links name `78f2546` and rest on a commit that is on GitHub already. If the guide changes before the pull request, use the newer commit.
- `stakeholder-summary.md` and `evidence.md` don't exist yet. The plan names the first one.
- If anything but papers changes after `78f2546`, the plan has to be checked again.

**The owner**

- Approve the evidence, choose a date from 30 December, and do steps 1 to 4 before merging.
- Not begin the clean-up until the second morning after the release. The clean-up can't be undone from its step 6 on. This is a little stricter than the clean-up list, which says one day.

### UX expert

**VERDICT: PASS**

I used the running site at commit 78f2546, next to a copy of origin/main, with made-up football data. The vault is gone, and nothing I tried is broken. The owner can sign in, return to the page they came from, see **Refresh pipeline** and sign out. All the findings below are minor and none has to hold the release. I'd fix 1 before the owner starts the clean-up, as those steps can't be undone.

#### FINDINGS (worst first)

**1. Clean-up list: hard to follow safely on a phone, and one warning is easy to miss.**

- I rendered the list with GitHub-like styling, not on GitHub itself. At 390 pixels, the "You should see" and "If you don't" columns are off the right edge, so the owner sees commands without the checks.
- In step 6, the first one that can't be undone, "Enter alone counts as yes" is the last sentence of the last column. rclone's own question confirms that yes is the default.
- Affects: the owner, once. Likely only if they use a phone, but it can't be undone.
- Smallest fix, words only:
  - Add to "Before you begin": "Do this on a computer, with this page wide enough to show all four columns."
  - In step 6, put this before the command: "Don't press Enter by itself: it counts as yes."

**2. Old vault bookmark, then Owner sign-in: leads back to "page not found".**

- The owner opens a saved `/learning/login/`, sees "This page wandered off", presses **Owner sign-in** and signs in. They land on the same "page not found" again. They are signed in, but it looks as if it failed.
- Affects: only the owner, perhaps once or twice. The account menu at the top shows that they are in, and "Take me home" works.
- Smallest fix: on the "page not found" page, make the link lead to the homepage after sign-in. Or tell the owner to replace the bookmark.

**3. Sign-in page: doesn't look like this site and has no way back.**

- It says "Django administration" and "Log in", while the link said "Owner sign-in". Its heading links only to the admin, so a curious visitor needs the browser's Back button.
- After a wrong password it says both fields "may be case-sensitive". The username isn't: I signed in as "BILL".
- Affects: the owner at each sign-in, and a few curious visitors. The design chose this page, so this is polish.
- Smallest fix: set the admin's heading to "itsbillw: owner sign-in". Later, add a "Back to the site" link.

**4. Locked page: cramped, and offers a link that can't help yet.**

- The heading sits right under the top bar, with no space. It looks the same on origin/main, so it is not new.
- The new **Owner sign-in** in the footer opens a normal form, although the account is still paused. The page does say to wait 15 minutes.
- Affects: the owner, rarely.
- Smallest fix: add space above the heading, and leave the link off this page.

**5. Homepage at 320 pixels: team names in the football card are cut short,** such as "Ashford Ro…".

- Affects: very few people, and the full names are one tap away. I didn't compare this detail with the old version. No fix is needed for this release.

#### WORKS WELL

- **Homepage:** the football card fills its row, with no gap at 1280, 390 and 320 pixels, light and dark. The order is clear.
- **Return after sign-in:** I picked a team, which changes the address without a reload. Using only the keyboard, I signed in and came back to exactly that team. A tap opens the sign-in page with the right return address, and without JavaScript the link carries it too.
- **Keyboard:** every stop I checked has a visible outline. The account menu opens with Enter, Escape closes it, and Sign out works and leads to the homepage. Pressing Back afterwards shows no owner controls.
- **Account menu:** it shows only Site admin and Sign out. It fits at 390 and 320 pixels, even with a very long username.
- **Sign-in:** a wrong password keeps the username. The fifth wrong one locks the account, and "Bill" and "bill" count as the same. The sign-in lasts two weeks.
- **Finger size:** "Owner sign-in" is 43 pixels tall on touch screens.
- **No side effects seen:**
  - The football overview at 1280 pixels, light, is pixel for pixel the same as before, apart from the top bar.
  - Signed out, the team view, About and the poem page also match below the top bar, at one theme per width.
  - "How this works" differs in a few small spots. I took these for run times and didn't look closer.
- **Leftover wording:** I found no mention of the vault on the public pages, or in robots.txt, the sitemap and the web manifest.
- **Shared-link picture:** it is clean and balanced, with "Football data" and "Self-hosted" and no "Notes".
- **Clean-up list:** it looks before each delete, says what to expect and when to stop. I ran the rclone commands of steps 4 to 10 and the delete in box F on made-up folders. The answers matched the list, and football's files stayed.
- **STAKEHOLDERS.md:** it now says the vault is gone, and I saw no broken promise.

#### TEST WITH REAL PEOPLE

1. **Most important:** can the owner follow the clean-up list alone? Watch steps 2 to 6, and whether they know when to stop.
2. Does the owner find **Owner sign-in** in the footer without being told, especially below the long football page on a phone?
3. Does the owner's password manager fill in the new sign-in page?
4. Do visitors press "Owner sign-in" by mistake, or wonder what it is?

#### NOT CHECKED

- The live site, the Pi and live data, as instructed. So I relied on the owner's word that they see "Site admin".
- Clean-up steps 1 to 3 and 11 to 24, apart from the delete in box F. I read them but didn't run them. I used rclone 1.60.1 with an encrypted local folder, not the owner's real storage.
- A real phone, a real screen reader, Safari and Firefox. I used Chromium with phone-sized screens.
- 200% text size and slow connections. I ran no accessibility scan or contrast measurement of my own. The supplied browser and accessibility log says 136 passed, 1 skipped.
- Pressing **Refresh pipeline**. I only saw that it appears.
- The admin's inner pages on small screens, and how apps show the shared-link picture.
- The before-and-after comparison was cut off by a time limit. Signed in, it covered 1280 pixels only.
