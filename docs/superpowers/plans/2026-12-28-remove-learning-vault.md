# Remove the learning vault: build plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** The vault is gone from the site, its code and its database, and the owner still signs in and runs the football update.

**Architecture:** Sign-in moves to Django's own admin page first, so nothing depends on the vault. Then the `learning` app goes in one step, with a database change in the `home` app that drops its tables. Last, shared code that only the vault used is trimmed, one area at a time.

**Tech stack:** Django, Postgres, plain JavaScript and CSS, pytest, Playwright. Nothing new is installed. Four packages go.

**Spec:** [`docs/superpowers/specs/2026-12-28-remove-learning-vault-design.md`](../specs/2026-12-28-remove-learning-vault-design.md), approved by the owner on 28 December 2026, together with building it without `/trio-review` and `/plan-review`. Read it before your task.

## Progress

Kept up to date, so that another session can carry on from here. Branch `claude/kind-bohr-iinfi2`. The decisions made on the way are in [`docs/releases/remove-learning-vault/decisions.md`](../../releases/remove-learning-vault/decisions.md).

| Task                               | State on 28 December 2026                                                                                                                                                                                                                                           |
| ---------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| 1. Sign-in, and no links           | **Done and reviewed:** `0fb1451`, `ed3578f`. Reviewer: approved.                                                                                                                                                                                                    |
| 2. The vault and its tables        | **Done and reviewed:** `33fe137`. Reviewer: approved, two small leftovers, which Task 3 takes first.                                                                                                                                                                |
| 3. Scripts and styles              | **Being built.** First, in a commit of its own: `.gitignore` gets its `beara_bones/media/` line back; `django.contrib.postgres`, and `blob:` and `worker-src` in the content policy, go from the settings. Also a test for the `click` listener on "Owner sign-in". |
| 4. File store and off-site copy    | Not started.                                                                                                                                                                                                                                                        |
| 5. Guides, clean-up list, last run | Not started. Also write down the three points on going back in `decisions.md`.                                                                                                                                                                                      |

Then: a review of the whole branch, and the owner runs `/release-check`. No pull request before that.

**To carry on:** don't change `uv.lock` with a uv older than 0.13.5, which writes an older format. Each task goes to the specialist it names, and then to a fresh reviewer who gets the task, the constraints above and the difference since the commit before it. `make test-store` works in a cloud session after `apt-get install rclone` and starting `dockerd`.

## Global Constraints

- **A test goes only when what it tests goes.** A test of something shared that happens to use the vault is pointed at what stays. The report lists every test removed, with the reason, and every test moved.
- **Sign-in is protected as before:** five wrong passwords lock the account for 15 minutes, whatever the case of the name, for each address on its own.
- **Badges behave exactly as today.** So do the backups of the database and the football files.
- The admin's own pages, the accounts, the football tables and the football pages aren't touched.
- Dated papers (`docs/superpowers`, `docs/releases`, `docs/runbooks/archive`) and older decision records stay. A decision record gets a one-line note only where it would mislead.
- Speed limits and accessibility checks stay as they are. No limit is raised, no rule switched off.
- Copy is plain British English. The link's words are **Owner sign-in**.
- Layout is checked at 1280, 390 and 320 pixels, light and dark, with no sideways scroll.
- Test first. Commit subjects are at most 72 characters. Push `claude/kind-bohr-iinfi2` after every task; never `main`.
- **Nobody touches live data or the Pi.** The clean-up is written for the owner to run.

## Review Focus

1. **The owner signs in from a football page with a league and season in its address.** They land on that same page, league and season included (Task 1).
2. **A sign-in address that names another website** (`?next=https://…`). The owner stays on this site (Task 1).
3. **A database that holds vault rows, and the admin's own history of them,** which names notes and invited people. Both go, and nothing else does (Task 2).
4. **Somebody opens or posts to an old vault address,** signed in or not. "Page not found", never a server error (Task 2).
5. **The vault's bucket is gone, or a setting still names it.** The off-site copy and the site work as if it had never been there (Task 4).

## File map

