# Links and previews on the football page: implementation plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** A link to any card on the football page shows what it is about before it is opened, and opens on that card.

**Architecture:** The address names the card and how it was set. One Python module reads those words, and everything else uses what it found: the page's tags, the preview picture and the page's scripts. Previews are drawn by the site with Pillow when somebody asks for one, and kept in a cache of their own. The page's scripts open the right card, keep the address true, and load the Share menu when it is first pressed.

**Tech Stack:** Python 3.14, Django 6.1, Pillow (already in the website), plain JavaScript modules, pytest, Playwright. No new package. One new font file, Inter, under the SIL Open Font License.

**Spec:** [the design](../specs/2027-01-01-data-page-sharing-design.md), approved by the owner on 1 January 2027. This plan covers its **first release** only: acceptance criteria 1 to 15 and 22 to 24. Criterion numbers below are its numbers.

**Lane:** standard.

## Before anything is built

The owner reads the data supplier's terms ([one](https://www.api-football.com/terms), [two](https://api-sports.io/terms)). **If they don't allow pictures made from the data,** every link keeps today's mascot picture. Then leave out:

- Tasks 3, 4 and 5. Task 2 writes ADR-0032 instead, about the headlines only.
- `alt` and `label` in Task 2. Otherwise the words would describe a chart while the picture is the mascot.
- The comparison of the fixtures in Task 6, and the picture in Task 8's menu.
- Steps 2 and 3 of Task 9, the first two guards in its step 4, and the first live check of its deployment plan.

The rest stands as it is. Part B of the [no lost data plan](2026-12-29-no-lost-data.md) also changes `how_it_works.py` and its page. Whichever is built second merges with the first.

## Global Constraints

- "No raw data leaves the site": no data files, no embedding, and the addresses that the page loads its figures from stay exactly as they are.
- "No new football facts." Previews use the published figures. They may pick the top row and subtract, and no more (ADR-0006). The one exception is in [What this plan adds](#what-this-plan-adds-to-the-design), number 1.
- "These words are permanent": `league, season, view, team, show, week, by, clubs, table, against, v`, always in that order.
- "The football page never waits for a picture."
- "Nothing new on the page is an ordinary link to `/data`."
- No change to the web server's settings, the database, or the block on framing. Nothing from another company loads on the page.
- Scripts at first load may grow by "4 KB at most over the three releases". They are 98.0 KB now. This release's share is 2.5 KB, so 100.5 KB. Tasks 6, 7 and 8 each end by weighing it with `make lighthouse`. If it is over, stop and say so. Task 6 raises the limit in `lighthouserc.cjs` from 99 to 101 KB, with a line on why in ADR-0022, or the check is red from then on.
- **A fault in any of this hides the extra, never the page, and the owner is told,** as with the fixtures card (`_fixtures_card` in `data/serving_payload.py`). Call `page_failed()` inside the `except`: it reads the error being handled, and does nothing after that.
- `payload["fixtures"]` and `payload["table_facts"]` can be `None`: for a cup, for a season without games, and when building them failed. That is normal and not an error.
- Buttons are "at least 24 pixels square on a computer and 44 on a phone".
- Modules never import each other in a circle (ADR-0019). `main.js` names every module that loads at the start, and not `share.js`.
- Team names reach the page through `textContent` only, never `innerHTML`.
- Write months and weekdays from lists in the code, never `strftime`: the names would come in the machine's language. Dates are in the site's time zone, Europe/Madrid.
- A number below zero has a real minus sign, "−3", as on the page.
- Test first. `uv` for everything, from the repo root. Never edit the golden files, and never skip or weaken a test. Plain British English.
- Publishing made-up seasons takes about 40 seconds for each test class. So put the tests that need published figures in one class for each file, and test the rest on made-up figures in memory.

## Review Focus

Five things that the design doesn't spell out and that could catch somebody out. Each has a test in the task named.

1. **A matchweek that is half played but isn't the last in the list.** La Liga has this today: one game of matchweek 23 was brought forward, while the league is on 17. Nothing may say "After matchweek 18" while matchweek 18 is being played. (Task 2)
2. **Opening a link on a phone and scrolling before everything has arrived.** The projection and the ratings add 1,385 to 1,865 pixels above the lower cards. Chrome steadies the page by itself, but not every browser does. The page must not jump while somebody reads. (Task 6)
3. **An update that runs past midnight, or that failed for one league.** The date on a picture is the day that league's figures were fetched, not the day the site last published. (Task 2)
4. **Three long names within a point of each other,** such as "Borussia Mönchengladbach" and "Wolverhampton Wanderers". They neither overlap nor run off the picture. (Task 3)
5. **Reloading, or coming back with the Back button,** on a page whose address names a card. The visitor stays where they were. (Task 6)

## Files

| File                                                                          | What it is for                                                    | Task    |
| ----------------------------------------------------------------------------- | ----------------------------------------------------------------- | ------- |
| `beara_bones/data/share_link.py` (new)                                        | Reads the words in an address and writes them back                | 1       |
| `beara_bones/data/headlines.py` (new)                                         | Title, headline, date and description, in words                   | 2       |
| `beara_bones/data/management/commands/list_headlines.py` (new)                | Lists every headline of a running site, for a person to read      | 2       |
| `beara_bones/data/preview_facts.py`, `preview_picture.py` (new)               | What a picture shows; drawing it                                  | 3, 4    |
| `beara_bones/data/fonts/` (new)                                               | `Inter-Medium.otf`, `Inter-Bold.otf` and their licence, `OFL.txt` | 3       |
| `beara_bones/data/previews.py` (new)                                          | Keeps pictures, and holds back a rush                             | 5       |
| `beara_bones/data/views.py`, `urls.py`, `how_it_works.py`                     | The page's tags, the picture's address, when a league was fetched | 1, 2, 5 |
| `home/templates/home/base.html`, `home/context_processors.py`                 | Room for a page's own picture words and `noindex`                 | 1, 2    |
| `season/landing.js` (new), `start.js`, `controls.js`, `player.js`, and more   | Opening a link                                                    | 6       |
| `season/address.js` (new), `tabs.js`, `team.js`, `fixtures.js`, and more      | Keeping the address, title and tags true                          | 7       |
| `season/share.js` (new), `data/_share_button.html` (new), `data.html`         | The Share button and its menu                                     | 8       |
| `how_it_works.html`, `lighthouserc.cjs`, ADR-0022, ADR-0032 (new), the guides | The sentence about downloads, limits, documentation               | 5, 9    |

In the tasks, paths that begin with `data/`, `home/` or `e2e/` are inside `beara_bones/`, and the settings are in `beara_bones/beara_bones/settings/`. `season/` is `beara_bones/data/static/data/js/season/`, and `season.css` is in `beara_bones/data/static/data/css/`. Python tests go in `beara_bones/data/tests/`, one file for each new module. Browser tests go in `beara_bones/e2e/test_sharing.py` (new), in classes built on `StoryTestCase`.

---

### Task 1: The words in an address

**Engineer:** backend-engineer. **Criteria:** 3, 5, 11, and half of 4.

**Files:** Create `data/share_link.py`, `data/tests/test_share_link.py`. Modify `data/views.py` (`data_page`), `data/templates/data/data.html` (the header block), `data/tests/helpers.py`, `home/tests/test_site_files.py`.

**Interfaces — Produces:**

```python
CARDS: dict[str, str]        # "race": "The season race", "table": "League table", "fixtures": "Fixtures and results",
                             # "projection": "Projected finish", "game-state": "Game state", "ratings": "Elo ratings",
                             # "attack-defence": "Attack vs defence", "records": "Season records", "grid": "Results grid"
CLUB_CHARTS: dict[str, str]  # "finish": "Projected finish", "position": "League position", "rating": "Elo rating"
LINK_WORDS = ("show", "week", "by", "clubs", "table", "against", "v")

@dataclass(frozen=True)
class ShareLink:             # only what fits the season; team is set only when the Team tab is open on a club
    league: int; season: int; team: int | None = None; show: str | None = None
    week: int | str | None = None          # "playoffs" for that page of the fixtures
    by: str | None = None; clubs: str | None = None; table: str | None = None
    against: int | None = None; v: int | None = None
    def query(self) -> str: ...            # the canonical query, in the permanent order
    def names_a_part(self) -> bool: ...    # any of LINK_WORDS is set

def read_link(address: Mapping[str, str], payload: dict[str, Any], version: int | None) -> tuple[ShareLink, list[str]] | None
    # the link, and the words of the address that don't fit the season; None for a season with no games
def place_of(link: ShareLink, payload: dict[str, Any]) -> int | None   # the place in payload["snapshots"] of link.week
def page_state(link: ShareLink, payload: dict[str, Any]) -> dict[str, Any] | None
    # {show, k, page, by, clubs, table, against}; show is "club" for a link to a club as a whole. None: no card and no club
```

`helpers.py` produces `made_up_season(points: dict[str, list[int]], **options) -> dict[str, Any]`: a season payload in memory. `points` is each club's total after each matchweek, clubs have ids 1, 2, 3… in that order, and the options are `rounds` (the matchweeks' numbers), `postponed` (matchweeks with no game played yet), `open_round`, `final`, `champion`, `facts=False` (no `table_facts`), `card=False` (no `fixtures`), `playoffs`, `half_time`, `starts` (a date, with no games played).

