# About me page: decisions made during the build and the release check

This is the record of what Claude, as the lead, decided while the page was being built and checked, without asking the owner first. Each ruling ends with what it costs if it was wrong. Any of them can be changed.

The eight tasks are those of [the plan](../../superpowers/plans/2027-01-01-about-me-page.md). The "fix wave" is the one round of mends after the review of the whole branch. Rulings 31 to 38 come from the release check, whose findings are in [evidence.md](evidence.md). The papers and reviews that some lines name are the build's working papers, which aren't in the repository.

**The ones most worth a look:**

- **Ruling 17:** a sign-in lasts two weeks. If it runs out while the form is open, a job or line that was just added can be lost. Opening the form could make the sign-in last longer, but that makes the admin a little less safe. That is for the owner to decide. Since the release check, the form warns about it (Ruling 31).
- **Ruling 9:** while the database is stopped, `/about/me` says "a short break" also when the page is hidden. So a stranger could learn that the address exists, never what is on it.
- **Rulings 11, 12 and 14:** three small choices about how the page looks: where the second tag on the portrait sits, which job is open at first, and very wide tags on very small phones. Look at them in the preview.
- **Rulings 18 and 19:** after a refused save, the form opens every section that holds something not saved yet. The limits, such as "Up to 3 cards.", always stand under the headings.
- **Rulings 33 and 36:** small points that the release check found, and that wait for later. One example: with a dark setting, the page prints in pale grey.
- **Rulings 3 and 4:** the tests ran on a slightly older database and browser than the pull request's own checks use. So read those checks before merging.

## Not checked

- Safari, Firefox and a real phone. Above all, try this on the owner's own phone: hide the page, press Back, and see that the tick is still off.
- The box that hides the page in a hurry, on the Pi itself. It was tried on a private copy.
- The 17 tests that need a real store for the football files. This page doesn't touch it.

## For the release plan

Pressing Revert takes this page's parts of the guide away too, so these stand in the release plan and in the pull request as well:

- Before an undo, untick "Show this page to visitors" and save.
- If a backup is restored while the release is undone, nothing hides the page. Look at `/about/me` in a private window as soon as the release comes back.
- The owner's steps by hand, before the merge and on the day, are at the end of the plan.

## Rulings I made

Word for word, in the order they were made.

