# When the Site Is Down: Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** When the site is down, one Telegram message and one page of the guide are enough for one person with a phone to bring it back.

**Architecture:** `scripts/self_deploy.py` keeps every decision it makes today and changes the words of one message. The guide gets a section that the message links to. Both are then tried on a private copy: a container in which the real systemd, sudo, SSH, Postgres and self-deploy script run.

**Tech Stack:** Python 3.14, pytest, Docker for the private copy only. No new package, setting or migration.

**Spec:** [docs/superpowers/specs/2026-12-23-release-while-down-design.md](../specs/2026-12-23-release-while-down-design.md), approved by the owner on 23 December 2026.

**Lane:** standard. **Slice folder:** `docs/releases/release-while-down/`.

**What this doesn't do:** the Pi still doesn't release a fix by itself while the site is down. Somebody has to sign in. The spec keeps that for later.

## Global Constraints

- When the script releases, refuses and goes back doesn't change. No condition, limit or order of steps in it does either.
- The message is sent once for each problem, as today.
- The message, word for word, with the commit's first seven characters, the site's service name and the link filled in:

  ```text
  The site isn't answering as abc1234, so I'm not releasing anything new. Sign in to the Pi and restart it:

  sudo systemctl restart beara-web

  If it answers within two minutes, I'll release what is waiting at my next look, between 07:00 and 22:45 Spain time. If it doesn't, follow the steps here: (link)

  If the site opens for you, or you're updating by hand, see the same page.
  ```

- One person follows the guide, alone and on a phone. No step rests on asking somebody else. Each command stands on a line of its own, to copy.
- The repository is public. The guide uses its usual example names (`example.com`, `beara-web`), never the real server's folder, user or address.
- Test first. British English. Never remove, skip or weaken a test. The one change to an existing test is named in Task 1.

## What was tried before writing this

On 24 December 2026, in a container with a real systemd:

- **`systemctl is-active postgresql` says `active` while the database is stopped.** The guide uses `pg_isready`, which said `no response`.
- **A plain `make deploy` stops halfway when the SSH connection is cut.** Started as in Task 2, it finished, and its last line said `FINISHED` or `FAILED`.
- **`journalctl` shows nothing to a user without the right to read the system's logs.** The guide uses `sudo journalctl`.
- **`cd "$(systemctl show -p WorkingDirectory --value beara-self-deploy)"` goes to the project folder,** whatever it is called.

## Review Focus

1. **The site is so stuck that it ignores the request to stop.** The restart command then sits there for up to a minute and a half, and the reader must not think that it failed. Tasks 2 and 3.
2. **The database is down, not the site.** Restarting the site changes nothing, and the obvious check says that all is well. Tasks 2 and 3.
3. **The phone loses its connection during a release by hand.** Tasks 2 and 3.
4. **The pause is left on,** or taken off before the bad version is reverted on GitHub, so that the Pi brings it back. Tasks 2 and 3.
5. **The version to undo changed the database.** The guide must stop the reader before the old code meets the new database. Task 2.

## Files

| File                                             | Change                                                                                   |
| ------------------------------------------------ | ---------------------------------------------------------------------------------------- |
| `scripts/self_deploy.py`                         | The message, and three small functions that it needs                                     |
| `tests/test_self_deploy.py`                      | The message's tests, and one that its link leads somewhere                               |
| `docs/deployment.md`                             | New section "When the site is down"; three places point to it                            |
| `docs/PROJECT_MAP.md`                            | "How to undo a release today", part B, points to the new steps instead of repeating them |
| `docs/releases/release-while-down/private-copy/` | New: the private copy, and three ways to break it                                        |
| `docs/releases/release-while-down/rehearsal.md`  | New: what happened when the guide was followed                                           |

---

### Task 1: The message

**For:** platform-engineer

**Files:**

- Modify: `scripts/self_deploy.py` (`_refuse_unless_running`, `_push_runs`, `_may_restart`)
- Test: `tests/test_self_deploy.py`

**Interfaces:**

- Produces: `GUIDE = "docs/deployment.md#when-the-site-is-down"`; `Deployer._repository(self) -> str | None`, which gives `owner/name` from the address of `origin`, or None if that isn't on GitHub; `Deployer._guide(self) -> str`; `_web_service() -> str`, beside `_worker()`.

**The existing test that changes:** `test_a_site_that_is_not_running_the_checkout_is_told_not_deployed_over` expects the word "healthz" in the message. The approved message no longer has the address, so that one assertion becomes the exact text, which is stricter. The rest of the test stays.

- [ ] **Step 1: Write the failing tests**

