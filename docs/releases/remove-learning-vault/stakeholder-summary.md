# The learning vault is removed: summary

**Not on the site yet.** This describes the version tested on 28 December 2026. The owner hasn't approved the release yet.

## What changes

The learning vault was a private library of notes on [itsbillw.eu](https://itsbillw.eu). It goes, with everything that belonged to it:

- **"Learning" leaves the menu,** and the vault's card leaves the homepage. The football card takes the full width.
- **The vault's old addresses say "page not found".**
- **"Sign in" goes from the top of the page,** as no visitor could use it. A small link at the bottom, "Owner sign-in", takes its place.
- **The owner signs in on the site's admin page,** and then comes back to the page they were on. Five wrong passwords still lock the account for 15 minutes.
- **The homepage's opening words, and the picture shown when somebody shares a link to the site, no longer mention notes.** They described the vault.

The football pages stay as they are.

## Who it is for, and why it matters

- **Visitors** get a simpler site, without a door that they can't open. Apart from the admin, everything on it is open to everybody.
- **The owner** has less to look after. The vault was the only private part of the site, and the owner says that nobody else used it. One piece of outside software that is no longer maintained goes with it.

No visitor has been asked, and there are no visitor numbers. So we don't know whether anybody will notice.

## What it doesn't do yet

- **It doesn't delete the vault's old files.** The owner deleted them in the vault, but copies can remain in the backup kept away from the site's own computer. No web address leads to them. The owner deletes them by hand after the release, with [a checked list](clean-up.md).
- **It doesn't add anything new.** The "About me" page is separate work.

## Known limits

- **What was in the vault can't be brought back on the site.** The release can be undone, but the vault then comes back empty. The owner says that nothing in it is needed.
- **After an undo, removing the vault again takes one extra step.** Without it, the vault's pages would go, but its place in the database would stay.
- **If the new version doesn't start, the site stays down until the owner steps in.** It can't go back by itself this time. An AI tried the way back on a private copy, and it worked. No person has practised it.
- **Older copies of the database still hold the titles of notes,** but not their text. They go by themselves, the last ones after about 90 days.
- The sign-in page doesn't look like the rest of the site.
- It hasn't been tried on the live site, on a real phone, in Safari or Firefox, or with a screen reader (software that reads the page aloud).
- Two automatic checks couldn't run where this was tested. One looks for known faults in outside software. The other looks at how the football calculations are built, which this release doesn't change. Both run on GitHub before the release.

## What happens next

1. The owner decides on two open questions: whether the extra step after an undo is acceptable, and whether to wait until the last release has been watched to its end, on the morning of 30 December 2026.
2. The owner approves the evidence and [the plan for the release](deployment-plan.md), checks that they can sign in the new way, and releases it.
3. The owner watches the site until the second morning after the release. If something is wrong, the release can be undone.
4. Then the owner deletes the old files. **That can't be undone, and only then is the vault really gone.**

The full record of what was tested is in [evidence.md](evidence.md). Why the vault went is in [the decision record](../../adr/0030-the-learning-vault-is-removed.md).
