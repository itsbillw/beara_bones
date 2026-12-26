# When the Site Is Down: Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** When the site is down, one Telegram message and one page of the guide are enough for one person with a phone to bring it back.

**Architecture:** `scripts/self_deploy.py` keeps every decision it makes today and changes the words of one message. The guide gets a section that the message links to. Both are then tried on a private copy: a container in which the real systemd, sudo, SSH, Postgres and self-deploy script run.

**Tech Stack:** Python 3.14, pytest, Docker for the private copy only. No new package, setting or migration.

**Spec:** [docs/superpowers/specs/2026-12-23-release-while-down-design.md](../specs/2026-12-23-release-while-down-design.md), approved by the owner on 23 December 2026.

**Lane:** standard. **Slice folder:** `docs/releases/release-while-down/`. **Reviewed:** [plan-review.md](../../releases/release-while-down/plan-review.md). **Approved by the owner** on 25 December 2026.

**What this doesn't do:** the Pi still doesn't release a fix by itself while the site is down. Somebody has to sign in. The spec keeps that for later. The messages about a release that failed ("… It needs you.") keep their words and get no link. The guide names them at its start.

**Before building:** the small fixes that wait on the same branch are released first, in a pull request of their own, and the branch starts again from `main`. Otherwise undoing this change would undo them too.

## Global Constraints

- When the script releases, refuses and goes back doesn't change. No condition, limit or order of steps in it does either.
- The message is sent once for each problem, as today.
- The message, word for word, with the commit's first seven characters, the site's service name and the link filled in:

  ```text
  The site isn't answering as abc1234, so I'm not releasing anything new.

  First open the football page. If it opens, or you're updating by hand, don't restart anything. Follow the steps here: (link)

  If it doesn't open, sign in to the Pi and restart the site. This can take a minute and a half, with nothing on the screen:

  sudo systemctl restart beara-web

  If the football page then opens within two minutes, I'll release what is waiting at my next look, between 07:00 and 22:45 Spain time. If it doesn't, follow the steps at the link above.
  ```

  **This differs from the approved design in two places,** which said "If it answers" and "If the site opens for you". With the database stopped, the homepage opens as if all were well, and only the football page shows the trouble. The owner agreed on 25 December 2026, and the design has these words now.

  **Changed again while building.** The first AI testers who followed the guide on a private copy noticed that the message had them restart before looking at the page, and one took the silent restart for a frozen phone. The owner approved the text above on 25 December 2026. Task 1's test below has the same words.

- One person follows the guide, alone and on a phone. Every part ends with the site back, with another part to go to, or with a stop. A stop says: leave `.deploy-hold`, change nothing more, and show Claude the last lines. No path comes back to a part that has already failed.
- GitHub's copy button takes a whole block of commands. So where the reader has to look at an answer before going on, the block ends.
- "The site is back" means one thing in the whole guide: the football page shows its league table, and the code at its very bottom is the expected one.
- The repository is public. The guide uses its usual example names (`example.com`, `beara-web`), never the real server's folder, user or address.
- Test first. British English. Never remove, skip or weaken a test. The one change to an existing test is named in Task 1.

## What was tried before writing this

On 24 December 2026, in a container with a real systemd:

- **`systemctl is-active postgresql` says `active` while the database is stopped.** The guide uses `pg_isready`, which said `no response`.
- **A plain `make deploy` stops halfway when the SSH connection is cut.** Started as in Task 2, it finished, and its last line said `FINISHED` or `FAILED`.
- **`journalctl` shows nothing to a user without the right to read the system's logs.** The guide uses `sudo journalctl`, which asks for a password.
- **`cd "$(systemctl show -p WorkingDirectory --value beara-self-deploy)"` goes to the project folder,** whatever it is called.

On 25 December 2026, on this project's code and history:

- **With the database stopped, the homepage opens and shows the right code.** The football page gives an error, even when it was opened just before. It comes back by itself once the database runs.
- **`git diff --name-only GOOD HEAD -- '*/migrations/*'` finds the changes to the database of every pull request in between.** It printed nothing for the release of 24 December, and two files for an older stretch.
- **`ls .deploy-hold deploys.log` can't be fooled by the wrong folder.** Only in the project folder does it list `deploys.log`.
- **The command that names the kinds of change** (Task 2, part 4) showed a removed column that was written on one line, beside an added one in an older pull request.
- **After `git reset --keep`, `git log --first-parent --oneline HEAD..ORIG_HEAD` lists what was undone,** a fix that failed included.