```python
def _down(code: str, service: str = "beara-web", guide: str = self_deploy.GUIDE) -> str:
    return (
        f"beara_bones: The site isn't answering as {code[:7]}, so I'm not releasing anything new. "
        "Sign in to the Pi and restart it:\n\n"
        f"sudo systemctl restart {service}\n\n"
        "If it answers within two minutes, I'll release what is waiting at my next look, between 07:00 and 22:45 "
        f"Spain time. If it doesn't, follow the steps here: {guide}\n\n"
        "If the site opens for you, or you're updating by hand, see the same page."
    )


def test_the_message_about_a_site_that_is_down_names_its_service(pi, monkeypatch):
    monkeypatch.setenv("SYSTEMCTL_SERVICE", "my-site")
    (pi.tmp / "running").write_text("none")
    pi.check()
    assert pi.alerts == [_down(pi.first, service="my-site")]


@pytest.mark.parametrize("origin", ["https://github.com/some/site.git", "git@github.com:some/site.git"])
def test_the_guide_is_linked_on_github(pi, origin):
    git(pi.root, "remote", "set-url", "origin", origin)
    link = "https://github.com/some/site/blob/main/docs/deployment.md#when-the-site-is-down"
    assert self_deploy.Deployer(pi.root)._guide() == link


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
Expected: an error that `GUIDE` doesn't exist. Add the constant alone, run again, and see the new tests and the changed one fail: the old message, no `_guide`. `test_the_log_says_where_it_asked` passes already, as the old message, which is logged, has the address. It is a safeguard: it must still pass after Step 3.

- [ ] **Step 3: Implement**

`_guide()` gives the link as in the test, or `GUIDE` itself if `origin` isn't on GitHub. `_push_runs` uses `_repository()` and still raises the same `Refused` when it is None. `_may_restart` uses `_web_service()`. `_refuse_unless_running` logs the address at error level, then raises `Refused` with the message.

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
- Produces: the section "When the site is down", with five numbered parts that Task 3 follows.

- [ ] **Step 1: Write the failing test**

```python
def test_the_message_links_to_a_section_that_exists():
    path, anchor = self_deploy.GUIDE.split("#")
    text = (Path(__file__).parents[1] / path).read_text()
    headings = [
        line.lstrip("# ").strip().lower().replace(" ", "-") for line in text.splitlines() if line.startswith("#")
    ]
    assert anchor in headings
```

Run: `uv run pytest -q tests/test_self_deploy.py -k links_to_a_section`
Expected: FAIL, as `when-the-site-is-down` isn't among the headings.

- [ ] **Step 2: Write the section `## When the site is down`,** between "Updating" and "Alerts"

It begins by saying that the steps were tried on a private copy, not on the Pi. Then: sign in, and go to the project folder with

```bash
cd "$(systemctl show -p WorkingDirectory --value beara-self-deploy)"
```

Then five parts. Each says what you should see and where to go if you don't. The commands are decided here; the sentences are the implementer's.

1. **Restart the site.** `sudo systemctl restart beara-web`. It can sit there for up to a minute and a half. Then wait two minutes and open the site. If it opens, there is nothing more to do: the Pi releases what is waiting by itself.

2. **Is it the site or the database?** `pg_isready`.
   - `no response`: a nightly backup that stops Postgres does this too, so wait for its end if it is that time. Otherwise `sudo systemctl restart postgresql`, `pg_isready` again, then part 1 again. Still nothing: `df -h /` for a full disk, and `sudo journalctl -u 'postgresql*' -n 30 --no-pager` for the reason. Say plainly that `systemctl is-active postgresql` can say `active` all the same.
   - `accepting connections`: it is the site. `sudo journalctl -u beara-web -n 30 --no-pager` shows why. Go to part 3 if a fix is on GitHub with a green tick, otherwise to part 4.

3. **Release a fix by hand.**

   ```bash
   touch .deploy-hold
   systemctl is-active beara-self-deploy
   git pull --ff-only
   nohup sh -c 'make deploy && echo FINISHED || echo FAILED' > ~/deploy.log 2>&1 &
   tail -f ~/deploy.log
   ```

   After the second line: go on at `inactive` or `failed`; at `activating`, wait a minute and ask again. The release goes on if the connection drops: sign in and type the last line again. At `FINISHED`, Ctrl and C, then open the site and compare the code at the bottom with `git rev-parse --short HEAD`. Then `rm .deploy-hold`, and `ls .deploy-hold` must say that there is no such file. At `FAILED`: leave `.deploy-hold`, read the lines above it, and go to part 4.

