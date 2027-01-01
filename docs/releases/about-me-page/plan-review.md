# Plan review: the About me page

1 January 2027. Four specialists each reviewed the [build plan](../../superpowers/plans/2027-01-01-about-me-page.md) as it stood at commit `0abbe14`, without seeing each other's reports. Nothing of the page was built yet.

| Reviewer             | First round                | After the changes                                                      |
| -------------------- | -------------------------- | ---------------------------------------------------------------------- |
| Testing (QA)         | **BLOCK**, for two reasons | **PASS WITH CONDITIONS**. Its three new conditions are now in the plan |
| Security             | PASS WITH CONDITIONS       | Not asked again                                                        |
| Hosting and releases | PASS WITH CONDITIONS       | Not asked again                                                        |
| Architect            | PASS WITH CONDITIONS       | Not asked again                                                        |

Only the reviewer who blocked saw the changed plan, as the project's steps ask. So no one but Claude has checked the other three reviewers' conditions against it.

## What changed

| Finding                                                                                                                                                                                                                                               | Who                                             | Result                                                                              |
| ----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | ----------------------------------------------- | ----------------------------------------------------------------------------------- |
| Without JavaScript the coloured words are invisible, on today's `/about` too                                                                                                                                                                          | QA 1, Architect 2                               | They get an ordinary colour there, and the test checks that they are drawn          |
| The tests couldn't see text running off a phone's screen                                                                                                                                                                                              | QA 2                                            | The test measures the text itself. The reviewer saw it catch long words             |
| The first save could lose text, or write it to the database's log                                                                                                                                                                                     | Architect 1, Security 2, Platform 2 and 8, QA 7 | One lock for every save. An older copy is refused, and its text stays on the screen |
| Pressing Save twice looks like a failure                                                                                                                                                                                                              | QA 8                                            | The second press answers "Saved"                                                    |
| A job deleted elsewhere takes another one's text off the screen                                                                                                                                                                                       | Architect 3                                     | All the sent jobs stay, with a test                                                 |
| A real fault would read "a short break" for ever                                                                                                                                                                                                      | Architect 4, Platform 1                         | The owner gets the usual message, without any typed text                            |
| Restoring a backup can show a page that was taken down                                                                                                                                                                                                | Platform 3, Security 5                          | The restore hides the page. Put to the owner as decision 4                          |
| Only the form itself can hide the page                                                                                                                                                                                                                | Platform 5                                      | One command in the guide, with a test                                               |
| A form left open can undo both of those                                                                                                                                                                                                               | QA, second round, A                             | The hide also makes open forms count as older copies                                |
| The search for the owner's details would miss them                                                                                                                                                                                                    | Security 1; QA, second round, C                 | A command that reads every version, merges included, before the merge               |
| Nobody tested who may open and save the form                                                                                                                                                                                                          | Security 3                                      | The right is checked first, with two kinds of account in the test                   |
| The log test couldn't work                                                                                                                                                                                                                            | Security 4, QA 9                                | It listens in both places, and may find nothing                                     |
| Between the measured colours, dark mode falls to 2.97                                                                                                                                                                                                 | Architect 5                                     | 68% instead of 70%, and the test measures the whole blend                           |
| `0003_about_me.py` must never change once it has been live                                                                                                                                                                                            | Platform 4                                      | A note in the file and in ADR-0031                                                  |
| Lines: which boxes take several, and how they are counted                                                                                                                                                                                             | QA 3 and 4, Architect 10                        | Named in the plan, and a line break counts as one letter                            |
| A new job with To but no From crashes                                                                                                                                                                                                                 | QA 5                                            | Years are compared only when both are there                                         |
| "There is room for 3" hides in a folded section                                                                                                                                                                                                       | QA 6, Architect 9                               | The section opens                                                                   |
| The typed-code test doesn't fit its boxes, and then can't pass                                                                                                                                                                                        | QA 10; QA, second round, B                      | A shorter text, looked for inside its own section                                   |
| A hidden page can be told from a missing one                                                                                                                                                                                                          | QA 11, Architect 7 and 8, Security note         | The same answer to four kinds of request, and the same menu                         |
| A half-written entry makes an odd preview                                                                                                                                                                                                             | QA 12                                           | "About me" stands in, with a test                                                   |
| Smaller notes: bullets with a tab, backslashes in links, huge years, order on the form, grey headings on the new page, names in the code, the Back button, the live file names, what an undo leaves, two more papers, `db.sqlite3` on the ignore list | All four                                        | In the plan                                                                         |

## Where they disagreed

- **How to make saves go one at a time.** Security proposed locking the table, the architect and the platform-engineer a lock of its own. Both worked when tried. The plan takes the second, as the project already does that for its football updates.
- **What a second press of Save should say.** The architect would have shown the refusal. QA wanted "Saved". The plan does what QA wanted: the first press did save, and a refusal would worry the owner for nothing.
- **After a restore:** security wanted a reminder, the platform-engineer wanted the page hidden. The plan hides it, as a reminder can be missed. The owner decides.
- **A form sent to the hidden page:** security would have left the different answer. The architect wanted the same one. The plan gives the same one, as the design says "exactly" and it costs one line.

## Not taken over

- **Card links in dark mode, 4.48 to 1 where 4.5 is needed.** That is the very worst spot, and today's `/about` has it too. QA agrees.
- **The demo command, forced on an empty live form, would publish Robin Sample.** The speed check and the browser tests run that way and need the page shown. Somebody would have to force it on purpose. QA accepts it.

## What Claude tried before changing the plan

On a small copy of the form, with Django 6.1.4 and a private Postgres 16, outside the repository. The real form doesn't exist yet.

- Save pressed twice at the same moment, 12 times as the first save ever and 12 times later: "Saved" twice and one job, each time. Nothing typed was in the database's log.
- An older copy, a second empty form and a job deleted elsewhere: refused, with everything typed still on the screen.
- Staff without rights got "forbidden" everywhere. Staff who may only view could open the form, and not save it.
- Hiding the page with only the tick: an older form showed it again. With the plan's command: refused, and still hidden.
- The search command, on a word added while settling a merge: 0 without `-m`, found with it.
- The colours along the whole blend: 3.17 in light mode, and 3.02 in dark mode with 68%.

## What needs a person

1. **Does anybody else have a staff account on the live site?** If so, who may open the form matters more.
2. **What does the live database write to its log?** The command is at the end of the plan, for the day of the release.
3. **Is a password alone enough for the sign-in?** From this release, whoever gets into the admin can publish words in the owner's name. A second step is already on the project map's list of work put off.
4. **Text about other people, or an employer's confidential work,** would need somebody qualified to look at it.

