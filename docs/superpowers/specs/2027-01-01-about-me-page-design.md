# An About me page: design

Status: **draft, 1 January 2027. Not approved yet.**

This file is public. The person in it, Robin Sample, is made up.

## Why

The owner decided on 27 December 2026 to add an "About me" page ([STAKEHOLDERS.md](../../STAKEHOLDERS.md)). The site shows the engineering, but nothing on it says that the owner is a product manager, or shows that work.

What the owner said on 1 January 2027:

- The page is "a bit of a biography/resume with experience, interests, etc".
- Their details must not be in this repository. GitHub keeps every old version for ever, and people can copy the project. The page itself is public, and Google may list it.
- `/about` still opens on the page about the site. The page about the owner is one step from there.

**Who it is for:** people sizing up the owner's work, such as a hiring manager or a peer. This is Claude's reading. The owner has seen it and hasn't corrected it.

## Goals

1. Somebody who opens the page knows within seconds who the owner is, what they do and what they stand for.
2. The owner can write and change all of it in the admin, from a phone, without a release.
3. None of the owner's details are in the repository, the tests or the project's papers.
4. Until the owner says so, visitors notice nothing.

**Not part of this:** a photo or any other upload, a CV to download, a version for printing, other languages, a blog, formatted text, a history of old versions of the text, and a link to the page from the homepage, the top menu or the footer.

**It has failed if** one of the owner's details ends up on GitHub, if the page goes live before the owner is ready, if the About page works less well than today, or if keeping it up to date is such a chore that it goes stale.

## Approaches

**Where the words live**

- **A form in the admin, with a box for each thing. Chosen by the owner.** The site does the layout, so the page can look designed. It can be edited from a phone, changes show at once, and the database backup covers it. It is the most to build, and a new kind of section needs a release.
- **One big text box in the admin,** for the whole page in Markdown (plain text with marks for headings and lists). Less to build and free in form, but it looks like a plain document and needs a new package.
- **A JSON or Markdown file on the Pi.** No change to the database. But every edit means signing in to the Pi, a typing slip could break the page, and the file would need a backup of its own.

**How visitors reach it**

- **A page of its own, `/about/me`, and a switch on both pages. Proposed by Claude, and the owner raised no objection.** It can be linked to, and Google can list it on its own.
- **One page that changes when you press a button.** The owner can't send anybody a link to their half, and Google sees one page about two things.

**The layout:** the owner saw three, and chose "Story first" over "Career first" (a card beside a timeline) and "At a glance" (small tiles). They then asked for an Education section.

## What visitors see

![The page on a computer and on a phone, with a made-up person](../../images/about-me-mockup.webp)

The picture shows the layout, not exact sizes. The page uses the site's own colours, cards and light and dark modes.

**The switch.** "Site | Me", at the top of `/about` and of `/about/me`. It is two ordinary links, so it works without JavaScript and with a keyboard. The one you are on is marked, also for screen readers (software that reads the page aloud). "About" stays marked in the top menu on both.

**The page, from top to bottom:**

| Section            | What it shows                                                                                                                                                | Left out when                      |
| ------------------ | ------------------------------------------------------------------------------------------------------------------------------------------------------------ | ---------------------------------- |
| **Opening**        | Name and role, one bold line whose second part is in colour, a short intro, the site's cartoon portrait with up to three tags                                | Never. Role, intro and tags may be |
| Its two buttons    | "See my experience" goes down to Experience. "Say hi" opens an email to the site's contact address                                                           | No jobs; no contact address is set |
| **Right now**      | Up to five lines, each with a label ("Learning") and a text. Under them, "Updated January 2027"                                                              | No lines                           |
| **How I work**     | Up to three cards, each with a title, a text and, if given, a link to proof                                                                                  | No cards                           |
| **Experience**     | Jobs: role, place, years. Each opens to show what the owner did, a list of results, and skills. The first is open. Opening one leaves the others as they are | No jobs                            |
| **Education**      | Course, place, years                                                                                                                                         | No entries                         |
| **Away from work** | Up to six interests, each with a title and, if given, an icon and a text                                                                                     | No interests                       |

- A section that is left out leaves no heading and no gap.
- A job with nothing more to show is a plain row, without an arrow that opens nothing.
- **Order.** Jobs and education sort themselves: what is still going on first, then the latest to end, then the latest to start. An entry without years goes last. The other lists follow a position number, as leagues do in the admin today.
- **In search results and link previews,** the title is the name and role, and the description is the start of the intro.

## How the owner edits it

There is one "About me" in the admin. Opening it leads straight to the form. It can be emptied or hidden, but not deleted, and a second can't be added.

```
About me                                              [ View page ]
  [ ] Show this page to visitors

  Name            [              ]   Role  [                    ]
  Bold line       [              ]   ...in colour  [            ]
  Intro           [                                             ]
  Tags            [        ] [        ] [        ]

  Right now       Position | Label | Text                   + Add
  How I work      Position | Title | Text | Link words | Link address   + Add
  Experience      Role | Place | From | To (empty: now)
                  What you did | Results, one per line | Skills, one per line   + Add
  Education       Course | Place | From | To (empty: now)   + Add
  Interests       Position | Icon | Title | Text            + Add
                                                            [ Save ]
```