| File                                                                     | Job                                                             | Task |
| ------------------------------------------------------------------------ | --------------------------------------------------------------- | ---- |
| `home/templates/home/base.html`, `index.html`, `landing.css`             | Menu, account menu, footer and homepage without the vault       | 1    |
| `beara_bones/settings/base.py`, `urls.py`                                | Sign-in and sign-out addresses; then no `learning` app          | 1, 2 |
| `home/migrations/0002_drop_learning_vault.py`                            | Drops the vault's tables and its traces in Django's own records | 2    |
| `beara_bones/learning/`                                                  | Deleted                                                         | 2    |
| `pyproject.toml`, `uv.lock`, `Makefile`, `.pre-commit-config.yaml`, etc. | No vault packages, paths or settings                            | 2    |
| `home/static/home/js/ui.js`, `css/components.css`, the icon sprite       | Only what the site still uses                                   | 3    |
| `home/file_store.py`, `football/object_store.py`, `home/offsite.py`      | One kind of caller (badges), one bucket (football)              | 4    |
| `docs/adr/0030-…`, README, the guides, the project map, stakeholders     | Why it went, and no promise of it left                          | 5    |
| `docs/releases/remove-learning-vault/`                                   | The owner's clean-up list and the decisions                     | 5    |

Paths are inside `beara_bones/` unless they start with `docs/`, `football/` or name a file at the top of the repo.

---

### Task 1: Sign in at the admin's page, and no link to the vault (frontend-engineer)

**Files:**

- Modify: `home/templates/home/base.html`, `home/templates/home/index.html`, `home/static/home/css/landing.css` (and `site.css` if the bottom line needs it), `beara_bones/settings/base.py`
- Test: `home/tests/test_pages.py`, `home/tests/test_login.py`, `e2e/test_smoke.py`

**Interfaces:**

- Produces: `LOGOUT_REDIRECT_URL = "/"`. Every page's bottom line has one link with the text `Owner sign-in` for a visitor who isn't signed in, to `admin:login` with `next` set to the page's full address. The account menu's sign-out form posts to `admin:logout`.
- The vault still exists after this task, without a link to it. `LOGIN_URL` and `LOGIN_REDIRECT_URL` change in Task 2.

- [ ] **Step 1: Write the failing tests.** In `home/tests/test_pages.py`, a class `SignInLinkTests`:
  - `test_no_page_links_to_the_vault`: for `home:index`, `home:about`, `data:data` and `data:how_it_works`, signed out and as a staff user, `assertNotContains(response, "/learning/")`.
  - `test_a_visitor_sees_the_owners_link_once_in_the_bottom_line`: the page has exactly one `Owner sign-in`, inside `.site-footer-bottom`, with `rel="nofollow"`, and no other sign-in link: `assertNotContains(response, ">Sign in<")`.
  - `test_signing_in_leads_back_to_the_same_page`: GET `/data?league=39&season=2025`, take the link's address from the page, POST the right password there as a staff user, and `assertRedirects(..., "/data?league=39&season=2025", fetch_redirect_response=False)`.
  - `test_signing_in_never_leads_to_another_site`: POST to `admin:login` with `?next=https://example.com/`; the redirect stays on this host.
  - `test_signing_out_leads_to_the_homepage`: POST to the action of the page's sign-out form; `assertRedirects(response, "/")`, and the next page has `Owner sign-in` again.
  - `VaultWordingTests` goes, as its card goes. The account-menu test expects `admin:logout`.
- [ ] **Step 2: Move the sign-in lock's tests** in `home/tests/test_login.py` to the admin's page: `self.login_url = reverse("admin:login")`, with `is_staff=True` for each user who signs in. `test_the_lock_covers_the_admin_login_too` is then the same as the first test and goes; every other test stays, with its expectations unchanged. `_authenticate` posts to `/admin/login/`.
- [ ] **Step 3: Run them.** `uv run pytest beara_bones/home/tests/test_pages.py beara_bones/home/tests/test_login.py -q`. Expected: the new page tests fail; the moved lock tests pass at once, because the lock already covers both pages (say so in the report).
- [ ] **Step 4: Change the pages.** Take out the menu's "Learning", the account menu's "Learning vault", the footer's "Learning vault", the header's "Sign in", the homepage's vault card, and the `noindex` line for `/learning/`. Add the bottom line's link: `<a href="{% url 'admin:login' %}?next={{ request.get_full_path|urlencode:'' }}" rel="nofollow">Owner sign-in</a>`, only for a visitor who isn't signed in. The football card spans the full width from 768 pixels up, and the two small cards share the row below, of equal width and height, with the same gap between rows as between cards. Remove the styles that only the vault card used (`.bento-card--learning`, `.doc-stack`, `.doc-chip…`).
- [ ] **Step 5: Browser tests** in `e2e/test_smoke.py`: `test_mobile_navbar_toggles_without_horizontal_overflow` waits for "Data" in place of "Learning". Add `test_the_owner_signs_in_from_a_football_page_and_out_again`: open a football page with a league and season, press "Owner sign-in", fill in the admin's form, land on the same address, see "Refresh pipeline", open the account menu, press "Sign out", and land on the homepage. Add `test_the_homepage_cards_leave_no_gap`: at 1280, the football card is as wide as the grid, the two small cards are equal in width and height, and nothing scrolls sideways at 1280, 390 and 320.
- [ ] **Step 6: Look at the homepage and a football page** at 1280, 390 and 320, light and dark. Save the pictures for the lead.
- [ ] **Step 7: Run** `make test` for `beara_bones/home` and `beara_bones/data` (`uv run pytest -q -n auto beara_bones/home beara_bones/data`), the two browser files, `uv run pre-commit run --all-files`. Commit "Move sign-in to the admin page and unlink the vault". Push.

