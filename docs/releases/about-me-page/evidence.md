# About me page: evidence for the release check

The release check of 1 January 2027, for [the About me page](../../superpowers/specs/2027-01-01-about-me-page-design.md), in the high care lane.

**In short:** nobody blocked the release. All 18 criteria are met. The check found one real fault, which was mended: an end date typed with a month was lost, and the page then said "to now". The conditions that are left can only be met by the owner, or once the pull request is open. Nothing was tried on the real Pi, on a real phone, or in Safari or Firefox.

## The tests

**Version tested:** `f5d3514`, on 1 January 2027 from 20:26 to 20:43 UTC, and two commands again until 21:03. After it, only papers in this folder changed.

| Command                             | Result                                                                                                                                                                                   |
| ----------------------------------- | ---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `make coverage`                     | `1544 passed, 176 skipped, 48 warnings in 602.74s`. 96% of the code is covered. The skipped ones need a browser, a file store or a site without the pipeline                             |
| `make test-e2e`                     | `158 passed in 254.05s`, in a real browser (Chromium). **That is the second try:** see the first note                                                                                    |
| `make test-site`                    | `365 passed, 2 skipped in 51.94s`: the site as the web service runs it, without the pipeline's packages                                                                                  |
| `make test-js`                      | 76 passed, 0 failed                                                                                                                                                                      |
| `make typecheck`                    | `Success: no issues found in 188 source files`                                                                                                                                           |
| `uv run pre-commit run --all-files` | All passed, on the second try: see the first note                                                                                                                                        |
| `make lighthouse`                   | Passed: the homepage, `/data`, `/about` and `/about/me` are within their speed limits                                                                                                    |
| `make test-store`                   | **Not run:** it needs a program that isn't on this computer. These are 17 tests of the store for the football files, which this page doesn't touch. GitHub runs them on the pull request |
| `make dbt-checks`                   | **Not run:** this change has no football models. GitHub runs it on the pull request                                                                                                      |

Four notes:

- **The first try of this last run wasn't clean.** Two browser tests of the football page failed, `2 failed, 156 passed`: a page took more than five seconds to load once, and the next test fell with it. The version that is live today does it too: run 36 times on a busy computer, the same test failed once on `cbd070b` and three times on this one, which is too few to tell the two apart. In those runs, it was each time the first page that a freshly started browser opened. It can happen in GitHub's checks too: then run the check again once, as the release plan says. The other command, `pre-commit`, failed as the lead edited a paper while it ran.
- The tests ran on Postgres 16 and on a browser that is one version older than the one the project names. The live site has Postgres 17. GitHub's checks use 17 and the newer browser, so **they have to be green before the merge**.
- The 48 warnings come from Dagster's own package, in tests that this change doesn't touch.
- The same commands also passed on `b96ee80`, the version that the reviewers saw first (1539 and 154 tests), and on `b82a03b`, the version of their second look (1544 and 158 tests). Since then, only a few sentences and their tests have changed.

## The criteria