4. **Go back to the version before.** First look on GitHub whether the pull request of the version to undo has a file in a folder called `migrations`. If it has, stop here and go by [part C of the project map](PROJECT_MAP.md#how-to-undo-a-release-today). Otherwise the same as part 3, with these two lines in place of `git pull --ff-only`:

   ```bash
   tail -n 3 deploys.log
   git reset --keep GOOD
   ```

   `deploys.log` shows "Deployed BAD (was GOOD)". Before `rm .deploy-hold`, revert the pull request on GitHub and wait until that is merged. Otherwise the Pi brings the bad version back.

5. **If the site opens for you.** Compare the code at the bottom of the site with `git rev-parse --short HEAD`. Different: somebody pulled and didn't finish, so run the last two lines of part 3. The same: the Pi asks at the wrong address. `sudo journalctl -u beara-self-deploy -n 20 --no-pager` shows it; see `DEPLOY_HEALTH_URL` in [Self-deploying](#self-deploying).

- [ ] **Step 3: Point to it from where people look**
  - `docs/deployment.md`, "Updating": from a phone, start `make deploy` as in part 3, as a dropped connection stops it halfway.
  - "Self-deploying": the line "the site isn't running the commit that is checked out" links to the section, as does "A migration ran". "You can still deploy by hand" becomes a link to part 3.
  - `docs/PROJECT_MAP.md`, part B of "How to undo a release today": the six steps become a link to part 4. Part C keeps its warning.

- [ ] **Step 4: Check**

Run: `uv run pytest -q tests/test_self_deploy.py && uv run pre-commit run --files docs/deployment.md docs/PROJECT_MAP.md tests/test_self_deploy.py`
Expected: all pass. Each of the five lines of the Review Focus has a sentence in the section.

- [ ] **Step 5: Commit**

`Add a guide for when the site is down`

---

### Task 3: Follow it on a private copy

**For:** platform-engineer builds the copy. Somebody who has seen neither this plan nor the design follows the guide: a fresh `ux-expert`.

**Files:**

- Create: `docs/releases/release-while-down/private-copy/Dockerfile`, `start.sh`, `break.sh`
- Create: `docs/releases/release-while-down/rehearsal.md`
- Modify: `docs/deployment.md`, wherever the follower stumbled

**Interfaces:**

- Consumes: the message of Task 1, and the five parts of Task 2.
- Produces: `start.sh`, which prints the SSH command to sign in with; `break.sh stuck|crash|database`; the command `visit`, inside the copy, which prints what a visitor would see.

- [ ] **Step 1: Build the copy**
  - `ubuntu:24.04` with systemd as its first program: `docker run --privileged --cgroupns=private --tmpfs /run --tmpfs /run/lock --tmpfs /tmp -e container=docker … /lib/systemd/systemd`.
  - A `deploy` user with the sudo line of `docs/deployment.md`, the services `beara-web`, `beara-self-deploy` and its timer as written there, Postgres, an SSH server, and the demo league. Its settings are made up in the container. Nothing reads a `.env` of this repository.
  - `origin` is a repository inside the container. The self-deploy script is the real one. A wrapper replaces only GitHub's answer (every check passed) and Telegram (each message goes to `/var/log/telegram`).
  - The version that is live has two hidden faults, in a commit of the copy's own. While `/tmp/stuck` exists, no request gets an answer and the site ignores the request to stop. A new start removes the file. While `/tmp/crash` exists, the site can't start.

- [ ] **Step 2: Check that the copy is a fair test**

The site answers. A harmless new commit is released by the timer's service by itself. After each `break.sh`, `visit` fails, one look of the self-deploy service sends exactly the message of Task 1, and a second look sends none. Write down the output.

- [ ] **Step 3: Have the guide followed, once for each case, from a fresh copy**

The follower gets the message, the guide and the SSH command, and isn't told what is broken.

| Case       | Also waiting on GitHub | It ends when                                                                    |
| ---------- | ---------------------- | ------------------------------------------------------------------------------- |
| `stuck`    | A harmless new version | The site is back after part 1, and the next look releases the new version       |
| `crash`    | A fix                  | The fix is live after part 3. The SSH connection is cut once during the release |
| `crash`    | Nothing                | The version before is live after part 4, and stays after the pause is taken off |
| `database` | Nothing                | The site is back after part 2                                                   |

For each, write down the commands typed, the time, whether `.deploy-hold` was gone at the end, and every place where the follower hesitated, guessed or left the guide.

- [ ] **Step 4: Mend the guide where they stumbled,** and have that case followed again by a fresh follower. At most twice for each case; then record what is still unclear.

- [ ] **Step 5: Write `rehearsal.md`:** the results by case, what was changed because of them, how to do it again, and what it doesn't show. That is at least the Pi itself, its own folder and user names, its Postgres 17, NGINX, and a real phone.

- [ ] **Step 6: Run everything, then commit**

Run: `make test`, `make typecheck` and `uv run pre-commit run --all-files`
Expected: all pass.

`Try the guide for a site that is down on a private copy`

## Which task meets which goal

| Goal of the design                                               | Task                                      |
| ---------------------------------------------------------------- | ----------------------------------------- |
| 1. The message says what to do                                   | 1, tried in 3                             |
| 2. The guide's section                                           | 2                                         |
| 3. Pause first, let go last, and survive a dropped connection    | 2, tried in 3                             |
| 4. Followed on a private copy: stuck, crashing, database stopped | 3                                         |
| 5. Once for each problem, and no other change                    | 1: the existing tests, and the exact text |

## Undoing it

Revert the pull request. If the script itself is broken, the Pi can't release that by itself: follow part 4 of the new section.