- **Hidden at first.** While "Show this page" isn't ticked, visitors get "page not found" at `/about/me`, no switch on `/about`, and nothing in the list of pages for search engines (the sitemap). The site is exactly as it is today.
- **Preview.** Signed in, the owner sees the switch and the page also while it is hidden, with a line at the top: "Only you can see this page. Visitors can't until you tick 'Show this page to visitors'."
- **Changes show at once.** Nothing keeps an old copy of the page.
- **Name and bold line are needed before the page can be shown.** Everything else is optional. A mistake in the form says which box, and what to write instead.
- **Years are plain years,** such as 2019. "From" without "To" means "now", for a job and for a course: "2024 to now". A job needs "From". A course may have only "To", the year it was finished, and then shows that year alone: "2019". It may also have no years. "To" can't be before "From". The form says this beside the boxes.
- **Text is plain text.** An empty line starts a new paragraph. Code that somebody types is shown as typed, never run.
- **Links** go to an address on this site (`/data/how-it-works`) or to a full `https://` address. Anything else is refused.
- **Icons** come from a short list in plain words: football, music, books, film, games, cooking, cycling, photography, travel, gardening, home servers and code.
- **"Updated"** is the month when a Right now line was last added, changed or removed. Saving the form without touching them doesn't move it.
- Above the form, two reminders: everything here is public once shown, so no phone number, home address or anything about other people; and an employer may be described instead of named ("a transport company"). Today the site calls the owner only "Bill", so a list of employers would tie that name to a whole career.

## Rules the build must keep

- **The owner's real details go in only through the admin of the live site,** typed by the owner. Never in code, tests, demo data, pictures, pull requests or a conversation with Claude. All of those use Robin Sample.
- **`/about` must still open when the database doesn't answer.** Today it needs no database for a visitor, and the nightly backup may stop the database for a while. Looking up whether to show the switch is new. If that fails, the page opens without the switch.
- **What is typed isn't written to logs or sent in Telegram messages,** as ADR-0025 asks for failed pages.
- **Only somebody signed in to the admin with the right to see the About me entry gets the preview.** To anybody else a hidden page answers exactly as an address that doesn't exist.
- **The database change only adds tables.** So the version before still runs beside them.
- **No new package, and nothing loaded from another site.**
- The speed limits of the other pages stay as they are. `/about/me` gets the same limits as `/about`. The icons are in one file that every page loads, so the new ones count everywhere.
- **The made-up person is demo data,** loaded by a command as the demo league is, and refused on the live site in the same way. The speed check and the browser tests use it.

## How we know that it works

1. With nothing filled in, or with "Show this page" unticked, a visitor sees `/about` as today with no switch, `/about/me` answers "page not found", and the sitemap doesn't have it.
2. With the page shown, both pages have the switch with the right half marked, "About" is marked in the top menu, and the sitemap has `/about/me`.
3. Everything in the form appears in its place on the page, and each section that is empty is gone, heading included. With only a name and a bold line the page still looks finished.
4. Jobs and education are in the right order and show the right years, including two jobs that are both still going on, a course still being studied, a course with only the year it was finished, and one with no years.
5. The owner, signed in, can preview the hidden page and sees the line that says so. A visitor and a signed-in account without the right can't.
6. The form refuses: showing the page without a name or a bold line, "To" before "From", a fourth How I work card, and a link such as `javascript:…` or `http://…`. Each message says what to do.
7. Typed code appears as text.
8. "Updated" moves when a Right now line changes, and stays when something else does.
9. With the database stopped, a visitor can still open `/about`.
10. The page works at 1280, 390 and 320 pixels, in light and dark, with a keyboard alone and without JavaScript. The automatic accessibility check finds nothing.
11. `/about/me`, filled with the made-up person, is within its speed limits, and the other pages are within theirs.
12. The form can be filled in on a phone 390 pixels wide, without anything out of reach.
13. The demo command refuses to run on the live site's settings.

## Putting it live, and going back

It is in the **high care** lane, as it keeps personal data. That is the owner's own, and is meant to be read.

1. The release adds empty tables. Visitors notice nothing.
2. The owner fills in the form, previews it on a phone and a computer, and ticks the box.

**To take the page down,** untick the box. It is gone at once.

**To undo the release,** press **Revert** on the pull request. The tables stay behind, unused, with what the owner typed. If the release comes back later, so does the text. As the release changes the database, the Pi doesn't go back by itself if something fails: it sends a message.

**What taking something off the page doesn't do.** Google and web archives may keep a copy for a while, or for good. Database backups keep the old text until they are replaced: the newest 10 on the Pi, and 90 days off-site.

**The text is as safe as the database backups.** [The project map](../../PROJECT_MAP.md) says that nobody has confirmed the off-site backup is running. Until it is, the owner should keep a copy of the text somewhere else.

## Papers that change with it

- A decision record, ADR-0031: the owner's details live in the database, and why.
- `STAKEHOLDERS.md`: the page moves from "next" to "done", and "How open is open" names this as something kept out of the repository, with the reason.
- The project map, the README, and the guide to working on the project (the demo command).
- The draft brief for a site that anyone can make their own, on its own branch, puts the About text in a public settings file. For the page about the owner, this design replaces that.

## Left to the builder

The names of the tables and boxes in the code, how long each text may be (long enough for the mockup with room to spare, short enough for the layout), how the one entry is kept to one, which Bootstrap icons stand for the twelve words, the exact wording of messages, what `/about/me` says while the database is stopped, and the order of the work.