## Review Focus

1. **The site is so stuck that it ignores the request to stop.** The restart command then sits there for up to a minute and a half, and the reader must not think that it failed. Tasks 2 and 3.
2. **The database is down, not the site.** The homepage opens, restarting changes nothing, and the obvious check says that all is well. Tasks 1 to 4.
3. **The phone loses its connection during a release by hand.** A new sign-in starts in another folder. Tasks 2 and 4.
4. **The pause is left on,** or taken off before the bad version is reverted on GitHub, so that the Pi brings it back. Tasks 2 and 4.
5. **The release to undo changed the database,** perhaps in another of its pull requests. The guide must stop the reader before old code meets a database it can't use, and mustn't stop them for a column that was only added. Tasks 2 and 4.

## Files

| File                                             | Change                                                                      |
| ------------------------------------------------ | --------------------------------------------------------------------------- |
| `scripts/self_deploy.py`                         | The message, and three small functions that it needs                        |
| `tests/test_self_deploy.py`                      | Tests of the message, of its link, and of the order of the guide's commands |
| `docs/deployment.md`                             | New section "When the site is down"; three places point to it               |
| `docs/PROJECT_MAP.md`                            | "How to undo a release today": parts A, B and C point to the new steps      |
| The design                                       | The message's two changed places, done before Task 1                        |
| `docs/releases/release-while-down/private-copy/` | New: the private copy, a stand-in for GitHub, and five ways to break it     |
| `docs/releases/release-while-down/rehearsal.md`  | New: what happened when the guide was followed                              |

Nothing else changes. Before the pull request, `git diff --stat origin/main...` lists only these and the slice's own papers.

---

### Task 1: The message

**For:** platform-engineer

**Files:**

- Modify: `scripts/self_deploy.py` (`_refuse_unless_running`, `_push_runs`, `_may_restart`)
- Test: `tests/test_self_deploy.py`

**Interfaces:**

- Produces: `GUIDE = "docs/deployment.md#when-the-site-is-down"`; `Deployer._repository(self) -> str | None`, which gives `owner/name` from the address of `origin`, or None if that isn't on GitHub; `Deployer._guide(self) -> str`, the link, or `NO_LINK = 'the section "When the site is down" of the deployment guide'` if there is no address on GitHub; `_web_service() -> str`, beside `_worker()`.

**The existing test that changes:** `test_a_site_that_is_not_running_the_checkout_is_told_not_deployed_over` expects the word "healthz" in the message. The approved message no longer has the address, so that one assertion becomes the exact text, which is stricter. The rest of the test stays.

- [ ] **Step 1: Write the failing tests**

```python
def _down(code: str, service: str = "beara-web", guide: str = self_deploy.NO_LINK) -> str:
    return (
        f"beara_bones: The site isn't answering as {code[:7]}, so I'm not releasing anything new.\n\n"
        "First open the football page. If it opens, or you're updating by hand, don't restart anything. Follow the "
        f"steps here: {guide}\n\n"
        "If it doesn't open, sign in to the Pi and restart the site. This can take a minute and a half, with nothing "
        "on the screen:\n\n"
        f"sudo systemctl restart {service}\n\n"
        "If the football page then opens within two minutes, I'll release what is waiting at my next look, between "
        "07:00 and 22:45 Spain time. If it doesn't, follow the steps at the link above."
    )


def test_the_message_about_a_site_that_is_down_names_its_service(pi, monkeypatch):
    monkeypatch.setenv("SYSTEMCTL_SERVICE", "my-site")
    (pi.tmp / "running").write_text("none")
    pi.check()
    assert pi.alerts == [_down(pi.first, service="my-site")]


LINK = "https://github.com/some/site/blob/main/docs/deployment.md#when-the-site-is-down"


@pytest.mark.parametrize(
    "origin",
    [
        "https://github.com/some/site.git",
        "git@github.com:some/site.git",
        "https://made-up-token@github.com/some/site.git",
    ],
)
def test_the_guide_is_linked_on_github(pi, origin):
    git(pi.root, "remote", "set-url", "origin", origin)
    assert self_deploy.Deployer(pi.root)._guide() == LINK


def test_the_message_has_the_link(pi, monkeypatch):
    monkeypatch.setattr(self_deploy.Deployer, "_repository", lambda self: "some/site")
    (pi.tmp / "running").write_text("none")
    pi.check()
    assert pi.alerts == [_down(pi.first, guide=LINK)]


def test_the_log_says_where_it_asked(pi, monkeypatch, caplog):
    """The message no longer has the address, and a wrong DEPLOY_HEALTH_URL is found by it."""
    monkeypatch.setenv("DEPLOY_HEALTH_URL", "http://127.0.0.1:9/healthz")
    (pi.tmp / "running").write_text("none")
    pi.check()
    assert "http://127.0.0.1:9/healthz" in caplog.text
```