---

# The reports, word for word

Only the level of their headings was changed.

## Testing (QA), first round

### Plan review (QA): About me page

**VERDICT: BLOCK.** Two planned checks would pass while the page is visibly broken. Both were reproduced in a real browser (Google Chrome), using the site's own style sheets on a throwaway page. Both are small to fix in the plan. Paths are from the top of the repository.

#### Findings, worst first

##### 1. BLOCK: without JavaScript, the coloured words are invisible

- **Where:** Task 4 "Colours"; design check 11; `beara_bones/home/templates/home/base.html`; `beara_bones/home/static/home/css/about.css`.
- **What goes wrong:** the light or dark theme is set only by a script. The coloured words are drawn as see-through text over a colour blend. With no script there is no blend, so nothing shows. The planned `--about-pop` is also defined only under `[data-theme]`.
- **Reproduced:** with JavaScript off, the title showed "A whole website" and nothing after it. The big number "8 GB" vanished too. Both had text colour `rgba(0,0,0,0)` and no background.
- **Effect:** the second half of the owner's bold line disappears. `/about` already does this today, and the new page would copy it.
- **Why the plan misses it:** `test_without_javascript` checks that sections are "visible". The browser tool counts see-through text as visible.
- **Smallest fix:** in `about.css`, when `html` has no `data-theme`, give `.about-title-pop` and `.number-value` no background and an ordinary text colour. The test should assert that their colour isn't transparent.

##### 2. BLOCK: the "nothing runs off the side" tests cannot fail

- **Where:** Task 4 Steps 7 and 8; Review Focus 3; design check 11.
- **What goes wrong:** both About pages sit inside `.landing`, which has `overflow: clip` (`site.css`). Anything too wide is cut off, and the page never scrolls sideways. The tests compare only `scrollWidth` with the screen width.
- **Reproduced:** a 60-letter word on a 320-pixel screen ran to 1,823 pixels. `scrollWidth` still said 320.
- **Effect:** long titles, employers or tags are cut off on a phone and every test passes. Step 8's "take out `overflow-wrap` and see it fail" would not fail.
- **Smallest fix:** measure the right-hand edge of the text in every element, including the tags (which are set never to wrap), and require it to be within the screen.

##### 3. Condition: the plan never says which boxes take several lines

- **Where:** Task 1's field table.
- **What goes wrong:** it gives only lengths. If the intro, "What you did", results or skills are built as single-line fields (`CharField`), the admin shows one-line boxes that cannot hold line breaks. Paragraphs and "one per line" lists then cannot be typed.
- **Why the tests miss it:** the paragraph and list tests put text straight into the database or a function. No planned test types two lines into the form and sees two lines on the page.
- **A second catch:** if they are `TextField`, Django 6.1.4 does not enforce `max_length` on the record itself (run: 50 letters passed a limit of 5). So Task 2's "the demo can't hold what the form would refuse" is not true.
- **Smallest fix:** name the field type in the table, add a length check to the long fields, and add one form-to-page test with two paragraphs and two results.

##### 4. Condition: every line break counts as two letters

- **Where:** Task 5, lengths.
- **What goes wrong:** browsers send a line break as two characters. Run on Django 6.1.4: "Hello, new line, world" was refused at a limit of 11 as "it has 12".
- **Effect:** a list of results that fits is refused, with a number the owner cannot reconcile.
- **Smallest fix:** turn the two characters into one before the length check, and test text of exactly the limit that contains line breaks.

##### 5. Condition: a likely crash on a new job

- **Where:** Task 1's `clean()` rule and Task 5's refusals.
- **What goes wrong:** for a new job or course with "To" filled and "From" empty, a straightforward "To is before From" comparison raises `TypeError`. I ran this on a small model of the same shape.
- **Effect:** an error page, and everything typed is lost. A course with only "To" is a normal entry.
- **Why the tests miss it:** the planned case empties "From" on an existing job, which keeps its old value.
- **Smallest fix:** compare only when both years are there. Test a new job with "To" and no "From", and a new course with "To" only.

##### 6. Condition: the "There is room for 3" message is hidden

- **Where:** Tasks 5 and 6.
- **What goes wrong:** Django opens a folded section only when a single entry has an error. "Too many" belongs to the section as a whole (confirmed: the entry errors are all empty).
- **Effect:** the owner reads "Please correct the errors below" with nothing to see. The test passes because the words are in the page's code.
- **Smallest fix:** keep a section open when it has a section-wide error, and test that.

##### 7. Condition: two copies of the empty form lose text without a word

- **Where:** Task 5, "Add, once there is an entry, redirects to change for GET and POST".
- **What goes wrong:** the owner opens the form on a phone and a computer before the first save. They save one, then the other. The second is sent to the saved entry and everything typed in it is thrown away. This contradicts Review Focus 1.
- **Smallest fix:** on that send, show the same refusal and keep the typed text. Test it. The `IntegrityError` catch also has no test that fails without it.

##### 8. Condition: a double press of Save looks like a failure, and the guard is untested

- **Where:** Task 5 "Older copy"; Task 6 `test_save_pressed_twice_adds_one_job`.
- **What goes wrong (from reading, not run):** the browser shows the answer to the second press. That is "This was saved after you opened it here… Copy anything new", although the first press saved. Nothing says whether visitors can see it (design check 9).
- **Tests:** a browser double-click may send only one request, so the test can pass with no protection. The older-copy test runs one step after another, so it still passes if the lock (`select_for_update`) is removed.
- **Smallest fix:** when what was sent matches what is saved, answer "Saved". Otherwise keep the refusal. Add a test with two saves at the same moment.

##### 9. Condition: the log test cannot work as written

- **Where:** Task 5 `test_saving_writes_nothing_typed_to_the_log`.
- **What goes wrong:** `assertLogs(level="DEBUG")` fails when nothing is logged, which is the good case (run). It also does not see the `django` loggers, because they don't pass messages up (`settings/base.py`).
- **Smallest fix:** attach a collector to the root, `django` and `home` loggers, then assert that "Zebra" is not in what it holds. An empty result must pass.

##### 10. Condition: the typed-code test won't fit its boxes

- **Where:** Task 4 `test_typed_code_is_text`.
- **What goes wrong:** the text is 38 characters. Tags hold 20 and a "Right now" label 30, so the database will refuse to store it.
- **Smallest fix:** use a short piece such as `<b>{{1}}` in the short boxes.

##### 11. Condition: a hidden page may not answer like a missing one

