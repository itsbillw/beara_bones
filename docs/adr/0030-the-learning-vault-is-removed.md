# ADR-0030: The learning vault is removed, and the owner signs in at the admin

**Status:** Accepted, 28 December 2026. Design: `docs/superpowers/specs/2026-12-28-remove-learning-vault-design.md`.

## Context

The site had a private library of notes and PDFs, by invitation only, called the learning vault. Only the owner ever used it. It was about 9,600 lines of code, the only part of the site with other people's privacy at stake, and the reason for four extra packages, one of which its makers had stopped looking after. The owner had already deleted their files, so nothing in it needed saving.

## Decision

- **The vault goes in one release:** its pages, code, tests, settings, packages and seven tables, and what Django's own records and the admin's history kept about them. Its old addresses answer "page not found". Hiding the links and keeping the code was the other way. It would have kept all the upkeep, and the risk of a private area.
- **The owner signs in on the admin's own page,** `/admin/login/`, through a small "Owner sign-in" link at the bottom of every page, and comes back to the page they were on. Five wrong passwords lock the account for 15 minutes, as before.
- **The files are deleted by hand,** by the owner, once a nightly backup from after the release is off the Pi ([the clean-up list](../releases/remove-learning-vault/clean-up.md)). A program with a mistake in it could delete football's files, and the off-site copy never deletes ([ADR-0015](0015-offsite-backups-copy-never-sync.md)).

## Consequences

- The sign-in page isn't styled like the rest of the site.
- **Only staff can sign in,** and an account that isn't staff can't sign out there either. The owner's is the only account.
- **A blog** would need pages, a table and a way to write, for which the admin could do. It needs no accounts for readers. **A members' area** would need a good deal more: a sign-in and a sign-out page of its own, a way to join and to reset a password, tests that keep members apart, and a promise about what is kept and for how long.
- **Undoing the release brings the vault back empty.** The version before makes its tables again. What was in them is only in the older copies of the database.
- After an undo, a second removal needs a new file name for the database change, as Django remembers the old one and would skip it.
- After the clean-up, an undo also needs the vault's bucket back, empty, or the nightly off-site backup fails ([the steps](../deployment.md#the-learning-vaults-removal-once-after-the-release-that-removes-it)).
- The site asks the file store only for badges it hasn't kept yet. So it can notice a store in trouble late, or not at all. The nightly update still does.