### Task 2: Take out the vault and its tables (data-engineer)

**Files:**

- Create: `home/migrations/0002_drop_learning_vault.py`, `home/tests/test_vault_removed.py`
- Delete: `beara_bones/learning/`
- Modify: `beara_bones/settings/base.py`, `beara_bones/urls.py`, `home/site_files.py`, `data/cache_utils.py` (a comment), `.env.example`, `.gitignore`, `.pre-commit-config.yaml`, `Makefile`, `pyproject.toml`, `uv.lock`, `AGENTS.md` (the layout line), `football/object_store.py` (its docstring only)
- Test: `home/tests/test_backups.py`, `test_db_counts.py`, `test_settings.py`, `test_site_files.py`, `data/tests/test_site_environment.py`, `e2e/test_smoke.py`, `e2e/test_accessibility.py`, `tests/test_real_store.py`

**Interfaces:**

- Produces: `LOGIN_URL = "admin:login"`, `LOGIN_REDIRECT_URL = "/"`. No module named `learning`. `home.file_store.vault_store` and `object_store.learning_bucket()` still exist for Task 4 to remove.

- [ ] **Step 1: Write the failing tests** in `home/tests/test_vault_removed.py`:
  - `test_every_old_address_says_page_not_found`: for `/learning/`, `/learning/login/`, `/learning/join/abc/`, `/learning/search/?q=a` and `/learning/d/<a uuid>/`, signed out and as staff, GET and POST: status 404.
  - `test_the_update_removes_every_trace_of_the_vault_and_nothing_else`: inside the test's transaction, make the seven tables by SQL with one row and their links to `auth_user`, a row for each in `django_content_type` and `auth_permission`, one permission given to a user and one to a group, two `django_admin_log` rows (one about a vault note, one about a league), and `learning` rows in `django_migrations`. Run the migration's own operations. Then: no table whose name starts with `learning_` is left, none of those records is left, the user, the group, the league's history row and the count of every other table are unchanged.
  - `test_the_update_works_where_there_never_was_a_vault`: run the operations on the test database as it is; nothing changes and nothing fails.
- [ ] **Step 2: Write the migration.** It depends on `("home", "0001_unique_lower_username")`, `("admin", "0003_logentry_add_action_flag_choices")`, `("auth", "0012_alter_user_first_name_max_length")` and `("contenttypes", "0002_remove_content_type_name")`. One `RunSQL`, with `reverse_sql=migrations.RunSQL.noop`:

  ```sql
  DROP TABLE IF EXISTS
      learning_learningdocument_tags, learning_learningstarred, learning_learningactivity,
      learning_learningdocument, learning_learningtag, learning_learningdirectory, learning_learninginvite;
  ```

  Then delete, for `app_label = 'learning'`: the admin's history rows, the permissions given to users and groups, the permissions, the content types; and the rows of `django_migrations` with `app = 'learning'`. No `CASCADE`: if something unknown depends on a vault table, the update must stop. The module's docstring says why the `django_migrations` rows go: the version before can then make its empty tables again after an undo.