- **Where:** Task 3; design rule "answers exactly as an address that doesn't exist".
- **What goes wrong:** the other views in `home/views.py` mostly use `require_GET`. If this one does, a `HEAD` or `OPTIONS` request gets "method not allowed" (405) on the hidden page and "not found" (404) elsewhere. The test tries only `GET`.
- **Smallest fix:** check who may see it before the method, and test `HEAD` and `OPTIONS`.

##### 12. Condition: previewing a half-filled entry is not covered

- **Where:** Tasks 3 and 4.
- **What goes wrong:** the owner may preview any saved entry, even one without a name or bold line. That can give an empty main heading and a title such as ", product manager".
- **Smallest fix:** test the preview of a blank entry, with sensible stand-ins.

#### Notes

- **Bullets from Word** are usually followed by a tab, not a space. Add that case to `test_bullets_and_empty_lines_go`, or the bullet may be doubled.
- **Grey text:** the colour test covers only the coloured words and intro. The picture shows grey headings and "Updated…" straight on the page. At the strongest glows today's grey is about 2.1 to 1 (light) and 2.7 (dark). Check where these sit.
- **Card links in dark mode** measure 4.48 to 1 at the very worst, just under 4.5.
- **Years** below 0 or above 32,767 get Django's own message, not "Use all four digits".
- **Form order:** jobs and courses on the form would appear in the order typed. The design's sketch shows newest first.
- **`test_every_box_is_in_its_place`:** the opening has no section id, and some fields are never shown. List the boxes it checks. Add tests that each of the four icons and both buttons appear when they should.
- **Names:** a view called `about_me` would hide a module called `about_me` if `views.py` imports the module itself. Import its functions.
- **Demo command:** forced on a live site with an empty form, it would publish Robin Sample. The design accepts this. Saving Robin as hidden when `DEBUG` is off would be safer.

#### Criteria

| #   | Criterion (short)                        | Would a planned test fail if broken?                                                                       | How a non-engineer can check                          |
| --- | ---------------------------------------- | ---------------------------------------------------------------------------------------------------------- | ----------------------------------------------------- |
| 1   | Hidden or empty: no trace                | Mostly. Finding 11                                                                                         | Private window: no switch, "not found" at `/about/me` |
| 2   | Shown: switch, menu, sitemap             | Yes                                                                                                        | Open both pages and `/sitemap.xml`                    |
| 3   | Everything in place, empty sections gone | Partly: findings 3, 12 and notes. Rewrite "looks finished" as "no empty heading, box or list"              | Fill every box, then empty one section at a time      |
| 4   | Order and years                          | Yes                                                                                                        | Two current jobs, a course with only an end year      |
| 5   | Preview only with the right              | Yes                                                                                                        | Signed in, then private window                        |
| 6   | Refusals keep what was typed             | No: findings 4, 5, 6                                                                                       | Try each mistake, on new entries too                  |
| 7   | Code shows as text                       | Not as written: finding 10                                                                                 | Type `<b>hi</b>`                                      |
| 8   | "Updated" date                           | Yes                                                                                                        | Needs a month to pass; rely on the test               |
| 9   | Each save says who can see it            | Partly: finding 8                                                                                          | Press Save twice quickly                              |
| 10  | Database stopped                         | Yes, by imitation                                                                                          | Not on the live site; rely on the test                |
| 11  | Sizes, keyboard, no script               | **No: findings 1 and 2**                                                                                   | Small phone with very long words; JavaScript off      |
| 12  | Colours                                  | Yes for the named words                                                                                    | Compare with the colour picture                       |
| 13  | Speed                                    | Yes                                                                                                        | `make lighthouse` passes                              |
| 14  | Form on a phone                          | Partly. Rewrite "nothing out of reach" as "every box and button lies within 390 pixels and can be pressed" | Fill it in on a real phone                            |
| 15  | Shared links                             | Yes                                                                                                        | Paste the address into a chat                         |
| 16  | History holds nothing typed              | Yes                                                                                                        | Open the admin's history                              |
| 17  | Demo command refuses                     | Yes                                                                                                        | Rely on the test                                      |
| 18  | Only creates tables                      | Yes                                                                                                        | The pull request's database file                      |

#### What I checked and found sound

- The plan's colour figures: I got 3.17 (light) and 3.02 (dark) for the coloured words, and 5.91 and 5.35 for the intro.
- All the icons it needs are already in the site's icon file.
- The speed limit looks comfortable for the portrait (12 to 19 KB). The page itself was not measured.
- Only `CreateModel` steps is consistent with the guide for going back.

#### Not checked, or could not judge

- **The test suite:** not run, as instructed. Nothing of the plan is built.
- **A real phone, a real double press and two saves at once:** not run. Finding 8 comes from reading the code and how browsers behave.
- **Django admin at 390 pixels**, the folding template with its add and remove buttons, and the real page layout: these can only be judged once built.
- **The browser download:** the installed Playwright asks for a newer browser than the one on this machine, as decision 2 says. My experiments used the installed Google Chrome.
- **The live server** (NGINX, backups, logs there): not looked at.
- **Whether the page says clearly what the owner does:** only the three-person test can answer that.

**Verdict: BLOCK** until findings 1 and 2 are fixed in the plan. Findings 3 to 12 are conditions to write into it before the build.

My throwaway experiments are in `/tmp/claude-1000/s/247947496544/scratchpad/review-qa/`. I changed nothing in the repository and did not open the database file or any `.env` file.

## Testing (QA), second round

### Plan review (QA), second round: About me page

**VERDICT: PASS WITH CONDITIONS.** Both blocking findings are fixed, and I tried both fixes in Google Chrome. Conditions 3 to 12 are met, with one new fault in a test (condition B below). There are three small conditions to write into the plan.

#### The two blocking findings

##### 1. Coloured words without JavaScript: met

I drew today's `/about` with the site's real style sheets, then with the plan's colour rules added.

| Version                             | No JavaScript, light and dark                                       |
| ----------------------------------- | ------------------------------------------------------------------- |
| Today                               | Coloured words and big numbers have no background: invisible        |
| New rules without the second colour | Still invisible                                                     |
| The plan's rules                    | Black blend in light, white in dark. I saw the words in screenshots |

The planned test (the background "isn't none") fails without the second colour and passes with it. With JavaScript on, the new colour blends apply as before.

##### 2. Text running off the side: met

I ran the plan's `runs_off()` exactly as written.