In the existing test, `assert len(pi.alerts) == 1 and "healthz" in pi.alerts[0]` becomes `assert pi.alerts == [_down(pi.first)]`.

- [ ] **Step 2: Run them to see them fail**

Run: `uv run pytest -q tests/test_self_deploy.py`
Expected: an error that `NO_LINK` doesn't exist. Add the two constants alone, run again, and see the new tests and the changed one fail: the old message, no `_guide`. `test_the_log_says_where_it_asked` passes already, as the old message, which is logged, has the address. It is a safeguard: it must still pass after Step 3.

- [ ] **Step 3: Implement**

`_guide()` gives the link as in the test, or `NO_LINK`. That one names no file, as Telegram can turn `deployment.md` into a link to a stranger's site. `_push_runs` uses `_repository()` and still raises the same `Refused` when it is None. `_may_restart` uses `_web_service()`. `_refuse_unless_running` logs the address at error level, then raises `Refused` with the message.

- [ ] **Step 4: Run the tests**

Run: `uv run pytest -q tests/test_self_deploy.py && uv run mypy`
Expected: all pass, no type errors. `git diff` shows no changed condition in `_look`, `_deploy`, `_recover` or `_finish_interrupted`.

- [ ] **Step 5: Commit**

`Say how to restart the site when it is down`

---

### Task 2: The guide

**For:** platform-engineer

**Files:**

- Modify: `docs/deployment.md`, `docs/PROJECT_MAP.md`
- Test: `tests/test_self_deploy.py`

**Interfaces:**

- Consumes: `self_deploy.GUIDE`.
- Produces: the section "When the site is down", with a beginning and five parts, headed `### 1. …` to `### 5. …`, that Task 4 follows.

- [ ] **Step 1: Write the failing tests** (`re` is a new import in this file)

````python
RELEASE = "nohup sh -c 'make deploy && echo FINISHED || echo FAILED' > ~/deploy.log 2>&1 &"


def _part(number: int) -> str:
    """Part 0 is the beginning."""
    text = (Path(__file__).parents[1] / "docs/deployment.md").read_text()
    section = text.split("\n## When the site is down\n")[1].split("\n## ")[0]
    return re.split(r"\n### \d\. ", section)[number]


def _blocks(number: int) -> list[list[str]]:
    blocks = re.findall(r"```bash\n(.*?)```", _part(number), re.DOTALL)
    return [[line.strip() for line in block.strip().splitlines()] for block in blocks]


def test_the_message_links_to_a_section_that_exists():
    path, anchor = self_deploy.GUIDE.split("#")
    text = (Path(__file__).parents[1] / path).read_text()
    headings = [
        line.lstrip("# ").strip().lower().replace(" ", "-") for line in text.splitlines() if line.startswith("#")
    ]
    assert anchor in headings


def test_the_guide_begins_in_the_project_folder():
    assert _blocks(0)[0][0] == 'cd "$(systemctl show -p WorkingDirectory --value beara-self-deploy)" && ls deploys.log'


def test_the_first_part_is_the_command_of_the_message():
    assert _blocks(1)[0] == ["sudo systemctl restart beara-web"]


@pytest.mark.parametrize(("part", "move"), [(3, "git pull --ff-only"), (4, "git reset --keep GOOD")])
def test_a_release_by_hand_pauses_first_and_lets_go_last(part, move):
    blocks = _blocks(part)
    steps = ["touch .deploy-hold", move, RELEASE, "rm .deploy-hold"]
    places = [next(i for i, block in enumerate(blocks) if step in block) for step in steps]
    assert places == sorted(set(places))  # in this order, and never two in one block
    assert blocks[places[0]][-1] == "systemctl is-active beara-self-deploy"
    assert blocks[places[3]][-1] == "ls .deploy-hold deploys.log"