- [ ] **Step 3: Delete the app** and every use of it. Packages: `bleach`, `markdown`, `python-frontmatter`, `pypdfium2`, `types-bleach`, `types-markdown` go with `uv remove`. `pyyaml` is now used only by tests: move it to the `test` group. Drop `HtmxMiddleware` if nothing reads `request.htmx`; the `django-htmx` package stays, for `{% htmx_script %}`. `MEDIA_ROOT`, `MEDIA_URL` and `.gitignore`'s media line go if nothing else reads them.
- [ ] **Step 4: Point shared tests at what stays.** `test_db_counts.py`: the move to Postgres is still proved with the models that are left, and every compared model still holds rows. `test_backups.py`: the dump holds `CREATE TABLE public.data_league`. Browser tests: the vault's own go; `/admin/login/` isn't ours to check for accessibility, so `/learning/login/` leaves those lists. `tests/test_real_store.py`: the tests of a refused question, a missing bucket and a damaged file go on with `badge_store` and the football bucket; the vault's save-and-delete test goes; the off-site test waits for Task 4.
- [ ] **Step 5: Go there and back on one database.** In a scratch folder, unpack `origin/main` with `git archive`. On one scratch database: migrate with `origin/main`, make a user, a folder, a note, a tag, a star and an invitation, and give the user a vault permission; then migrate with this branch, then with `origin/main`, then with this branch again. Expected: every step succeeds; after the second, no `learning_` table; after the third, seven empty ones and `/learning/` answers for a signed-in user; after the fourth, none. Put the output in the report.
- [ ] **Step 6: Run** `make test`, `make test-site`, `make typecheck`, the whole browser folder, `makemigrations --check` as in `AGENTS.md`, `uv run pre-commit run --all-files`. Commit "Remove the learning vault and its tables". Push.

### Task 3: Drop the scripts and styles that only the vault used (frontend-engineer)

**Files:**

