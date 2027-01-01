# An About me page: design

Status: **approved by the owner on 1 January 2027,** after the [trio review](../../releases/about-me-page/trio-review.md). The colours were corrected the same day, as the owner chose, when planning showed that the first ones were too pale on a phone.

This file is public. The person in it, Robin Sample, is made up.

## Why

The owner decided on 27 December 2026 to add an "About me" page ([STAKEHOLDERS.md](../../STAKEHOLDERS.md)). The site shows the engineering, but nothing on it says that the owner is a product manager, or shows that work.

What the owner said on 1 January 2027:

- The page is "a bit of a biography/resume with experience, interests, etc".
- Their details must not be in this repository. GitHub keeps every old version for ever, and people can copy the project. The page itself is public, and Google may list it.
- `/about` still opens on the page about the site. The page about the owner is one step from there.

**Who it is for:** people sizing up the owner's work, such as a hiring manager or a peer. This is Claude's reading. The owner has seen it and hasn't corrected it.

## Goals

1. Somebody who opens the page knows within seconds who the owner is, what they do and what they stand for. Three people try it before it goes live ([below](#putting-it-live-and-going-back)).
2. The owner can write and change all of it in the admin, from a phone, without a release.
3. None of the owner's details are in the repository, the tests or the project's papers.
4. Until the owner says so, visitors notice nothing but easier-to-read colours on `/about`: its coloured words and its intro.

**Not part of this:** a photo or any other upload, a CV to download, a version for printing, other languages, a blog, formatted text, a history of old versions of the text, and a link to the page from the top menu or the footer.

**Later, as a small change of its own:** a link from the homepage, decided by the owner. Today its links to `/about` say "How it's built" and "Under the hood", so few people who start there will look for a person. The link shows only while the page does, and the homepage must still open when the database is stopped. Until it is done, it is on the project map's list of work put off.

**It has failed if** one of the owner's details ends up on GitHub, if the page goes live before the owner is ready, if the About page works less well than today, if people who open the page still can't say what the owner does, or if keeping it up to date is such a chore that it goes stale.

## Approaches

**Where the words live**

- **A form in the admin, with a box for each thing. Chosen by the owner.** The site does the layout, so the page can look designed. It can be edited from a phone, changes show at once, and the database backup covers it. It is the most to build, and a new kind of section needs a release.
- **One big text box in the admin,** for the whole page in Markdown (plain text with marks for headings and lists). Less to build and free in form, but it looks like a plain document and needs a new package.
- **A JSON or Markdown file on the Pi.** No change to the database. But every edit means signing in to the Pi, a typing slip could break the page, and the file would need a backup of its own.

**How visitors reach it**

- **A page of its own, `/about/me`, and a switch on both pages. Proposed by Claude, and the owner raised no objection.** It can be linked to, and Google can list it on its own.
- **One page that changes when you press a button.** The owner can't send anybody a link to their half, and Google sees one page about two things.

**Smaller than a page.** The product advisor put two to the owner: one line on the homepage that says "product manager", or a link to a profile on another site. Either is far less work, and leaves out the biography, the experience and the interests. The owner chose to go on with the page.

**The layout:** the owner saw three, and chose "Story first" over "Career first" (a card beside a timeline) and "At a glance" (small tiles). They then asked for an Education section.

## What visitors see

![The page on a computer and on a phone, with a made-up person](../../images/about-me-mockup.webp)

The picture shows the layout, not exact sizes. The page uses the site's own colours, cards and light and dark modes.

**The switch.** "About the site | About me", at the top of `/about` and of `/about/me`. The owner chose these words over "Site | Me", as "Me" can look like an account button. It is two ordinary links, so it works without JavaScript and with a keyboard. The one you are on is marked, also for screen readers (software that reads the page aloud). "About" stays marked in the top menu on both.

**The page, from top to bottom:**

| Section            | What it shows                                                                                                                                                | Left out when                      |
| ------------------ | ------------------------------------------------------------------------------------------------------------------------------------------------------------ | ---------------------------------- |
| **Opening**        | Name and role, one bold line whose second part is in colour, a short intro, the site's cartoon portrait with up to three tags                                | Never. Role, intro and tags may be |
| Its two buttons    | "See my experience" goes down to Experience. "Say hi" opens an email to the site's contact address                                                           | No jobs; no contact address is set |
| **Right now**      | Up to five lines, each with a label ("Learning") and a text. Under them, "Updated January 2027"                                                              | No lines                           |
| **How I work**     | Up to three cards, each with a title, a text and, if given, a link to proof                                                                                  | No cards                           |
| **Experience**     | Jobs: role, place, years. Each opens to show what the owner did, a list of results, and skills. The first is open. Opening one leaves the others as they are | No jobs                            |
| **Education**      | Course, place, years                                                                                                                                         | No entries                         |
| **Away from work** | Up to six interests, each with a title and, if given, one of four icons and a text                                                                           | No interests                       |

- A section that is left out leaves no heading and no gap.
- A job with nothing more to show is a plain row, without an arrow that opens nothing.
- **Order.** Jobs and education sort themselves: what is still going on first, then the latest to end, then the latest to start. An entry without years goes last. The other lists follow a position number, as leagues do in the admin today.
- **In search results and link previews,** the title is the name and role, and the description is the start of the intro. A shared link shows the cartoon portrait, with a description to match. The other pages keep the site's general picture, which says "a Django playground".
- **The coloured words and the intro are easier to read,** on both pages. The coloured words, and the big coloured numbers on `/about`, are darker in light mode and a little paler in dark mode. The intro takes the main text colour instead of grey. On a phone both sit on the page's soft glows, where today's colours are too pale in either mode. Large text needs 3 to 1 and small text 4.5. Where the glows are strongest, the new words reach 3.2 in light mode and 3.0 in dark, and the intro 5.9 and 5.3. [The picture](../../images/about-me-colours.webp) shows today's colours, the ones first approved (2.0 to 1 on a phone) and these.

## How the owner edits it

There is one "About me" in the admin. Opening it leads straight to the form. It can be emptied or hidden, but not deleted, and a second can't be added.

```
About me                    [ Save ]  [ View saved page ]
  [ ] Show this page to visitors
      While this is ticked, every save is public at once.

  Name            [                        ]
  Role            [                        ]
  Bold line       [                        ]
  ...in colour    [                        ]
  Intro           [                        ]   up to N letters
  Tags            [        ] [        ] [        ]

  v Right now                                    + Add a line
      Position | Label | Text
      [ ] Still true today (moves the "Updated" date)
  v How I work                                   + Add a card
      Position, Title, Text, Link words, Link address
  v Experience                                   + Add a job
      v Senior product manager, 2022 to now
          Role    [                        ]
          Place   [                        ]
                  You can describe it: "a transport company"
          From    [ 2022 ]
          To      [      ]  Empty means now
          What you did, Results (one per line), Skills (one per line)
      > Data product manager, 2018 to 2022
  > Education                                    + Add a course
      Course, Place, From, To (empty means now)
  > Interests                                    + Add an interest
      Position, Icon, Title, Text
                                                 [ Save ]
```

- **Hidden at first.** While "Show this page" isn't ticked, visitors get "page not found" at `/about/me`, no switch on `/about`, and nothing in the list of pages for search engines (the sitemap). But for the colours, the site is as it is today.
- **Preview.** Signed in, the owner sees the switch and the page also while it is hidden, with a line at the top: "Only you can see this page. Visitors can't until you tick 'Show this page to visitors'."
- **Changes show at once.** Nothing keeps an old copy of the page. So once the page is live there is no preview, and a half-written job is public when it is saved. The form says so beside the tick box, and each save answers "Saved. Visitors can see this now" or "Saved. Only you can see this".
- **Made for a phone.** The boxes are stacked and each section folds, so nothing scrolls sideways. There is a Save at the top and at the bottom, and both stay on the form. "View saved page" opens in a new tab, so text that isn't saved yet isn't lost.
- **Nothing is cut without a word.** Each box says how long its text may be. Text that is too long is refused with a message, and stays in the box.
- **Name and bold line are needed before the page can be shown.** Everything else is optional. A mistake in the form says which box, and what to write instead.
- **Years are plain years,** such as 2019. "From" without "To" means "now", for a job and for a course: "2024 to now". A job needs "From". A course may have only "To", the year it was finished, and then shows that year alone: "2019". It may also have no years. "To" can't be before "From". The form says this beside the boxes.
- **Text is plain text.** An empty line starts a new paragraph. Code that somebody types is shown as typed, never run.
- **Links** go to an address on this site (`/data/how-it-works`) or to a full `https://` address. Anything else is refused.
- **Icons** are football, books, home servers and code, or none. The owner chose four over twelve: the site already has pictures for these, so no page gets heavier.
- **"Updated"** is the month when a Right now line was last added, changed or removed. Saving the form without touching them doesn't move it, unless the owner ticks "Still true today".
- Beside "How I work", a hint: a card says most with a link to a real decision, such as why the notes library was removed. It is advice, not a rule.
- Above the form, two reminders: everything here is public once shown, so no phone number, home address or anything about other people; and an employer may be described instead of named ("a transport company"). Today the site calls the owner only "Bill", so a list of employers would tie that name to a whole career.

## Rules the build must keep

- **The owner's real details go in only through the admin of the live site,** typed by the owner. Never in code, tests, demo data, pictures, pull requests or a conversation with Claude. All of those use Robin Sample.
- **A stopped database takes down as little as possible.** Today a visitor's `/about` and the sitemap need no database, and a nightly backup may stop it for a while. Looking up whether the page is shown is new. If that fails, `/about` opens without the switch, and the sitemap leaves the page out. `/about/me` says "This page is taking a short break. Please try again in a few minutes", with a link to `/about`. It answers with the code that means "try again later" (503), as search engines may drop a page that says "not found".
- **What is typed isn't written to logs or sent in Telegram messages,** as ADR-0025 asks for failed pages. **The admin's own history calls entries "Job 2" or "Course 1",** never by what is in them. Otherwise a name that the owner takes off the page would stay there, and in every new backup.
- **Only somebody signed in to the admin with the right to see the About me entry gets the preview.** To anybody else a hidden page answers exactly as an address that doesn't exist.
- **The database change only creates tables,** and holds nothing else. So the version before still runs beside them, and [the guide to going back](../../deployment.md#4-go-back-to-the-version-before) allows pressing Revert: it stops at any change that isn't a new table, column or index. The one "About me" entry is made when the owner first saves the form, not by the release.
- **No new package, and nothing loaded from another site.**
- The speed limits of the other pages stay as they are. `/about/me` gets the same limits as `/about`. If the portrait doesn't fit in them, it gets smaller. The limit doesn't get bigger.
- **The made-up person is demo data,** loaded by a command as the demo league is, and refused on the live site in the same way. The demo league's command can be forced. This one refuses, also when forced, if the form holds anybody but Robin Sample, as it would write over the owner's text. The speed check and the browser tests use it.

## How we know that it works

1. With nothing filled in, or with "Show this page" unticked, a visitor sees `/about` as today but for its new colours, with no switch. `/about/me` answers "page not found", and the sitemap doesn't have it.
2. With the page shown, both pages have the switch with the right half marked, "About" is marked in the top menu, and the sitemap has `/about/me`.
3. Everything in the form appears in its place on the page, and each section that is empty is gone, heading included. With only a name and a bold line the page still looks finished.
4. Jobs and education are in the right order and show the right years, including two jobs that are both still going on, a course still being studied, a course with only the year it was finished, and one with no years.
5. The owner, signed in, can preview the hidden page and sees the line that says so. A visitor and a signed-in account without the right can't.
6. The form refuses: showing the page without a name or a bold line, "To" before "From", a fourth How I work card, text that is too long, and a link such as `javascript:…` or `http://…`. Each message says what to do, and nothing that was typed is lost.
7. Typed code appears as text.
8. "Updated" moves when a Right now line changes or "Still true today" is ticked, and stays when something else changes.
9. Each save says whether visitors can see the result.
10. With the database stopped, a visitor can still open `/about` and the sitemap, and `/about/me` asks them to try again in a few minutes.
11. The page works at 1280, 390 and 320 pixels, in light and dark, with a keyboard alone and without JavaScript. The automatic accessibility check finds nothing.
12. On both pages, in light and dark, the coloured words reach 3 to 1 and the intro 4.5 to 1, also where the glows behind them are strongest. This is worked out from the colours, as the automatic check can't be relied on for blended text.
13. `/about/me`, filled with the made-up person, is within its speed limits, and the other pages are within theirs.
14. The form can be filled in on a phone 390 pixels wide, without scrolling sideways and with nothing out of reach.
15. A link to `/about/me` shows the portrait in previews. Links to other pages show what they show today.
16. After a job is added, changed and deleted, the admin's history holds nothing that was typed.
17. The demo command refuses to run on the live site's settings. It also refuses, when forced, to write over anybody but Robin Sample.
18. The database change creates tables and does nothing else.

**By hand, as a test can't hold the words it looks for:** before the pull request is merged, the owner searches every version of the project for their surname and their employers, with [the command in the plan](../plans/2027-01-01-about-me-page.md#by-hand-before-the-pull-request-is-merged). GitHub's own search isn't enough, as it looks only at the main branch as it is now.

## Putting it live, and going back

It is in the **high care** lane, as it keeps personal data. That is the owner's own, and is meant to be read.

1. **Before the build, the owner drafts the text,** outside the repository and not with Claude. They say only which boxes don't fit, as changing a box is cheap now and needs a release later.
2. The release adds empty tables. Visitors notice nothing but the new colours on `/about`.
3. The owner fills in the form and previews it on a phone and a computer.
4. **Three people see the preview for ten seconds,** on the owner's own screen. Who is this, and what do they do? If one of them can't say, the owner rewrites the opening first. Their answers stay out of the repository.
5. The owner ticks the box and saves.

**To take the page down,** untick the box and press Save. It is gone at once.

**To undo the release,** press **Revert** on the pull request. The tables stay behind, unused, with what the owner typed. If the release comes back later, so does the text, and the page too if it was shown: untick the box first. To be rid of the words, empty the form and save before pressing Revert. As the release changes the database, the Pi doesn't go back by itself if something fails: it sends a message.

**What taking something off the page doesn't do.** Google and web archives may keep a copy for a while, or for good. Database backups keep the old text until they are replaced: the newest 10 on the Pi, and 90 days off-site once that is set up. A separate backup at 04:00 may hold it too, and the project doesn't know where that one goes or for how long ([question 8 of the project map](../../PROJECT_MAP.md#8-questions-for-you)).

If the database ever refuses a save for a reason nobody foresaw, its log on the Pi may hold what was typed. The form is built so that it never comes to that.

**Restoring a backup** brings back the text of that day. The restore guide hides the page, and the owner reads it before ticking the box again.

**The text is as safe as the database backups.** On 29 December 2026 the owner looked on the Pi, and [the off-site backup wasn't set up](../../releases/no-lost-data/trio-review.md#checked-after-the-reviews). Until it is, the text is only on the Pi's one disk. There is no history either, so a job deleted by mistake is gone. The owner should always keep a copy of the text somewhere else.

## Papers that change with it

- A decision record, ADR-0031: the owner's details live in the database, and why.
- `STAKEHOLDERS.md`: the page moves from "next" to "done", and "How open is open" names this as something kept out of the repository, with the reason.
- The project map (with the homepage link on its list of work put off), the README, and the guide to working on the project (the demo command).
- The draft brief for a site that anyone can make their own, on its own branch, puts the About text in a public settings file. For the page about the owner, this design replaces that. If that brief goes ahead, the owner's name will live in two places: its settings file and this form.

## Left to the builder

The names of the tables and boxes in the code (the code behind `/about` is called `about_me` today, so it needs a new name first), how long each text may be (long enough for the mockup with room to spare, short enough for the layout), how the one entry is kept to one without a rule of its own in the database change, which of the site's pictures stand for the four icons, the exact wording of other messages, whether the new lookup on `/about` needs a time limit for a database that hangs instead of stopping, and the order of the work.