- Ruling 1: Task 5 also puts "You can describe it: a transport company" under a job's Place, and says "One per line" at Results and Skills. — The approved design's sketch has both, and the plan's table leaves them out. — If wrong: two hints to remove.
- Ruling 2: Task 5 stores the reminders as text in admin.py (help texts, inline and fieldset descriptions), and the one above the form is shown by Task 5 in the simplest way the stock page allows; Task 6 moves it to form_top. — Each task must work on its own. — If wrong: a few lines moved twice.
- Ruling 3: tests run on a private Postgres 16, as the one on port 5432 isn't the project's and Docker's Postgres 17 couldn't take that port. — Nothing here depends on a version between 16 and 17, and the pull request's checks use 17. — If wrong: a difference shows up when the pull request opens.
- Ruling 4: the browser tests run with Playwright's Chromium that is already here, one version older, through a folder of links in the scratchpad (PLAYWRIGHT_BROWSERS_PATH). Nothing is downloaded. — The owner hasn't answered about the download, and 8 existing browser tests passed this way. — If wrong: a difference in the newer browser shows up in the pull request's checks.
- Ruling 5: a pasted bullet goes when any white space follows, also a non-breaking space. — Word and web pages paste those, and the plan's Review Focus 2 promises "no double bullets". — If wrong: nothing lost, one character class.
- Ruling 6: commit trailers name the model that wrote the commit (specialists run on Sonnet 5.6). — That is the truth of who wrote it. — No cost.
- Ruling 7: three of the review's minors are fixed now, by the same implementer: bullets with a non-breaking space (Ruling 5), has_more with only bullets, heading of a half-filled job. — Tasks 4 and 6 show these to people. — If wrong: three small edits.
- Ruling 8: has_more stays as it is for "What you did". — That box is a text shown as typed, not a list, so a lone "•" there does show something: the bullet. The fix did what I asked; my wording of the finding was loose. — If wrong: one job could open onto a single bullet that the owner typed and sees in the preview.
- Ruling 9: while the database is stopped, /about/me says "a short break" also when the page is hidden. — The design's criterion 10 asks for it, nothing can be looked up then, and the address is public in this repository anyway. — If wrong: a stranger learns that the address exists, never what is on it.
- Ruling 10: two test gaps are closed now, by Task 3's implementer: a preview right without staff (Task 3's minor 1), and the demo's refusal without --force (Task 2's minor). — One guards a permission, in the high care lane, and CLAUDE.md asks for permission cases to be covered. — If wrong: two tests too many.
- Ruling 11: the second portrait tag sits at 58% of the height, not the picture's 42%. — A 20-letter tag covered an eye, and the design says "the picture shows the layout, not exact sizes". — If wrong: one number in about_me.css.
- Ruling 12: if the newest job has nothing more to show, no job is open at first. — The design says "the first is open" and "a job with nothing more is a plain row"; opening the second instead would say that it matters more. — If wrong: one line in the template.
- Ruling 13: three of the review's minors are fixed now, by a fresh frontend-engineer: the intro in dark without JavaScript (2.7 to 1 on a phone), the jump test that can't fail, and long words in a job's title at 320 px. — Criteria 11 and 12 ask for dark, no script and 320 px. — If wrong: a few lines of CSS.
- Ruling 14: two portrait tags of 20 wide letters may overlap at 320 px. — It takes twenty W's; ordinary words of 20 letters don't. The owner sees it in the preview. — If wrong: the tags move under the portrait on small phones.
- Ruling 15: two additions beyond the plan stay, if the review agrees: each saved state of the form has its own address (after Back, Chromium put an older "Show this page" tick into the fresh form, and Save published a hidden page), and a save also locks the entry's row (or Task 7's hide command could be undone by a save under way). — Both keep "nothing goes public by accident". — If wrong: a few lines each.
- Ruling 16: fixed now, by a fresh backend-engineer: an account with only the "add" right could publish through the change address while there is no entry (minor 1), and the test of what the database would refuse also checks that the text is still there (minor 3). — A permission gap in the high care lane is not left open, however unlikely. — If wrong: a line and two checks.
- Ruling 17: a sign-in that runs out (two weeks after signing in) while the form is open can lose a newly added job. Recorded as a known limit, not fixed. — The fix would make every sign-in last longer each time the form is opened, which changes how safe the sign-in is; that is the owner's to decide. — If wrong: the owner loses one typed job; advice: sign in afresh before a long writing session.
- Ruling 18: after any refusal, each section, and each job, that holds something not saved yet is open: new entries and changed ones alike. — The expert's rule, plus the gap it named: "Copy anything new" must not point at text that is folded away. Django's `has_changed()` tells both. — If wrong: some sections stand open that needn't.
- Ruling 19: the limits stand under the three headings, in the expert's words. — If wrong: three short lines.
- Ruling 20: when the whole entry has gone, the message at the top of the page is enough, and the entries don't repeat it. — The same words under every entry help nobody. — If wrong: one more message.
- Ruling 21: three of the review's minor points go along with the fix, as they touch the same lines: the condition said once, the list's name as an option, one accessibility check of the form.
- Ruling 22: the to-do stays below, and "All three are right" sends the reader to it first, then to step 10. — Above the checks, somebody would rewrite their page before knowing that the restore is good, and lose it on swapping back. — If wrong: one line.
- Ruling 23: four of the review's small points go along, as they are about an emergency box: press Enter; what to do on "No such file" or "Permission denied"; what the form may say instead; what an undo leaves. And the test takes the site's messages from the code.
- Ruling 24: three small points of that re-review go into Task 8, as a commit of their own: the emergency box half-copied (a lone ">"), a new Pi's reader sent to step 10 although item 9 may say to leave it out, and the "Permission denied" test, which fails for the administrator account (root), as in some containers. — The guide is for bad nights, and a test must not fail for where it runs. — If wrong: three small edits.
- Ruling 25: docs/releases/about-me-page/decisions.md is written by me after the final review, not in Task 8, as that review adds rulings. — One complete record instead of two halves. — If wrong: nothing; it is there before the release check.
- Ruling 26: five of its small wording points go into the one fix wave after the final review: the new-Pi reader's exception first; the budget sentence that doesn't hold for /about/me; "None failed" names the 17 tests that weren't run; section 9's introduction; the homepage's main button without JavaScript. — They are about papers saying what is true. — If wrong: five lines.
- Ruling 27: all six of its minor points go into the one fix wave, with Ruling 26's five: a second guard on the "Show this page" tick after Back (autocomplete="off"); the two ways to lose typed text are written where the owner reads; the preview also for an account with only the right to change the entry; STAKEHOLDERS' line that goes stale; a pointer in the accessibility test; the search by hand also looks in pull requests closed without a merge (tried on a scratch copy: it reads 1 commit more, 749 instead of 748). — Each is a few lines, and the first and last guard the owner's privacy. — If wrong: a few lines each.
- Ruling 28: an account with only the right to change the About me entry gets the preview too. The design says "with the right to see the About me entry", and whoever may change it sees it in the form already. — If wrong: one condition.
- Ruling 29: everything that the final review set aside ("Declined to judge", 12 lines) stays set aside, for the reasons it gives. — The design, the plan or an earlier ruling settles each. — If wrong: a later change.
- Ruling 30: two deferred points go along, as their files are open anyway: the icon box in the test of what the database would refuse (Task 5), and the tick box's label in the restore guide's test (Task 7).
- Ruling 31: mended now, before the pull request, as conditions: an end date typed with a month was dropped by the browser, and the page then said "to now" (quality 1); the form warns what to do when a sign-in page appears (ease of use 1); a refused save says that nothing was saved, and whether visitors still see the page (ease of use 2); the guide's part 4 points to "untick first" (ease of use 3); the search by hand goes word by word, with and without accents (security 1); the plan points to the release plan's better check of the database's log (hosting 1); ADR-0031 names the site's own log too (hosting 3). — Each is a condition or guards a false statement in public. — If wrong: a few lines each.
- Ruling 32: mended along with them, though nobody made it a condition: the page prints whole, instead of blank below the opening (ease of use 4); "This field is required." and the stock words about numbers say what to write (quality 3, ease of use 6), as the design asks; .gitignore covers every SQLite file (security 4). — A hiring manager may save the page as a PDF, and the rest is a few words. — If wrong: a few lines each.
- Ruling 33: left for later: "open the form again" as a link (ease of use 5); where the mistake is, said at the top (6, first half); "characters" in place of "letters", and "Add a line" in an empty list (7); the hide box that also works on the older version, in the guide (hosting 2): the release plan and the pull request have it, and the guide's own goes away with an undo; two names of temporary folders in the plan review, which is kept word for word (security 5). — None misleads or loses anything. — If wrong: a later change of a few lines each.
- Ruling 34: the unasked changes in that round stay, if the second look agrees: a print rule for the coloured words and the big numbers on /about, wider number boxes (a phone showed "June 201"), and the phone test that centres each box before measuring. — The first two finish what was asked; the third keeps its limit. — If wrong: a few lines each.
- Ruling 35: one more sentence on the form, "Then check the tick box, and add any new job or line again.", and one in the guide's "Hide the About me page in a hurry" about a refused save. — Three of the four met the same gap: who hides the page with an ended sign-in and follows the form's advice leaves it public. — If wrong: two sentences.
- Ruling 36: left for later: pale grey text when printing with a dark setting; the home page's own print (landing.css), not tried; the technical message for a position above 32767; "delete" in place of "remove" for saved lines. — None loses or misleads. — If wrong: a few lines each.
- Ruling 37: the form's new sentence names the box, in the qa-engineer's own words, changed by me and not by an implementer. — "Check the tick box" can be read as "tick it", which would publish a hidden page. — If wrong: one sentence. Commit f5d3514; suite stopped on 4e4dff2 and started again on it.
- Ruling 38: a browser test of the football page that fails at times on a busy computer (`test_a_league_s_season_without_ratings_has_no_average`) stays as it is. — It fails on the live version too, this change doesn't touch it, and a test isn't made more patient in passing. — If wrong: a check on the pull request has to be run again.

