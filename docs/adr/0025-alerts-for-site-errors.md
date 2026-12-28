# ADR-0025: A failed page sends a Telegram message, without its details

**Status:** Accepted, 22 December 2026.

**Note, 28 December 2026:** the learning vault has been removed ([ADR-0030](0030-the-learning-vault-is-removed.md)), and with it the invite page, the zip import and the files that visitors saved, which this record gives as examples. The site uses the file store for badges only, and a badge never fails for the store's sake: it shows initials.

## Context

When a page of the live site failed, the error went to the log on the server and nowhere else. Nobody knew unless a visitor said so. Sentry would add an outside account, and GlitchTip, which can be self-hosted, several more services on the Pi. Telegram already carries the pipeline's alerts.

## Decision

- **Django's own signal starts it.** Django sends a signal when a page raises an error that nothing catches. In production, `home/error_alerts.py` answers it with a message through `football.notify`. The log would come too late: Django writes to it only once the error page is made, and that can fail as well. A page that catches an unexpected error itself, such as the vault's zip import, calls the same function.
- **It says where, not what.** The message has the kind of error, the line of code, the page's pattern (`/learning/join/<token>/`, not the real address) and the version. The error's text, the address and the user are left out: they can hold personal details or an invite's token, and Telegram is an outside service. The full error is in the log, and the message gives the command that shows it.
- **Once an hour for each fault,** told apart by the kind of error, the line and the version. Each process remembers what it sent, and they tell each other through the cache. If the cache can't be written, as on a full disk, or if two processes meet a fault at the same moment, each may send it. A process sends at most 20 different faults an hour.
- **No connection to the database sends nothing.** A nightly backup may stop it, and each visit in that time would fail. `/healthz` answers 503 then, which Uptime Kuma can watch. This also hides a refused password or too many connections, which look the same from the site. A query that fails is still sent.
- **A file store in trouble** has messages of its own ([ADR-0026](0026-the-site-gives-up-on-the-file-store.md)), so a page that fails because of it sends none. There are two exceptions, as this message would then be the only one: a file that can't be saved, because with a full disk reading still works, and a question that the store calls bad, as with a wrong `S3_REGION`, because the site doesn't count that as trouble.
- **The visitor doesn't wait** for Telegram: the message is sent from a thread of its own.

## Consequences

- There is no history or grouping of errors beyond the log.
- Errors in the browser's own scripts aren't reported.
- If the site doesn't answer at all, nothing here runs: that is Uptime Kuma's to notice.