- [ ] **Step 1: Write the failing test.** The season has clubs 1 and 2, matchweeks 1, 2, 3 and 5 (4 was postponed as a whole), play-offs and half-time scores. The latest update is 152. `BASE` is `league=39&season=2025`.

```python
ADDRESSES = [  # (the address, what its canonical query adds to BASE)
    ("", ""),
    ("v=152&week=2&show=race&season=2025&league=39", "&show=race&week=2&v=152"),
    ("show=race&by=position&clubs=bottom", "&show=race&by=position&clubs=bottom"),
    ("show=race&week=5", "&show=race&week=5"),
    ("show=race&week=4", "&show=race"),
    ("show=race&week=0", "&show=race"),
    ("show=race&week=playoffs", "&show=race"),
    ("show=fixtures&week=4", "&show=fixtures&week=4"),
    ("show=fixtures&week=playoffs", "&show=fixtures&week=playoffs"),
    ("show=table&week=2&table=ht", "&show=table&week=2&table=ht"),
    ("show=table&by=position", "&show=table"),
    ("show=records&week=2", "&show=records"),
    ("week=2&by=position", ""),
    ("view=team&team=2&against=1", "&view=team&team=2&against=1"),
    ("view=team&team=2&show=rating&against=1", "&view=team&team=2&show=rating"),
    ("view=team&team=2&against=2", "&view=team&team=2"),
    ("view=team&team=99", ""),
    ("view=team&team=2&show=race", "&view=team&team=2"),
    ("team=2", ""),
    ("view=team", ""),
    ("show=finish", ""),
    ("show=race&v=153", "&show=race"),
    ("show=nonsense&week=1_0&v=-3&by=&table=HT&utm_source=x", ""),
    ("show=race&week=٢", "&show=race"),
]


def test_each_address_has_one_canonical_form(self) -> None:
    for address, adds in ADDRESSES:
        with self.subTest(address):
            found = read_link(QueryDict(address), SEASON, 152)
            assert found is not None
            self.assertEqual(found[0].query(), "league=39&season=2025" + adds)
```

- [ ] **Step 2: Write the tests of the edges.** `table=ht` doesn't fit a season without half-time scores. `read_link` gives `None` without games. `place_of` gives 4 for `show=race&week=5`, and `None` without a week. Misfits are named: `["week"]` for `show=race&week=4`, and `[]` for an address with `utm_source=x`, which isn't ours. With `card=False`, `show=fixtures` is a misfit, and nothing raises.
- [ ] **Step 3: Write the tests of the page,** in `test_share_link.py` through the test client on published figures:
  - `/data` keeps `/data` as its canonical address and `og:url`. `/data?league=39&season=2025` has itself. `/data?season=2025&show=race&league=39` has the sorted one. In HTML, `&` is written `&amp;`.
  - `<meta name="robots" content="noindex">` is there exactly when `names_a_part()`. It isn't there for a season or a club.
  - `id="fd-link"` holds `page_state`, written with `json_script` as `fd-season-data` is. It isn't there when `page_state` is `None`, as for `/data?league=39&season=2025`.
  - A season without games keeps today's tags, so the test in `test_site_files.py` still passes. Correct its comment: the query is dropped only when there are no games.
  - `league=999999999999999999999`, `team=abc` and `week[]=1` all answer 200.
  - **A fault never takes the page down:** with `read_link` made to raise, `/data` and `/data?league=39&season=2025&show=race` answer 200 with today's tags and no `fd-link`, and the owner is told. Test that as `test_a_fault_hides_the_facts_and_tells_the_owner` in `test_table_facts.py` does.
- [ ] **Step 4: See them fail.** Run `uv run pytest beara_bones/data/tests/test_share_link.py`. Expected: `ModuleNotFoundError: data.share_link`.
- [ ] **Step 5: Implement.** Numbers must match `-?[0-9]{1,18}` in full, because `int()` also takes `1_0` and other alphabets' digits. A club's id can be below zero. For the race and the table, a week fits if `payload["snapshots"]` has that `round` after the first entry. For the fixtures, it fits if a match has that `round`, or for `playoffs`, if `payload["fixtures"]["playoffs"]` isn't empty. Everything for the page's tags comes from one new function in `views.py`, `link_tags(payload, request) -> dict[str, Any]`, which holds the only `try` and gives `{}` after a fault. Its `canonical_url` wins over the one in `context_processors.py`.
- [ ] **Step 6: See them pass,** with `uv run pytest beara_bones/data/tests/test_share_link.py beara_bones/home/tests/test_site_files.py beara_bones/data/tests/test_views.py`.
- [ ] **Step 7: Commit** "Read what a link to the football page shows", then push.

### Task 2: Headlines, titles and dates

**Engineer:** backend-engineer. **Criteria:** 7, 8, and the words of 6.

**Files:** Create `data/headlines.py`, `data/management/commands/list_headlines.py`, `data/tests/test_headlines.py`. Modify `data/how_it_works.py`, `data/views.py`, `data/templates/data/data.html`, `home/templates/home/base.html`, `home/context_processors.py`.

**Interfaces — Consumes:** `ShareLink`, `place_of`, `CARDS`, `CLUB_CHARTS`, `made_up_season`. **Produces:**

```python
@dataclass(frozen=True)
class Words:
    title: str; headline: str; when: str; description: str; alt: str
    label: str   # the small line at the top of the picture

def words_for(link: ShareLink, payload: dict[str, Any], updated: date, ratings: dict[str, Any] | None = None) -> Words
    # ratings: what elo_history(league) returns; needed for show=ratings only
def updated_on(league: int, season: int) -> date | None   # in how_it_works.py
```

- [ ] **Step 1: Write the failing tests of the race and the table.** One test runs every row below for `show=race` and for `show=table`. The rows without a week give the same for `show=grid` and with no card named, too. `updated` is 1 January 2027.