| Case                                                       | Result                                                         |
| ---------------------------------------------------------- | -------------------------------------------------------------- |
| Today's `/about` at 1280, 390 and 320, all drop-downs open | Nothing listed, so no false alarms                             |
| Long words at 320, no wrapping rule                        | 8 pieces of text listed, while the page's width still said 320 |
| The same with `overflow-wrap: anywhere`                    | Nothing listed                                                 |

So Step 8's "see it fail" will work. One limit: it sees text leaving the screen, not text cut off by a card's edge while still on the screen. Looking at the page in Step 9 covers that.

#### Conditions from round one

| #   | Finding                      | Now | Comment                                                                                        |
| --- | ---------------------------- | --- | ---------------------------------------------------------------------------------------------- |
| 3   | Several-line boxes           | Met | Types are named, and a test goes from the form to the page                                     |
| 4   | Line breaks counted twice    | Met | The test text comes to exactly 600                                                             |
| 5   | Crash on a new job           | Met | Tested on the record and through the form                                                      |
| 6   | "Room for 3" hidden          | Met | Rule and test added to Task 6                                                                  |
| 7   | Two copies of the empty form | Met | Refused, text kept, and tested                                                                 |
| 8   | Double press of Save         | Met | I accept your way in place of mine. It answers "Saved", and two requests at once are tested    |
| 9   | Log test                     | Met | Also set the two loggers to DEBUG, not only the test's handler, or DEBUG messages never arrive |
| 10  | Typed code too long          | Met | The text now fits. The new wording has a fault: condition B                                    |
| 11  | Hidden page against missing  | Met | Four kinds of request are tested                                                               |
| 12  | Half-filled preview          | Met | Tested                                                                                         |

| Note from round one                  | Now                                                                                                                          |
| ------------------------------------ | ---------------------------------------------------------------------------------------------------------------------------- |
| Bullets followed by a tab            | Met                                                                                                                          |
| Grey text on the glows               | Met for `/about/me`. No test checks it                                                                                       |
| Years out of range                   | Met for negative and small numbers. A huge number may also show Django's own message                                         |
| Jobs in page order on the form       | Met                                                                                                                          |
| Every box, icons, buttons            | Met                                                                                                                          |
| Module name clash                    | Met                                                                                                                          |
| Card links at 4.48 to 1              | Left on purpose. I agree: it is the very worst spot, and `/about` already has it                                             |
| Demo command shows Robin when forced | Left on purpose. I accept it, as the design does. A separate `--show` option would let tests have both, but it is not needed |

#### Conditions now

##### A. A page hidden in a hurry, or by a restore, can be shown again by an old form

- **Where:** Task 7, both `update(shown=False)` and `SET shown = false`, together with "How a save works".
- **What goes wrong:** these change the tick but not `saved_at`. A form opened before then still counts as up to date. If it has "Show this page" ticked and somebody presses Save with any change, it is accepted and the page is public again. After a restore this applies to a form opened on the same saved version as the backup.
- **Why it matters:** the hurry command is for when the form won't save, so a form is likely to be open. This comes from reading the plan and how Django's `update()` works; I did not run it.
- **Smallest fix:** in both places, also set `saved_at` to now and empty `saved_form`. Add one test: open the form, run the hide, send the old form, and the page stays hidden.

##### B. The typed-code test cannot pass as written

- **Where:** Task 4, `test_typed_code_is_text`, "once for each box".
- **What goes wrong:** several boxes appear more than once. The name and role are in the browser title and again on the page. The intro is also in the page's description for search engines.
- **Smallest fix:** "at least once inside its own section", and no raw `<b>{{7}}` anywhere.

##### C. The search for your surname and employers can miss something

- **Where:** "By hand, before the pull request is merged".
- **What goes wrong:** by default, `git log -p` shows no changes for merge commits. A word added only while settling a merge clash would not be found, although the plan says `0` means it is in no version. This is Git's documented default; I did not run it.
- **Smallest fix:** add `-m` after `-p`.

#### Criteria that were not clean last time

| Criterion                     | Result on the plan | Proof                                        | How a non-engineer can check                |
| ----------------------------- | ------------------ | -------------------------------------------- | ------------------------------------------- |
| 1 Hidden: no trace            | Testable           | Four-method test                             | Private window shows "not found"            |
| 3 Everything in place         | Testable           | Every box, icon and button listed            | Fill every box, then empty each section     |
| 6 Refusals keep the text      | Testable           | New-job, line-break and section tests        | Try each mistake on a new job too           |
| 7 Code shows as text          | Fix condition B    | Test as worded would fail                    | Type `<b>hi</b>`                            |
| 9 Each save says who sees it  | Testable           | Two-presses test                             | Press Save twice quickly                    |
| 11 Sizes, keyboard, no script | Testable           | Both fixes tried above                       | Small phone with long words; JavaScript off |
| 14 Form on a phone            | Testable           | "Lies between 0 and 390, and can be pressed" | Fill it in on a real phone                  |

No criterion is left without a planned test. None has proof from the built feature yet, because nothing is built.

#### Also checked

- **New dark-mode colours (68%):** the lowest figure is 3.02 or better, whichever way the browser blends between the colours. Light mode stays at about 3.17.
- **A new job with no "From":** Django's message is "This field cannot be null.", as the test expects.

#### Not checked, or could not judge

- **The test suite:** not run, as instructed.
- **The one-save-at-a-time lock, the two-presses test and the deleted-job fix:** not run, as they need a database. I did not repeat the 24 double presses the plan reports, or check that the test fails every time the lock is removed.
- **The new page, the admin on a phone, the restore guide's boxes and the live server:** these can only be judged once built.
- **How I tried the browser fixes:** I built `/about` without a database and without reading any `.env` file, and answered the browser's requests from the site's own files. No server was started. I replaced the htmx script with an empty one, because it blanked the page in this set-up.

My experiments are in `/tmp/claude-1000/s/247947496544/scratchpad/review-qa/`. I changed nothing in the repository and installed nothing.

**Verdict: PASS WITH CONDITIONS** (A, B and C).

## Security

### Security review of the About me page plan

**VERDICT: PASS WITH CONDITIONS**

Nothing here blocks the plan. Its privacy rules are sound, and most of them have a test. Five things need changing in the plan before the build starts. Each is a few lines.

"Tried" means I ran it on a private copy of the site with a throwaway database, using a small version of the planned code that I wrote myself. "Read" means it comes from the code or the documents. File paths start at the top of the repository.

#### FINDINGS, worst first

##### 1. Condition: the search for private details would miss the places where they would be