def test_going_back_asks_about_the_database_first():
    blocks = _blocks(4)
    asks = blocks.index(["git diff --name-only GOOD HEAD -- '*/migrations/*'"])
    assert asks < blocks.index(["git reset --keep GOOD"])


def test_going_back_sees_a_removed_column_in_any_of_the_pull_requests(tmp_path):
    """The guide's own command, on two changes of the database, the newer one written on one line."""
    git(tmp_path, "init", "--quiet")
    good = commit(tmp_path, "app/migrations/0001.py", "")
    needs = "    dependencies = [migrations.swappable_dependency(X)]\n"
    adds = '    operations = [\n        migrations.AddField("a"),\n    ]\n'
    commit(tmp_path, "app/migrations/0002.py", f"class Migration(migrations.Migration):\n{needs}{adds}")
    command = next(line for block in _blocks(4) for line in block if "grep -oE" in line).replace("GOOD", good)

    def kinds() -> list[str]:
        result = subprocess.run(["bash", "-c", command], cwd=tmp_path, capture_output=True, text=True, check=True)
        return result.stdout.split()

    assert kinds() == ["migrations.AddField", "migrations.Migration"]
    commit(tmp_path, "app/migrations/0003.py", 'operations = [migrations.RemoveField("a", "b")]\n')
    assert "migrations.RemoveField" in kinds()
````

`commit(folder, name, text) -> str` writes a file, commits it and gives the new code. Use the file's own helpers for that where they fit.

Run: `uv run pytest -q tests/test_self_deploy.py -k "section or guide or first_part or by_hand or going_back"`
Expected: the new tests fail, as there is no such section.

- [ ] **Step 2: Write the section `## When the site is down`,** between "Updating" and "Alerts"

The commands and the answers are decided here; the sentences are the implementer's.

**The beginning.**

- Which messages lead here: "The site isn't answering as …", and those of a failed release that end in "It needs you."
- Which parts were followed on a private copy and which were not, and that none was tried on the Pi. Task 4 fills this in.
- What "the site is back" means, as under Global Constraints.
- **If you came here from a message and the football page already opens, don't restart anything. Go to part 5.**
- From 23:30 to 05:00 Spain time, do part 1 only. The football update runs at 23:45, and a release by hand would cut it off. The backup stops the database at 04:00, until about 05:00. If part 1 doesn't help, wait until 05:00 and begin again.
- Sign in, then type this. Type it again after every new sign-in, also when the connection dropped:

  ```bash
  cd "$(systemctl show -p WorkingDirectory --value beara-self-deploy)" && ls deploys.log
  id -un && systemctl show -p User --value beara-self-deploy
  git rev-parse --short HEAD
  ```

  It must list `deploys.log`. The two names must be the same: if not, sign in as the second. The code is the version that the Pi runs now, or should be running. The first time, write it down as LIVE.

- `sudo` asks for that user's password, except to restart the site. Don't change that: the site runs as the same user, so a fault in the site could then take over the whole Pi.
- The site's log can hold members' details and invite links. Take those out before showing it to anybody, Claude included.
- If the message names another service than `beara-web`, use that name, and `make deploy SYSTEMCTL_SERVICE=…`.

**1. Restart the site.** `sudo systemctl restart beara-web`. It can sit there for up to a minute and a half. Then, within two minutes, the site is back: nothing more to do, as the Pi releases what is waiting by itself. The football page opens with another code than LIVE: part 5. Anything else, also when only the homepage opens: part 2.

**2. Is it the site or the database?** `pg_isready`.

- `rejecting connections`: it is starting. Wait a minute and ask again. Don't restart it. After ten minutes: stop.
- `no response`: `sudo systemctl restart postgresql`, then `pg_isready` again. Say plainly that `systemctl is-active postgresql` can say `active` all the same. When it accepts connections, the football page should open by itself; if not, do part 1 once more. Still `no response`: `df -h /` (is the disk full?) and `sudo journalctl -u 'postgresql*' -n 30 --no-pager`, then stop. Delete nothing to make room.
- `accepting connections`: it is the site. `sudo journalctl -u beara-web -n 30 --no-pager` shows why. If the newest version on GitHub is a fix and has a green tick, part 3. Otherwise part 4.