- Modify: `home/static/home/js/ui.js`, `home/static/home/js/feedback.js`, `home/static/home/css/components.css`, `home/static/home/css/site.css`, `home/static/home/icons/sprite.svg`
- Test: `home/tests/test_pages.py` (the sprite's own check), `e2e/test_smoke.py`

- [ ] **Step 1: List what nothing uses any more,** with proof for each: a class, a data attribute or a function goes only if no template, script or Python file outside the vault names it, in full or built from parts. Known: dialogs and their fallbacks, `data-close-dialog-on-success`, `data-confirm`, the wikilink preview, form, breadcrumb and modal styles. The menus, the header, the theme switch and what the football page's **Refresh pipeline** shows (its messages use `feedback.js`) stay.
- [ ] **Step 2: Take pictures before,** of the homepage, `/about`, `/data`, `/data/how-it-works`, a "page not found" and the locked sign-in page, at 1280 and 390, light and dark. Remove the unused code. Take the same pictures after, and compare them pixel by pixel, with animations off and live parts hidden. Expected: no difference.
- [ ] **Step 3: Rebuild the icon sprite** as `scripts/build_icon_sprite.py` says. Only icons that nothing uses leave it.
- [ ] **Step 4: Run** `make test-js`, the whole browser folder, `make lighthouse` (with `CHROME_PATH=/opt/pw-browsers/chromium`), `uv run pytest -q beara_bones/home`, pre-commit. Report the size of the scripts and styles before and after. Commit "Drop the scripts and styles only the vault used". Push.

### Task 4: The file store holds football only (backend-engineer)

**Files:**

- Modify: `home/file_store.py`, `home/offsite.py`, `home/error_alerts.py` (if a comment names the vault), `football/object_store.py`, `docs/adr/0026-the-site-gives-up-on-the-file-store.md` (one note)
- Test: `home/tests/test_file_store.py`, `home/tests/test_error_alerts.py`, `home/tests/test_backups.py`, `data/tests/test_crests.py`, `tests/test_football.py`, `tests/test_real_store.py`

**Interfaces:**

- Produces: `home.file_store.badge_store()` with today's behaviour, and nothing else to ask the store with. `football.object_store.football_bucket()`; `learning_bucket()` is gone. `copy_offsite()` copies the dumps and the football bucket, and its summary says `copied the dumps and the football bucket to <remote>`.

- [ ] **Step 1: The off-site copy, test first.** `test_the_copy_leaves_the_vaults_bucket_alone`: with `S3_LEARNING_BUCKET=learning` still set, no rclone call names `learning`. The argument-list test expects the dumps, then football. The tests of replaced files keep their expectations, with `football` in place of `learning`. Then change `offsite.py` and `object_store.py`.
- [ ] **Step 2: The gate.** Remove `vault_store`, `VAULT_WAIT`, `_wait_as_vault_page`, `SENDING_SECONDS`, and the parameters `badge`, `sending` and `clearing_up` with the branches they choose. The message to the owner loses "Vault files can't be opened or saved." **Don't change any rule for badges:** how long they wait, the pause, who tries again, what counts as an answer, when the owner is told.
- [ ] **Step 3: Its tests.** A test of a vault page's own rule goes: its wait, sending, clearing up. A test that used the vault's door only as a way in goes on with `badge_store`, with the same expectation. Where a test needs a request inside the store while the site pauses, open `badge_store()` before the trouble begins. If a rule for badges can't be tested any more without the vault's door, keep a helper in the tests, not in the site. Report the count of tests before, removed (each with its reason) and moved.
- [ ] **Step 4: Prove that badges are unchanged.** Run `data/tests/test_crests.py` and the moved gate tests against `origin/main`'s `file_store.py` too, in a scratch copy with the old module in place: they pass there as well.
- [ ] **Step 5: Run** `make test`, `make typecheck`, pre-commit; `make test-store` if Docker and rclone can be used here, otherwise say "not checked: GitHub runs it on the pull request". Commit "Keep only football in the file store and the off-site copy". Push.

### Task 5: The guides, the clean-up list and the last run (platform-engineer)

**Files:**

- Create: `docs/adr/0030-the-learning-vault-is-removed.md`, `docs/releases/remove-learning-vault/clean-up.md`, `docs/releases/remove-learning-vault/decisions.md`
- Modify: `docs/adr/README.md`, `README.md`, `AGENTS.md`, `docs/PROJECT_MAP.md`, `docs/STAKEHOLDERS.md`, `docs/deployment.md`, `docs/development.md`; one-line notes in ADR-0005, 0015, 0025 and 0026 where they would mislead

- [ ] **Step 1: The decision record,** at most a page: why the vault went, what sign-in uses now and what that costs (the admin's page isn't styled like the site; only staff can sign in), what a blog or a members' area would need, and that undoing the release brings back an empty vault.
- [ ] **Step 2: The guides.** Nothing describes, promises or asks for the vault any more: the README's list, the project map's product description, its risks 3 and 9, "A vault member", "About the vault" and "To do before anyone is invited", and the stakeholders' promises, users and "Where it is heading" (item 1 is done). In `docs/deployment.md`: one bucket, `^/admin/login/$` as the address with the limit on tries (the Pi's own `(learning|admin)` works too and can stay), the store's messages without the vault, and the restore steps.
- [ ] **Step 3: The owner's clean-up list,** `clean-up.md`, one table: what to type, what you should see, what to do if not. Before the first deletion: the release has worked for a day, a backup from after the release exists off-site, and the names on the screen are the vault's. In order: the vault's files off-site, in `learning` and in every `replaced/<date>/learning`; the vault's bucket in Garage; the site's saved copies; the settings nobody reads. After each: how to see that football's files are all still there. Take the commands' form from `docs/deployment.md`, use the settings' names and never a real key, and say which user runs each. Try every rclone command here on made-up folders that look like the real ones, with a football folder beside them, if rclone can be installed; otherwise say "not checked" beside it. Say plainly that this can't be undone, and that old database backups still hold note titles until they expire.
- [ ] **Step 4: Look for leftovers.** `git grep -niE "learning|vault"` outside dated papers. Every hit is an ordinary word, ADR-0030, a note, the migration, its test, or the clean-up list. Put the list in the report.
- [ ] **Step 5: Run everything on the final version** and read the output, in parts that don't disturb each other: `make coverage`, `make test-site`, `make typecheck`, `make test-js`, `make test-e2e`, `make lighthouse`, `uv run pre-commit run --all-files`, `makemigrations --check`. `make dbt-checks` isn't needed: `data_modelling/` doesn't change.
- [ ] **Step 6: Write `decisions.md`** with the lead's "Rulings I made" and "Deferred minors", word for word. Commit "Explain why the vault went and how to clear up after it". Push, and ask the owner to run `/release-check`.

---

## Which task proves each point of the design

| Point | Proved in                                                               |
| ----- | ----------------------------------------------------------------------- |
| 1     | Task 1 (links), Task 2 (addresses)                                      |
| 2, 3  | Task 1                                                                  |
| 4     | Task 1, the sign-in lock's tests                                        |
| 5     | Task 1                                                                  |
| 6, 7  | Task 2, the migration's tests and Step 5                                |
| 8     | Task 4 for the off-site copy; the restore test's own tests in the suite |
| 9     | Task 5, Step 4                                                          |
| 10    | Task 5, Step 5                                                          |

Not automatic, and said so at `/release-check`: the clean-up on the real Pi, a real phone and a real screen reader.

## Releasing and going back

One pull request, after `/release-check` and the owner's approval. Merging puts it live within minutes, and the update of the database runs by itself, after a backup. During that minute, an old vault page would fail; nobody uses one.

**To go back:** press **Revert** on the pull request and merge it. The version before makes its tables again, empty. The Pi doesn't go back by itself this time, because the release changes the database: it leaves the new version in place and sends a message.
