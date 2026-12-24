#!/usr/bin/env python3
"""How fast does the file store answer? A read-only check, run on the Raspberry Pi.

    python3 store_timing.py            about a minute
    python3 store_timing.py --night    until 06:00 Spain time, over the refresh and the backup

WHAT IT DOES: reads team badges from the file store, the way the website does, and times each answer.
WHAT IT DOESN'T DO: it changes nothing, writes no files, and doesn't touch the vault. It talks only to
the file store that the site uses.
SAFE TO PASTE: it prints times and counts. It never prints a password, key or address. The one name it
can print is that of the site's own user on this computer, in the command to try again.

It starts itself again with the project's own Python, which has the packages it needs.
"""

import itertools
import os
import shlex
import subprocess  # nosec B404
import sys
import time
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta
from pathlib import Path

AT_ONCE = 8  # requests the site can handle at the same time
GIVE_UP = 30  # seconds: long enough to see how late a late answer is
LIMIT = 3  # seconds: the limit in the design
SLOW = 1  # seconds: worth a line of its own
QUICK_SECONDS = 40
NIGHT_PAUSE = 20  # seconds between looks at night
MOST_LINES = 150  # lines about single slow answers
# By name: written out in the `except`, the formatter gives it Python 3.14's form, which the Pi's own Python can't read.
NO_SERVICE = (OSError, subprocess.SubprocessError)
NO_OWNER = (KeyError, OSError)


def say(text=""):
    print(text, flush=True)


def stop(text):
    say(text)
    say("Nothing was changed.")
    sys.exit(1)


def find_project():
    """The site's folder: from its service, or else the place the guide uses."""
    folder = ""
    try:
        command = ["systemctl", "show", "--property=WorkingDirectory", "--value", "beara-web"]
        folder = subprocess.run(command, capture_output=True, text=True, timeout=5).stdout.strip()  # nosec B603
    except NO_SERVICE:
        pass
    places = [os.environ.get("BEARA_ROOT", ""), folder, os.path.dirname(folder), "/srv/beara_bones"]
    for place in filter(None, places):
        try:
            if (Path(place) / "football" / "object_store.py").is_file():
                return Path(place)
        except OSError:
            continue
    stop("I can't find the site's folder. Tell Claude: project folder NOT found.")


def as_the_sites_user(root):
    """What to try next. Not plain sudo, which would run the project's code with full control of the server."""
    advice = "Try again as the site's own user"
    try:
        owner = "" if root.stat().st_uid == 0 else root.owner()
    except NO_OWNER:
        owner = ""
    if not owner:
        return f"{advice}, the one that the project's folder belongs to."
    started_as = os.environ.get("STORE_TIMING_STARTED") or sys.argv[0]
    return f"{advice}: " + shlex.join(["sudo", "-u", owner, "python3", started_as, *sys.argv[1:]])


def use_the_projects_python(root):
    """Start again with the project's Python, unless this is it. -B: leave no compiled files behind."""
    python = root / ".venv" / "bin" / "python"
    if os.environ.get("STORE_TIMING_STARTED"):
        return
    if not os.access(python, os.X_OK):
        stop(f"I can't use the project's Python as this user. {as_the_sites_user(root)}")
    os.environ["STORE_TIMING_STARTED"] = sys.argv[0]  # as it was typed, for as_the_sites_user
    os.execv(python, [str(python), "-B", os.path.abspath(__file__), *sys.argv[1:]])  # nosec B606


def spain():
    from zoneinfo import ZoneInfo

    return datetime.now(ZoneInfo("Europe/Madrid"))


def connect(root):
    """The site's own settings, with a wait long enough to measure, and no second try."""
    import urllib3
    from dotenv import load_dotenv
    from minio import Minio

    sys.path.insert(0, str(root))
    settings = root / ".env"
    if not os.access(settings, os.R_OK):
        stop(f"I may not read the site's settings as this user. {as_the_sites_user(root)}")
    load_dotenv(settings)
    from football import object_store

    if not object_store.is_configured():
        stop("The site's settings don't name a file store.")
    waits = urllib3.Timeout(connect=GIVE_UP, read=GIVE_UP)
    http = urllib3.PoolManager(timeout=waits, retries=urllib3.Retry(total=0), maxsize=AT_ONCE)
    return Minio(**object_store.connection_settings(), http_client=http), object_store.football_bucket()


def what_happened(error):
    """In a few words, without the error's own text, which can hold an address."""
    names = [type(e).__name__ for e in (error, getattr(error, "reason", None)) if e is not None]
    if any("Timeout" in name for name in names):
        return f"no answer in {GIVE_UP} s"
    if any(name in ("NewConnectionError", "ConnectionRefusedError") for name in names):
        return "switched off (connection refused)"
    code = getattr(error, "code", None)
    return f"error: {code if isinstance(code, str) else names[-1]}"