- **Where:** the design's "By hand" check, and the same line at the end of the plan.
- **The weakness:** the owner is to search GitHub for their surname and employers at the release check. GitHub's code search covers only the main branch as it is now. At that moment this work is still on its own branch, so the search would find nothing even if a detail were there. It also leaves out older versions of files.
- **What could happen:** the owner gets a false all-clear on the failure the design fears most. The branch is public from its first push, so a detail could already have been copied.
- **How sure:** I know this limit of GitHub's search from general knowledge. I couldn't test it here.
- **Smallest fix:** replace the search with this command, and still do it before the merge. The owner runs it in their own terminal, never through Claude. They type one word, which isn't shown, and press Enter:

  ```bash
  git fetch --all
  read -rs W; git log --all -p --format=fuller | grep -aciF -- "$W"
  ```

  `0` means that the word isn't in any version of any text file, in any commit message, or in the names and email addresses on commits. I tried the second line in two common shells, with a word that is there and one that isn't. It can't read pictures or the text of pull requests, so the owner looks at those by eye.

##### 2. Condition: the very first save can write the owner's text to the database's own log, or lose it without a word

- **Where:** Task 5, step 3, "Save pressed twice on the very first save", and the test `test_there_is_one_entry_and_the_menu_leads_to_it`.
- **Text in a log (tried):** the plan lets the second press fail in the database, then hides the error. With its standard settings, Postgres (the database) writes the whole failed command to its own log. In my trial the log held the typed name and intro. This breaks the rule "What is typed isn't written to logs".
  - On a standard Debian setup those logs are kept for about ten weeks. Only an administrator of the Pi can read them.
  - Text that the owner later takes off the page would still be there. The design's list of leftover copies doesn't mention it.
- **Lost text (tried):** if the empty form is open in two windows, the second one saved is sent to the saved entry. What was typed there is gone, with no message. The plan's own Review Focus 1 says that it must refuse, say why, and keep what was typed.
- **Smallest fix, for both:** when the form is sent and no entry existed at the time it was opened, lock the table, then look whether an entry exists now. If it does, refuse with the "This was saved after you opened it here" message and keep the text on the screen. Opening the "add" address can still redirect.
  - I tried this with two saves at once, using `LOCK TABLE … IN SHARE ROW EXCLUSIVE MODE` in the form's `clean()`. It left one entry and one job, kept the second text on the screen, and put nothing in the database's log. Visitors can still read the page during the lock.

##### 3. Condition: nothing tests who may open and save the form

- **Where:** Task 5. Its tests all use a superuser (an account that may do everything). Task 3 tests other accounts, but only for the preview.
- **The weakness:** the plan replaces three of Django's own entry points: the list, the "add" page and the "only one entry" rule. Each can drop the permission check that Django normally makes.
- **What could happen (tried):** I wrote the "only one" rule in the usual short way, `return not AboutMe.objects.exists()`. A staff account with no rights at all could then create the page and show it to the public under the owner's name. Separately, sending people from "add" to the saved entry before checking their rights tells such an account that an entry exists.
- **How sure:** certain that the mistake has this effect. Whether the builder would make it is unknown, and no planned test would catch it. It matters only if somebody other than the owner has a staff account.
- **Smallest fix:** say in Task 5 that the normal permission check comes first, as in `super().has_add_permission(request) and …`, and before any redirect. Add one test with two accounts:
  - Staff without the right get "forbidden" (403) on the list, add and change pages, both when opening and when sending.
  - Staff who may only view can open the form but not save it.

##### 4. Condition: the test that nothing typed reaches the log can't work as written

- **Where:** Task 5, `test_saving_writes_nothing_typed_to_the_log`, which uses `assertLogs(level="DEBUG")`.
- **The weakness (tried):** that call listens to the general log. This project keeps Django's messages apart from it (`"propagate": False` in `beara_bones/beara_bones/settings/base.py`), so the test can't hear them. The call also fails when nothing is logged, which is the right result here. So correct code fails the test, and a builder would be tempted to weaken it.
- **Also (tried):** when the database refuses a save for a reason nobody expected, Django's log gets the whole row, typed text included. I forced this by sending a job without a year past the form. I found no planned route to it, as the form refuses an empty year first. The Telegram message stays clean: it names only the kind of error and the place in the code (read).
- **Smallest fix:**
  - Listen to both the general log and the `django` log, and check that the typed word is in neither. Don't require that something was logged.
  - Add to ADR-0031 and to the design's list of leftover copies that a save the database refuses can leave text in the Pi's own logs.

##### 5. Condition: restoring a backup, or bringing the release back, can publish the page again

- **Where:** `docs/deployment.md`, "Restore a database backup", step 8. The plan doesn't change that guide.
- **The weakness (read):** the "Show this page" tick and all the text are in every backup. If the owner hides the page or removes an employer, and later restores an older backup, the old version is public again as soon as the site starts. Step 8 tells them to look at the football page, the sign-in and whatever they restored for, but not at this page. In the same way, Revert leaves the tick on, so the page is public at once if the release comes back.
- **What could happen:** something the owner took down on purpose returns without anybody noticing.
- **Smallest fix:** in Task 7, add two lines to the guide.
  - Under "What it costs" and in step 8: "Open `/about/me`. If you have hidden it or taken something off since the backup, do that again now."
  - For Revert: "Untick 'Show this page' and save first."

##### Notes: cheap to do, and none holds up the plan

- **A hidden page isn't quite the same as a missing one.** Tried, with two differences:
  - If the top menu marks "About" by the page's address, the hidden page's "not found" answer has "About" marked and a missing page's doesn't. The planned test will catch this. Mark it only when the page is really shown.
  - Sending a form to `/about/me` gives 403, and to a missing address 404. This gives nothing away. It is the same with or without an entry, and the address is already in this public repository. Leave it.
- **Erasing the text after an undo.** After Revert, the admin no longer has the form, so the owner can't delete what stays in the tables. Add to the undo notes: "If you want the text gone, empty the form and save before you press Revert."
- **Previews and the browser's memory.** Mark `/about/me` as never to be stored (`never_cache`, which `/healthz` already uses). Then a hidden preview is less likely to reappear with the Back button on a shared computer. The documented web server settings keep no copies of pages.
- **`beara_bones/db.sqlite3` isn't on the ignore list.** One careless "add everything" would publish it, and several agents will be pushing from this folder. I didn't open it. One line in `.gitignore` closes this. The plan's "commit files by path" is a good habit, but not a lock.
- **Links.** Every address starting with `/` that the planned rule accepted stayed on this site when I tested it with a browser-style address reader. Refuse a backslash anywhere in the address too. Browsers and Django read `https://example.com\@other.example` as two different sites. Only the owner can type links, so the risk is tiny.
- **Load.** Each visit to `/about` will now ask the database one small question. I agree with the plan that this needs no limit of its own.

