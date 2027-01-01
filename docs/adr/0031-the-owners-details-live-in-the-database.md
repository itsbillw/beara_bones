# ADR-0031: The owner's details live in the database

**Status:** Accepted, 1 January 2027. Design: `docs/superpowers/specs/2027-01-01-about-me-page-design.md`.

## Context

The site is getting a page about its owner, at `/about/me`: who they are, what they do, their jobs, courses and interests. This repository is public. GitHub keeps every old version of it for ever, and anybody can copy it. The owner wants to write and change the page themselves, also from a phone, without a release.

## Decision

- **The words are typed into the live site's admin and kept in its database,** in six tables of the `home` app: one entry, and its lines, cards, jobs, courses and interests. None of them is in the repository. Code, tests, demo data and pictures use Robin Sample, who is made up.
- **Not a JSON or Markdown file on the Pi.** Every edit would mean signing in to the Pi, a typing slip could break the page, and the file would need a backup of its own.
- **Not one big text box** for the whole page in Markdown. It is less to build, but the page would look like a plain document, and it needs a new package.
- **The admin's history holds numbers, not words.** It calls entries "Job 2" or "Course 1". Otherwise a name that the owner takes off the page would stay there, and in every new backup.
- **Saves happen one at a time,** the first ever included: every save takes one lock. It locks the entry's row too, as the command that hides the page in a hurry knows nothing of that lock. The form can then refuse a copy that is older than what is saved, and tell a second press of Save from a new one. It must refuse before the database does: Postgres writes a command that it refuses to its log, words and all.
- **Each saved state of the form has an address of its own,** in the part after "#". After Back, a browser fills in what was typed before, which may be older than what was saved since. With another address, it doesn't.
- **The release only creates tables.** So the version before runs beside them, and the release can be undone by reverting it. No rule is put in the database as a constraint, as the guide to going back would stop at one.
- **The database change is never changed once it has been on the live site.** The database remembers the file by its name, also after an undo. Every correction goes in a new file.

## Consequences

- **A new kind of section needs a release,** and so does a longer box.
- **Undoing the release leaves the tables,** unused, with what was typed. If the release comes back, so does the text, and the page too if it was shown: untick the box first. To be rid of the words, empty the form and save before reverting.
- **Taking something off the page doesn't remove every copy.** Google and web archives may keep one for a while, or for good. Database backups keep the old text until they are replaced: the newest 10 on the Pi, and 90 days off-site once that is set up. A separate backup at 04:00 may hold it too, and the project doesn't know where that one goes or for how long ([question 8 of the project map](../PROJECT_MAP.md#8-questions-for-you)).
- **Restoring a backup brings back the text of that day.** So the restore guide hides the page, and the owner reads it before showing it again.
- **The text is only as safe as the database backups,** and there is no history: a job deleted by mistake is gone. The owner keeps a copy of the text elsewhere.
- **Typed text can be lost on the way to Save.** So sign in afresh before a long session, and keep a copy of the text elsewhere. What was tried below was tried in Chromium, on a private copy, on 1 January 2027; Safari, Firefox and a phone weren't.
  - **The sign-in runs out** (it lasts two weeks) while the form is open. Save leads to the sign-in page. With a new sign-in, as from another tab, Back brought back what was typed in the boxes that were already there, and the tick showed what is saved. A job or line that had been added and not saved didn't come back. A card is added in the same way, but wasn't tried. Signing in on that page itself opens the form as it was last saved, without what was typed. Pressing Back twice then brought it back, again only in the boxes that were already there, and not once something had been saved in between. Nobody would guess that, so the form says to sign in in another tab.
  - **The database is stopped** when Save is pressed. The general error page shows and nothing is saved. Once the database is back, reload that page and agree to send the form again: all that was typed is sent, added entries too. Back, once the database is back, brings back only the boxes that were already there, and the tick shows what is saved. Back while the database is still stopped loses everything typed.
- If the database ever refuses a save for a reason nobody foresaw, its log may hold what was typed, and so may the site's own. So neither is for pasting into a conversation.