The numbers are those of [the design](../../superpowers/specs/2027-01-01-about-me-page-design.md#how-we-know-that-it-works). Each was tested twice: by the automatic tests named here, and again by the qa-engineer, by hand or with tests of their own. Their proof is in [their report](#qa-engineer-first-look-b96ee80). The tests are in `beara_bones/home/tests/`, and those marked "browser" in `beara_bones/e2e/test_about_me.py`.

| #   | What must be true                                                                                 | Result                | Proof                                                                                                                                                                                                                             | How you can check it                                                                           |
| --- | ------------------------------------------------------------------------------------------------- | --------------------- | --------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | ---------------------------------------------------------------------------------------------- |
| 1   | Hidden or empty: a visitor sees no trace of the page                                              | Met                   | `test_while_hidden_visitors_see_no_trace`, `test_a_hidden_page_answers_as_an_address_that_does_not_exist`, `test_without_an_entry_nobody_finds_a_page`                                                                            | With the box unticked, open `/about/me` in a private window: "This page wandered off."         |
| 2   | Shown: the switch on both pages, "About" marked in the menu, the page in the sitemap              | Met                   | `test_shown_everybody_gets_both_halves`                                                                                                                                                                                           | Tick the box, save, then open `/about` in a private window                                     |
| 3   | Everything appears in its place, and empty sections are gone                                      | Met                   | `test_every_box_is_in_its_place`, `test_an_empty_section_leaves_nothing`, `test_a_name_and_a_bold_line_are_enough`                                                                                                                | Fill in only a name and a bold line, and press "View saved page"                               |
| 4   | Jobs and courses are in the right order, with the right years                                     | Met                   | `test_order_and_years`, `test_years_read_as_the_design_says`, `test_what_goes_on_comes_first_and_no_years_comes_last`                                                                                                             | Add two jobs with an empty "To", and look at the saved page                                    |
| 5   | Only the owner, or staff with the right, can preview                                              | Met                   | `test_only_staff_with_the_right_can_preview`, `test_a_hidden_page_is_missing_to_accounts_without_the_right`                                                                                                                       | Open the hidden page signed in, then in a private window                                       |
| 6   | The form refuses what it should, says what to do, and keeps what was typed                        | Met, **after a mend** | `test_what_the_form_refuses`, `test_mistyped_years_are_refused`, `test_anything_else_is_refused`. Since the mend also `test_an_end_date_with_a_month_is_refused_and_kept` (browser)                                               | Type `June 2018` as the year a job ended, and save: it says "Use only the year, such as 2018." |
| 7   | Typed code appears as text                                                                        | Met                   | `test_typed_code_is_text`                                                                                                                                                                                                         | Type `<b>hello</b>` in the intro, and look at the saved page                                   |
| 8   | "Updated" moves only with Right now, or with "Still true today"                                   | Met                   | `test_updated_moves_only_with_right_now`                                                                                                                                                                                          | Change a job, save, and see that the month stays. You need an older month to see it            |
| 9   | Each save says whether visitors can see the result                                                | Met                   | `test_each_save_stays_on_the_form_and_says_who_can_see_it`. Since the mend, a refused save says it too: `test_a_refused_save_says_what_visitors_see`                                                                              | Save once with the box ticked, and once without                                                |
| 10  | With the database stopped, `/about` and the sitemap open, and `/about/me` asks to try again later | Met                   | `test_a_stopped_database_takes_down_only_the_page_itself`                                                                                                                                                                         | Not safe to try on the live site. The green checks on the pull request include this test       |
| 11  | The page works at three widths, in light and dark, with a keyboard alone and without JavaScript   | Met                   | `test_about_me_fits_and_passes_the_accessibility_check_at_1280`, `…_390`, `…_320`, the same three for `/about`, `test_with_a_keyboard_alone`, `test_without_javascript` (browser)                                                 | Open the page on your phone. On a computer, go through it with the Tab key                     |
| 12  | The coloured words and the intro can be read, also on the strongest glows                         | Met                   | `test_coloured_words_can_be_read_on_the_glows`, `test_small_text_can_be_read_on_the_glows`. The qa-engineer worked it out again: 3.02 at the lowest for the words, where 3 is needed, and 5.35 for the intro, where 4.5 is needed | Look at the top of both pages on a phone, in light and in dark                                 |
| 13  | `/about/me` and the other pages are within their speed limits                                     | Met                   | `make lighthouse`. `/about/me` weighs about 122 KB of its 125                                                                                                                                                                     | The "lighthouse" check on the pull request                                                     |
| 14  | The form can be filled in on a phone                                                              | Met                   | `test_the_whole_form_can_be_filled_in_on_a_phone` (browser)                                                                                                                                                                       | Fill in one job on your own phone                                                              |
| 15  | A shared link shows the portrait, and other pages show what they do today                         | Met                   | `test_a_shared_link_shows_the_portrait`                                                                                                                                                                                           | Once it is live, paste the link into a chat with yourself                                      |
| 16  | The admin's history holds nothing that was typed                                                  | Met                   | `test_the_history_holds_nothing_typed`, `test_saving_writes_nothing_typed_to_the_log`                                                                                                                                             | Press "History" on the form: it says "Job 8", never a name                                     |
| 17  | The demo command refuses on the live site, and never writes over anybody else                     | Met                   | `test_it_refuses_where_debug_is_off`, `test_even_forced_it_never_writes_over_anybody_else`                                                                                                                                        | Don't run it on the live site. The green checks on the pull request include these tests        |
| 18  | The database change only creates tables                                                           | Met                   | `test_the_database_change_only_creates_tables`                                                                                                                                                                                    | In the pull request, `0003_about_me.py` holds only "CreateModel"                               |

**By hand:** the owner's own search for their surname and employers hasn't been done. It is step 1 of [the release plan](deployment-plan.md#a-before-the-merge), and nobody else can do it.

## What the check found, and what was mended

All four reviewers passed the first version with conditions. These were mended in `c23e839`, `b82a03b`, `4e4dff2` and `f5d3514`, and the reviewers looked again:

- **An end date typed with a month was lost.** Somebody who typed "June 2018" got "Saved", and the public page said that they still work there. The form now refuses it, says what to type, and keeps what was typed.
- **A sign-in that runs out while you write.** Signing in on the page that appears opens the form without the new text. The form now says what to do instead, and what to look at before saving again. The last change of its words, in `f5d3514`, is the qa-engineer's own sentence. The qa-engineer, the platform-engineer and the ux-expert had passed the version just before it, and the platform-engineer this one too.
- **A refused save didn't say so.** With a mistake in another box, unticking "Show this page" hides nothing. The form now says "Nothing was saved. Visitors still see the page as it was."
- **On paper, and as a PDF, most of the page was blank.** Both About pages now print whole.
- **The guide:** going back to an older version now first sends you to the steps that hide the page.
- **The search by hand** could miss a name that is split over two lines or has an accent. The plan now says how to search.
- **The check of the database's log** could say that all is well when it isn't. The release plan has a better one.

What was left for later is in [decisions.md](decisions.md), Rulings 33, 36 and 38.

## Conditions that are left

| Who set it                              | What must be done                                                               | When                                         |
| --------------------------------------- | ------------------------------------------------------------------------------- | -------------------------------------------- |
| security-reviewer                       | The owner searches the history for their surname and employers                  | Before the merge: step 1 of the release plan |
| platform-engineer                       | All of GitHub's checks are green on the final version                           | Before the merge: step 5                     |
| platform-engineer                       | The pull request's text holds the release plan's steps, with its hide box       | When the pull request is opened              |
| security-reviewer and platform-engineer | The log check on the Pi says `QUIET`, and nobody unexpected has a staff account | Before the first real words: steps 10 and 11 |

## Not checked

Gathered from all the reports:

- **The real Pi and the live site:** their settings, accounts, logs, services and backups, how long the release takes there, and the command that hides the page in a hurry.
- **A real phone, Safari and Firefox.** The testers used Chromium, with screens the size of a phone. Step 14 of the release plan has the owner try the form, and the Back button, on their own phone.
- **Postgres 17, the newest test browser and the 17 tests of the file store,** until the pull request is open.
- **The owner's surname and employers in the project's history.** Only the owner knows the words, and shouldn't tell them.
- **A screen reader in use.** Only the automatic accessibility check ran.
- **A real printer,** and the homepage on paper, which probably comes out partly blank as the About pages did.
- **How a real chat app or search engine shows the link,** and real Telegram messages.
- **GitHub's buttons,** and going back on the Pi after another release has been merged on top.
- **Whether the owner's real backups can be restored,** and where the 04:00 backup goes.
- **Why that football test is slow at times,** beyond what the first note says.
- **A database that hangs** instead of stopping, and saving the form while the database is stopped.
- **Known problems in the packages that the site uses.** This release adds and changes none.

## Needs a human

- **You: the search by hand,** and the two checks before the first real words (see the conditions above).
- **You: who else has an administrator's account?** Anybody with the right to this page can read a hidden draft. Step 11 of the release plan shows where to look.
- **You: a second step at sign-in,** such as a code from a phone. A password alone opens the admin, and from this release it can publish words in your name. It is on [the project map's](../../PROJECT_MAP.md) list of work put off, and the security-reviewer sees this page as a reason to do it sooner.
- **You: one point of the security-reviewer about your own details.** The lead puts it to you in the conversation, not here.
- **You: where does the 04:00 backup go, and for how long?** It may hold the text of this page.
- **Somebody qualified,** only if your text describes other people or an employer's confidential work.
- **Three real people,** before the page is shown, as the design already plans. Ten seconds each: who is this, and what do they do? The ux-expert also asks you to notice:
  1. Can you find the form on your own phone, and hide the page without the guide?
  2. Does anybody look for a way to contact you, or for a CV to keep?
  3. Do they notice "About the site | About me", and do they open the closed jobs?
  4. Does your real opening fit? A long name and role push the bold line down on a small phone.

## The verdicts, word for word

Only the size of the headings was changed, to fit this page, one path to a file was shortened, and one finding was left out, where it says so.

### qa-engineer, first look (`b96ee80`)

#### Release check: the About me page, tested by QA

Checked on 1 January 2027, on branch `about-me-page` at `b96ee80`, against `main` at `cbd070b`. I used a private copy of the site with a made-up person, mostly served the way the live site is.

##### 1. Verdict: PASS WITH CONDITIONS

All 18 criteria are met as written. I tried hard to break the page, and found one fault that should be mended.

**The condition: mend finding 1 before the pull request is merged.** If you type an end date with a month, such as "June 2018", the form throws it away without a word. It says "Saved", and the public page then says that you still work there. It isn't a BLOCK because the page starts hidden, no criterion names this case, and you can see the mistake if you look. But it puts a false statement about a job on a public page, and the design promises that "nothing is cut without a word".

##### 2. The criteria

| #                                            | Result                                                        | My proof                                                                                                                                                                                                                                                                                                                                                                         | How you can check it                                                                                                |
| -------------------------------------------- | ------------------------------------------------------------- | -------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------- |
| 1. Hidden: no trace                          | Met                                                           | I ran the old and new versions side by side. Apart from colours, `/about` differed only by blank lines and the version number in the footer. The sitemap was identical. `/about/me` answered exactly as a made-up address did, for five kinds of request. I also tried it with a saved but unticked entry; the "nothing filled in" case rests on the automatic test, which I ran | With the box unticked, open `/about/me` in a private window: "This page wandered off."                              |
| 2. Shown: switch, menu, sitemap              | Met                                                           | Both pages had the switch with the right half marked, and "About" marked in the menu. The sitemap had the page                                                                                                                                                                                                                                                                   | Tick the box, save, then open `/about` in a private window                                                          |
| 3. Everything in its place, empty parts gone | Met                                                           | I filled in every kind of box in a browser and read the page back. With a name, a bold line and a short intro there were no empty headings, and it looked finished. With no jobs, the Experience section and its button went. "Say hi" appeared once a contact address was set. Name and bold line alone: automatic test, which I ran                                            | Fill in only a name and a bold line, and preview                                                                    |
| 4. Order and years                           | Met                                                           | Two current jobs came first, the later start on top. Courses showed "2025 to now", "2019", "2003 to 2006" and no years, in that order. But see finding 1 for what happens to a date with a month                                                                                                                                                                                 | Add two jobs with an empty "To", and preview                                                                        |
| 5. Who can preview                           | Met                                                           | I tried seven kinds of visitor and account. Only the owner and staff with the right saw the page and its "Only you can see this page" line                                                                                                                                                                                                                                       | Open the hidden page signed in, then in a private window                                                            |
| 6. What the form refuses                     | Met for every case it lists; see finding 1 for one it doesn't | I tried 26 entries in a browser. 25 were refused, with nothing saved and the typed text I checked still there. The other was a good link with spaces round it, which was rightly accepted. The browser hides "Add another card" at three; I forced a fourth, and it was refused                                                                                                  | Type `http://example.com` as a card's link, and save                                                                |
| 7. Typed code is text                        | Met                                                           | Script, bold and template code showed as typed. Nothing ran                                                                                                                                                                                                                                                                                                                      | Type `<b>hello</b>` in the intro, and preview                                                                       |
| 8. "Updated"                                 | Met                                                           | It stayed when I changed nothing, the intro, a job or a card. It moved when I changed, reordered, added or deleted a line, and with "Still true today"                                                                                                                                                                                                                           | Change a job, save, and see that the month stays. You need an older month to see it                                 |
| 9. Each save says who can see it             | Met                                                           | Both messages appeared, and each matched what a visitor got                                                                                                                                                                                                                                                                                                                      | Save once with the box ticked and once without                                                                      |
| 10. Database stopped                         | Met                                                           | `/about` and the sitemap opened. `/about/me` gave the "short break" page, with the code for "try again later" and a working link to `/about`                                                                                                                                                                                                                                     | You can't do this safely on the live site. Ask to see the test "a stopped database takes down only the page itself" |
| 11. Sizes, themes, keyboard, no JavaScript   | Met                                                           | At 1280, 390 and 320 pixels, in light and dark, nothing left the screen and the accessibility check found nothing. It can't judge text on the glows, so I measured that for criterion 12. Every link and job could be reached by keyboard, with a visible outline. Without JavaScript every section showed and jobs opened                                                       | Open the page on your phone, then press Tab through it on a computer                                                |
| 12. Readable colours                         | Met                                                           | My own sum for the strongest glows gave 3.18 (light) and 3.02 (dark) for the coloured words, where 3 is needed. The intro gave 5.91 and 5.35, where 4.5 is needed. Measured on the page as drawn, the lowest were 3.44 and 7.55                                                                                                                                                  | Look at the top of both pages on a phone, in light and dark                                                         |
| 13. Speed limits                             | Met                                                           | I ran the speed check myself. `/about/me` weighed about 122 KB of its 125. The other three pages passed too                                                                                                                                                                                                                                                                      | See the "lighthouse" check on the pull request                                                                      |
| 14. The form on a phone                      | Met                                                           | I filled in the whole form at 390 pixels. Nothing scrolled sideways or left the screen                                                                                                                                                                                                                                                                                           | Fill in one job on your own phone                                                                                   |
| 15. Link previews                            | Met                                                           | The preview details point to the portrait, 1200 by 630. Those of five other pages are the same as before                                                                                                                                                                                                                                                                         | Once live, paste the link into a chat with yourself                                                                 |
| 16. History holds nothing typed              | Met                                                           | I added, changed and deleted a job with a tell-tale word. Afterwards it was nowhere in the history, the server logs or the whole database                                                                                                                                                                                                                                        | Press "History" on the form: it says "Job 8", never a name                                                          |
| 17. Demo command refuses                     | Met                                                           | On the live site's kind of settings it refused. Forced, it refused to write over another name, an entry without a name, and "Robin Sample" with a space after it                                                                                                                                                                                                                 | Ask to see the demo command's tests. Don't run it on the live site                                                  |
| 18. Database change only creates tables      | Met                                                           | I read what it does: it creates six tables, with their indexes and the links between them. The old version ran beside them                                                                                                                                                                                                                                                       | See the "Add the six tables" file in the pull request                                                               |

**Do the tests notice a fault?** I broke a temporary copy in five ways: showing the hidden page, putting job names in the history, making `/about` need the database, accepting `http` links, and using paler colours. The tests failed each time.

**The guide's changes.** I ran the command that hides the page in a hurry. It answered `1`, and a visitor then got "This page wandered off.", as the guide says.

**Tests I ran:** 200 for the page, the form, the colours and the restore guide, and 20 in a browser. All passed.

##### 3. Findings, most serious first

**1. An end date typed with a month is lost, and the page says you still work there. Mend before merging.**

- **What I did:** on a computer, I opened a job that ended in 2018, emptied "To", typed `June 2018` and pressed Save.
- **What happened:** the box is for numbers only, so it dropped most of the letters. In the same way, `June 2022` was left as `e2022`. The browser then sent nothing at all, and the form takes an empty "To" as "now". It said "Saved. Visitors can see this now." The public page changed from "2015 to 2018" to "2015 to now". `Dec 2014` and `2022-` did the same. A course can lose its years in the same way.
- **What should have happened:** the form refuses, says to use a year such as 2018, and keeps what was typed.
- **Who it affects:** you, when typing on a computer. A phone's number keypad makes it less likely. Visitors, such as a hiring manager, would read a false date.
- **Likely mend:** make the year boxes ordinary text boxes that still bring up the number keypad. I tried a text box in my copy, and the form then refused with "Enter a whole number." It needs a test in a real browser, as the tests today send the form without one and can't see this.

**2. A new job can be lost if your sign-in runs out, or if you leave the form and come back. Known limit, already recorded.**

- **What I did:** I typed a new job, let the sign-in run out and pressed Save. Separately, I typed a new job, opened another page and pressed Back.
- **What happened:** the new job was gone both times. The intro could be recovered with Back.
- **What should have happened:** ideally, nothing typed is lost. It is your decision, in ruling 17. Until then, sign in afresh before a long session, save often, and keep your own copy of the text.

**3. A few messages don't say what to write. Small.**

- **What I did:** I left a job's role empty, emptied a position, and typed a position of -3.
- **What happened:** "This field is required." twice, and "Ensure this value is greater than or equal to 0."
- **What should have happened:** the design asks each message to say what to write instead. They do stand beside the right box, and nothing is saved.

**Not new:** with the database stopped, `/about` fails for somebody who is signed in. The version before does the same, and visitors aren't affected.

##### 4. What I didn't check

- **Safari, Firefox and a real phone.** I had only Chromium, with phone-sized screens. Try the form on your own phone. Firefox may handle finding 1 differently.
- **The live site and the Pi.** That includes the emergency command there.
- **A full restore by hand.** I relied on the tests that type the guide's commands, which passed.
- **The whole test suite.** I ran the parts for this work, as several testers shared the computer. I read the saved output for this version: 1,539 passed and 172 were skipped. The browser tests are among the skipped; they were run separately, and 154 passed.
- **The live site's database version (17).** I had 16. The pull request's checks use 17.
- **How a real chat app or Google shows the link.**
- **A screen reader in use.** I ran only the automatic check.
- **Your real details in the project's history.** Only you know the words to search for. Do that search before merging.
- **Whether a stranger knows within seconds who you are.** That is the test with three people, on your own text.

My private copy is stopped, and I changed nothing in the project.

### qa-engineer, second look (`b82a03b`)

#### Second look, at `b82a03b`

**Is the condition met? Yes. Verdict now: PASS.**

**What I tried and saw, in Chromium**

- **Finding 1 is mended.** I typed months and other words, such as "June 2018", "2022-" and "now", into From and To, for jobs and courses, at computer and phone size. Each was refused with "Use only the year, such as 2018." The words stayed in the box, nothing was saved, and the public page kept its years. Good years saved and showed correctly, and an empty To on a job still means now.
- **Finding 3 is mended.** An empty role now says "Fill this in, or remove this job." A position of -3 says "Use a whole number, 0 or higher."
- **Criterion 6:** I repeated my first round of refusals. All still hold.
- **Criterion 9:** each save still says who can see it. A refused save now says "Nothing was saved", and whether visitors still see the page. That was right each time.
- **Criterion 11:** both pages passed again at three widths, in light and dark. `/about/me` also passed with a keyboard and without JavaScript.
- **Criterion 14:** at 390 and 320 pixels, nothing on the form was out of reach.
- **Tests:** 81 form, page and colour tests and 24 browser tests passed.

**The changed browser test still proves what it did.** The old version fails on the new form only because one box ended about a pixel below the screen. I made boxes too wide, then covered part of the screen: the new version failed both times.

**New, both small**

1. **The form's sign-in advice leaves something out.** I followed it after adding a job. My changed intro came back, but the added job didn't, and Save then said "Saved". The form should say that added entries don't come back. It does advise keeping a copy.
2. **A position of 99999** still gets a technical message: "Ensure this value is less than or equal to 32767."

**Not checked:** Safari, Firefox, a real phone, the live site, the speed limits again, the whole test suite, and the papers beyond reading what changed.

My copy is stopped, and I changed nothing in the project.

### qa-engineer, last word (`4e4dff2`)

#### Third look, at `4e4dff2`

**Point 1 is answered, and my verdict is the same: PASS.** I read the change and ran the two tests of this advice; both passed. I didn't open a copy.

**One wording to mend, small:** "check the tick box" can also be read as "tick it". On a hidden page, that would make it public. Clearer: "Then make sure that 'Show this page to visitors' is as you want it, and add any new job or line again."

**Point 2:** I agree with leaving it for later. Nobody needs a position above 32767, and nothing is lost.

### security-reviewer, first look (`b96ee80`)

#### Security and privacy check: the About me page

Checked on 1 January 2027, branch `about-me-page` at `b96ee80`, against `main` at `cbd070b`. "Tried" means I ran it on a private copy with the made-up person. "Read" means it comes from the code or the papers. File paths start at the top of the repository.

##### 1. VERDICT: PASS WITH CONDITIONS

I found no way for a visitor, or for an account without the right, to see or change the page while it is hidden. Code typed into the form never ran. No typed text reached a log in my tests. The code needs no change before release.

Both conditions are steps for the owner, because only the owner can do them:

1. **Before the merge:** search the project's history for your surname and employers, with the better instructions in finding 1.
2. **Before typing any real text:** run the database log check on the Pi that is at the end of the build plan. Good is `none` and `-1`. Put this step in the deployment plan and in the pull request's text, because an undo removes the build plan.

##### 2. FINDINGS, most serious first

###### 1. The search for private details can give a false all-clear (condition)

- **Where:** "By hand, before the pull request is merged", in `docs/superpowers/plans/2027-01-01-about-me-page.md`.
- **The weakness (tried on a scratch project, with made-up words):** the command looks at one line at a time, and for exactly what you type.
  - A two-word employer that was split over two lines gave `0`, although it was there. Commit messages are wrapped at about 72 letters, so this can happen.
  - A surname typed without its accent gave `0`, although the accented form was there.
- **What could happen:** you read `0` as "my details aren't on GitHub" when they are. The branch is already on GitHub, so this search finds a leak; it can't prevent one.
- **How sure:** certain about the gap. I have no sign that a detail has leaked. I read or searched the text of every commit on the branch and saw only made-up people and companies. But I don't know your surname or employers, so I can't rule it out.
- **Fix:** add two sentences to the plan. "Search for one distinctive word at a time, not a whole name. If a word has an accent, search with and without it."

###### 2. A stolen password now lets somebody publish in the owner's name (not a condition)

- **Where:** the admin's sign-in, which this release doesn't change.
- **The weakness:** a password alone opens the admin. Five wrong tries lock that name for 15 minutes, but only from the same internet address (tried). Somebody with many addresses gets five tries from each.
- **What could happen:** until now, an intruder could change football settings and accounts. From this release they could also read a hidden draft, or publish false words about the owner's career.
- **How sure:** certain that there is no second step. How likely an attack is, I can't say.
- **Fix:** use a long password that you use nowhere else. Then decide on a second step, such as a code from a phone. It is already on the project map's list of work put off, and this page is a reason to do it sooner.

###### 3. _(Left out)_

_The lead put this finding to the owner in the conversation, as it is about the owner's own details and this paper is public. It is no weakness of the page, and it isn't a condition._

###### 4. Only one exact database file is kept out of git (small)

- **Where:** `.gitignore`, the new line for `beara_bones/db.sqlite3`.
- **The weakness (tried):** a copy such as `db.sqlite3.bak`, the temporary file beside it, and a database file in the top folder aren't covered.
- **What could happen:** a careless "add everything" could publish a local copy of a database. None is in git today.
- **Fix:** change the line to `*.sqlite3*`.

###### 5. Two temporary folder names are in a public paper (cosmetic)

- **Where:** `docs/releases/about-me-page/plan-review.md`, lines 220 and 327.
- **What could happen:** nothing that I can see. They name a scratch folder on the computer used for the build.
- **Fix:** replace both with "a temporary folder". An older release's paper, `docs/releases/no-lost-data/evidence.md`, has the same kind of line.

###### Known limits that I agree with

- While the database is stopped, `/about/me` says "a short break" even if the page is hidden. That gives away only an address that is already public.
- If the database refuses a save for a reason nobody foresaw, its log can hold what was typed. I couldn't make that happen.
- Backups, search engines and web archives can keep words after they are taken down. The papers say so.

##### 3. WHAT I TRIED THAT HELD

**Who can see it**

- With settings like the live site's, a hidden page gave the same answer as an address that doesn't exist, for eight kinds of request. I left only the page's length out of the comparison.
- `/about` and the sitemap didn't mention the hidden page.
- I tried seven accounts besides the full administrator. Only administrators' accounts with the right to view or change the page got the preview. An account with that right but no access to the admin got "not found".
- After signing out, the Back button didn't bring the preview back.

**Who can change it**

- Accounts without the right to change the page couldn't save it through any of the form's addresses, whether or not an entry existed.
- An account that could change the page, but not its jobs, couldn't add, change or delete a job.
- A save without the form's security token, or sent from another website, was refused.

**What is typed**

- Code in the text boxes appeared as text on the page and in the form. In a real browser, none of it ran.
- Links that run code, and disguised links to other sites, were refused. The odd ones that were accepted stay on this site or are ordinary `https` links.
- I sent 645 broken values to 43 boxes, starting from a valid form. None caused an error page, and none of the marked text appeared in the site's or the database's log. An earlier, longer run agreed, but many of its saves were refused for another reason, so I don't count it.
- The admin's history held names such as "Work card 4" and the names of boxes, never the words.

**Staying hidden**

- These didn't show the page again: an older window with the tick on, the Back button, and sending an old save again.
- I hid the page while eight saves with the tick on were under way, six times over. It stayed hidden each time.
- Ten first saves at the same moment made one entry and one job.

**The guide and the demo command**

- The Python line in "Hide the About me page in a hurry" hid the page. The restore guide's database commands hid it and signed everybody out.
- The demo command refused with the live site's kind of settings. When forced, it refused to write over somebody else's text.

**With the database out of reach**

- `/about` and the sitemap opened for a visitor. `/about/me` asked them to try again later. None of these pages showed technical details.
- `/about` still fails for somebody who is signed in. That is on the project map's list.

**The branch's history and parts**

- I saw no passwords, keys, phone numbers or internet addresses of computers.
- I looked at every version of the three pictures. They show only the made-up person, the cartoon portrait and the site itself, and hold no hidden information.
- The release adds no packages and doesn't change GitHub's automatic checks.

**Load**

- `/about` now asks the database one question, and `/about/me` six. Neither was noticeably slower than the homepage, so I see no need for a limit.

##### 4. NEEDS A HUMAN, AND NOT CHECKED

**Needs a human**

- **The owner:** both conditions above, and the decision about a second step at sign-in.
- **The owner:** does anybody else have an administrator's account on the live site? Anybody with the right to this page can read the hidden draft.
- **The owner:** where does the 04:00 backup go, and for how long? It may hold the text of this page, and the project doesn't know.
- **Somebody qualified,** only if the text describes other people or an employer's confidential work. The reminder above the form is good, but it isn't legal advice.

**Not checked**

- The live site and the Pi: their real settings, accounts, logs and backups.
- Your surname and employers, which I don't know and shouldn't be told.
- The text of pull requests, and pictures from before this branch.
- Known faults in the packages already in use. That check needs the internet, and I was asked to download nothing.
- Postgres 17, which the live site has. I used 16.
- Safari, Firefox and a real phone. Try hiding the page and pressing Back on your own phone.
- A whole restore from start to finish. I ran only the commands that concern this page.
- A database that hangs instead of stopping.

I changed nothing in the repository, and my private copy of the site is stopped.

### security-reviewer, second look (`b82a03b`)

#### Second look, on `b82a03b`

**VERDICT: PASS WITH CONDITIONS.** The new code needs no change. Both conditions are still the owner's:

1. **Before the merge:** search the history for your surname and employers.
2. **Before typing real text:** run the log check from the release plan on the Pi. It should say `QUIET`.

##### What I tried and saw

- **Number boxes.** I sent 22 kinds of code and broken values to each of the seven kinds of number box.
  - 126 tries were refused: nothing changed, and what was typed was shown again as text.
  - 28 were accepted, all harmless ways to write 2018.
  - There were no error pages, and no marked text in either log.
  - In a real browser, none of the code ran.
- **"Visitors still see the page as it was."** It was true in all eight cases, compared each time with what a visitor got. They included a tick just changed, an older copy of the form, and a page hidden meanwhile.
  - Only the person whose save was refused sees it, once. Accounts that may not save got "forbidden" without that line.
  - It is true when the answer is sent. A tab left open can go out of date.
- **Finding 1, the search:** right in the build plan. On a scratch project, single words and the accented form were found.
- **Finding 4, database files:** right. Copies, side files and the top folder are covered, and no file already in git is affected.
- **Finding 5:** I agree with leaving it. It does no harm.

##### New

**The release plan lacks part of the search advice (small).** The owner will follow `docs/releases/about-me-page/deployment-plan.md`, still an uncommitted draft when I read it. It says to type one word, but not to choose a distinctive one, nor to search with and without an accent. A surname with an accent could give a false `0`. **Fix:** copy the two sentences from the build plan before the owner starts.

Its log check is better than the old one: it noticed a setting made for one database alone.

##### Not checked

- The live site, the Pi, Postgres 17, Safari, Firefox and a real phone.
- The rest of the draft release plan, the print styles, and the new advice about signing in from another tab.
- The full test suite, as you asked.

I changed nothing in the project. My copy is stopped.

### platform-engineer, first look (`b96ee80`)

#### Release check: running and undoing the About me page

Checked: branch `about-me-page` at `b96ee80`, against the main branch at `cbd070b`, on 1 January 2027.

The release plan is written: `docs/releases/about-me-page/deployment-plan.md`. It is not committed, and no other project file was changed.

##### VERDICT: PASS WITH CONDITIONS

The release can go live on its own, and it can be undone. I released it, undid it and brought it back on a private copy, and no typed words were lost. I found nothing that should stop it.

**Conditions:**

1. **All of GitHub's checks are green on the final version.** They will be the first run on the live site's database version (17), on the newest test browser, and of the 17 tests that need a real file store.
2. **The pull request's text holds the steps of the release plan, including its "hide box",** before the merge. An undo takes the plan out of the project.
3. **No real words are typed until step 10 of the release plan says `QUIET`** (finding 1).
4. **If anything but papers changes after `b96ee80`,** this check is done again for that part.

##### FINDINGS, most serious first

**1. The planned check for "does the database write down what I type?" can give a false all-clear.**

- **What would happen:** the build plan asks the database as its administrator. A setting can also apply to the site's own database only, and that question doesn't see it. The owner would read "all good" while each save was copied into a log on the Pi.
- **How to see it:** on a test copy, switch on `log_min_duration_statement` for the site's database alone. The planned command still says `none` and `-1`. A normal save in the form then put a test word into the log. With the setting off, it didn't.
- **Whether the Pi has such a setting isn't known.**
- **Fix:** step 10 of the release plan asks through the site's own connection, and noticed the setting in the same trial. The build plan's last section should point to it.

**2. If the release comes back after an undo with the tick still on, the page is public at once.**

- **What would happen:** old words could become public without anybody pressing anything. The papers say so already, and I saw it happen. What they don't say is that the guide's emergency command doesn't work on the older version: it ends in an error, and the page stays ticked.
- **Fix:** the release plan has a hide box that worked on both versions, and says to use it before a second merge. It would be good to put the same box in the guide later.

**3. If the database ever refuses a save, the typed words also land in the site's own log.**

- **What would happen:** the papers mention only the database's log. The Telegram message itself holds none of the words, but it gives the command that shows the site's log. The owner could then paste their own details into a conversation with Claude.
- **How likely:** low. The form is built to refuse first. I had to add a rule to the database to cause it.
- **Fix:** the release plan says not to copy that log. The decision record (ADR-0031) should name both logs.

**4. After the owner types their text, none of the project's own backups holds it until the next release.**

- **What would happen:** the Pi's own copies are made during a release. The nightly one wasn't set up when the owner looked on 29 December. If the Pi's disk failed, the text could be gone. A separate backup at 04:00 may hold it, but the project doesn't know where that goes.
- **Fix:** step 16 of the release plan makes a backup by hand, and the plan tells the owner to keep a copy elsewhere.

**5. The Pi's own check after a release doesn't notice a broken About page.**

- **What would happen:** with a damaged table, the Pi's check still said that all was well. A Telegram message does come, but only once somebody opens one of the pages.
- **Fix:** the owner looks at the pages by hand. The release plan lists which ones and what is healthy.

##### THE WAY BACK

To take the page down, untick "Show this page to visitors" and press Save. To undo the whole release, untick the box first, then press **Revert** on the pull request and merge that. If the site is down, follow part 4 of "When the site is down" on the Pi.

The Pi can't go back by itself this time, because the release changes the database. Going back by hand is safe, as the release only adds empty tables.

##### WHAT I TRIED THAT HELD

I used the live site's kind of settings, a real database, made-up football data and Robin Sample, who is made up. The project's own release script did the releasing. The Pi's services, GitHub and Telegram were stand-ins.

- **The database change** only creates six tables. There is no new package, setting, service or cost, and the branch merges without conflict.
- **The minutes in which the old version still runs:** it worked on the new tables. Signing in, the admin and every page I opened were fine.
- **The release** took 19 seconds there, with the site away for three to four. The page was hidden and the form empty.
- **Undoing it with Robin's page still shown** took 24 seconds. The page was gone, the admin worked, and the words stayed in the database. Bringing it back needed no database change.
- **A release that changes the database and then doesn't start:** the Pi left it in place and wrote "It needs you". The commands in the guide's part 4 named the right older version, and the site came back.
- **The restore guide,** typed box by box through a whole restore, twice. One backup had the page shown, and it was hidden afterwards. The other was from before this release, and worked too. The guide's 92 tests pass.
- **The guide's emergency command** hid the page, also while a save that showed it was under way. With the release plan's hide box, a form that was open before was refused when saved.
- **The owner's path in a phone-sized browser:** save hidden, preview, show, hide, then Back. The tick stayed off.
- **Emptying the form for good,** as the guide describes, left no words in the live tables.
- **Messages:** a damaged table led to messages about `/about`, `/about/me`, the form and the list for search engines. A stopped database sent none, as intended, and `/about` still opened for visitors.
- **The automatic checks:**
  - I read the full run on `b96ee80`, and everything passed.
  - I ran 105 of the tests around this page again in GitHub's time zone, and they passed.
  - I broke three things on purpose: the "only creates tables" rule, the hiding after a restore, and the emergency command. The matching test failed each time.
  - No existing test was weakened.
- **The search by hand for a name** works in both common kinds of terminal. An empty word gives a number over a million, and the release plan says so.
- **The boxes for the Pi in the finished release plan,** typed from the file itself on the private copy.

##### NOT CHECKED

- **Anything on the real Pi or the live site.** I don't know which version the Pi runs now, how long the release takes there, or how its database log is set. Steps 3, 4 and 10 of the release plan find out the first and the last.
- **GitHub's buttons,** and GitHub's checks on this branch. There is no pull request yet. Recent runs took 7 to 17 minutes.
- **The live database version (17).** I had 16.
- **Real Telegram messages,** and the real background services.
- **A real phone, Safari and Firefox.** Step 14 has the owner try hiding and Back on their own phone, with made-up words.
- **Whether the owner's real backups can be restored,** and where the 04:00 backup goes.
- **Going back on the Pi after another release has been merged on top.** The release plan then sends the owner to the general guide.
- **The look of the page, its wording and its security in depth.** Other specialists have those.

My private copies are stopped and deleted.

### platform-engineer, second look (`b82a03b`)

#### Second look, at `b82a03b`

##### VERDICT: PASS WITH CONDITIONS

1. The browser tests and the speed check pass on `b82a03b`. I had no result for either when I finished.
2. GitHub's checks are all green on the final version.
3. The pull request's text holds the plan's steps, including the hide box.
4. No real words before steps 10 and 11 of the plan are done.

##### What I tried and saw

On a fresh private copy:

- **Release, undo, return:** all worked. The database change is the same file as before. The old version ran on the new tables, and the words survived.
- **The guide's part 4:** its database questions still give the safe answer. Its new pointer comes before the first step, where it belongs.
- **The hide box** worked on both versions. A form opened earlier was refused.
- **A sign-in that ran out:** the form's advice brought the typed text back, but not a job just added.
- **Findings 1 and 3** are answered in the papers.

##### What I changed in the plan

- The version checked, and what was tried on it.
- Step 1: accents.
- Step 11: who has staff rights, the password, and the form's own advice about signing in.
- Refusals: "Nothing was saved." wherever one is described.
- Step 22: the portrait in a chat, without a step of its own.
- One description of how to hide the page, used throughout.

##### New, most serious first

1. **Unticking the box with a mistake elsewhere in the form leaves the page public,** though the tick looks off. The form says so: "Visitors still see the page as it was." The plan now says what to do. The guide's "Hide the About me page in a hurry" doesn't mention that message, and should later.
2. **Every page can look bare for some seconds before the restart,** as the shared stylesheet changed. It was about eight on a busy computer. It passes by itself, and step 8 says so.

##### Not checked

- The real Pi, GitHub's buttons and database version 17.
- A real phone, Safari, Firefox, and a real chat's link preview. The portrait file itself loads.
- Printing.
- A whole restore again. The guide's three tests about this page pass.

My copies are stopped, and their databases deleted.

### platform-engineer, last word (`4e4dff2`)

#### Third look: `4e4dff2`, and the sentence that follows it

**VERDICT: PASS WITH CONDITIONS,** for both. I saw the new sentence and its test before they were committed. It is better: "check the tick box" could be read as "tick it". The tests that these changes touch pass. The release and the way back are unchanged.

**Conditions left:**

1. The full suite passes on the final commit, which changes nothing but that sentence and its test.
2. GitHub's checks are all green.
3. The pull request's text holds the plan's steps, including the hide box.
4. No real words before steps 10 and 11.

**Changed in the plan:** step 11 now says what the form says. "What was tried" mentions the later changes. The version checked last reads `4e4dff2`, for you to replace.

### ux-expert, first look (`b96ee80`)

VERDICT: PASS WITH CONDITIONS

A visitor on a phone can read the page, and the owner can fill it in, save, preview, show and hide it. I found nothing that stops the task or shuts somebody out. The conditions are findings 1 to 3, which are small changes to wording. Finding 1 can lose typing. I have not made it a BLOCK because saved text is safe, it needs a sign-in to run out while the form is open, and the limit is already recorded. If the owner expects long writing sessions, fix it before they start.

I tried this in Chromium on a private copy with made-up people, at widths of 320, 390 and 1280, in light and dark.

FINDINGS (worst first)

1. **The owner can lose typing when the sign-in has run out.**
   - What happens: they write, press Save and get a sign-in page with no explanation. They sign in there, and the form comes back with the old saved words. I tried it by ending the sign-in while the form was open: the new text in Role was gone.
   - The decision record (ADR-0031) says typed text comes back if you sign in from another tab and press Back. It says signing in on that page wasn't tried. It is the obvious thing to do, and it loses the text.
   - The record of decisions says "a newly added job" can be lost. By this route it is everything typed since the last save.
   - Who: the owner, rarely (a sign-in lasts two weeks).
   - Smallest change: add this under the reminder at the top of the form, where the owner will see it: "Writing for a while? Keep a copy in your notes. If a sign-in page appears when you press Save, don't sign in there. Open a new tab, sign in, then come back and press Back."
   - A new job or line still won't come back that way, so the copy matters.

2. **A refused save doesn't say that nothing was saved, or that the page is still public.**
   - What happens: the owner unticks "Show this page" in an old window, or while another box has a mistake, and presses Save. They see "Please correct the error below." The box now looks unticked (or, in an old window, the words talk only about copying), but visitors still see the page.
   - Who: the owner, most likely when hiding in a hurry.
   - Smallest change: when a save is refused and the page is public, show: "Nothing was saved. Visitors still see the page as it was." When it is hidden: "Nothing was saved."

3. **The undo steps don't mention the About me page where somebody in a hurry will be.**
   - "Before you undo the release that added the About me page" is clear, but it sits near the end of docs/deployment.md, under troubleshooting. "When the site is down", part 4, "Go back to the version before", doesn't point to it. Neither does the top of the page.
   - What happens: the owner follows part 4, the form disappears, and the tick stays on. The page is public again the moment the release returns.
   - Smallest change, first line of part 4: "Is the About me page shown? First read [Before you undo the release that added the About me page](#before-you-undo-the-release-that-added-the-about-me-page)." If Revert on GitHub is the likelier route, put the same line near the top of the page too.

4. **Printing the page, or saving it as a PDF, drops most of it.**
   - In Chromium's print output, the opening appears and "Right now" and everything after it is missing or blank. The sections fade in as you scroll, so unscrolled ones stay invisible on paper.
   - Who: a hiring manager who saves the page to pass on. A print layout was out of scope, but blank pages look broken.
   - Smallest change: switch the fade-in off for printing (one short style rule). The page about the site uses the same effect; I didn't print it.

5. **"Open the form again" gives no way to do it.**
   - After the old-window message, the owner on a phone has to work out that "About me" in the small trail at the top reloads the form.
   - Smallest change, make the last words a link: "Copy anything new, then [open the form again]."

6. **After a mistake, the top of the form doesn't say where it is.**
   - It says "Please correct the errors below." With a mistake inside a job, the owner on a phone scrolls a long way to find it. The right sections do stand open.
   - One message is also stock wording: an empty Label says "This field is required."
   - Smallest change: "Please correct the errors below. Look for the red messages." and "Fill this in, or remove this line."

7. **Small wording points.**
   - The limits say "letters" but count spaces too. Use "Up to 600 characters, spaces included."
   - An empty list offers "Add another line" or "Add another job". "Add a line" and "Add a job" read better when there are none.

WORKS WELL

- The visitor's page is clear within seconds, matches the approved picture, and has no sideways scrolling at 320 pixels, even with very long names. It reads well without JavaScript, and the keyboard focus I stepped through on a phone width was visible.
- The owner's form is solid. "Saved. Only you can see this." and "Saved. Visitors can see this now." leave no doubt, an old window is refused, Back doesn't bring back an old tick after a save, and text that is too long stays in the box. The preview notice, the hidden "page not found", the "short break" page with the database stopped, and the "Hide in a hurry" steps all did what they say.

TRY WITH REAL PEOPLE

- Ten seconds on the preview: who is this, and what do they do? This is the most important test, and the design already plans it.
- Can the owner find the form on their own phone, and hide the page without the guide?
- Does anybody look for a way to contact the person, or for a CV to keep?
- Do readers notice the "About the site | About me" switch, and do they open the closed jobs?
- Does the owner's real opening fit well? A long name and role make a tall badge that pushes the bold line down on a small phone.

NOT CHECKED

- Safari, Firefox, a real phone or a screen reader.
- The live site or the Pi. So I haven't seen the "Say hi" button (my copy had no contact address), or the live "page not found" and error pages.
- The link preview in a real chat app or search engine. I only looked at the picture.
- Contrast figures: I judged colours by eye and did not recalculate them or run the automatic accessibility check.
- The restore and new-server steps: I read the About me changes but did not run them. Of "Hide in a hurry", I ran only the database command, on my copy with development settings.
- Saving the form with the database stopped.
- The test suite: I didn't rerun it.

I changed no project files, and my private copy is stopped.

### ux-expert, second look (`b82a03b`)

SECOND LOOK, on b82a03b

VERDICT: PASS. The changes do what I asked. One sentence is still worth adding.

CONDITIONS

1. **Sign-in run out: met.** I followed the form's words on a phone-sized screen. Typed text came back on an existing entry and on a first-ever fill, and saved.
2. **Refused save: met.** A public page says "Nothing was saved. Visitors still see the page as it was." A hidden one says "Nothing was saved." Both worked with a mistake and from an old window.
3. **Undo steps: met.** Part 4 of "When the site is down" now points to the About me steps.

Finding 4 (PDF): fixed. "Right now" and what follows now appear, on both About pages.

Finding 6, second half: fixed. Empty boxes say what to do.

NEW, most serious first

1. **The form's advice leaves out two things, as my suggested words did.** After Back, an added job is gone, and the tick shows what was last saved. I unticked to hide, followed the advice and saved: the page stayed public. "Saved. Visitors can see this now." did say so. Add: "Then check the tick box, and add any new job or line again." Restored text can also sit inside closed sections.
2. **A phone or computer set to dark prints pale grey text.** It can be read, but is faint. Printing in light is clear apart from two faint button labels.
3. "Remove this line" suits a new entry, but a saved one offers "Delete". "Fill this in, or delete this line" is a little better for saved ones.

A year typed with a month, such as "June 2018", is now refused, kept in the box and explained. Nothing new blocked me.

I agree that findings 5, 7 and the first half of 6 can wait.

NOT CHECKED

- A real phone, Safari, Firefox or a real printer. PDFs came from Chromium.
- The test suite.
- The database stopped during Save.

I changed no project files, and my copy is stopped.

### ux-expert, last word (`4e4dff2`)

Yes, point 1 is answered. The form now says to check the tick box and add any new job or line again. The hiding steps also say what a refused save means and what to do next.

Verdict on 4e4dff2: PASS, unchanged. I agree that points 2 (pale print with a dark setting) and 3 ("delete" or "remove") can wait.

I read the changes only. I didn't open a copy or run any tests.

## The product-advisor's position, word for word

**POSITION: yes, with concerns.**

The work delivers what the design promised, and the page stays hidden until the owner shows it. My yes depends on a clean last test run, GitHub's checks, and the owner's own search for their details.

The best argument against: a well-built form doesn't make a clear page. Only the owner's real words can do that, and nobody has seen them in it.

**What each stakeholder is likely to say**

Nobody has asked any visitor, so these are judgements.

- **The owner:** likely to enjoy the control. May object to the upkeep, and to a release plan of 22 steps.
- **Somebody looking at the owner's work:** likely to value the clear opening. Will probably ask, "What did you decide, and why?"
- **Somebody learning from it:** may ask why the text is private. The decision record says why.
- **A football follower:** unlikely to notice.

**Where it differs from what was promised**

- The owner agreed to draft the text before the build. No paper says whether that happened, or whether it fits.
- Refused saves keep what was typed, but a sign-in that runs out can still lose it. The form warns about this.
- One tag on the portrait sits lower than in the picture, so that it doesn't cover an eye.
- Better than promised: both About pages now print whole.

**Concerns, most serious first**

1. **The boxes may not fit the real text.** After the merge, a longer box needs another release, and the guide to going back says not to press Revert for that kind of database change. The release plan has no step for this.
   _Decide before the merge:_ does your draft fit? The main limits, in letters: intro 600, a card's text 300, what you did in a job 800, its results 1,000. Tell Claude only which box is too small. I recommend waiting for this.
2. **Nothing yet shows that the page does its job.** The test with three people is the only check of the first goal.
   _Decide:_ will you hold the page back if one of them can't say what you do? I recommend yes.
3. **Few people will find it.** The homepage still doesn't link to it.
   _Decide:_ when does that link follow? I recommend making it the next small change once the page is shown. Until then, send people the link.
4. **A stolen password could now publish words in the owner's name.**
   _Decide:_ add a second step at sign-in before or after showing the page? I recommend before, if it is a small job. I don't know its size.
5. **The page can go stale, or its text be lost.** Nothing reminds the owner to update it, though "Updated" shows its age. The backup to another place wasn't set up when last checked.
   _Decide:_ how often will you reread it, and where will you keep your own copy?

**What I couldn't judge**

- I read the papers, the code and the pictures. I ran nothing and didn't see the finished page.
- Whether the owner's real words are clear, or fit the layout.
- Whether the real page stays within its speed limit. Robin Sample's has about 3 KB to spare, and longer text adds a little.
- Anything on the live site, a real phone, Safari or Firefox.
- What visitors really want.