## Deferred minors

Word for word. None of them stops the release. Four were mended later, and say so at the end.

- Task 1: minor (deferred): a four-digit year too far off, such as 2220, is told to "use all four digits". The plan fixes the wording and its test.
- Task 2: minor (deferred): the "somebody else's text" refusal is tested only with --force, not with DEBUG on and no --force. _(Fixed since: Ruling 10.)_
- Task 3: minor (deferred): the sitemap's alert doesn't say which page failed ("address not known"); it does name the file and line.
- Task 4: minor (deferred): grey text at the tinted edge of a card or job row could fall to about 3.8 in dark and 4.2 in light (4.5 wanted) if that row lay on the strongest glow; only on a page with very little text above it. /about has the same cards.
- Task 4: minor (deferred): at 320 px a word of about 18 letters in a job's title breaks without a hyphen. _(Fixed since: Ruling 13.)_
- Task 5: minor (deferred): in the test of what the database would refuse, the icon box is left out of the check in all five cases, not only in the one that sends a wrong icon. _(Fixed since: Ruling 30.)_
- Task 6: minor (deferred): a job ticked for deletion and then folded is marked only by a line through its title, which a screen reader doesn't tell.
- Task 6: minor (deferred): after a refusal, a job's title can disagree with its box (a role that is too long keeps the old title); the entry is open, with its message.
- Task 6: minor (deferred): on an older copy, How I work opens with all its cards and nothing marks which one is new; only jobs show that, by being open.
- Task 7: minor (deferred): tests/test_restore_guide.py: `_manage` repeats the `manage` helper inside the `ready` fixture.
- Task 7: minor (deferred): the tick box's label is typed by hand in tests/test_restore_guide.py, so a new label there wouldn't make it fail. _(Fixed since: Ruling 30.)_
- Task 8: minor (deferred): 48 warnings in the full run come from Dagster's own package, in tests that this branch doesn't touch.
- Final fix wave: minor (deferred): in step 8 of the restore guide, "It ends by sending you to step 10" isn't true for a reader who comes from "After losing the Pi"; the part's last line sends them to item 9.
- Final fix wave: minor (deferred): ADR-0022 and lighthouserc.cjs say that the sizes were first set "a sixth to a quarter above" what each page weighed; /about/me took the budget of /about. The 3% of room is stated right.

## What the final review set aside

Word for word. Ruling 29 is about these.

- `/about` fails for somebody signed in while the database is stopped: there before this build, on the list of work put off, and criterion 10 is about visitors.
- "A short break" also while the page is hidden: the design asks for it (Ruling 9).
- A database that hangs instead of stopping: the plan chose no time limit.
- New lines, cards and interests start at position 0, so they go to the top: the design follows how leagues work.
- "Only you can see this" is also shown to other staff with the right: there is one owner.
- Emoji count as several letters, and right-to-left text has no direction mark: both are stored and shown safely; the site is in English.
- An intro that is one unbroken word of over 155 letters gives the description "…": nobody writes that.
- Links with a user name in them, or to `localhost`, are accepted: only the owner types them, and they stay `https`.
- Unusual pasted bullets such as "◦" stay in the text: the plan names four.
- The list template is pinned to Django's own by a fingerprint: a deliberate alarm.
- Reading comfort, and the look beside the approved picture: the task reviews and the owner's preview cover it.
- Postgres 17, Playwright's newest browser and the 17 real-store tests: not run here; the pull request's checks cover the first two (Rulings 3 and 4).
