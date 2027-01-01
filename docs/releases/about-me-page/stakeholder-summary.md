# The About me page: summary for stakeholders

Written on 1 January 2027, before the release.

## In short

The site is getting a page about its owner, at `itsbillw.eu/about/me`. The owner writes it in the **admin**, the part of the site behind a sign-in. It stays hidden until they choose to show it, which can be days after the release.

[The picture](../../images/about-me-mockup.webp) shows the layout, with Robin Sample, who is made up.

## What changes, and for whom

**On the day of the release**

- **Visitors** see almost nothing new. The coloured words, the big numbers and the intro on the About page are easier to read, and that page now prints whole. The site is away for a minute or two while it restarts.
- **The owner** gets a form for writing the page, which can also be used on a phone-sized screen.

**Once the owner shows the page**

- **Somebody looking at the owner's work** can read whatever the owner fills in: who they are, what they do now, how they work, their jobs, courses and interests. Two links at the top of both pages, "About the site" and "About me", lead from one to the other.
- **Somebody learning from the project** can see how the page was built and why, but not the owner's own text, which is kept out of the project's public files. Those keep every old version for ever.
- **Football followers** will find the football pages as they were.

## Why it matters

The site shows how it was built, but not what its owner does for a living. This page gives the owner a place to say so, and to change it without a release.

## What was tried

AI testers used private copies of the site, with made-up people. All 18 points that the design asks for were met. They found one real fault: an end date typed with a month was lost, and the page then said that the job was still going on. That is mended.

The automatic tests passed on the final version. Two groups of football tests haven't run yet. GitHub runs them before the release.

## What it doesn't do yet

- **The homepage doesn't link to it.** You reach it from the About page, or with a link that somebody sends you. A homepage link is planned, without a date.
- It has no photo, no CV to download and no other languages.
- It keeps no older versions of the text. Once the page is shown, each save is public at once.
- A longer box, or a new kind of section, needs another release.

## Known limits

- **What has been public can't be fully taken back.** The owner can hide the page at once, but search engines, web archives and backups may keep a copy.
- Nobody has tried it on the live site, on a real phone, in Safari or Firefox, or with a screen reader (software that reads the page aloud).
- No real visitor has yet been asked whether the page is clear.
- While the database is stopped, as in the nightly backup, the page asks you to try again in a few minutes.
- The owner can lose text that isn't saved yet if their sign-in runs out. The form says what to do, and to keep a copy.

## What happens next

1. The owner reads [the evidence](evidence.md) and decides.
2. Before the release, they check that none of their details are in the project's public files.
3. The release goes live with the page hidden. [The plan](deployment-plan.md) says how, and how to undo it.
4. The owner tries the form with made-up words. Visitors may see Robin Sample for about a minute.
5. They write the real text, and show it to three people for ten seconds each. If one can't say who this is and what they do, the opening is rewritten.
6. The owner shows the page.
