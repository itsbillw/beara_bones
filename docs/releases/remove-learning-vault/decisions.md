# Remove the learning vault: decisions made during the build

Kept during the build, which is finished. The owner approved the design on 28 December 2026, and building it without `/trio-review` and `/plan-review`.

## Rulings I made

- **The football card goes across the full width of the homepage,** as the design says, with the two small cards below. The ux-expert was asked, with pictures of two layouts: this one reads in one clear order, leaves no empty band, and has room for another card later. If wrong: two lines of CSS.
- **"Owner sign-in" takes the address on screen at the moment it is used,** not the one the page was built with. The design promises a return to the page the owner came from, and the football page changes its address without reloading. If wrong: a few lines of JavaScript too many.
- **The word "notes" goes from the homepage's opening, the page description and the web manifest.** It described the vault. If wrong: one word to put back.
- **An account that isn't staff can't sign out at the admin's address, and nothing is built for it.** The owner's is the only account, and the design makes the admin the only way in. If other accounts are ever added, the site needs a sign-out address of its own.
- **The starting point for the tests is GitHub's green run on `main`** (`48d21f5`, all 12 checks), as the branch added only papers to it.
- **After an undo, a second removal needs a new file name for the database change.** Django remembers the change by its name, also after an undo, and would skip it: the seven empty tables would stay, harmlessly. The other ways were a command typed on the Pi, or permanent code that deletes tables. The file says so itself, and the notes on going back will too. If wrong: seven empty tables.
- **Git goes on ignoring `beara_bones/media/`,** although nothing writes there any more. An old copy of the site on a laptop may still hold private files in that folder, and this repo is public. If wrong: one line too many.
- **The picture shown when a link to the site is shared no longer says "Notes".** It advertised the vault. Nothing else in it changed. If wrong: one picture to put back.
- **Two checks in the file store's gate that badges alone can't trigger any more stay, with their tests.** The design says that badges behave exactly as today, and the checks cost nothing. If wrong: a few lines too many.
- **`main` was merged in before the last test run,** as the footer fix (#103) changed the same footer. If wrong: nothing to undo.
- **The work moved to the branch `claude/magical-einstein-clvkie`,** because it went on in a new session. If wrong: a branch to rename.
- **Nobody changed `uv.lock` in the second session,** as its version of uv was older than the one that wrote the file. If wrong: nothing to undo.
- **No pull request before `/release-check`,** as `CLAUDE.md` and the approved plan say, although the owner's usual rule is to open one once a reviewer approves. If wrong: a pull request some hours later.
- **The mark for an answer that broke off (`StoreTrouble.broke_off`) went, and the one for trouble nobody was told of (`untold`) stayed.** Only the vault read the first; the alerts still read the second. If wrong: one unused mark.
- **The database change waits for its turn without a time limit.** It needs the accounts table for a moment. No page holds it for long, and a limit could make a good release fail. If wrong: signed-in pages wait until the other query ends.
- **The "something went wrong" page has no "Owner sign-in".** It works without the site's own layout on purpose, and it never had a sign-in link. If wrong: one link to add.
- **The last wording of the clean-up list had no reviewer of its own.** The last review found that its new rule on when to stop would halt the owner on a normal run, and gave the words to put it right. The lead put them in. If wrong: a needless stop, or a line to reword.

For the notes on going back:

- After an undo, the off-site restore test fails until the next nightly backup, because the newest backup has no vault tables. That is expected.
- In the minute between the database change and the restart, the old version can't delete an account. Nothing is lost, and it works again after the restart.
- Once [the clean-up](clean-up.md) has deleted the vault's bucket, an undo needs an empty one back, or the whole nightly off-site backup fails. [The guide has the commands](../../deployment.md#the-learning-vaults-removal-once-after-the-release-that-removes-it).

## Deferred minors

- `test_a_waiting_badge_takes_over_when_the_one_trying_finds_no_place` sets up by hand a situation that the site can't get into today.
- `scripts/build_site_images.py` doesn't fix the font, so drawing the pictures again on another computer can change how every word looks. It was so before.
- Some commits of this branch name another model version in their last lines than the rest. Harmless.

## Minors that were done

- The `click` listener on "Owner sign-in", there for screen readers, had no test of its own. Task 3 added it.