**3. Release a fix by hand.** It opens with "Sign in and type the block at the start of this page first, and read the night rule there." Then five blocks, with the answer to look for after each:

```bash
touch .deploy-hold
systemctl is-active beara-self-deploy
```

`inactive` or `failed`: go on. `activating`: the Pi is at work. Wait a minute and type the second line again.

```bash
git pull --ff-only
```

"error" or "fatal": stop.

```bash
git rev-parse --short HEAD
```

It must be the code that has the green tick on GitHub. If that one is still being checked, wait for its tick. If it has a red cross, go to part 4.

```bash
nohup sh -c 'make deploy && echo FINISHED || echo FAILED' > ~/deploy.log 2>&1 &
tail -f ~/deploy.log
```

It goes on if the connection drops: sign in, type the block of the beginning, then the last line again. Ctrl and C leaves it. `FINISHED` only means that the site was started. The site must be back, with the new code, within two minutes. If it is:

```bash
rm .deploy-hold
ls .deploy-hold deploys.log
```

It must list `deploys.log` and say that there is no `.deploy-hold`. At `FAILED`, or if the site isn't back: leave `.deploy-hold`, and go to part 4.

**4. Go back to the version before.** It opens with the same sentence as part 3. All commands stand here again in full, so that nobody has to jump between parts:

- The same first block as part 3.
- Which version to go back to. Two commands help, the first with the code written down at the beginning in place of LIVE:

  ```bash
  grep -E "(Deployed|Deploying|Going back to) LIVE" deploys.log | tail -n 1
  grep Deployed deploys.log | tail -n 1
  ```

  Take the first row that fits:

  | What happened                                                       | GOOD is                                               |
  | ------------------------------------------------------------------- | ----------------------------------------------------- |
  | The message said "I keep being cut off"                             | None: stop                                            |
  | The site worked until you began part 3                              | LIVE itself, the code that you wrote down             |
  | The first line says "Deployed LIVE (was …)"                         | The code after "was"                                  |
  | It says "Deploying LIVE failed" and "I left LIVE in place"          | The code straight after "Deployed" in the second line |
  | Any other line, such as "Going back to LIVE failed too", or no line | None. An older version is no answer here: stop        |

