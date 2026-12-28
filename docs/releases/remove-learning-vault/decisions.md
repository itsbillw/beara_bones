# Remove the learning vault: decisions made during the build

Being kept while the build goes on. The owner approved the design on 28 December 2026, and building it without `/trio-review` and `/plan-review`.

## Rulings I made

- **The football card goes across the full width of the homepage,** as the design says, with the two small cards below. The ux-expert was asked, with pictures of two layouts: this one reads in one clear order, leaves no empty band, and has room for another card later. If wrong: two lines of CSS.
- **"Owner sign-in" takes the address on screen at the moment it is used,** not the one the page was built with. The design promises a return to the page the owner came from, and the football page changes its address without reloading. If wrong: a few lines of JavaScript too many.
- **The word "notes" goes from the homepage's opening, the page description and the web manifest.** It described the vault. If wrong: one word to put back.
- **An account that isn't staff can't sign out at the admin's address, and nothing is built for it.** The owner's is the only account, and the design makes the admin the only way in. If other accounts are ever added, the site needs a sign-out address of its own.
- **The starting point for the tests is GitHub's green run on `main`** (`48d21f5`, all 12 checks), as the branch added only papers to it.
- **After an undo, a second removal needs a new file name for the database change.** Django remembers the change by its name, also after an undo, and would skip it: the seven empty tables would stay, harmlessly. The other ways were a command typed on the Pi, or permanent code that deletes tables. The file says so itself, and the notes on going back will too. If wrong: seven empty tables.
- **Git goes on ignoring `beara_bones/media/`,** although nothing writes there any more. An old copy of the site on a laptop may still hold private files in that folder, and this repo is public. If wrong: one line too many.

For the notes on going back:

- After an undo, the off-site restore test fails until the next nightly backup, because the newest backup has no vault tables. That is expected.
- In the minute between the database change and the restart, the old version can't delete an account. Nothing is lost, and it works again after the restart.

## Deferred minors

- The `click` listener on "Owner sign-in", there for screen readers, has no test of its own. Task 3 adds it.