##### What is already right

- The page is hidden by default, and every check on who may see it is made on the server.
- Typed text is shown as text, with no way round it in the plan, and there is a test.
- The database change only creates tables. The one I generated passes the undo guide's question.
- The demo command can't write over real text, even when forced. The speed check uses a database of its own.
- The two pictures hold no hidden information and show only the made-up person.

#### NEEDS A HUMAN

1. **The owner: does anybody else have a staff account on the live site?** If so, finding 3 matters more.
2. **The owner: what does the live database write to its log?** Before typing any real text, run this on the Pi:

   ```bash
   sudo -u postgres psql -c "SHOW log_statement" -c "SHOW log_min_duration_statement"
   ```

   Good is `none` and `-1`. With other values, ordinary saves may be written to the log too.

3. **The owner: is a password alone enough for the sign-in?** From this release, whoever gets into the admin can publish words in the owner's name. A second step, such as a code from a phone, is already on the project map's list of work put off. This page is a reason to decide it sooner.
4. **Somebody qualified, only if the text describes other people or an employer's confidential work.** The reminder above the form is good, but it isn't legal advice.

#### NOT CHECKED

- **The finished feature.** Nothing is built. My trial had two of the six tables, and none of the planned page design or phone form.
- **The live site and the Pi:** its real web server, database and log settings, its accounts, and where the 04:00 backup goes.
- **Postgres 17.** I used version 16, which was already here. As far as I know, the log setting behind finding 2 is the same in both.
- **Known faults in outside packages.** I had no network, so I didn't run `make audit`. The plan adds no package. The browser download in its decision 2 is for testing only, and I didn't examine it.
- **A real browser.** I didn't test the Back button or the pages in one.
- **The project's own tests.** I didn't run them, as other reviewers share the same database.
- **`.env` files and `beara_bones/db.sqlite3`,** which I left unopened.

I changed nothing in the repository, and I stopped the throwaway database.

## Hosting and releases (platform)

**VERDICT: PASS WITH CONDITIONS**

The release can go live by itself and can be undone. Nothing here is a BLOCK. Five things should be changed in the plan before the build starts. All are small.

"Tried" means I ran it on a private copy, with a database of its own that I have since removed. The copy had rough versions of three of the six planned tables, because nothing is built yet. It ran on Postgres 16; the Pi should have 17. "Read" means it comes from the code or the papers.

#### The five questions

| Question                                                 | Answer                                                                                                                                                                                                                                             |
| -------------------------------------------------------- | -------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Can it go live without breaking the version running now? | **Yes.** It only adds tables, and the page stays hidden until the owner ticks the box. Visitors see only the new colours on `/about`.                                                                                                              |
| Can it be undone?                                        | **Yes, tried.** I put the version on `main` (`cbd070b`) back on top of the new tables. The homepage, `/about`, `/data`, the sitemap, the health check and the admin all opened, and the typed text was still there when the new version came back. |
| Do data changes follow "add first, remove later"?        | **Yes, tried.** Django's own tool made a file with only `CreateModel` in it. The question in part 4, step 3 of the guide then gives the answer that lets the owner go on.                                                                          |
| New settings, keys, services or costs?                   | **None** (read). The browser download is for the development computer only. Its size and the "one version older" claim are right.                                                                                                                  |
| How will anyone know that it is broken?                  | **Not well enough.** See finding 1.                                                                                                                                                                                                                |

#### FINDINGS

##### 1. Condition: a real fault on the new page would be hidden from the owner

**Where:** Task 3, step 3, and the rule "Log fixed sentences, never an error's text".

**What goes wrong:** the plan catches every database error in three places: the switch, the sitemap and the page. That is right for a stopped database. But it also catches real faults, such as a missing column. Visitors would then read "This page is taking a short break" for ever. The switch would disappear from `/about`. No Telegram message would come, the log would not say why, and the Pi's own check would still say that all is well. I tried a missing column: it is caught by exactly this rule, and the health check answered 200.

**Fix:** in all three places, also call `page_failed()` from `home/error_alerts.py`.

- It already stays silent when the database is stopped.
- For anything else, it sends the kind of error and the line of code, never the text.
- ADR-0025 asks for this, and the fixtures card in `data/serving_payload.py` already does it.
- These three only read, so the error in the log would hold nothing typed. Say so beside the logging rule.

Add a test with alerts turned on: a query that fails sends one message, and a stopped database sends none.

##### 2. Condition: pressing Save twice the first time writes the typed text into the database's own log

**Where:** Task 5, step 3, "Save pressed twice on the very first save".

**What goes wrong:** the plan lets the second press fail in the database, then catches the error. By then Postgres has written the whole refused command to its own log file, with the name, the bold line and the intro in it. Tried: all three were there in plain text. This breaks the rule "What is typed isn't written to logs". The planned test looks only at the site's log, so it would pass.

**Fix:** make the second press wait, so that nothing fails.

- When the add form is sent, open a transaction, take a Postgres advisory lock (a "one at a time" sign), and only then look whether the entry exists. Tried: one press saved, the other found the entry, and the database logged nothing.
- Leave out the `IntegrityError` catch. Then a test fails if the lock is ever lost.
- Test it with two requests sent at the same moment from the test itself. Without protection, that gave me one good answer and one error page. A double click in a browser may cancel the first request, so that test could pass without proving anything. Keep it as an extra.

##### 3. Condition: restoring a backup can publish text that the owner has taken down

**Where:** Task 7, step 3. `docs/deployment.md` is not on the list of papers.

**What goes wrong:** a restore brings back the page as it was on the day of the backup, including whether it was shown. Tried: I hid the page and deleted a job, then restored an older backup. The page was shown again, with the job on it. On the live site that would be public as soon as the site starts, in step 8 of the restore guide. The guide doesn't mention it. It also says that only accounts, settings and football history are at stake.

**Fix:** in "Restore a database backup":

- In step 4, item 2, add `-c "UPDATE home_aboutme SET shown = false"` to the box. Item 1 has made the table by then, also for a backup from before this release (tried).
- Under "What it costs", say that the About me text goes back to the day of the backup, and that the page is hidden until the owner has read it and ticked the box again.
- Add the About me text to the line that says what the database holds.
- Add a check to `tests/test_restore_guide.py`, which already types these boxes.

##### 4. Condition: after the release, the file `0003_about_me.py` must never be edited