```python
HEADLINES = [  # points after each matchweek, the season's options, what the address adds, headline, when
    ({"Arsenal": [3, 41], "Chelsea": [3, 36]}, {}, "", "Arsenal lead by 5 points", AS_OF),
    ({"Arsenal": [3, 37], "Chelsea": [3, 36]}, {}, "", "Arsenal lead by 1 point", AS_OF),
    (
        {"Arsenal": [47], "Chelsea": [47], "Hull City": [14]},
        {},
        "",
        "Arsenal and Chelsea are level on 47 points",
        AS_OF,
    ),
    ({"Arsenal": [47], "Chelsea": [47], "Leeds": [47]}, {}, "", "Three clubs are level on 47 points", AS_OF),
    ({f"Club {n}": [3] for n in range(11)}, {}, "", "11 clubs are level on 3 points", AS_OF),
    ({"Arsenal": [6, 9], "Chelsea": [1, 12]}, {}, "&week=1", "Arsenal led by 5 points", "After matchweek 1"),
    (
        {"Arsenal": [3, 6], "Chelsea": [3, 4]},
        {},
        "&week=1",
        "Arsenal and Chelsea were level on 3 points",
        "After matchweek 1",
    ),
    # Matchweek 18 is being played, and a game of 23 was brought forward (Review Focus 1).
    (
        {"Arsenal": [40, 43], "Chelsea": [38, 41]},
        {"rounds": [18, 23], "open_round": 18},
        "&week=18",
        "Arsenal led by 2 points",
        "Matchweek 18, as of 1 January 2027",
    ),
    (
        {"Arsenal": [70], "Chelsea": [70]},
        {"final": True, "champion": "Arsenal"},
        "",
        "Arsenal won the league",
        "Final table",
    ),
    (
        {"Barcelona": [76], "Real Madrid": [76]},
        {"final": True},
        "",
        "Barcelona and Real Madrid finished level on 76 points",
        "Final table",
    ),
    ({"Arsenal": [85], "Chelsea": [80]}, {"final": True}, "", "Arsenal finished top, with 85 points", "Final table"),
    ({"Arsenal": [85], "Chelsea": [80]}, {"facts": False}, "", "Arsenal are top, with 85 points", AS_OF),
    ({"Arsenal": [47], "Chelsea": [47]}, {"facts": False}, "", "Arsenal and Chelsea are level on 47 points", AS_OF),
    (
        {"Arsenal": [3, 6], "Chelsea": [1, 2]},
        {"facts": False, "card": False},
        "&week=1",
        "Arsenal led by 2 points",
        "After matchweek 1",
    ),
    ({"Arsenal": [0], "Chelsea": [0]}, {"starts": "2027-08-14T19:00:00+00:00"}, "", "Starts on 14 August 2027", AS_OF),
    ({"Arsenal": [0], "Chelsea": [0]}, {"starts": None}, "", "Not started yet", AS_OF),
]
BOTTOM = [  # the same, for the race with &clubs=bottom
    ({"Arsenal": [41], "Hull City": [14]}, {}, "", "Hull City are bottom, with 14 points", AS_OF),
    ({"Arsenal": [41], "Derby": [-3]}, {}, "", "Derby are bottom, with −3 points", AS_OF),
    (
        {"Arsenal": [41], "Hull City": [14], "Leeds": [14]},
        {},
        "",
        "Hull City and Leeds are level at the bottom, on 14 points",
        AS_OF,
    ),
    (
        {"Arsenal": [6, 9], "Hull City": [1, 2]},
        {},
        "&week=1",
        "Hull City were bottom, with 1 point",
        "After matchweek 1",
    ),
    (
        {"Arsenal": [41], "Hull City": [14]},
        {"final": True},
        "",
        "Hull City finished bottom, with 14 points",
        "Final table",
    ),
]
```

- [ ] **Step 2: Write the test of points taken off,** on published figures. Publish the story with one line more in `FIXED_LISTS["points_deductions"]`: `40,2025,6,Leicester,10,2025-12-01,made up,https://example.com/x`. For `league=40&season=2025&show=race` (tried):

| The link adds | Headline                                         | If the points were forgotten     |
| ------------- | ------------------------------------------------ | -------------------------------- |
| Nothing       | "Ipswich and Southampton are level on 18 points" | "Leicester lead by 3 points"     |
| `&week=4`     | "Southampton led by 3 points"                    | Leicester and Southampton, level |
| `&week=3`     | "Three clubs were level on 9 points"             | The same                         |

- [ ] **Step 3: Write the tests of the other cards.**
  - **Table's views:** "League table: home games", "League table: away games", "League table: last six games", "League table: if games ended at half time". In a finished season `when` is "At the end of the season", because only the overall table is final.
  - **Fixtures:** "Matchweek 18: 29 to 30 December", "Matchweek 18: 30 December to 2 January", "Matchweek 19: 1 January" for one day, "Matchweek 20" with no dates, "Play-offs: 10 to 24 May". The dates leave out rearranged, postponed and cancelled games unless all are, as `dating()` in `fixtures_model.js` does. `when` is always "As of …".
  - **Attack vs defence:** "Arsenal have the best attack", "Arsenal and Chelsea have the best attack", "Three clubs have the best attack", and "had" in a finished season. Best means most goals per game played, so a club with a game in hand isn't passed over: 20 goals in 10 games beat 21 in 11.
  - **Elo ratings:** "Arsenal are rated highest, on 1636", "were" in a finished season, from the club's last rating of that season. Two on the same rounded rating: "Arsenal and Chelsea are rated highest, on 1636". A season without ratings gives the table's headline, label and `alt`, as the four cards that borrow the table do.
  - **A club, and its three charts:** "Leeds United: 9th with 34 points", or "Leeds United finished 9th, with 54 points".
  - For attack vs defence and the ratings, a finished season says "At the end of the season".
  - In a season that hasn't started, every card but the fixtures says "Starts on …" or "Not started yet".
- [ ] **Step 4: Write the tests of the other words.** Every card's title is its name in `CARDS`, then the league and season: "League table: Premier League 2026/27", and so on for all nine. League "Premier League", season "2026/27", headline "Arsenal lead by 5 points":

| The link                    | `title`                                            | `label`                                    |
| --------------------------- | -------------------------------------------------- | ------------------------------------------ |
| No card                     | "Football data: Premier League 2026/27"            | "Premier League 2026/27 · The season race" |
| `show=race`                 | "The season race: Premier League 2026/27"          | the same                                   |
| `show=projection`           | "Projected finish: Premier League 2026/27"         | "Premier League 2026/27 · League table"    |
| `view=team&team=2`          | "Leeds United: Premier League 2026/27"             | "Premier League 2026/27 · League position" |
| The same with `show=rating` | "Leeds United, Elo rating: Premier League 2026/27" | the same                                   |

`description` is "Arsenal lead by 5 points. As of 1 January 2027." `alt` puts what the picture is in front: "A chart of every club's points: …", "… every club's place: …" with `by=position`, "The top of the league table: …", "A list of games: …", "A chart of goals scored and conceded per game: …", "The five highest Elo ratings: …", "A chart of the club's place through the season: …".

- [ ] **Step 5: Write the tests of the date** (Review Focus 3), for `updated_on(39, 2026)`. Each run is a `PipelineRun` whose `pull_id` says when it was fetched, such as `league=39/season=2026/pulled_at=20261231T224500Z`. That one gives 31 December 2026, even if the publish ended on 1 January. A newer failed run changes nothing. Nor does a newer good run with `rows=0`: the supplier sent no games, and the site kept the old figures. A run whose `rows` is empty is from before they were counted, and does count. Nor does a newer good run that ended after the last publish. Without runs, it is the day of the last publish. Without a publish, it is `None`.
- [ ] **Step 6: Write the tests of the page.** `/data?league=39&season=2025&show=race` has the title, description and `og:image:alt` from `words_for`. A season without games keeps today's three. The home page keeps its own. `show=ratings` reads the ratings, and no other address does. With `words_for` made to raise, and then `updated_on`, the page answers 200 with today's title, description and mascot, and the owner is told.
- [ ] **Step 7: See them fail,** with `uv run pytest beara_bones/data/tests/test_headlines.py`. Expected: `ModuleNotFoundError: data.headlines`.
- [ ] **Step 8: Implement.** The rules run in the order of the design's table, and the first that fits wins. One pair swaps places: "level at the top" comes before "can't tell". Level means equal points. Numbers of clubs are words up to ten, then figures. `when` for an earlier matchweek is "After " and the label in small letters, unless that matchweek is the one that `payload["fixtures"]["open"]` names in an unfinished season. `updated_on` takes the newest run with status SUCCESS, a `pull_id`, `rows` other than 0, and a `finished_at` no later than the last publish, and reads it with `football.raw_store.parse_pull_id`. `og_image_alt` gets today's words as its default in `site_meta`.
- [ ] **Step 9: Write `list_headlines`,** test first. `manage.py list_headlines <site address>` reads the league and season lists from that site's `/data`, then `/data/api/season` and `/data/api/elo`, one at a time. It prints a line for each season: league, season, and the headlines for the race, the bottom, attack vs defence and the ratings, and `no games` where there are none. It uses `urllib3`, already in the website. The test gives it a made-up fetcher: `headlines_of(fetch: Callable[[str], str]) -> Iterator[str]`.
- [ ] **Step 10: See all pass,** then, outside 23:30 to 05:00 when the nightly update can run, run it on the live site and read every line: `DJANGO_SETTINGS_MODULE=beara_bones.settings.dev uv run python beara_bones/manage.py list_headlines https://itsbillw.eu`. Expected: 119 lines, 10 of them `no games`. The planner's trial found 103 champions, three of them level on points at the top, and six leagues in play. Put anything odd in front of the owner. Don't commit the list.
- [ ] **Step 11: Commit** "Say in words what a link to the football page shows", then push.

