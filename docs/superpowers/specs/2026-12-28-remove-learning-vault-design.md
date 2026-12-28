# Remove the learning vault: design

Status: **approved by the owner on 28 December 2026,** who also agreed to build it without `/trio-review` and `/plan-review`. `/release-check` stays.

## Why

The owner decided on 27 December 2026 to remove the vault ([STAKEHOLDERS.md](../../STAKEHOLDERS.md)). It is the site's only private part, only the owner ever used it, and it is about 9,600 lines of code to look after. What is left is a simpler site that is open to everybody.

What the owner said on 28 December 2026:

- They are the site's only user, and theirs is the only account.
- They have deleted all the files they had in the vault. Nothing in it needs saving.
- No stakeholder is at risk.

## Goals

1. The vault is gone: its pages, its links, its code, its tests, its settings, its packages and its tables.
2. The owner can still sign in, see **Refresh pipeline** and open the site's admin.
3. No copy of the old files stays behind, on the Pi or in the off-site backup.

**Not part of this:** the "About me" page, a blog, and any change to the football pages.

**It has failed if** the owner can't sign in, or if badges, backups or the nightly update work less well than before.

## Approaches

- **One release that removes everything, then a short clean-up by hand. Chosen.** Nothing needs saving, so there is no reason to wait.
- **Two releases, two weeks apart:** first hide the vault, then delete its data. This was the first proposal. It only protected files that might have been missed, and there are none.
- **Hide the links and leave the code.** Quick, but all the upkeep stays, and so does the risk that comes with a private area.

## What changes for people

| Where               | Now                                                | After                                                                                              |
| ------------------- | -------------------------------------------------- | -------------------------------------------------------------------------------------------------- |
| Menu at the top     | Home, Data, **Learning**, Services, About          | Home, Data, Services, About                                                                        |
| Homepage            | A vault card and a football card                   | The football card, across the full width. No gap where the vault was                               |
| Top right, visitors | **Sign in**, which no visitor can use              | Nothing. The light and dark switch stays                                                           |
| Bottom line         | Source on GitHub, Version                          | The same, and a small link, **Owner sign-in**                                                      |
| Signing in          | The vault's page, `/learning/login/`               | The admin's page, `/admin/login/`, which already exists. Then back to the page the owner came from |
| Top right, owner    | Account menu: Learning vault, Site admin, Sign out | Account menu: Site admin, Sign out. Signing out leads to the homepage                              |
| Old addresses       | `/learning/…`                                      | The site's own "page not found"                                                                    |

Staying signed in works as with "Remember me" today: two weeks.

## Rules the build must keep

- **Sign-in is protected as before.** Five wrong passwords still lock the account for 15 minutes, whatever the case of the name, and for each address on its own. Those tests move to the admin's sign-in page. None is dropped.
- **A test goes only when what it tests goes.** Tests of shared things that happen to use the vault are pointed at what stays: the sign-in lock, the page checks for accessibility, the file store's rules, the real-store test and the off-site copy.
- **Badges behave exactly as today.** `home/file_store.py` loses only what the vault alone used.
- **The off-site copy goes on for the database and the football files.** It no longer looks at the vault's files, so the bucket can be deleted without the nightly backup failing.
- **The tables go in a database change that also works on an empty database** and leaves no trace of the vault in Django's own records. So if the release has to be undone, the old version makes the vault's tables again, empty.
- **The site's admin, the accounts and the football tables aren't touched.**
- The speed limits of the football page and the homepage stay as they are.
- A decision record, ADR-0030, says why the vault went. The README, the guides, `AGENTS.md`, the project map and `STAKEHOLDERS.md` no longer describe or promise it. Dated papers and older decision records stay, with a note where they would mislead.

## The clean-up on the Pi, by the owner

Claude never touches live data. After the release works, the owner does this once, from a checked list in the deployment plan:

1. **Delete the vault's folder in the file store.** It should be empty, but failed uploads could leave hidden pieces, and before 24 December 2026 the vault could say "deleted" when a file had stayed.
2. **Delete the vault's files in the off-site backup.** This matters most. **The off-site copy never deletes, so the files deleted in the vault are still there.**
3. **Clear the site's saved copies,** which can still hold the text of deleted notes.
4. Take three settings that nothing reads any more out of the Pi's settings file. Leaving them does no harm. The same goes for the vault's address in the web server's settings.

Each step says what to type, what should appear, and how to check that nothing of football's is touched. Old database backups hold the notes' titles, not their text. They go by themselves: on the Pi as newer ones replace them, off-site after 90 days.

**The clean-up can't be undone. The release can.**

## How we know that it works

1. No page links to the vault, and every old address answers "page not found".
2. Signed out, there is no **Sign in** at the top of any page, and **Owner sign-in** is in the bottom line.
3. From the football page: press **Owner sign-in**, sign in, land on the football page again, and see **Refresh pipeline**. Then sign out and land on the homepage.
4. Five wrong passwords lock the admin's sign-in page for 15 minutes.
5. The homepage has no gap at 1280, 390 and 320 pixels, light and dark.
6. On a copy of a database with vault data in it: the update removes every vault table and changes no other. Going back to the version before then works, with an empty vault. Going forward again works too.
7. The update also works on an empty database.
8. With the vault's bucket deleted, the off-site copy and the restore test pass.
9. No code, setting or package of the vault is left. A search for "learning" and "vault" finds only ordinary words, dated papers, the decision record and the database change.
10. All tests, the speed limits and the accessibility checks pass.

## Going back

Press **Revert** on the pull request. The site is as before within minutes, with an empty vault. The release changes the database, so the Pi doesn't go back by itself if something fails: it sends a message, and the owner decides.

## Left to the builder

The order of the work, how the football card fills its row, the exact wording of the "removed" notes in older records, and whether `django-htmx` is still needed once the vault is gone.