**Where:** Task 1, and "Undoing it" at the end of the plan.

**What goes wrong:** the database remembers a change by its file name, also after an undo. Suppose the release is undone, somebody corrects a box inside `0003_about_me.py`, and it is released again. The database then says "No migrations to apply" and skips it. Tried: the new box was missing, and reading the entry failed. With finding 1 unfixed, nobody would be told.

**Fix:** put a note at the top of the file, as `0002_drop_learning_vault.py` has, and the same line in ADR-0031: "Once this has been on the live site, never change this file. Put every correction in a new one, also after an undo." Bringing the same file back unchanged is safe (tried).

##### 5. Condition: the only quick way to hide the page is the new form itself

**Where:** the design's "To take the page down, untick the box", and Task 5.

**What goes wrong:** the form is the newest and most complicated part. If it doesn't open, or refuses to save because another box has a mistake, the owner can't hide their own details. What is left is Revert, which takes 20 to 40 minutes plus the Pi's own time, and works only in the daytime.

**Fix:** put one command in `docs/deployment.md`, under Operations, and have a test run its Python part. I tried that part, and it hid the page. The first line, which finds the folder on the Pi, is not tried:

```bash
cd "$(systemctl show -p WorkingDirectory --value beara-self-deploy)/beara_bones"
DJANGO_SETTINGS_MODULE=beara_bones.settings.prod uv run --no-dev python manage.py shell --no-imports -c "from home.models import AboutMe; print(AboutMe.objects.update(shown=False))"
```

A good answer is `1`: the page is hidden. `0` means that there is no entry.

##### Notes

6. **After Revert there is no screen to delete the words.** They stay in the database, unused. Add to "Undoing it": if you want the words gone, empty the form and save before you press Revert. Copies in backups stay until those are replaced.
7. **The "taking a short break" page is never opened the way the live site serves it.** The live site gives style files coded names, and a mistyped name there is an error page. The ordinary tests don't notice: I mistyped one on the form, and it answered 200 with the test settings and 500 with the live ones. The browser tests should catch this on the pages that they open, but they don't open this one. Add one test that opens it, the hidden preview and the form with the live file settings.
8. **Opening the add form in two windows can lose text.** The plan sends the second window to the saved entry, so what was typed there is gone without a word. Show the "This was saved after you opened it here" message instead.
9. **Two more papers name the pages in the speed check:** ADR-0022, and the command table in `docs/PROJECT_MAP.md`, which says "All three pages". Add them to Task 7.
10. **GitHub's checks run for the first time when the pull request opens,** not when the branch is pushed. There is enough room. On 30 December the main check took 12.5 of its 30 minutes, the browser tests 4 of 20, and the speed check 2.5 of 15.
11. **For the deployment plan, which I write at the release check:**
    - The Pi can't go back by itself this time, because the release changes the database. So merge in the morning, on a day when the owner can sign in to the Pi.
    - The Pi's own check opens no page. Straight after the release, the owner should open `/about`, `/about/me` signed in and signed out, the sitemap and the form.
    - The way back must also be in the pull request's text, because Revert removes the plan from the project.

#### THE WAY BACK

To hide the page, untick "Show this page to visitors" and press Save: it is gone at once. To undo the whole release, press **Revert** on the pull request and merge the new one when its checks are green: allow 20 to 40 minutes plus the Pi's own time, between 07:00 and 22:45 Spain time, and the typed text stays in the database, unused.

There is no point of no return in the release itself. Ticking the box is different: search engines and web archives may keep what they have seen.

#### NOT CHECKED

- **The Pi and the live site.** I didn't contact either. No undo has ever been rehearsed on the real Pi, as far as the papers show. My trial doesn't count as one.
- **The real tables and the real form.** They don't exist yet. The undo should be tried again at the release check with the finished version, all six tables and Postgres 17.
- **Where the Pi's Postgres writes its log, and who can read it.** Finding 2 assumes the usual settings.
- **Whether `/about/me` fits its speed limits.** That needs the finished page.
- **The test suite.** I didn't run it, as others were using the same database.
- **The contrast figures, the wording and the look of the form.** Those are for the other reviewers.
- **The off-site backup.** The design says that it isn't set up. Until it is, the owner's own copy of the text is the only one that survives a broken disk.

## Architect

### Architect's review of the About me page plan

**VERDICT: PASS WITH CONDITIONS**

The plan is sound and fits how the project works. Every acceptance criterion has a task, the order works, and the release can be undone. Five things should be put right in the plan before the build. Each is small, and none changes the approved scope.

I tried the risky parts on a small copy of the planned form, with Django 6.1.4 and a private Postgres 16 database, all outside the repository. "Tried" below means that. "Read" means it comes from the code. File paths start at the repository's top folder.

#### FINDINGS

##### Conditions, worst first

**1. The first save can lose typed text without a word, and can copy it into the database's log. (Task 5, steps 1 and 3)**

- **What is wrong:** Once an entry exists, the plan sends every save from the "add" form to the saved entry. That covers two quick presses of Save. It also catches an add form still open in a second window, or reached with the Back button after the first save.
- **Lost text (tried):** The second window's text was gone, with no message. This breaks the plan's own promise in Review Focus 1, and the design's "nothing that was typed is lost".
- **The log (tried):** For two presses at once, the plan lets the second save fail in the database and catches the error. Postgres, with its normal settings, then wrote the whole failed command to its own log, name and intro included. The design says that what is typed isn't written to logs.
- **For the owner:** An evening's typing can vanish, and their details can stay in a log that nobody thinks of.
- **Smallest fix:** Use one lock for every save, in place of the plan's two mechanisms.
  - In `AboutMeForm.clean()`, take a Postgres advisory lock (`pg_advisory_xact_lock`, a "one at a time" sign held until the save ends). Then compare `saved_at`.
  - Redirect only GET from the add form. Let POST reach the "saved after you opened it" message.
  - Drop the `IntegrityError` catch.
- **Result (tried):** One job each time, the typed text stayed on the screen, and nothing was in the log.
- **Tests to change:** The "GET and POST" line in the first form test. Add a second add form with other text. The second of two quick presses now gets the refusal message, as it already does for later saves.

**2. Without JavaScript, the coloured half of the bold line is invisible. (Task 4, "Colours" and step 7)**