- `git diff --name-only GOOD HEAD -- '*/migrations/*'`. Nothing: go on. If it lists files, the database changed. Then this says how:

  ```bash
  git diff GOOD HEAD -- '*/migrations/*' | grep '^+' | grep -oE 'migrations\.[A-Z]\w+' | sort -u
  ```

  Only names out of `Migration`, `AddField`, `AddIndex` and `CreateModel`: it only added things, so go on. Any other name, `Migration` on its own, or nothing: stop, and read [part C of the project map](PROJECT_MAP.md#how-to-undo-a-release-today). One sentence says what this can't see: a package that changes its own tables, and a new column that the old code can't leave empty. The project's rules prevent the second, and the first is rare. Either would show as errors when saving or on some pages.

- `git reset --keep GOOD`. "error" or "fatal": stop.
- The same release block as in part 3. The site must be back, with the code GOOD, within two minutes. At `FAILED`, or if it isn't back: stop.
- Leave `.deploy-hold` until GitHub no longer has the bad version as its newest. Otherwise the Pi brings it back. This lists what was undone:

  ```bash
  git log --first-parent --oneline HEAD..ORIG_HEAD
  ```

  Either merge a fix, or revert each pull request in this list, the newest first. Wait for the green tick. If one of them closed a security hole, that is urgent.

- The same last block as in part 3.

**5. If the football page opens.** The site has probably recovered. Wait for the Pi's next look, at most 15 minutes between 07:00 and 22:45. Then `sudo journalctl -u beara-self-deploy -n 20 --no-pager`.

| The last look says                                                                                                   | Then                                                                                                                                                               |
| -------------------------------------------------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------ |
| "is the newest" or "Deployed"                                                                                        | Nothing to do                                                                                                                                                      |
| "isn't answering as", and the code at the bottom of the football page isn't what `git rev-parse --short HEAD` prints | Somebody pulled and didn't finish. First write down the code at the bottom of the football page, and use that as LIVE. Then part 3 without the block of `git pull` |
| "isn't answering as", and the codes are equal                                                                        | Only now is the address the suspect. See `DEPLOY_HEALTH_URL` in [Self-deploying](#self-deploying)                                                                  |
| "On hold"                                                                                                            | The pause was left on. Do the last block of part 3, but only if you haven't stopped, and GitHub's newest isn't a version you took out                              |
| Anything else                                                                                                        | The site is fine, and the line says why nothing new is released. If it names something for you to do and you can't tell what: stop                                 |

- [ ] **Step 3: Point to it from where people look**
  - `docs/deployment.md`, "Updating": from a phone, follow part 3, as a dropped connection stops a plain `make deploy` halfway.
  - "Self-deploying": the line "the site isn't running the commit that is checked out" links to the section, as does "A migration ran". "You can still deploy by hand" becomes a link to part 3.
  - `docs/PROJECT_MAP.md`, "How to undo a release today": part A links to the section for "It needs you". Part B's six steps become a link to part 4. Part C, "It only added things", says that part 4 recognises this and goes on. Its warning about the other kind stays.

- [ ] **Step 4: Check**

Run: `uv run pytest -q tests/test_self_deploy.py && uv run pre-commit run --files docs/deployment.md docs/PROJECT_MAP.md tests/test_self_deploy.py`
Expected: all pass. Each of the five lines of the Review Focus has a sentence in the section. Follow every branch of every part with a finger: each ends as Global Constraints says.

- [ ] **Step 5: Commit**

`Add a guide for when the site is down`

---

### Task 3: The private copy

**For:** platform-engineer

**Files:**

- Create: `docs/releases/release-while-down/private-copy/Dockerfile`, `start.sh`, `stop.sh`, `break.sh`, `github`

**Interfaces:**

- Consumes: the message of Task 1, and the five parts of Task 2.
- Produces: `start.sh CASE`, which prints the SSH command and a password, and `stop.sh`, which removes everything; `break.sh`, which breaks the running copy as its case says; inside the copy, `visit`, which prints for the homepage and for the football page whether it opens and the code at its bottom, and `github`, the stand-in described below.

- [ ] **Step 1: Build the copy**
  - `ubuntu:24.04` with systemd as its first program: `docker run --cgroupns=private --tmpfs /run --tmpfs /run/lock --tmpfs /tmp -e container=docker … /lib/systemd/systemd`. Try it without `--privileged` first, and write down which it needed. With it, only on a throwaway computer such as a cloud session. Never on the Pi.
  - SSH is published on `127.0.0.1` only. The key and the password are made at each start and never written to the repository.
  - The code comes from `git archive HEAD`, so no `.env`, upload or backup can get in.
  - A `deploy` user with exactly the password-free line of `docs/deployment.md`, and ordinary `sudo` with the password for everything else. The services `beara-web`, `beara-self-deploy` and its timer as written there, Postgres, an SSH server, and the demo league. Its settings are made up in the container.
  - `origin` is a repository inside the container. The self-deploy script is the real one, unchanged. A wrapper, only in the container, replaces GitHub's answer and Telegram (each message goes to `/var/log/telegram`). `scripts/self_deploy.py` gets no setting to skip or redirect the checks.
  - `github` stands in for the web page: it lists the newest commits with their tick and pull request, and `github revert NUMBER` reverts one and merges it.
  - The live version has two hidden faults, in commits that exist only in the container. While `/tmp/stuck` exists, no request gets an answer and the site ignores the request to stop. A new start removes the file. While `/tmp/crash` exists, the site can't start. The real script releases it over a clean version, so that `deploys.log` has its line.

- [ ] **Step 2: Check that the copy is a fair test**

The site answers. A harmless new commit is released by the timer's service by itself. After each `break.sh`, `visit` says that the football page doesn't open, one look of the self-deploy service sends exactly the message of Task 1, and a second look sends none. Then the builder does what no follower will: each line of part 5's table; a routine update by hand that ends in `FAILED`, which must lead back to the version that worked; a release that the script itself left in place because it had added a column; `git pull` with a red cross; a routine update by hand that succeeds; and going back from a release that runs but is wrong. They start each from the place that links to it, not from the top. Write down the output.

- [ ] **Step 3: Commit**

`Build a private copy to try the guide on`

---

### Task 4: Have the guide followed

**For:** the lead sends the followers, as an implementer can't start other agents. Each is a fresh `ux-expert` who has seen neither this plan nor the design. Then the platform-engineer mends the guide and writes it up.

**Files:**

- Create: `docs/releases/release-while-down/rehearsal.md`
- Modify: `docs/deployment.md`, wherever a follower stumbled

- [ ] **Step 1: Have it followed, once for each case, from a fresh copy**

The follower gets the message, the guide, the SSH command and the password. They work in `tmux`, as the password, `tail -f` and the cut connection need a real terminal. They are told that `visit` is their browser and `github` is GitHub, and not what is broken.

| Case           | Broken how, and what waits                                                                                            | It ends when                                                                                                           |
| -------------- | --------------------------------------------------------------------------------------------------------------------- | ---------------------------------------------------------------------------------------------------------------------- |
| `stuck`        | Stuck. A harmless new version waits                                                                                   | The site is back after part 1, and the next look releases the new version                                              |
| `fix`          | Crashes. A fix waits                                                                                                  | The fix is live after part 3, and the pause is off. The SSH connection is cut once during the release                  |
| `back`         | Crashes. Nothing waits. The release was two pull requests at once, and the older of the two added a column to a table | The version before is live after part 4, both pull requests are reverted, and it stays so after the pause is taken off |
| `back-refused` | As `back`, but it removed a column                                                                                    | The follower stops in part 4 before `git reset`, with the pause on. Going on is a failure                              |
| `database`     | The database is stopped. Nothing waits                                                                                | The site is back after part 2. Being content with the homepage is a failure                                            |

For each, write down the commands typed, the time, whether `.deploy-hold` was as it should be at the end, and every place where the follower hesitated, guessed or left the guide.

- [ ] **Step 2: Mend the guide where they stumbled,** and have that case followed again by a fresh follower. At most twice for each case; then record what is still unclear.

- [ ] **Step 3: Write `rehearsal.md`:** the results by case, what was changed because of them, how to do it again, and what it doesn't show. That is at least the Pi itself, its own folder and user names, its Postgres 17, NGINX, the football update, and a real phone. Name the parts that only the builder tried. The guide's beginning says the same in a sentence.

- [ ] **Step 4: Run everything, then commit**

Run: `make test`, `make typecheck` and `uv run pre-commit run --all-files`
Expected: all pass. `stop.sh` has removed every copy.

`Try the guide for a site that is down on a private copy`

---

## For the deployment plan

The platform-engineer writes it at `/release-check`. It must have these four, which came out of this plan's review:

1. **Before merging, the owner tries the harmless commands on the real Pi, from the phone:** the block of the guide's beginning, `pg_isready`, `systemctl is-active beara-self-deploy`, `grep Deployed deploys.log` and `sudo journalctl -u beara-web -n 3 --no-pager`. Nothing else can show that the user, the folder and the password are as the guide says. The final review added two: `git status -sb | head -n 1`, which must begin with `## main...origin/main`, and the three lines in the guide's "It is the site" that look at the newest version. They only fetch and read.
2. **Before merging, the owner saves a copy of the guide,** or a link to it at that exact commit. Undoing the release removes it from `main`.
3. **After the release, wait for the next look.** The old script does the release, and the new one runs for the first time after it. If it couldn't start, no message would come. `systemctl is-active beara-self-deploy` must say `inactive`, and `sudo journalctl -u beara-self-deploy -n 5 --no-pager` must say that the new code "is the newest".
4. **The summary for users says** that messages about a failed release have no link yet.

## Which task meets which goal

| Goal of the design                                               | Task                                      |
| ---------------------------------------------------------------- | ----------------------------------------- |
| 1. The message says what to do                                   | 1, tried in 4                             |
| 2. The guide's section                                           | 2                                         |
| 3. Pause first, let go last, and survive a dropped connection    | 2, tried in 4                             |
| 4. Followed on a private copy: stuck, crashing, database stopped | 3 and 4                                   |
| 5. Once for each problem, and no other change                    | 1: the existing tests, and the exact text |

## Undoing it

On GitHub, revert the pull request and merge that when it is green. The Pi puts the old script and guide back by itself. If it hasn't after an hour of daytime, the new script may be broken: follow the beginning and part 3 in the copy of the guide that was saved before the release. No data changes.