def find_badges(client, bucket):
    names = []
    try:
        for item in client.list_objects(bucket, prefix="crests/", recursive=True):
            names.append(item.object_name)
            if len(names) >= 2000:
                break
    except Exception as error:
        stop(f"The file store didn't give me a list of badges: {what_happened(error)}.")
    small = [name for name in names if name.endswith("_64.webp")]
    found = small if len(small) >= AT_ONCE else names
    if not found:
        stop("The file store answered, but it holds no badges.")
    return found


class Tally:
    """The answers so far."""

    def __init__(self):
        self.times = []
        self.failures = Counter()

    def add(self, seconds, failure):
        self.times.append(seconds)
        if failure:
            self.failures[failure] += 1

    def line(self):
        if not self.times:
            return "no reads"
        times = sorted(self.times)
        slow, late, failed = sum(t > SLOW for t in times), sum(t > LIMIT for t in times), sum(self.failures.values())
        text = (
            f"{len(times)} reads, usual {times[len(times) // 2]:.3f} s, "
            f"1 in 100 over {times[min(len(times) - 1, len(times) * 99 // 100)]:.3f} s, slowest {times[-1]:.2f} s, "
            f"over {SLOW} s: {slow}, over {LIMIT} s: {late}, failed: {failed}"
        )
        if self.failures:
            text += " (" + ", ".join(f"{what} x{n}" for what, n in self.failures.most_common(4)) + ")"
        return text


def timed(call):
    """How long one question to the store took, and what went wrong, if anything."""
    start = time.monotonic()
    failure = None
    try:
        call()
    except Exception as error:
        failure = what_happened(error)
    return time.monotonic() - start, failure


def read_badge(client, bucket, name):
    """What the site does for one badge: ask whether it is there, then fetch it."""

    def fetch():
        answer = client.get_object(bucket, name)
        try:
            answer.read()
        finally:
            answer.close()
            answer.release_conn()

    return [timed(lambda: client.stat_object(bucket, name)), timed(fetch)]


def quick(client, bucket, badges):
    one, many, turn = Tally(), Tally(), itertools.cycle(badges)
    ends = time.monotonic() + QUICK_SECONDS / 2
    while time.monotonic() < ends and len(one.times) < 400:
        for answer in read_badge(client, bucket, next(turn)):
            one.add(*answer)
    ends = time.monotonic() + QUICK_SECONDS / 2
    with ThreadPoolExecutor(AT_ONCE) as pool:
        while time.monotonic() < ends and len(many.times) < 1600:
            names = list(itertools.islice(turn, AT_ONCE))
            for answers in pool.map(lambda name: read_badge(client, bucket, name), names):
                for answer in answers:
                    many.add(*answer)
    say(f"One at a time:  {one.line()}")
    say(f"{AT_ONCE} at a time:    {many.line()}")


def night(client, bucket, badges, ends):
    """A burst of reads every few seconds, with a line each half hour and one for each slow moment."""
    everything, part, lines, turn = Tally(), Tally(), 0, itertools.cycle(badges)
    say(f"Reading until {ends:%H:%M on %d %B} (Spain time). You can close this window.")
    began = spain()
    try:
        with ThreadPoolExecutor(AT_ONCE) as pool:
            while spain() < ends:
                at = spain()
                if (at.hour, at.minute // 30) != (began.hour, began.minute // 30):
                    say(f"{began:%H:%M} to {at:%H:%M}  {part.line()}")
                    part, began = Tally(), at
                names = list(itertools.islice(turn, AT_ONCE))
                burst = [a for answers in pool.map(lambda n: read_badge(client, bucket, n), names) for a in answers]
                for answer in burst:
                    part.add(*answer)
                    everything.add(*answer)
                slowest = max(seconds for seconds, _ in burst)
                failed = Counter(failure for _, failure in burst if failure)
                if (slowest > SLOW or failed) and lines < MOST_LINES:
                    lines += 1
                    why = "; " + ", ".join(f"{what} x{n}" for what, n in failed.items()) if failed else ""
                    say(f"  {at:%H:%M:%S}  slowest {slowest:.2f} s{why}")
                time.sleep(NIGHT_PAUSE)
    except KeyboardInterrupt:
        say("Stopped early.")
    say(f"{began:%H:%M} to {spain():%H:%M}  {part.line()}")
    say(f"All night:      {everything.line()}")


def main():
    if set(sys.argv[1:]) - {"--night"}:
        stop("Use: python3 store_timing.py, or python3 store_timing.py --night")
    root = find_project()
    use_the_projects_python(root)
    now = spain()
    say(f"File store timing, {now:%d %B %Y, %H:%M} (Spain time)")
    client, bucket = connect(root)
    badges = find_badges(client, bucket)
    say(f"Badges to choose from: {len(badges)}")
    if "--night" in sys.argv:
        ends = now.replace(hour=6, minute=0, second=0, microsecond=0)
        night(client, bucket, badges, ends if ends > now else ends + timedelta(days=1))
    else:
        quick(client, bucket, badges)
    say("Finished. Nothing was changed.")


if __name__ == "__main__":
    main()