- **What is wrong:** The site's colours exist only once a script has set light or dark mode. Without it, `--about-pop` is empty and the words are transparent.
- **Tried in a browser:** "I turn messy problems into" was there, and "products people use" was blank. The words on today's `/about` have the same fault.
- **For visitors:** Without scripts, the page's most important sentence stops halfway. Criterion 11 says that the page works without JavaScript.
- **The planned test would miss it:** Playwright calls transparent words "visible".
- **Smallest fix (tried, works in light and dark):** Give both uses a fallback: `background: var(--about-pop, linear-gradient(CanvasText, CanvasText))`. Keep the `background-clip` lines after it. Add a check to `test_without_javascript` that the words are really drawn, for example that their background isn't `none`.

**3. Refusing an older copy of the form can drop a job from the screen. (Task 5, `test_an_older_copy_of_the_form_is_refused`)**

- **What is wrong:** If a job was deleted in another window, Django pairs the sent jobs with the shorter list in the database, and leaves out the last one.
- **Tried:** With three jobs sent and one deleted elsewhere, the save was refused correctly. The third job's text was missing from the page, and the titles sat over the wrong jobs.
- **For the owner:** The message says "Copy anything new", but some of it is no longer there to copy.
- **Smallest fix:** Add this case to the test. On the shared inline base, use a small formset class whose `get_queryset()` returns the sent forms' own entries once the forms are built. This took three lines, and all three jobs stayed.

**4. A real fault would look like "a short break" for ever, and nobody would be told. (Task 3, step 3)**

- **What is wrong:** The plan catches every database error in three places and only writes a log line. That is right for a stopped database. It also hides a missing table or column, for example after an old backup is restored.
- **Project rule (read):** ADR-0025 says that a page which catches an unexpected error calls `page_failed`, and that a failed query is still reported. `beara_bones/data/serving_payload.py` already does this.
- **For visitors:** The page could be down for weeks, and the owner would hear nothing.
- **Smallest fix:** Call `page_failed(request)` in the page and the switch, and `page_failed()` in the sitemap. It already stays silent when the database is only stopped, and sends no error text to Telegram. Add one test with a failed query.

**5. In dark mode the coloured words fall just under 3 to 1 between the measured points. (Task 4, step 2)**

- **What is wrong:** The test measures the three named colours, but the words also show every shade between them. I recalculated the plan's figures and they are right: 3.17 in light, 3.02 in dark, and 5.9 and 5.3 for the intro. Between lilac and coral in dark mode, the lowest is 2.97.
- **For visitors:** Nobody would notice. It needs all three glows at full strength in one spot. But criterion 12 says 3 to 1, and the test would pass while the figure is lower.
- **Smallest fix:** Change 70% to 68% for lilac and coral in dark mode, which gives 3.02 at the lowest point. Have the test measure points along the whole blend. Tell the owner, as they chose these colours from a picture.

The big numbers on `/about` sit on cards and are well clear, at 6.1 or more.

##### Notes

**6. Lists pasted from Word may keep their bullets. (Task 1, `split_lines`)** The plan removes a bullet "only when a space follows". Word usually puts a tab there. This is from general knowledge, not tried with Word. Fix: say "a space or a tab", and add a `"•\tLed a team"` line to the test.

**7. A hidden page can be told from a missing one by sending it a form. (Task 3)** Tried: a POST to the hidden page answered 403, and to a missing address 404. The code is public, so this reveals nothing secret, but the design says "exactly". Fix: mark the view `csrf_exempt`, don't limit it to GET, and compare POST in the test too. `test_vault_removed.py` already checks old addresses both ways.

**8. The top menu could give the hidden page away. (Task 3, `base.html`)** If "About" is marked only for `/about` and `/about/me`, the hidden page's "not found" has the mark and `/about/xx` doesn't. The planned test would catch it. Fix: mark everything under `/about/`, as "Data" does for `/data/`.

**9. "There is room for 3" can be hidden inside a folded section. (Task 6)** Tried: Django opens a section for a mistake in an entry, but not for too many entries. It is rare, as the Add button disappears at the limit. Fix: have `list_inline.html` also open a section that has a message of its own, and add this to `test_a_section_with_a_mistake_is_open`.

**10. Each line break counts as two letters. (Task 5)** Tried: a text of exactly 600 letters with one empty line was refused as 602. Fix: turn Windows line ends into single ones before counting.

#### The review questions

1. **Does it deliver every criterion?** Each of the 18 has a task. Criteria 11 and 12 have the gaps in findings 2 and 5. Criteria 6 and 16 are met as written, but finding 1 breaks the design rules behind them.
2. **Does it fit the project?** Yes, apart from finding 4. It reuses the site's styles, icons, demo command pattern, browser test classes and speed check.
3. **Is there a simpler way?** Only for the saves: one lock instead of two mechanisms (finding 1). The form is the biggest part of the work, and the owner chose it knowing that.
4. **What if an outside service fails?** Only the database matters here. Stopped is handled well. A database that hangs isn't, and the plan says so. I agree with leaving that, as the football page has the same risk.
5. **What about ten times the users or data?** No concern. `/about` gains one tiny lookup, and the new page needs about six.
6. **Can each task be built, tested and undone alone?** Yes, in the order given. "Still true today" exists from Task 5 but shows only from Task 6, which is harmless on a branch.
7. **Which assumptions did I check?** See below.

#### CHECKED

**Read**

- The plan, the design, the project map, the stakeholder list and the project's rules.
- The home app's code, the About and base templates, and the styles.
- The existing page, sitemap, sign-in, icon and browser tests.
- The speed check, the image script, ADR-0025 and the guide to going back.
- The installed Django's form and admin code.

**Tried, and the plan is right**

- The single entry with a fixed key saves correctly through the admin.
- A later save pressed twice adds one job.
- The admin's history holds only "Job 21", also after a delete.
- The database change contains only new tables, and passes the guide's own question before going back.

**Also confirmed by reading**

- ADR number 0031 is free, and all four interest icons are in the site's icon file.
- No existing test forbids a database lookup on `/about` or the sitemap.
- The view's own picture and description override the shared ones, as the plan expects.

**Estimated from file sizes:** the new page should weigh about 80 KB, against a limit of 125 KB.

#### NOT CHECKED

- **The test suite, the speed check and the type check:** not run, because other reviewers share this checkout and its test database.
- **The real pages in a browser:** I drew only the title and intro, with the site's own styles. The layout, the form on a phone and the accessibility check can't be judged until they exist.
- **The Pi:** whether its Postgres keeps the normal log settings, and who can read that log. The project's papers don't say.
- **Postgres 17:** my trial used version 16. I know of no difference that matters here.
- **Pasting from Word or a phone,** and any browser other than Chromium.
- **Whether the box lengths suit the owner's text:** only the owner can say (decision 3 in the plan).
