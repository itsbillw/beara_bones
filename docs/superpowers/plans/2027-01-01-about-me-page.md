# About me page Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** A page about the owner at `/about/me`, which they write and show in the admin, with none of their details in this repository.

**Architecture:** Six new tables in the `home` app hold the text: one entry, and its lines, cards, jobs, courses and interests. The pages and the sitemap ask one small module, `home/about_me_access.py`, who may see it. One admin form edits everything. The site renders plain text into the layout that the owner chose.

**Tech Stack:** Python 3.14, Django 6.1, Postgres, plain CSS, Django's own admin scripts, pytest, Playwright, Lighthouse CI. No new packages.

**Spec:** [the design](../specs/2027-01-01-about-me-page-design.md), approved by the owner on 1 January 2027. "Criterion 4" below is its number 4. The agreed look is [the picture](../../images/about-me-mockup.webp).

**Lane:** high care (personal data). **Status:** [reviewed by four specialists](../../releases/about-me-page/plan-review.md) and **approved by the owner** on 1 January 2027.

## Decisions for the owner

1. **Colours. Decided on 1 January 2027: the proposed ones, on both About pages.** The design's first figures were measured against the plain page. On a phone the title sits on the soft glows, where the colours first approved measure only 2.0 to 1. The owner saw [the picture](../../images/about-me-colours.webp) and chose darker words in light mode, slightly paler ones in dark mode, and the intro in the main text colour. The design now says so. After the review, lilac and coral keep 68% in dark mode instead of 70%: between the measured colours the blend fell to 2.97. Nobody will see the difference.
2. **A download.** The browser tests need the browser that Playwright's current version asks for: `uv run playwright install chromium`, from Playwright's own site. The copy already here is one version older, and takes about 700 MB.
3. **Does the drafted text fit?** The table in [Task 1](#task-1-the-tables-and-their-rules) says how long each box may be. Changing one is cheap now and needs a release later.
4. **After a restored backup, the page starts hidden. Decided on 1 January 2027: yes.** A backup holds the text and the tick as they were on its day. So restoring one could publish something the owner had taken down.
   - **Chosen, and what this plan builds:** the restore guide hides the page, and the owner reads it and ticks the box again.
   - **Not chosen: only a reminder** in the guide. The page would be back sooner, but the old text would be public until the owner looks.

## Global Constraints

- "The owner's real details go in only through the admin of the live site." Code, tests, demo data and pictures use **Robin Sample**.
- "No new package, and nothing loaded from another site." No new setting.
- "The database change only creates tables, and holds nothing else." The migration may hold `migrations.CreateModel` only.
- "What is typed isn't written to logs or sent in Telegram messages." Postgres writes a command that it refuses to its own log, words and all. So the form must refuse first, and no save may count on the database saying no.
- Code that catches a database error logs it with `logger.exception` and calls `page_failed()` from `home/error_alerts.py` ([ADR-0025](../../adr/0025-alerts-for-site-errors.md)). It stays silent when the database is only stopped. This is allowed only where the code reads: such an error holds nothing typed.
- "The admin's own history calls entries 'Job 2' or 'Course 1', never by what is in them." So no `__str__` may return typed text.
- "To anybody else a hidden page answers exactly as an address that doesn't exist."
- "The speed limits of the other pages stay as they are. `/about/me` gets the same limits as `/about`."
- Test first: see each new test fail for the right reason. Never remove, skip or weaken a test.
- Everything works without JavaScript, but for adding rows in the admin. No inline scripts.
- Plain British English in every message. `uv` for everything, from the repo root. Commit files by path, and never `beara_bones/db.sqlite3`. Push `about-me-page` after every task.
- Tests share one test database, so run one pytest command at a time. `make typecheck`, `make test-js` and pre-commit can run beside it.

## Review Focus

Five things the design doesn't mention and that could catch somebody out. Each has a test in the task named.

1. **The form is open in two places, or Save is pressed twice.** An older copy must not write over newer text: it is refused, says why, and keeps everything typed on the screen. A second press of the same Save adds nothing, and answers "Saved". (Task 5)
2. **Lists pasted from Word or a phone:** "•" or "-" with a space or a tab at the start, empty lines, Windows line ends. No double bullets and no empty ones. (Task 1)
3. **The longest text each box takes, and one long word, on a 320-pixel phone.** Nothing runs off the side. (Task 4)
4. **A link that only looks like this site's,** such as `//example.com` or `/\example.com`, which a browser opens on another site. Refused. (Task 1)
5. **A mistyped year,** such as 22 or 20222. Refused with an example of a good one. (Task 1)

## Files

| File                                                                                                        | What it is for                                                  | Task    |
| ----------------------------------------------------------------------------------------------------------- | --------------------------------------------------------------- | ------- |
| `beara_bones/home/about_me_rules.py` (new)                                                                  | Years, pasted lists, and what is refused. No database           | 1       |
| `beara_bones/home/models.py`, `migrations/0003_about_me.py` (new), `.gitignore`                             | The six tables and their order                                  | 1       |
| `beara_bones/home/management/commands/seed_demo_about_me.py` (new)                                          | Loads Robin Sample                                              | 2       |
| `beara_bones/home/about_me_access.py` (new)                                                                 | Is the page shown, and who may see it                           | 3       |
| `home/views.py`, `urls.py`, `site_files.py`, `templates/home/about_me_break.html` (new)                     | The address, the switch's lookup, the sitemap, "taking a break" | 3       |
| `templates/home/about_me.html` (new), `_about_switch.html` (new), `about.html`, `base.html`                 | The page and the switch                                         | 3, 4    |
| `static/home/css/about_me.css` (new), `about.css`, `images/og-me.png` (new), `scripts/build_site_images.py` | The look, the colours, the picture on shared links              | 4       |
| `beara_bones/home/admin.py`                                                                                 | The form: what it refuses, says and remembers                   | 5       |
| `home/templates/admin/home/aboutme/` (new), `static/home/css/admin_about_me.css` (new)                      | The form's folding, titles and "View saved page"                | 6       |
| `docs/deployment.md`, `tests/test_restore_guide.py`                                                         | Restoring, hiding in a hurry, undoing                           | 7       |
| `scripts/lighthouse.sh`, `lighthouserc.cjs`                                                                 | Speed limits                                                    | 8       |
| `docs/adr/0031-the-owners-details-live-in-the-database.md` (new) and the papers named in the tasks          | Why, and how                                                    | 1, 2, 8 |
| `home/tests/test_about_me_{rules,demo,page,form}.py`, `test_colours.py`, `e2e/test_about_me.py` (all new)   | Tests                                                           | all     |

---

### Task 1: The tables and their rules

**Who:** data-engineer. **Criteria:** 18; the order behind 4, the rules behind 6.

**Files:** Create `home/about_me_rules.py`, `home/migrations/0003_about_me.py`, `home/tests/test_about_me_rules.py`, `docs/adr/0031-…md`. Modify `home/models.py`, `docs/adr/README.md`, `.gitignore` (add `beara_bones/db.sqlite3`; leave the file itself alone).

**Interfaces — produces:**

```python
# home/about_me_rules.py: imports no models, as the migration imports it
def years_text(from_year: int | None, to_year: int | None) -> str
def split_lines(text: str) -> list[str]
def check_year(value: int) -> None        # field validators: raise ValidationError
def check_link(value: str) -> None
```

`home/models.py`. Every text may be empty unless marked "needed". A number is the most letters. **Several lines** means a `TextField` with `max_length` and a `MaxLengthValidator`, as Django doesn't enforce the first on its own; the others are one line.

| Model (name from `AboutMe`)  | One line                                                                                     | Several lines                                    | Other                                                                                                                                                                        |
| ---------------------------- | -------------------------------------------------------------------------------------------- | ------------------------------------------------ | ---------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `AboutMe`                    | `name` 60, `role` 80, `bold_line` 80, `bold_line_in_colour` 60, `tag_1`, `tag_2`, `tag_3` 20 | `intro` 600                                      | `id` (PositiveSmallInteger, primary key, default 1), `shown` (off), `right_now_updated` (date or none), `saved_at` (`auto_now`), `saved_form` 64. Only `shown` can be edited |
| `RightNowLine` (`right_now`) | `label` 30 needed, `text` 160 needed                                                         |                                                  | `position`                                                                                                                                                                   |
| `WorkCard` (`cards`)         | `title` 50 needed, `link_words` 40, `link_address` 200                                       | `text` 300                                       | `position`                                                                                                                                                                   |
| `Job` (`jobs`)               | `role` 80 needed, `place` 80                                                                 | `what_you_did` 800, `results` 1000, `skills` 300 | `from_year` needed, `to_year`                                                                                                                                                |
| `Course` (`courses`)         | `title` 100 needed, `place` 80                                                               |                                                  | `from_year`, `to_year`                                                                                                                                                       |
| `Interest` (`interests`)     | `title` 40 needed                                                                            | `text` 200                                       | `position`, `icon` (`football`, `books`, `servers`, `code`, or empty)                                                                                                        |

- The five child models share an abstract base: the `about_me` link, `__str__` ("Job 2", from the key) and an abstract property `heading -> str`, the title shown on the form.
- Years are `IntegerField` with `check_year`. `position` is PositiveSmallInteger, default 0, and orders its list, then the key.
- **Jobs and courses share one order,** `NEWEST_FIRST`, as `Meta.ordering`, so the page and the form can't differ: no years at all last; then still going on first; then `to_year`, latest first; then `Coalesce(from_year, to_year)`, latest first; then the key. Tried in the review: it works, and the migration stays `CreateModel` only.
- `Job.years`, `Course.years`: `years_text`. `Job.result_lines`, `Job.skill_lines`: `split_lines`. `Job.has_more`: any of the three texts is filled in.
- `Job.heading` is "Senior product manager, 2022 to now". The others use the label or title.
- Cross-field rules go in `clean()`, each error on its own box. Compare two years only when both are there: an empty From beside a To would otherwise be an error page. No database constraints: they would make the undo guide stop.

- [ ] **Step 1: Write the failing tests**

```python
class YearsTests(SimpleTestCase):
    def test_years_read_as_the_design_says(self):
        for (start, end), text in {
            (2022, None): "2022 to now",
            (2018, 2022): "2018 to 2022",
            (None, 2019): "2019",
            (2019, 2019): "2019",
            (None, None): "",
        }.items():
            with self.subTest(text):
                self.assertEqual(years_text(start, end), text)

    def test_mistyped_years_are_refused(self):
        for year in (0, 22, 1949, 20222):
            with (
                self.subTest(year),
                self.assertRaisesMessage(ValidationError, "Use all four digits of the year, such as 2022."),
            ):
                check_year(year)
        check_year(1950)
        check_year(date.today().year)


class PastedListTests(SimpleTestCase):
    def test_bullets_and_empty_lines_go(self):
        pasted = "• Cut errors by a third\r\n\r\n•\tLed a team\n* Wrote it up\n  \n– Spoke about it\n-5% costs"
        self.assertEqual(
            split_lines(pasted), ["Cut errors by a third", "Led a team", "Wrote it up", "Spoke about it", "-5% costs"]
        )


class LinkTests(SimpleTestCase):
    def test_links_to_this_site_and_https_are_accepted(self):
        for link in ("/data/how-it-works", "/data?league=39#table", "https://example.com/a"):
            with self.subTest(link):
                check_link(link)

    def test_anything_else_is_refused(self):
        for link in (
            "javascript:alert(1)",
            "http://example.com",
            "//example.com",
            "/\\example.com",
            "data",
            "https://",
            "/a b",
            "/\texample.com",
            "https://example.com\\@example.org",
            " https://example.com",
            "ftp://example.com",
        ):
            with (
                self.subTest(link),
                self.assertRaisesMessage(
                    ValidationError, "Start with / for a page on this site, or with https:// for another site."
                ),
            ):
                check_link(link)


class TableTests(TestCase):
    def test_the_database_change_only_creates_tables(self):  # criterion 18, asked as the undo guide asks it
        text = (Path(home.__file__).parent / "migrations/0003_about_me.py").read_text()
        self.assertEqual(
            set(re.findall(r"migrations\.[A-Z]\w+", text)), {"migrations.Migration", "migrations.CreateModel"}
        )
        self.assertFalse(AboutMe.objects.exists())

    def test_a_name_never_holds_what_was_typed(self):
        me = AboutMe.objects.create(name="Typed")
        job = Job.objects.create(about_me=me, role="Typed", from_year=2020)
        number = job.pk
        self.assertEqual((str(me), str(job)), ("About me", f"Job {number}"))
        job.delete()  # Django empties the key: a trial wrote "Job None"
        self.assertEqual(str(job), f"Job {number}")

    def test_what_goes_on_comes_first_and_no_years_comes_last(self):
        me = AboutMe.objects.create()
        want = [(2024, None), (2022, None), (2020, 2022), (2018, 2022), (None, 2019), (None, None)]
        for start, end in reversed(want):
            Course.objects.create(about_me=me, title="C", from_year=start, to_year=end)
        self.assertEqual(list(me.courses.values_list("from_year", "to_year")), want)

    def test_long_boxes_are_limited_on_the_record_too(self):
        me = AboutMe(intro="x" * 601)
        self.assertRaises(ValidationError, me.full_clean)

    def test_rules_across_two_boxes(self):
        me = AboutMe.objects.create()
        for entry, box, message in (
            (Job(about_me=me, role="R", from_year=2020, to_year=2019), "to_year", "This is before the year in From."),
            (Job(about_me=me, role="R", to_year=2019), "from_year", "This field cannot be null."),
            (Course(about_me=me, title="C", from_year=2020), None, None),
            (Course(about_me=me, title="C", to_year=2019), None, None),
            (
                WorkCard(about_me=me, title="T", link_address="/data"),
                "link_words",
                "Say what the link leads to, or empty the address.",
            ),
            (
                WorkCard(about_me=me, title="T", link_words="See"),
                "link_address",
                "Add the address, or empty the link words.",
            ),
        ):
            with self.subTest(entry=type(entry).__name__, box=box):
                if box is None:
                    entry.full_clean()
                    continue
                with self.assertRaises(ValidationError) as caught:
                    entry.full_clean()
                self.assertEqual(caught.exception.message_dict, {box: [message]})
```

- [ ] **Step 2: Run them.** `uv run pytest beara_bones/home/tests/test_about_me_rules.py -q`. Expected: FAIL, "No module named 'home.about_me_rules'".
- [ ] **Step 3: Write `about_me_rules.py`.** Years run from 1950 to ten years from now, so a course may end in the future. `split_lines` drops one leading `•`, `-`, `*` or `–` only when a space or a tab follows. `check_link` refuses white space, control characters and backslashes anywhere, then `//` and `/\`, then checks `https` addresses with Django's `URLValidator(schemes=["https"])`.
- [ ] **Step 4: Write the models, then make the change:** `DJANGO_SETTINGS_MODULE=beara_bones.settings.dev uv run python beara_bones/manage.py makemigrations home --name about_me`. At the top of the new file, in the words of `0002_drop_learning_vault.py`: the database remembers this file by its name, also after an undo. Once it has been on the live site, never change it; put every correction in a new file.
- [ ] **Step 5: Run the tests again.** Expected: PASS. Then `makemigrations --check` (the command in AGENTS.md). Expected: "No changes detected".
- [ ] **Step 6: Write ADR-0031,** "The owner's details live in the database", and its row in `docs/adr/README.md`. It says: why not a file on the Pi or a big text box; the admin's history holds numbers, not words; only tables are created, so the release can be undone; what taking text off the page doesn't remove (the design's list); why every save takes one lock; and that the migration file is never changed once it has been live. Name no employer, surname or place.
- [ ] **Step 7: Commit and push:** "Add the tables behind the About me page"

### Task 2: The made-up person

**Who:** backend-engineer. **Criterion:** 17.

**Files:** Create `home/management/commands/seed_demo_about_me.py`, `home/tests/test_about_me_demo.py`. Modify `docs/development.md`, `README.md` (beside `seed_demo_football`).

**Interfaces — consumes:** the models of Task 1. **Produces:** `manage.py seed_demo_about_me [--force]`, which leaves one shown entry with the picture's words: 3 right-now lines, 3 cards (links `/data`, `/data/how-it-works` and the project map on GitHub), 3 jobs (the first with 2 results and 2 skills), 2 courses, 3 interests (`football`, `servers`, `books`), 3 tags, `right_now_updated` today. Constant `DEMO_NAME = "Robin Sample"`.

- [ ] **Step 1: Write the failing tests**

```python
class DemoPersonTests(TestCase):  # tests run with DEBUG off, as the live site does
    def test_it_refuses_where_debug_is_off(self):
        with self.assertRaisesMessage(CommandError, "DEBUG is off"):
            call_command("seed_demo_about_me")
        self.assertFalse(AboutMe.objects.exists())

    def test_even_forced_it_never_writes_over_anybody_else(self):
        for words in ({"name": "Somebody Else"}, {"name": "", "intro": "Half written"}):
            with self.subTest(words):
                AboutMe.objects.all().delete()
                AboutMe.objects.create(**words)
                with self.assertRaisesMessage(CommandError, "holds somebody else's text"):
                    call_command("seed_demo_about_me", "--force")
                self.assertEqual(AboutMe.objects.values("name", "intro").get(), {"name": "", "intro": "", **words})
                self.assertFalse(Job.objects.exists())

    def test_running_it_twice_leaves_one_robin(self):
        for _ in range(2):
            call_command("seed_demo_about_me", "--force")
        me = AboutMe.objects.get()
        self.assertEqual((me.name, me.shown), ("Robin Sample", True))
        self.assertEqual(
            [getattr(me, n).count() for n in ("right_now", "cards", "jobs", "courses", "interests")], [3, 3, 3, 2, 3]
        )
```

- [ ] **Step 2: Run them.** Expected: FAIL, "Unknown command: 'seed_demo_about_me'".
- [ ] **Step 3: Write the command,** in one transaction. Any entry whose name isn't exactly "Robin Sample" is somebody else's. Each row goes through `full_clean()`, so the demo can't hold what the form would refuse. Word the DEBUG refusal as `seed_demo_football` does.
- [ ] **Step 4: Run them again.** Expected: PASS.
- [ ] **Step 5: Add the command to the two guides. Commit and push:** "Add a made-up person for the About me page"

### Task 3: Who sees the page

**Who:** backend-engineer. **Criteria:** 1, 2, 5, 10.

**Files:** Create `home/about_me_access.py`, `home/templates/home/{about_me,about_me_break,_about_switch}.html`, `home/tests/test_about_me_page.py`. Modify `home/views.py`, `home/urls.py`, `home/site_files.py`, `home/templates/home/{base,about}.html`.

**Interfaces — produces:**

```python
# home/about_me_access.py: not about_me.py, as home/views.py has a function of that name
def is_shown() -> bool                                      # may raise django.db.Error
def can_see(user: AbstractBaseUser | AnonymousUser) -> bool # shown, or this person may preview an entry that exists
# home/views.py
def about_site(request) -> HttpResponse   # today's about_me, renamed. Address and name stay: /about, "home:about"
def about_me(request) -> HttpResponse     # /about/me, "home:about_me"
```

- To preview: active, staff, and `has_perm("home.view_aboutme")`.
- `about.html` gets `switch: bool`. `about_me.html` gets `me` (the entry) and `preview: bool`. In this task the page shows only the switch, the preview line and the name. Task 4 does the rest.
- The switch is `<nav class="view-switch" aria-label="About">` with two links. The marked one has `aria-current="true"`, not `"page"`: an existing test allows one `"page"` on each page, and the top menu has it.
- **A hidden page answers every kind of request as a missing one does.** So the view is `csrf_exempt` and has no `require_GET`: otherwise a sent form would get 403, and a missing address gives 404. It changes nothing, so this is safe.
- The top menu marks "About" for `/about` and everything under `/about/`, as it does for Data. Otherwise the mark would give the hidden page away.
- The preview is sent with `add_never_cache_headers`, so the Back button on a shared computer is less likely to show it.
- An entry without a name or a bold line can only be previewed. The title is then "About me", and the heading is the name, or "About me".
- `/about/me` isn't added to the addresses that `base.html` loads ahead. That list is on every page, and would name a hidden address.

- [ ] **Step 1: Write the failing tests**

```python
def database_stopped():
    def refuse(execute, sql, params, many, context):     # the cause is what error_alerts looks at
        raise OperationalError("stopped") from psycopg.OperationalError("stopped")
    return connection.execute_wrapper(refuse)            # any query at all fails

class WhoSeesItTests(TestCase):
    # setUp: seed Robin with --force, then shown=False. staff(perm) makes a staff account with or without home.view_aboutme
    PREVIEW = "Only you can see this page. Visitors can't until you tick 'Show this page to visitors'."

    def test_without_an_entry_nobody_finds_a_page(self)                   # visitor and superuser: 404, no "view-switch" on /about
    def test_a_hidden_page_answers_as_an_address_that_does_not_exist(self):
        visitor = Client(enforce_csrf_checks=True)
        for method in ("get", "head", "options", "post"):
            hidden, missing = (getattr(visitor, method)(path) for path in ("/about/me", "/about/xx"))
            self.assertEqual((hidden.status_code, missing.status_code), (404, 404))
            self.assertEqual(hidden.headers, missing.headers)             # leave out the policy header if its nonce differs
            self.assertEqual(plain(hidden), plain(missing))               # plain(): the body without nonces and its own path
    def test_while_hidden_visitors_see_no_trace(self):
        self.assertNotContains(self.client.get("/about"), "about/me"); self.assertNotContains(self.client.get("/sitemap.xml"), "about/me")
    def test_only_staff_with_the_right_can_preview(self):
        for user, status in ((ordinary, 404), (staff_without_right, 404), (staff_with_right, 200), (superuser, 200)): ...
        # where 200: PREVIEW is on the page, "no-store" in Cache-Control, and /about has the switch. Where 404: none of them
    def test_a_half_written_entry_can_be_previewed(self)                   # name and bold line empty: 200, <title>About me</title>, no empty <h1>
    def test_shown_everybody_gets_both_halves(self):
        # /about and /about/me: 200; "About the site" and "About me" both link; aria-current="true" once, on the right half;
        # aria-current="page" once, on "About"; PREVIEW on neither, also for the owner; /sitemap.xml has http://testserver/about/me
    def test_a_stopped_database_takes_down_only_the_page_itself(self):    # criterion 10
        AboutMe.objects.update(shown=True)
        with database_stopped():
            about, sitemap, me = (self.client.get(p) for p in ("/about", "/sitemap.xml", "/about/me"))
        self.assertEqual([r.status_code for r in (about, sitemap, me)], [200, 200, 503])
        self.assertNotContains(about, "view-switch"); self.assertContains(sitemap, "/about</loc>"); self.assertNotContains(sitemap, "about/me")
        self.assertContains(me, "This page is taking a short break. Please try again in a few minutes", status_code=503)
        self.assertContains(me, 'href="/about"', status_code=503); self.assertEqual(me["Retry-After"], "300")
    def test_the_owner_hears_of_a_real_fault_but_not_of_a_stopped_database(self):
        # alerts set up as in ErrorAlertTests, with ERROR_ALERTS=True. The same three addresses, with the same three answers:
        # database_stopped() → no message. Every query raising ProgrammingError("no such column") → one message for each address,
        # without "no such column" in it. Clear the cache and error_alerts._recent between them, as the same fault is sent once an hour
```

- [ ] **Step 2: Run them.** `uv run pytest beara_bones/home/tests/test_about_me_page.py -q`. Expected: FAIL. `/about/me` is 404 for everybody, and there is no switch.
- [ ] **Step 3: Write it.** Catch `django.db.Error` in three places: the switch's lookup, the sitemap and the page. Each logs and calls `page_failed()` (Global Constraints). Without that, a missing column would read "a short break" for ever, and nobody would hear of it. No time limit for a database that hangs: a stopped one refuses at once, and the football page has lived with the same risk.
- [ ] **Step 4: Run them, then the whole `home` folder.** Expected: PASS, with `test_current_section_is_marked_in_nav` unchanged.
- [ ] **Step 5: Commit and push:** "Give the About me page its address, and keep it hidden at first"

### Task 4: The page

**Who:** frontend-engineer. **Criteria:** 3, 4, 7, 11, 12, 15. Needs decision 2.

**Files:** Modify `about_me.html`, `about.css`, `base.html`, `views.py`, `scripts/build_site_images.py`. Create `about_me.css`, `images/og-me.png`, `home/tests/test_colours.py`, `e2e/test_about_me.py`. Add tests to `test_about_me_page.py`.

**Interfaces — consumes:** Task 3's context; the model properties of Task 1. **Produces:** section ids `opening`, `right-now`, `how-i-work`, `experience`, `education`, `away-from-work`; `og_image_url` and `og_image_alt` in the view's context, over the shared ones.

**Look:** the picture, built from `about.css`'s own classes (`about-hero`, `about-section`, `theme-card`, `stack-layer`, `stack-chips`, `pi-tag`). The switch's styles go in `about.css`, as both pages load it, and the rest in `about_me.css`. Jobs are `<details>` without a `name`, so opening one leaves the others as they are. Icons: football `trophy`, books `book-half`, servers `hdd-stack-fill`, code `cpu`. Write each as `{% icon "…" %}` in the template, so that the icon test counts them. The portrait is `tukibill-420.webp` and `-604.webp`, as on the homepage.

**Colours,** in `about.css`, for both pages:

```css
[data-theme="light"] .about {
  --about-pop: linear-gradient(
    100deg,
    var(--color-accent),
    color-mix(in srgb, var(--fun-lilac) 35%, var(--color-text)) 55%,
    color-mix(in srgb, var(--fun-coral) 35%, var(--color-text))
  );
}
[data-theme="dark"] .about {
  --about-pop: linear-gradient(
    100deg,
    color-mix(in srgb, var(--color-accent) 65%, var(--color-text)),
    color-mix(in srgb, var(--fun-lilac) 68%, var(--color-text)) 55%,
    color-mix(in srgb, var(--fun-coral) 68%, var(--color-text))
  );
}
```

- `.about-title-pop` and `.number-value` take `background: var(--about-pop, linear-gradient(CanvasText, CanvasText))`, before their `background-clip` lines. The second colour is for a browser without JavaScript: the theme is set by a script, and without it these words are invisible on today's `/about` too. Tried in the review.
- `.about-lede` takes `--color-text`. So do the section headings and "Updated…" on `/about/me`, as they sit on the glows too. Those on `/about` stay as they are.

- [ ] **Step 1: Write the failing page tests** in `test_about_me_page.py`

```python
class PageTests(TestCase):                              # a visitor, Robin Sample shown
    def test_every_box_is_in_its_place(self)            # every box an owner can fill in (the two "lines" columns of Task 1, years, links, tags):
        # its text is inside its own section's id. Each of the four icons shows its own picture, and "none" shows none. Both buttons are there
    def test_an_empty_section_leaves_nothing(self):
        # for each of the five sections, delete its rows: neither its id nor its heading is on the page. Without jobs, no "See my experience"
    def test_a_name_and_a_bold_line_are_enough(self):   # no <section> but the opening, no empty tag, paragraph or list, title "Robin Sample"
    def test_say_hi_needs_a_contact_address(self)       # override_settings(CONTACT_EMAIL="") → "Say hi" is gone; the page is whole
    def test_order_and_years(self):                     # criterion 4. Jobs, by role, in page order, with their years:
        # saved in another order: [("B", "2024 to now"), ("A", "2022 to now"), ("C", "2018 to 2022")]
        # Courses: [("Studying", "2025 to now"), ("Finished", "2019"), ("No years", "")]
    def test_the_first_job_is_open_and_a_bare_one_has_no_arrow(self)   # one <details open>; a job without more isn't a <details>
    def test_typed_code_is_text(self):                  # criterion 7. "<b>{{7}}</b>" in every text box, as the smallest holds 20 letters:
        # assertNotContains "<b>{{7}}"; assertContains "&lt;b&gt;{{7}}&lt;/b&gt;", at least once inside its own section. And "<script>alert(1)</script>" in the intro
    def test_an_empty_line_starts_a_paragraph(self)     # intro "One\r\n\r\nTwo" → two <p>
    def test_updated_says_month_and_year(self)          # date(2027, 1, 31) → "Updated January 2027"
    def test_title_and_description(self):
        # <title>Robin Sample, product manager</title>. Description: the intro cut at a word to 155 letters (textwrap.shorten, "…");
        # without an intro, the whole bold line
    def test_a_shared_link_shows_the_portrait(self):    # criterion 15
        # /about/me: og:image ends "home/images/og-me.png", alt "Cartoon portrait of Robin Sample". /, /about, /data: og-card.png and today's alt
        # og-me.png itself is 1200 x 630 (bytes 16 to 24 of the file)
```

- [ ] **Step 2: Write the failing colour test** in `test_colours.py`. It works the colours out from the style sheets, as criterion 12 asks. What is behind the words is the worst case: every glow at full strength, one over the other.

```python
def behind(theme) -> RGB:          # glows from site.css: teal, then lilac, at --blob-opacity; then coral at 0.6 of it
    strength = blob_opacity(theme)
    colour = over(FUN["lilac"], over(accent(theme), page(theme), strength), strength)
    return over(FUN["coral"], colour, strength * 0.6)

class ColourTests(SimpleTestCase):
    def test_coloured_words_and_intro_can_be_read_on_the_glows(self):
        for theme in ("light", "dark"):
            for stop in pop_stops(theme):                                   # 50 points along --about-pop, read from about.css: between two
                                                                            # colours the blend can be paler than either
                self.assertGreaterEqual(contrast(stop, behind(theme)), 3.0)
                self.assertGreaterEqual(contrast(stop, page(theme)), 3.0)
            self.assertGreaterEqual(contrast(lede(theme), behind(theme)), 4.5)
    def test_both_kinds_of_coloured_words_use_these_colours(self)           # .about-title-pop and .number-value: var(--about-pop)
```

Helpers read hex values and `color-mix` percentages with regular expressions, and fail if a colour isn't found. Expected lowest figures: words 3.17 light and 3.02 dark, intro 5.9 and 5.3 (worked out twice, by the plan and by a reviewer).

- [ ] **Step 3: Run both files.** Expected: FAIL (no sections; no `--about-pop`).
- [ ] **Step 4: Write the template and styles.** Use `{{ …|linebreaks }}` for paragraphs, which escapes what was typed. Long words break (`overflow-wrap: anywhere`).
- [ ] **Step 5: Make `og-me.png`.** Add it to `build_site_images.py`: the portrait on the card's background, no words. Run the script and keep only the new file, as it redraws the others too.
- [ ] **Step 6: Run both files again.** Expected: PASS.
- [ ] **Step 7: Write the browser tests** in `e2e/test_about_me.py`, on `AxeTestCase`, with Robin seeded by `call_command("seed_demo_about_me", "--force")`

```python
class AboutMePageTests(AxeTestCase):
    def test_it_fits_and_passes_the_accessibility_check(self)   # /about and /about/me at 1280, 390, 320: runs_off() == [], then self.check()
    def test_the_longest_text_fits_a_small_phone(self)          # every box at its limit, starting with one word of 60 letters (or as many as fit);
                                                                # all jobs open; 320 wide: runs_off() == []
    def test_with_a_keyboard_alone(self)                        # Tab to "About me", Enter → /about/me. Tab to the second job, Enter → open, and the first still is
    def test_without_javascript(self)                           # a context with java_script_enabled=False: the switch works, every section is visible, a job opens.
                                                                # .about-title-pop and .number-value: computed background-image isn't "none"
```

`runs_off()` lists the text that leaves the screen. The page's width can't show it: `.landing` cuts off what is too wide, so the page never scrolls sideways. In the review a word ran to 1,823 pixels on a 320-pixel screen, and the width still said 320.

```js
() => {
  const found = [];
  const walk = document.createTreeWalker(
    document.querySelector("main"),
    NodeFilter.SHOW_TEXT,
  );
  while (walk.nextNode()) {
    const range = document.createRange();
    range.selectNodeContents(walk.currentNode);
    const off = [...range.getClientRects()].some(
      (box) => box.width > 1 && (box.left < -1 || box.right > innerWidth + 1),
    );
    if (off && walk.currentNode.data.trim())
      found.push(walk.currentNode.data.trim().slice(0, 40));
  }
  return found;
};
```

- [ ] **Step 8: Run them.** `E2E=1 uv run pytest -q -n auto beara_bones/e2e/test_about_me.py`. Expected: PASS. Then see two fail: without `overflow-wrap` the second lists the long words, and without the second colour the last one says "none".
- [ ] **Step 9: Look at it** beside the picture at 1280, 390 and 320, light and dark. Commit and push: "Show the About me page, and make both About pages easier to read"

### Task 5: The form

**Who:** backend-engineer. **Criteria:** 6, 8, 9, 16.

**Files:** Modify `home/admin.py`. Create `home/tests/test_about_me_form.py`.

**Interfaces — produces:** `AboutMeAdmin` (form `AboutMeForm`, with two boxes that aren't in the table: `still_true: bool`, and a hidden `opened_at: str`, the entry's `saved_at` when the form was opened, or empty) and one inline for each list, on a shared base `ListInline(admin.StackedInline)` with `extra = 0`, `classes = ("collapse",)` and `fold_items: bool = False` (true for jobs). Most entries: right now 5, cards 3, interests 6; no limit for jobs and courses. Task 6 uses `fold_items` and `still_true` in its templates. `SAVE_LOCK_ID = 0x61626F75` ("abou"), beside which `QUEUE_LOCK_ID` in `data/pipeline_service.py` is the only other one.

**How a save works.** The whole of this was tried in the review, on Django 6.1.4 and Postgres 16: 24 double presses, one job each time, and nothing typed in the database's log.

1. `changeform_view`, for a sent form, opens a transaction and takes `pg_advisory_xact_lock(SAVE_LOCK_ID)`. So saves go one at a time, the first ever included.
2. If this person may change the entry, and its `saved_form` equals the fingerprint of what was sent, it is a second press of the same Save. Nothing is saved again, and the answer is "Saved". The fingerprint is a SHA-256 of `sorted(request.POST.lists())`, which `save_model` stores.
3. Otherwise `AboutMeForm.clean()` compares `opened_at` with the entry's `saved_at`. If they differ, it refuses. That includes an empty form sent after an entry was made elsewhere, so a sent form is never redirected. Only opening the "add" address redirects to the saved entry.

There is no `IntegrityError` catch. If the lock were ever lost, a test must fail.

**Who may do what.** The list and the "add" address are the plan's own, so they check the right first (`has_view_or_change_permission`, else 403) and redirect after that. `has_add_permission` stays Django's own.

**Messages, word for word:**

| When                                | What it says                                                                                                                                                                                         |
| ----------------------------------- | ---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Saved, shown / hidden               | "Saved. Visitors can see this now." / "Saved. Only you can see this."                                                                                                                                |
| Shown without a name or bold line   | On that box: "Fill this in before you show the page, or untick 'Show this page to visitors'."                                                                                                        |
| A job without From                  | "Fill in the year it began."                                                                                                                                                                         |
| Too long                            | "This is 612 letters. Shorten it to 600 or fewer." Under each box: "Up to 600 letters."                                                                                                              |
| Too many                            | "There is room for 3. Delete one, then save again."                                                                                                                                                  |
| Saved elsewhere since it was opened | "This was saved after you opened it here, perhaps in another window or before you pressed Back. Copy anything new, then open the form again."                                                        |
| Above the form                      | "Everything here is public once the page is shown. Leave out phone numbers, home addresses and anything about other people. You can describe an employer instead of naming it: a transport company." |
| Beside the tick box                 | "While this is ticked, every save is public at once."                                                                                                                                                |
| Beside How I work                   | "A card says most with a link to a real decision, such as why the notes library was removed."                                                                                                        |
| Beside From and To                  | Job: "Leave To empty for now." Course: "Leave To empty for now. For only the year you finished, fill in To alone."                                                                                   |

- [ ] **Step 1: Write the failing tests.** `post(**changes)` sends the whole form as a superuser, with the five lists' counters. Start from Robin Sample.

```python
class FormTests(TestCase):
    def test_there_is_one_entry_and_the_menu_leads_to_it(self):
        # the list redirects to add, and once saved to change. Opening add, once there is an entry, redirects to change.
        # The delete address is 403. AboutMe.objects.count() == 1 throughout
    def test_only_somebody_with_the_right_gets_in(self):
        # staff without rights: 403 on the list, add and change addresses, opened and sent, with and without an entry; nothing changes.
        # Staff who may only view: the form opens (200), and sending it is 403
    def test_each_save_stays_on_the_form_and_says_who_can_see_it(self)     # criterion 9: both messages, added and changed, redirect to change
    def test_what_is_typed_reaches_the_page(self)                          # through the form: an intro of two paragraphs, two results, two skills → two <p>, two <li> each
    def test_what_the_form_refuses(self):                                  # criterion 6
        for changes, message in (
            ({"shown": "on", "name": ""}, SHOW_NEEDS), ({"shown": "on", "bold_line": "  "}, SHOW_NEEDS),
            ({"jobs-0-from_year": 2022, "jobs-0-to_year": 2021}, "This is before the year in From."),
            ({"jobs-0-from_year": ""}, "Fill in the year it began."),
            (a_new_job(role="New", to_year=2021), "Fill in the year it began."),
            (a_fourth_card(), "There is room for 3. Delete one, then save again."),
            ({"intro": "x" * 612}, "This is 612 letters. Shorten it to 600 or fewer."),
            ({"cards-0-link_address": "javascript:alert(1)"}, LINK), ({"cards-0-link_address": "http://example.com"}, LINK),
        ):
            # 200; the message is on the page; EVERY value that was sent is still in its box; the database is as it was
    def test_a_course_may_have_only_the_year_it_ended(self)                # a new course, To alone: saved
    def test_a_line_break_counts_as_one_letter(self)                       # intro "x" * 298 + "\r\n\r\n" + "y" * 300: saved
    def test_boxes_never_cut_a_paste(self)                                 # no maxlength= on the page; "Up to 600 letters." is
    def test_jobs_stand_in_the_page_s_order(self)
    def test_updated_moves_only_with_right_now(self):                      # criterion 8. localdate patched to 1 March 2027, from 1 January
        # unchanged save, new intro, new job → January. A line changed, added, removed, or still_true ticked → March
    def test_the_history_holds_nothing_typed(self):                        # criterion 16
        # add, change, then delete a job with "Zebra" in every text box. Then over all LogEntry rows:
        # object_repr + change_message + get_change_message() holds f"Job {number}" three times, and neither "Zebra" nor "None"
    def test_an_older_copy_of_the_form_is_refused(self):
        older = self.form_as_opened(); self.post(intro="Newer")
        response = self.post_as(older, intro="Older", **a_new_job())
        self.assertContains(response, "This was saved after you opened it here"); self.assertContains(response, "Older")
        self.assertEqual(AboutMe.objects.get().intro, "Newer"); self.assertEqual(Job.objects.count(), 3)
    def test_an_older_copy_keeps_a_job_that_was_deleted_elsewhere(self)    # three jobs sent, the first deleted since: refused, all three still in their boxes
    def test_an_empty_form_sent_after_another_was_saved_keeps_its_text(self)   # add, sent twice with other text: refused, text kept, first text saved
    def test_saving_writes_nothing_typed_to_the_log(self)
        # a handler of the test's own on the root logger AND on "django", which doesn't pass its messages up. Set both loggers to DEBUG, not only the handler.
        # One good and one refused save, "Zebra" in every box. No record holds it. An empty list passes

class TwoPressesTests(TransactionTestCase):                                # two requests let go at the same moment: threads and a Barrier
    def test_two_presses_of_one_save_add_one_job(self):
        for first_ever in (True, False):
            # both answers say "Saved. Only you can see this."; one entry; one job. Five times each, as chance decides the order
```

- [ ] **Step 2: Run them.** `uv run pytest beara_bones/home/tests/test_about_me_form.py -q`. Expected: FAIL, as the entry isn't in the admin.
- [ ] **Step 3: Write the admin.** What the tests leave open:
  - Text boxes, one line or several, use one form field class that turns Windows line ends into single ones before anything is counted. They drop the `maxlength` attribute, which makes browsers cut a paste without a word, and set `error_messages["max_length"]`.
  - Too many: `validate_max=True` in `get_formset`, and the formset's `too_many_forms` message.
  - A job deleted elsewhere: Django pairs the sent jobs with the shorter list in the database, and drops the last one from the screen. A formset class whose `get_queryset()` returns `[form.instance for form in self.initial_forms]`, once a sent form's `forms` are built, keeps them all.
  - "Updated": in `save_related`, when the right-now formset `has_changed()` or `still_true` is ticked. Write the date with `update()`.
  - `save_on_top = True`. Hide "Save and add another" and "Save and continue editing": Save does the second.
- [ ] **Step 4: Run them again.** Expected: PASS. Then take out the lock for a moment: `TwoPressesTests` must fail.
- [ ] **Step 5: Commit and push:** "Let the owner write the About me page in the admin"

### Task 6: The form on a phone

**Who:** frontend-engineer. **Criterion:** 14.

**Files:** Create `home/templates/admin/home/aboutme/{change_form,list_inline}.html`, `home/static/home/css/admin_about_me.css`. Modify `home/admin.py` (template names, `Media`). Add tests to `test_about_me_form.py`, `test_static_files.py` and `e2e/test_about_me.py`.

**Interfaces — consumes:** `fold_items`, `still_true`, `heading`.

- `list_inline.html` starts from Django's `admin/edit_inline/stacked.html`. It keeps every class and id that Django's `inlines.js` uses, and shows `heading` where Django shows `str()`. With `fold_items`, each entry is a `<details>`: open when new or when it has an error, else closed. "Still true today", with the help text "Moves the 'Updated' date without changing a line.", goes at the end of Right now.
- A section also opens when it has a message of its own, such as "There is room for 3". Django opens it only for a mistake inside an entry.
- `change_form.html` adds "View saved page" to `object-tools-items`: `target="_blank" rel="noopener"`, to `/about/me`. Task 5's reminders go in `form_top`.

- [ ] **Step 1: Write the failing tests**

```python
# test_about_me_form.py
def test_view_saved_page_opens_in_a_new_tab(self)        # the link has target="_blank" and href="/about/me"; not on the add form
def test_jobs_fold_under_a_title(self)                   # <summary> holds "Senior product manager, 2022 to now"; "Job 1" isn't shown
def test_a_section_with_a_mistake_is_open(self)          # a job with To before From: its section and its entry are open, the other jobs closed.
                                                         # A fourth card: How I work is open
# test_static_files.py
def test_the_about_me_pages_open_with_the_live_file_names(self)
    # collectstatic with the live STORAGES, as the test beside it. A mistyped name is an error page there, and passes everywhere else.
    # Opens: the page, the hidden preview, "taking a short break" (503), and the form
# e2e/test_about_me.py
class AboutMeFormTests(BrowserTestCase):                 # 390 x 800, superuser, no entry yet
    def test_the_whole_form_can_be_filled_in_on_a_phone(self):
        # Fill in the opening. In each of the five sections: open it, press "Add another …", fill in every box. Add a second job and remove it again.
        # After each section: every visible box and button lies between 0 and 390, and can be pressed. Save → "Saved. Only you can see this."
        # Open "View saved page": a new tab on /about/me with everything typed. The form's tab still has its text. No console errors
    def test_a_double_click_on_save(self)                # one Job, "Saved", no error page. An extra: the browser may send one request only
```

- [ ] **Step 2: Run them.** Expected: FAIL (no link, no titles).
- [ ] **Step 3: Write the templates and styles.**
- [ ] **Step 4: Run them again.** Expected: PASS.
- [ ] **Step 5: Commit and push:** "Make the About me form work on a phone"

### Task 7: Restoring, hiding and undoing

**Who:** platform-engineer. Needs decision 4. No criterion of its own: it keeps "untick, and it is gone" true.

**Files:** Modify `docs/deployment.md`, `tests/test_restore_guide.py`.

- [ ] **Step 1: Write the failing tests** in `test_restore_guide.py`, which types the guide's own boxes

```python
def test_a_restore_never_shows_the_about_me_page_by_itself(ready)   # the backup holds a shown entry with text. After step 4: hidden, the text whole;
                                                                     # the live one unchanged
def test_the_page_can_be_hidden_without_the_form()                   # takes the Python out of the guide's box and runs it on a shown entry: prints 1, and it is hidden.
                                                                     # A form opened before, sent after with the box ticked: refused, and still hidden (tried in the review)
```

- [ ] **Step 2: Run them.** `uv run pytest tests/test_restore_guide.py -q -n auto`. Expected: these two FAIL, the rest pass.
- [ ] **Step 3: Change "Restore a database backup".**
  - Step 4, item 2: add `-c "UPDATE home_aboutme SET shown = false, saved_at = now(), saved_form = ''"` to the box, and say why. The last two make a form that was opened before the restore count as an older copy. Otherwise, saving it would show the page again. Item 1 has made the table by then, also for a backup from before this release.
  - "What it costs": the About me text goes back to the day of the backup, and the page is hidden until the owner has read it and ticked the box again. Step 8 repeats it as a thing to do.
  - The sentence that says what the database holds: add the About me text.
- [ ] **Step 4: Add "Hide the About me page in a hurry" under Operations,** for when the form doesn't open or won't save:

  ```bash
  cd "$(systemctl show -p WorkingDirectory --value beara-self-deploy)/beara_bones"
  DJANGO_SETTINGS_MODULE=beara_bones.settings.prod uv run --no-dev python manage.py shell --no-imports -c "from django.utils.timezone import now; from home.models import AboutMe; print(AboutMe.objects.update(shown=False, saved_at=now(), saved_form=''))"
  ```

  `1`: the page is hidden. `0`: there is no entry. Anything else: stop, and ask Claude.

- [ ] **Step 5: Say what an undo leaves,** in the same place: before pressing Revert, untick the box and save, or the page is public at once if the release comes back. If the words should go for good, empty the form and save first, as there is no form after the undo.
- [ ] **Step 6: Run the file again.** Expected: PASS. **Commit and push:** "Keep the About me page hidden after a restore"

### Task 8: Speed, papers and the whole suite

**Who:** platform-engineer. **Criterion:** 13.

**Files:** Modify `scripts/lighthouse.sh`, `lighthouserc.cjs`, `docs/adr/0022-speed-budgets.md`, `docs/development.md`, `docs/STAKEHOLDERS.md`, `docs/PROJECT_MAP.md`, `README.md`.

- [ ] **Step 1: Add the page without a limit.** In `lighthouse.sh`, `manage seed_demo_about_me --force`, and `/about/me` in the list of pages; in `lighthouserc.cjs`, the address in `url`. Run `make lighthouse`. Expected: FAIL, "Pages without exactly one budget".
- [ ] **Step 2: Add** `budget("/about/me", { totalKB: 125, scriptKB: 30, blockedMs: 300 })`. Run it again. Expected: PASS, with the other limits untouched. If the page is too heavy, make the portrait smaller.
- [ ] **Step 3: Write the papers.**
  - `STAKEHOLDERS.md`: the page moves from "next" to "done", and "How open is open" names it as kept out of the repository, with the reason.
  - `PROJECT_MAP.md`: what the page is and how to hide it, and "All three pages" in the command table. In section 9: the homepage link; that the homepage's coloured words and the grey text on the homepage and `/about` are too pale on the glows; and that the homepage's coloured words are invisible without JavaScript, if that proves true there too.
  - `README.md`, `development.md` and ADR-0022: the fourth page in the speed check.
- [ ] **Step 4: Run everything on the final version and read the output.** First `make coverage`, with `make typecheck`, `make test-js` and `uv run pre-commit run --all-files` beside it. Then, one after the other, `make test-site`, `make test-e2e` and `make lighthouse`. Expected: all pass, coverage at 90% or more.
- [ ] **Step 5: Write `docs/releases/about-me-page/decisions.md`** ("Rulings I made" and "Deferred minors", word for word). Commit and push: "Check the About me page's speed, and bring the papers up to date". Ask the owner to run `/release-check`.

## Which task proves what

| Criterion                     | Task      | Criterion              | Task |
| ----------------------------- | --------- | ---------------------- | ---- |
| 1, 2, 5, 10 Who sees it       | 3         | 13 Speed               | 8    |
| 3, 4, 7 What is on the page   | 4 (and 1) | 14 The form on a phone | 6    |
| 6, 8, 9, 16 The form          | 5 (and 1) | 15 Shared links        | 4    |
| 11 Sizes, keyboard, no script | 4         | 17 The made-up person  | 2    |
| 12 Colours                    | 4         | 18 Only tables         | 1    |

## By hand, before the pull request is merged

As a test can't hold the words it looks for, the owner does this in their own terminal, once for their surname and once for each employer. Not through Claude. GitHub's own search would miss it: it looks only at the main branch as it is now.

The search looks at one line at a time, and for exactly what is typed. So type one distinctive word at a time, not a whole name, which may be split over two lines. Search for a word with an accent twice: with it, and without it.

```bash
git fetch --all
```

That leaves out what is only in pull requests that were closed without a merge, so fetch those too:

```bash
git fetch origin '+refs/pull/*/head:refs/remotes/pr/*'
```

```bash
read -rs W; git log --all -p -m --format=fuller | grep -aciF -- "$W"
```

Paste the second line, press Enter, type the word (it isn't shown) and press Enter again. `0` means that it is in no version of any text file, no commit message, and no name or address on a commit. (`-m` makes it look inside merges too.) It can't read pictures or the text of pull requests, so the owner looks at those.

Three people see the preview before the page is shown.

## Undoing it, and the day of the release

Press **Revert** on the pull request, as the design says. A reviewer tried it: the version on `main` ran on top of the new tables, and the typed text was still there when this version came back. Task 1's test asks the same question as the guide. The pull request's text holds these steps too, as Revert removes this plan.

For the deployment plan, which the platform-engineer writes at the release check:

- The Pi can't go back by itself this time, as the release changes the database. Merge in the morning, on a day when the owner can sign in to the Pi.
- The Pi's own check opens no page. Straight after the release the owner opens `/about`, `/about/me` signed in and signed out, `/sitemap.xml` and the form.
- Before typing any real text, the owner runs this on the Pi. Good is `none` and `-1`. Anything else means that ordinary saves may reach the database's log:

  ```bash
  sudo -u postgres psql -c "SHOW log_statement" -c "SHOW log_min_duration_statement"
  ```

  The two settings can also be set for the site's own database alone, which this command doesn't see. The release plan (`docs/releases/about-me-page/deployment-plan.md`) has a better check.