### Task 3: Drawing the race and the league table

**Engineer:** backend-engineer. **Criteria:** 6 and 9, for these two.

**Files:** Create `data/preview_facts.py`, `data/preview_picture.py`, `data/fonts/` (three files), `data/tests/test_preview_pictures.py`. Modify `README.md` (one line on the font's licence), `data/tests/test_site_environment.py`.

**Interfaces — Consumes:** `ShareLink`, `place_of`, `Words`. **Produces:**

```python
# preview_facts.py: what a picture shows, with nothing about how it looks
Club(name: str, code: str, colour: tuple[int, int, int])
Series(values: tuple[int | None, ...], name: str = "", label: str = "")       # no name: a grey line
Lines(series: tuple[Series, ...], places: int, start: str, end: str, note: str = "")
    # places: 0 for points, else how many clubs. note: a second line under the headline
Row(place: int, club: Club, played: int, difference: int, points: int)
Table(rows: tuple[Row, ...])
Facts = Lines | Table | None                                                  # None: not started, so words only. Task 4 adds four
def facts_for(link, payload, *, tables: dict[str, Any] | None = None, ratings: dict[str, Any] | None = None) -> Facts

# preview_picture.py
def draw(words: Words, facts: Facts) -> bytes                                 # a JPEG, 1200 by 630
def paint(words: Words, facts: Facts) -> Canvas                               # the same, with Canvas.texts for the tests
TextBox(text: str, size: int, left: float, top: float, right: float, bottom: float)
```

- [ ] **Step 1: Write the failing tests of the facts,** on `made_up_season`:
  - **The race:** every club has a series, and three have names: the top three by place, or the bottom three with `clubs=bottom`. Their labels are their points, such as `"41"` or `"−3"`. With `by=position`, `values` are places, `places` is the number of clubs and labels are `"1st"`. An earlier matchweek cuts every line there. A season of two clubs names two.
  - **The ends of the axis** are "Start" and "Now", "End" in a finished season, or "Matchweek 12". Never the last matchweek's own number: in La Liga today that would say 23 while the league is on 17.
  - **The table:** the first five rows, from `payload["table"]`. For a view or an earlier matchweek they come from `tables[view][k]`, as `season_tables` gives them.
  - **A club's colour** is the one on its page badge without a crest. Move the sum out of `_monogram_svg` in `views.py` into `club_colour(name)` in `preview_facts.py`, and use it in both.
- [ ] **Step 2: Write the failing tests of the drawing,** for each kind of facts:
  - `Image.open(draw(...))` is a JPEG of 1200 by 630, and under 300 × 1024 bytes with 24 clubs and 46 matchweeks.
  - **Nothing overlaps or runs off:** every `TextBox` is inside the picture, and no two cross. Run it with the three longest names within a point of each other: "Borussia Mönchengladbach", "Wolverhampton Wanderers", "Eintracht Braunschweig" (Review Focus 4). Run it again with a headline that names the first two.
  - **Sizes:** the headline is at least 42, club names and numbers at least 28, everything else at least 24. At 400 pixels wide, those are 14, 9 and 8.
  - **Every letter has a shape:** none of "Mönchengladbach, Köln, Hércules, Beşiktaş, Łódź, Târgu Mureș, Saint-Étienne, Brøndby, −3, 2–1, “…”" draws the same box as `"\uffff"`.
  - **The same lettering everywhere:** every font in use has `layout_engine == ImageFont.Layout.BASIC`. Pillow's other engine needs FriBiDi, a library of the computer's own, and the Pi may not have it. Then asking for a font feature fails, and every preview would be the mascot while all tests pass here.
  - One picture is drawn in `test_site_environment.py`, so that `make test-site` covers the web service's own packages.
- [ ] **Step 3: See them fail,** with `uv run pytest beara_bones/data/tests/test_preview_pictures.py`.
- [ ] **Step 4: Add the font.** Take `extras/otf/Inter-Medium.otf`, `extras/otf/Inter-Bold.otf` and `LICENSE.txt` (kept as `OFL.txt`) from [Inter-4.1.zip](https://github.com/rsms/inter/releases/download/v4.1/Inter-4.1.zip). First check its fingerprint with `sha256sum`: `9883fdd4a49d4fb66bd8177ba6625ef9a64aa45899767dde3d36aa425756b11e`. Cut each to the letters needed, because the repo refuses files over 500 KB. This makes about 132 KB each, and every letter in step 2 draws (tried):

```bash
uvx --from fonttools==4.69.1 pyftsubset Inter-Bold.otf --output-file=beara_bones/data/fonts/Inter-Bold.otf --layout-features= \
  --unicodes="U+0020-024F,U+1E00-1EFF,U+2013,U+2014,U+2018,U+2019,U+201C,U+201D,U+2026,U+2212"
```

- [ ] **Step 5: Implement the drawing.** Draw at twice the size and shrink it, or the lines have steps. Load each font with `layout_engine=ImageFont.Layout.BASIC`, never pass `features=`, and line numbers up on their right edge.
  - **Colours:** background `#10191a`, words `#efefef`, small words `#a9b6b8`, grid `#26353a`, other clubs' lines `#3a4a4e`. The three named lines are `#338ced`, `#e76624` and `#00a888`, in that order, which people who are colour-blind can tell apart (checked with a validator). A name is in the colour of words, with a dot of its line's colour beside it.
  - **On every picture:** `label` at the top left; the headline under it, at 52 on one line, or at 42 on two; `when` at the bottom left; "itsbillw.eu" at the bottom right.
  - **The race:** the column for the names is as wide as the longest of the three needs, up to 420, and the chart takes the rest. Names at least 40 pixels apart, each joined to its line by a thin one. Longer names end in "…".
  - **The table:** a heading row, then place, a disc in the club's colour with its code, name, played, goal difference, points.
- [ ] **Step 6: See them pass. Then look.** Draw each picture from the demo league and from the longest names, shrink it to 400 wide, and look at it beside the full one. Read every word. Say what you saw in the report. Save the small ones in `docs/ux/data-page-sharing/`: the owner reads all six at `/release-check`, which is how criterion 9 is judged.
- [ ] **Step 7: Commit** "Draw the season race and the league table for link previews", then push.

### Task 4: Drawing the other four

**Engineer:** backend-engineer. **Criteria:** 6, 9, and half of 10.

**Files:** Modify `data/preview_facts.py`, `data/preview_picture.py`, `data/tests/test_preview_pictures.py`.

**Interfaces — Produces,** added to `Facts`:

```python
Game(home: Club, middle: str, away: Club)
Games(games: tuple[Game, ...], more: int)
Dots(dots: tuple[tuple[float, float], ...], named: tuple[tuple[float, float, str], ...])   # goals per game: scored, conceded
Bars(bars: tuple[tuple[Club, int, float], ...])                                            # club, rating, share of the width
```

- [ ] **Step 1: Write the failing tests of the facts.**
  - **Fixtures:** the link's page, else the one in `payload["fixtures"]["open"]`. Games in date order, undated last, ties in the payload's order. At most six, and `more` counts the rest: ten games give six and `more == 4`. Clubs from outside the league, in play-offs, come from `payload["fixtures"]["clubs"]`. `middle` is:

| The game                           | `middle`                                                                     |
| ---------------------------------- | ---------------------------------------------------------------------------- |
| Played, or begun and with a score  | "2–1"                                                                        |
| Postponed (`PST`)                  | "Postponed"                                                                  |
| Cancelled or abandoned             | "Cancelled", "Abandoned"                                                     |
| Still to come, or no result in yet | The day without a time: "Sat 3 Jan". "TBC" without one, or with status `TBD` |

- **Attack vs defence:** a dot for each club that has played. `named` has the best attack and the best defence, by goals per game. One club that is both is named once. Level clubs are all named, up to three, else none.
- **Ratings:** the five highest, with shares as on the page: the league's lowest gets 0.15 and its highest 1. A club without a rating that season is left out. If no club has one, the facts are the table's.
- **A club, and its three charts:** `Lines` with one named series of places, `places` as the number of clubs, and its place as the label: `"9th"`. `note` is its record: "Won 10, drawn 4, lost 3".
- Projected finish, Game state, Season records and Results grid give the same facts as `show=table`.
- [ ] **Step 2: Add the four kinds to Task 3's drawing tests,** with six play-off games between long names, 24 clubs, and two clubs level for the best attack at the same spot.
- [ ] **Step 3: See them fail, implement, see them pass.** Dots have the words "Goals scored per game" and "Goals conceded per game" on the axes, with few conceded at the top, as on the page. "and 4 more" goes under the games.
- [ ] **Step 4: Look at all four** as in Task 3, step 6.
- [ ] **Step 5: Commit** "Draw the other four link previews", then push.

### Task 5: The picture's address

**Engineer:** backend-engineer. **Criteria:** 12, 13, and the picture of 6.

**Files:** Create `data/previews.py`, `data/tests/test_previews.py`, `docs/adr/0032-the-site-draws-its-own-link-previews.md`. Modify `data/urls.py`, `data/views.py`, `data/serving_payload.py`, `settings/base.py`, `settings/test.py`, `settings/lighthouse.py`, `docs/adr/README.md`, `docs/adr/0026-the-site-gives-up-on-the-file-store.md`, `docs/deployment.md` (the paragraph on caches, and the one on `AT_ONCE`).

**Interfaces — Consumes:** `read_link`, `words_for`, `updated_on`, `facts_for`, `draw`, and `client_ip` from `home/throttle.py`. **Produces:**

```python
GET /data/preview.jpg?<the link's own words>   # url name "data:preview"; require_safe, so HEAD works too
def stamp() -> str                             # release, publish number and cache version. Read it before any figures
def preview(link: ShareLink, stamp: str, address: str | None, make: Callable[[], bytes]) -> bytes | None
    # the picture, or None for the stand-in. make() gathers the figures and draws. What it raises comes out
def known_season(league: int, season: int) -> bool   # in serving_payload.py
AT_ONCE = 2               # requests in each process that may draw or wait
WAIT_SECONDS = 3          # how long the second waits
DRAWINGS_A_MINUTE = 20    # for one visitor's address, in each process. Stored pictures never count
```

- [ ] **Step 1: Write the failing tests of the answers.** Each has the header `Cross-Origin-Resource-Policy: same-origin`, so that browsers refuse to show the picture on another site. That keeps the owner's rule, "no charts embedded on other sites".

| Asked for                                                                                                    | Answer                                                                                                |
| ------------------------------------------------------------------------------------------------------------ | ----------------------------------------------------------------------------------------------------- |
| A real link with the current `v`                                                                             | 200, `image/jpeg`, `public, max-age=86400`                                                            |
| The same with an old, missing or made-up `v`                                                                 | The same bytes, `public, max-age=300`. `draw` ran once for all of them                                |
| The same with HEAD                                                                                           | 200, the same headers, no body                                                                        |
| A league, season, matchweek, club or card that doesn't exist, a season without games, or no league or season | 404. `draw` never ran, and neither cache holds anything new                                           |
| `words_for`, `facts_for` or `draw` raises                                                                    | 200 with `home/images/og-card.png`, `image/png`, `public, max-age=60`. Nothing stored                 |
| The same, with `ERROR_ALERTS=True` and `home.error_alerts.notify` patched                                    | A message was sent, and it names the page `data/preview.jpg`. "`page_failed` was called" isn't enough |
| The same link after that, mended                                                                             | The picture                                                                                           |
| The same link after a new publish, or after a new release                                                    | `draw` runs again                                                                                     |
| `show=grid`, then `show=table`                                                                               | `draw` ran once: same picture                                                                         |
| The overall table, and its home view                                                                         | Two pictures                                                                                          |
| A link, with a publish landing while its figures are being gathered                                          | Stored under the older stamp, so the next request draws again                                         |

- [ ] **Step 2: Write the failing tests of the rush,** with threads and a `draw` that waits for an event. Patch `WAIT_SECONDS` to 0.2 to keep them quick.
  - Two requests for the same picture: `draw` runs once, and both get it.
  - Ten for the same picture: `draw` runs once, two get it, eight get the stand-in at once. After that, all ten get the picture.
  - Three for three different pictures: the third gets the stand-in in under half a second.
  - A `draw` slower than `WAIT_SECONDS`: the second request gets the stand-in, and the first still stores its picture.
  - One address asks for 21 new pictures within a minute: the last gets the stand-in. Another address still gets its picture, and the first still gets stored ones. IPv6 addresses count by their first 64 bits. A minute later the first can draw again, and nothing is kept about it.
- [ ] **Step 3: Write the failing tests of the page.** `og:image` is the picture's full address with the link's words and the current `v`. With `draw` made to fail, `/data?league=39&season=2025&show=race` still answers 200 and never called it. A season without games keeps the mascot. `/robots.txt` doesn't shut the picture's address out.
- [ ] **Step 4: See them fail, implement, see them pass.**
  - The view goes: `stamp()`, `known_season`, `season_payload`, `read_link`, `preview`. `known_season` looks in `ServingLeagueSeason`, and comes first because `season_payload` stores an empty season for every made-up number. One `try` holds it all but the 404s.
  - The store is a fourth cache, `previews`, a file cache in `beara_bones/cache/previews` with a limit of 1,000 pictures and 7 days. `settings/test.py` and `settings/lighthouse.py` move it to their temporary folders, as they do the others. The key is the words that change the picture: never `against` or `v`, and one key for the four cards that borrow the table. The value is the stamp and the picture. Another stamp means drawing it again, in the same place, so old pictures don't pile up.
  - A request first looks in the store, holding nothing. Then it takes one of `AT_ONCE` places without waiting, or gets the stand-in. Then it waits up to `WAIT_SECONDS` for the one lock, looks in the store again, and runs `make()`.
  - Write a line in the log for each drawing, `Link preview: drew race in 1.8 s`, and for each stand-in, `Link preview: stand-in for race (busy)`. The other reasons are `slow`, `limit` and `failed`. No visitor's address goes in it.
- [ ] **Step 5: Write ADR-0032.** Why the site draws previews itself: chat apps run no scripts, and a browser on the Pi was turned down. What the drawing may work out: the top row, a difference, and goals per game, which the page's own chart already divides. Why a stand-in is never stored. That the limit for one address doesn't stop an attack from many, which would only bring back the mascot. That every new card costs a preview and a headline. Cite it in `previews.py` and `headlines.py`.
- [ ] **Step 6: Say that two limits add up.** Club badges may already hold two of a process's four threads while the file store is slow. With two for pictures, pages can wait a few seconds. Write this beside `AT_ONCE` in `docs/deployment.md` and in ADR-0026. Task 9 tries it.
- [ ] **Step 7: Measure,** and write the numbers in the ADR: seconds for each kind of picture, and the size on disk of 100 pictures. If 1,000 pictures need more than 150 MB, lower the limit to fit.
- [ ] **Step 8: Commit** "Give every link to the football page its own picture", then push.

### Task 6: Opening a link

**Engineer:** frontend-engineer. **Criteria:** 1, 2, 3, 5.

**Files:** Create `season/landing.js`, `e2e/test_sharing.py`. Modify `season/main.js`, `start.js`, `controls.js`, `player.js`, `fixtures.js`, `team.js`, `elo.js`, `projection.js`, `dom.js`, `data/templates/data/data.html`, `season.css`, `lighthouserc.cjs`, `docs/adr/0022-speed-budgets.md`.

**Interfaces — Consumes:** `#fd-link`, the JSON of `page_state`. **Produces:**

```js
// start.js: link is page_state or undefined, and only main.js passes it. Resolves once everything it loads has come or failed:
// the earlier tables, the ratings, the projection, and the head-to-head box that team.js fetches on a timer
init(data, link);
// dom.js: each sets the state, the pressed buttons and the race's sentence
setRaceMode(mode);
setRaceGroup(group);
setTableView(view);
// fixtures.js: opens the page with that key, else the usual one
renderFixtures(key);
// player.js: the slider to the latest matchweek
showLatest();
// landing.js: loaded is what init gave
land(card, loaded);
```

In the page, each card's `<section>` has `data-card` with its word: the nine in `CARDS`, and `club` for the Team tab's own. The three charts' headings on the Team tab have `data-card` `finish`, `position` and `rating`.

- [ ] **Step 1: Write the failing browser tests,** at 1280 and 390 wide, with the ratings held back for a second:

```python
LINKS = [  # what the address adds to /data?league=39&season=2025&show=, and what must then be so
    (
        "race&week=6&by=position&clubs=top",
        {"#fd-scrub": "6", "[data-race-mode=position]": "true", "[data-race-group=top]": "true"},
    ),
    ("race&week=12", {"#fd-scrub": "8"}),  # matchweek 12 has one early game, so it is the eighth in the list
    ("table&week=3&table=away", {"#fd-scrub": "3", "[data-table-view=away]": "true"}),
    ("fixtures&week=5", {"#fd-fixtures-pick": "5", "#fd-scrub": "8"}),
    ("projection", {}),
    ("game-state", {}),
    ("ratings", {}),
    ("attack-defence", {}),
    ("records", {}),
    ("grid", {}),
]
```

What these tests check:

- `/data?league=40&season=2024&show=fixtures&week=playoffs` opens the fixtures on the play-offs: `#fd-fixtures-pick` is `playoffs`.
- For each link above, and for `view=team&team=1` alone and with `show=finish`, `position` and `rating`: once everything has loaded, the top of the card's title is under the header by 0 to 32 pixels, or the page is at its very end. The title has the focus. It holds "Premier League 2025/26".
- **Letting go (criterion 2):** with `overflow-anchor: none` on `<html>`, so that Chrome doesn't steady the page by itself and hide a fault. Open `show=attack-defence` and hold the ratings back. Use the wheel, a tap, a key, and `scrollBy` as a dragged scroll bar would, each in its own test. Then the test itself makes the card above 800 pixels taller. The page's scroll position doesn't change by a single pixel. Without that push, the test would pass even if letting go were broken.
- **Holding on:** the same push without touching anything, while the ratings are held back: the title is back under the header. And again a second after everything has loaded: nothing moves, so a phone turned sideways minutes later doesn't jump.
- **The Team tab's late box:** the head-to-head sits above the rating chart and arrives on its own. Open `view=team&team=1&show=rating` with `overflow-anchor: none` and the head-to-head held back for two seconds. Once it has come, the chart's title is still under the header.
- **Steady without help (Review Focus 2):** with `overflow-anchor: none` again, which also stands in for a browser that doesn't steady the page, scroll first and then let the ratings in. What was under the header is still there, within 24 pixels. The same when the ratings fail to load, and when the league has none.
- **Coming back (Review Focus 5):** open `show=grid`, scroll up 600 pixels, reload: the page isn't at the grid's title. Follow "How this works", press Back: the same. The view that the address names is still set.
- **Old links:** `#fd-fixtures`, `?team=1` and `?view=team` behave as today. The tests in `test_fixtures_card.py`, `test_smoke.py`, `test_accessibility.py` and `test_ratings.py` still pass.
- **Nonsense:** every address in Task 1's list opens without an error in the console.
- **"Show the latest"** shows on the race and the table with `week=3`. Pressing either one shows "latest" and hides both, and the focus goes to that card's title, not to the top of the page. It also shows after moving the slider, and never while the race plays.
- **Against:** `view=team&team=1&against=3` opens Head to head on Chelsea.
- **The picture and the card agree (criterion 10),** in Madrid time. For the opening matchweek, one earlier, one later and the play-offs, `facts_for` and the fixtures card have the same games in the same order, with the same scores and days. The headline has the same dates as the card.

- [ ] **Step 2: See them fail,** with `E2E=1 uv run pytest -n auto beara_bones/e2e/test_sharing.py`.
- [ ] **Step 3: Set the page before it is drawn.** `init` uses `link.k`, `by`, `clubs`, `table` and `against` in place of its defaults, so that nothing is drawn twice. The three setters move out of the click handlers in `controls.js`, which then call them.
- [ ] **Step 4: Keep the space (Review Focus 2).** Until the projection and the ratings arrive, their cards hold as many empty rows as there are clubs, in the rows' own markup, hidden from screen readers. That is how the key figures and the fixtures do it already. The card's height changes by at most 24 pixels when the real ones come. If they fail or there are none, the message sits in a space of the same height. A season with no games played keeps no rows.
- [ ] **Step 5: Land.** Only when `#fd-link` is there, on the card or heading whose `data-card` is its `show`. Only when `performance.getEntriesByType("navigation")[0].type` is `navigate`, and only without a `#`. This was tried on today's page: it held within a pixel while 1,865 pixels arrived above.

```js
// place(): title.scrollIntoView({block: "start"}), then note the title's top and the body's height.
// Call place() once, focus the title with preventScroll, then again each time a ResizeObserver says the body changed.
// Let go for good on wheel, touchstart, pointerdown or keydown; and on a scroll event
// if the body's height is as noted and the title is over 2 pixels from where it was: somebody dragged the scroll bar.
// Let go as well two frames after `loaded`, when nothing more is coming.
```

The title gets `scroll-margin-top`, as `#fd-fixtures` has. The league and season go inside the title, in a span, so that a screen reader says them. They go away when the visitor picks another season.

- [ ] **Step 6: See them pass,** then run the whole of `make test-e2e` and `make test-js`, and weigh it with `make lighthouse`.
- [ ] **Step 7: Commit** "Open the football page on the card that a link names", then push.

### Task 7: An address that stays true

**Engineer:** frontend-engineer. **Criterion:** 4.

**Files:** Create `season/address.js`. Modify `season/main.js`, `tabs.js`, `controls.js`, `player.js`, `team.js`, `fixtures.js`, `dom.js`, `elo.js`, `start.js`, `e2e/test_sharing.py`.

**Interfaces — Produces:**

```js
// address.js
LINK_WORDS; // the same seven as in share_link.py
plain(href); // that address as a URL without LINK_WORDS; nothing else changes
settle(); // the address bar without LINK_WORDS, then describe()
describe(); // document.title, the canonical tag and og:url, for what is on the screen. Not called on loading, but for view=team without a club
// dom.js, moved from tabs.js, or address.js and tabs.js would import each other
currentView();
```

- [ ] **Step 1: Write the failing tests.** Start each from `/data?league=39&season=2025&show=race&week=6&by=position&v=1`. Do one thing: pick another season; pick another league; open the Team tab; pick a club; move the slider; press Play; press "Show the latest"; press Points; press Top six; press a table view; turn the fixtures. After it, none of `LINK_WORDS` is in the address bar. Then load the canonical address afresh in a second tab: its title, canonical address and `og:url` are the same as those the first tab has now. Also:
  - Picking another opponent under Head to head does the same, from `view=team&team=1&against=3`.
  - After a club's name is pressed on the race card, Back returns to the Overview, and the address has no `show`.
  - A season without games ends with the title "itsbillw - Football data" and the canonical address `/data`.
  - From a plain address, moving the slider leaves the address bar as it was.
  - With `table=away` and the earlier tables failing to load, the page falls back to the overall table, and the address has no `table`.
  - A season that fails to load changes neither the title nor the address, because the page still shows the old one.
  - **A link that was only opened keeps what the server wrote:** for each address in Task 6's list, with `&v=1`, the title, the canonical address and `og:url` are unchanged once everything has loaded. A phone's own share button reads them.
  - `/data?view=team` names no club. Once the page has picked one, the title and the canonical address name it.
  - `LINK_WORDS` in `address.js` and in `share_link.py` are the same list (a Python test that reads the script).
- [ ] **Step 2: See them fail, implement, see them pass.** `describe()` writes the same titles as `words_for`: "Football data: Premier League 2025/26", or "Arsenal: Premier League 2025/26" on the Team tab. The canonical address always has the league and season, and on the Team tab `view=team` and the club on show. `setView` first replaces the current entry with its plain address and then adds the new one, so that Back never brings an old matchweek's words back.
- [ ] **Step 3: Weigh it** with `make lighthouse`.
- [ ] **Step 4: Commit** "Keep the football page's address true to what it shows", then push.

### Task 8: The Share button

**Engineer:** frontend-engineer. **Criteria:** 1, 11, 14, 15, 22, 23. **Before step 3,** ask the ux-expert two things, one at a time. With a picture of each: on a phone, does the button sit at the end of the title's row, or after the card's other buttons? And what does the message say when the Share menu fails twice? A tab that was open during a release asks for a file that is gone, so trying again never helps there. Proposed: "Couldn't open that. Reload the page, then try again."

**Files:** Create `season/share.js`, `data/templates/data/_share_button.html`. Modify `data.html`, `season/controls.js`, `dom.js`, `start.js`, `fixtures.js`, `team.js`, each script that draws a card, `season.css`, `data/views.py` (the update's number), the icon sprite, `e2e/test_sharing.py`, `e2e/test_accessibility.py`.

**Interfaces — Consumes:** Tasks 1, 5, 6 and 7. **Produces:** `openShare(button)` in `share.js`; `shareable(card, on)` in `dom.js`, which shows or hides a card's button; `shownPage()` in `fixtures.js`, giving `{key, title}`. `#fd` gets `data-update` (the publish number), `data-page-url` and `data-preview-url`.

- [ ] **Step 1: Write the failing tests.**
  - **Every card's own link:** on each of the nine cards, the Team tab's card and its three charts, press Share, then "Copy link". Open what was copied: it lands on that card (Task 6's check), and it has `league`, `season` and the current `v`.
  - **The words written:** with the slider at the latest, the race's link has no `week`, and the message is "Link copied. It will show the latest figures". At matchweek 6, `week=6` and "Link copied. It opens at matchweek 6". At "Kick-off", no `week`. The fixtures always have one. The play-offs say "It opens at the play-offs". Position, Top six and a table view are written. All and Points aren't. The club's link keeps an opponent that was picked.
  - **Copying refused:** with `navigator.clipboard.writeText` made to fail, and with no `navigator.clipboard` at all, the address shows in a box, selected, and the menu stays open.
  - **"Share link with an app…"** is there only if `navigator.share` is. It passes the title and the same address. Closing the device's menu shows no error.
  - **The preview:** "Drawing the preview…" until it arrives, in a space of its final size. With the picture's address refusing, or answering with the mascot, the picture and its heading go and "Copy link" works. The menu never shows the mascot as "How your link will look".
  - **A slow or lost connection:** while `share.js` loads, the button has `aria-busy="true"`. If it can't load, the message is "Couldn't open that just now. Please try again." Pressing again once the connection is back opens the menu. After a second failure in a row, the message is the one that the ux-expert settled.
  - **Nothing to show, no button:** a season not started has none on the race, Projected finish, Game state, Elo ratings, Attack vs defence, Season records and Results grid. The space stays, so that nothing moves when one appears.
  - **Names and keys (criterion 22):** each button is called "Share " and the card's title. Enter opens the menu with the focus on "Copy link". Tab goes to "Share link with an app…" and no further than the menu. Enter copies, and the focus stays. When copying is refused, it goes to the box. Esc closes the menu, and the focus is back on the button. So is it after the device's own menu closes.
  - **Size and fit:** at least 24 by 24 at 1280, and 44 by 44 at 390 and 320. No title is cut off and the page doesn't scroll sideways.
  - **Nothing in advance (criterion 14):** rest the mouse on every Share button and on each item of the menu for a second. No request for `/data` is made.
  - **Only from here (criteria 15, 23):** every request made in these tests goes to the site itself. No link or button has a `download` or an address under `/data/api/`.
- [ ] **Step 2: Add the menu to the accessibility tests:** the page with the menu open, in both themes, at 1280 and 390.
- [ ] **Step 3: See them fail, implement, see them pass.**
  - The handler for `[data-share]` is in `controls.js` and does `await import("./share.js")`. Only that literal form gets the file's hashed name in production.
  - There is one menu, built on first use: a `popover` with the class `dropdown-menu`, `role="dialog"`, and the button's name as its label. Open it with `showPopover({source: button})`, which puts it under the button and gives the focus back. Where `CSS.supports("position-area: bottom")` is false, place it as `ui.js` does. Its items aren't `.dropdown-item`, which would close the menu before copying has worked.
  - The picture's address is `data-preview-url` with the same words as the link. Get it with `fetch` first, and show it only if its `Content-Type` is `image/jpeg`: the mascot is a PNG. Then give the `<img>` the same address, which the browser has kept.
  - The button's words show on a computer and are hidden on a phone. The icon is Bootstrap's `share`. Rebuild the sprite as its script says.
- [ ] **Step 4: Look at it** at 1280, 390 and 320 wide, in both themes, with the menu open and shut. Save the pictures in `docs/ux/data-page-sharing/`.
- [ ] **Step 5: Weigh it** with `make lighthouse`.
- [ ] **Step 6: Commit** "Share any card of the football page", then push.

### Task 9: Limits, documents and a dress rehearsal

**Engineer:** platform-engineer. **Criteria:** 11, 13, 22, 23, 24.

**Files:** Modify `data/templates/data/how_it_works.html`, `docs/adr/0022-speed-budgets.md`, `docs/PROJECT_MAP.md`, `docs/development.md`, `docs/deployment.md`, `docs/STAKEHOLDERS.md`, `e2e/test_sharing.py`. Create `docs/releases/data-page-sharing/deployment-plan.md` and `decisions.md`.

- [ ] **Step 1: The sentence about downloads,** test first. Under "The steps", "How this works" says: "There is no data download, because the football data isn't ours to pass on."
- [ ] **Step 2: A whole trip,** as a browser test. Copy the race's link. Then do what an update does: take 2 points off the leader in `serving.fct_standings_by_round`, add a row to `serving.publish_log` that copies the last one's `rows`, and call `invalidate_football_dashboard_cache()`, or the page goes on using its stored figures. Load the page again and copy the link again. Do that twice, as on a day with two updates. The three links have three different `v`. Each one's canonical address is its own. The first link's picture has changed, and is now the same as the last link's.
- [ ] **Step 3: The rush, on a copy served as in production.** Serve it as `scripts/lighthouse.sh` does, with `TRUST_X_REAL_IP` on for this run. Send each request for a picture with its own `X-Real-IP`, or the limit for one visitor stops the drawing after 20. Load `/data?league=990000` 30 times in each of these, and write the middle and the slowest time in `decisions.md`:

| While                                                                                                                                                                                                                                    | Pass                                                                                                                                                                                                        |
| ---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | ----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Nothing else                                                                                                                                                                                                                             | For comparison                                                                                                                                                                                              |
| 40 at a time ask for `/about`, which draws nothing                                                                                                                                                                                       | For comparison                                                                                                                                                                                              |
| 40 at a time ask for different new pictures. The log must show that they were drawn                                                                                                                                                      | No page over a second. The middle time is at most 1.2 times the one with `/about`                                                                                                                           |
| The same, with each drawing slowed by 5 seconds, and then with each one failing. Start the server on a small file in the run's temporary folder that replaces `draw` and then loads the site, so that the site's own code stays as it is | The same                                                                                                                                                                                                    |
| The same, with a file store that takes questions and never answers, and badges asked for                                                                                                                                                 | No page over a second longer than without the pictures. Otherwise stop and ask the owner: the way out is `AT_ONCE = 1`, and then a second request no longer waits for the first, as the design says it does |

- [ ] **Step 4: Show that the guards work.** Take each of these out once, see its test fail, put it back, and note it in `decisions.md`: nothing is drawn for an unknown league; the third request gets the stand-in; the page survives when `words_for` fails.
- [ ] **Step 5: Weigh it** a last time with `make lighthouse`, and write the figure in ADR-0022. Over 100.5 KB, stop and say so: two more releases need the rest of the 4 KB.
- [ ] **Step 6: Documents.** In `PROJECT_MAP.md`: what the page does, and off the "where people get stuck" list what this mends. In `development.md`: how to add a card, with its word, headline and picture, and how to cut the font. In `deployment.md`: what a message about `data/preview.jpg` means, how to see the drawings (`sudo journalctl -u beara-web --since today | grep "Link preview"`), and that deleting `beara_bones/cache/previews` is safe. On the list of work put off in `PROJECT_MAP.md`: made-up league numbers on `/data` fill the shared cache, which is older than this work. In `STAKEHOLDERS.md`: what the owner answers to the question at the end of this plan.
- [ ] **Step 7: The deployment plan,** from the template. No settings, migrations or server changes. Copy its steps into the pull request too, because a revert takes the plan out of the repo. Any command starts with the "Start here" block of `docs/deployment.md`, which finds the site's folder. It says:
  - **Before:** the commit to go back to. Merging in the morning leaves the day to go back in. "Tried on staging" and "Rollback rehearsed" stay empty, with the words "there is no staging".
  - **First check, before any chat app:** open `/data/preview.jpg?league=39&season=2026&show=race` on the live site. A football picture is healthy. The mascot twice, a minute apart, isn't. This tells "the site can't draw" from "WhatsApp didn't show it".
  - **Then:** open three links on a phone, and send one on WhatsApp and one on Mastodon. Healthy is the right card, and a picture with today's leader. In the log, a drawing takes under 3 seconds.
  - **The next morning:** yesterday's link has a picture with a newer date. Nothing else has to wait for that.
  - **Go back if:** the football page doesn't open, twice, five minutes apart; a picture or title names a wrong leader or champion; a copied link opens the wrong card, twice; or a second message in a day says that a page of the site failed and names `data`.
  - **Don't go back for the mascot alone.** It is what links show today.
  - **Going back:** press Revert on the pull request, and merge the new one when its checks are green: about 20 to 40 minutes, and then the Pi's own time. If release 2 or 3 is live by then, revert the newest first. Nothing to undo in settings or data. Links already sent still open the football page on the right league and season. A picture that is already in somebody's chat can't be taken back.
  - **If the site is down,** follow "When the site is down" in `docs/deployment.md`, or the Pi puts the bad version back.
- [ ] **Step 8: Run everything** on the final version and read the output: `make coverage`, `make test-site`, `make test-js`, `make test-e2e`, `make lighthouse`, `uv run pre-commit run --all-files`. Run `list_headlines` on the live site again.
- [ ] **Step 9: Commit** "Document links and previews, and set their limits", then push. Ask the owner to run `/release-check`.

---

## Which task proves which criterion

| Criterion | Task                          | Criterion | Task    |
| --------- | ----------------------------- | --------- | ------- |
| 1         | 6, 8                          | 10        | 4, 6    |
| 2         | 6                             | 11        | 1, 8, 9 |
| 3         | 1, 6                          | 12        | 5       |
| 4         | 7                             | 13        | 5, 9    |
| 5         | 1, 6                          | 14        | 8       |
| 6         | 2, 3, 4, 5                    | 15        | 8       |
| 7, 8      | 2                             | 22, 23    | 8, 9    |
| 9         | 3, 4, and a person reads them | 24        | 9       |

## What this plan adds to the design

Approving the plan approves these, and the design is then changed to match. Each came up while checking the design against the code or the real figures.

1. **Goals per game is a third thing the drawing may work out.** The design says "pick the top row and subtract, and no more". But "the best attack" goes by goals per game, and no published table holds that number. The page's own chart does the same division.
2. **A matchweek that is being played never says "After",** even when a later one has already had a game. It says "Matchweek 18, as of 1 January 2027".
3. **The date is when that league was last fetched,** not when the site last published. The nightly update starts at 23:45, so the two can be a day apart. A league whose update failed keeps its older date.
4. **The chart's axis ends in "Now",** not in a matchweek's number, for the same reason as number 2.
5. **Only the overall table says "Final table".** The other views, the ratings and attack vs defence say "At the end of the season".
6. **A finished season with a clear leader and no C** says "Arsenal finished top, with 85 points". The design has no line for it. And if the site can't tell whether a season is over, clubs that are level are called level, where the design would name one of them as top. None of the 109 stored seasons with games needs either today.
7. **Any address that opens the Team tab on a club now lands on the club's card.** Today it opens at the top of the page. The link words have none for "the club as a whole", and they are permanent, so I didn't add one.
8. **The page keeps room for the projection and the ratings** while they load. This also helps visitors who didn't come by a link.
9. **In a rush, a third request while a picture is being drawn gets the stand-in,** not a place in the queue, even if it wants that same picture. Otherwise requests for pictures could take every place that answers visitors. Opening the Share menu draws the picture first, but every nightly update and every release start afresh. So a link copied yesterday and posted today can meet a rush with no picture ready. See question 2 below.
10. **Other websites can't show the pictures.** The picture's address tells browsers so. The design's block on framing doesn't cover pictures, and your rule is "no charts embedded on other sites". Chat apps that fetch the picture themselves aren't affected. One that lets the reader's browser fetch it would show none, which the first live check finds out.
11. **One visitor can have 20 new pictures drawn a minute,** in each of the site's two processes. Otherwise one person could keep the Pi drawing, and everybody else's new links would show the mascot.

## Known limits

- **Press Share again just before posting** on a busy app, so that the picture is ready.
- **A cup would read oddly.** If you ever add one, its preview says "Alpha are top, with 3 points", because it follows the page's own table. The site has no cup today.
- **Not tried until it is live:** how WhatsApp, Mastodon and the others show the preview, and how long the Pi takes to draw one. Here it takes about 0.1 to 0.2 seconds.
- **Not tried at all:** Firefox, a real iPhone or Android phone, a real screen reader.
- If Firefox or Safari remember that `share.js` failed to load, pressing again won't help until the page is reloaded. In Chromium it does (tried).
- A tab left open over a nightly update writes that morning's update number. The link still opens on the latest figures.

## For the owner to decide

1. **The supplier's terms:** do they allow pictures made from the data? Nothing is built before this.
2. **What does an app get when many ask at once and the new picture isn't ready?** The plan is written for the mascot, as the design says. I suggest the last good picture of that link instead, if the site has one from the same release. It has its own date, so it stays true: "Arsenal lead by 5 points. As of 31 December 2026." It matters most on Mastodon, which keeps what it got for up to two weeks. It would be kept for a minute at most, like the mascot. In Task 5 it changes what is sent in a rush and the tests for it, and no more.
3. **The public list:** `docs/STAKEHOLDERS.md` says that an "About me" page is next. Does this work go above it? I suggest yes, as that is the order you have chosen in practice.
