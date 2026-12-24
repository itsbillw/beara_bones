# ADR-0026: The site gives up on the file store in seconds, then leaves it alone for a minute

**Status:** Accepted, 23 December 2026.

## Context

A football page needs the file store only for its badges. Yet the site waited up to five minutes for each answer, several times over, and it can answer eight requests at once. So a store that took the call and never answered filled the site up, and every page waited behind the badges. In a [rehearsal](../releases/file-store-outage/rehearsal.md), a football page then hadn't come after two minutes. The vault also said "Document deleted" when the store had never answered.

Three ways out were weighed:

- **Give up after three seconds.** The smallest change, but a page full of badges could still slow the site for about 20 seconds, again and again.
- **Give up, then leave the store alone for a minute.** One short pause, then normal pages. The site has to remember the trouble and notice when it is over.
- **Keep the badges out of the store,** as files that NGINX sends. Football pages would never depend on the store, but it touches the refresh and the server's set-up, and the vault would still need the first.

## Decision

The second. Every question the website asks goes through `home/file_store.py`. The pipeline, the worker and the commands don't use it and keep their long waits: nobody is watching a page there.

- **Limits:** one second to connect and three to answer, with no second try. For sending a file, 30 seconds each, for each 5 MB piece.
- **A cap:** at most two of each process's four threads may be at the store at once, so a slow store can't hold them all. A badge gives up its place in the queue when nobody has been let through for half a second, or when badges have been queuing for four seconds on end. A vault page waits up to three seconds.
- **A pause:** after trouble, nobody asks for 60 seconds. Then one request tries, and the others still get the quick reply until the store has answered it. Each process remembers for itself. Only the clean-up after a failed upload asks during the pause, so that a member's file doesn't stay behind.
- **"No such file" is an answer.** Everything else that isn't a good answer is trouble. The one exception is a question that the store calls bad: that fails alone and starts no pause.
- **Real badges are kept on the server for good,** and by browsers for a day. That is safe because the pipeline never replaces a badge that it has. So a badge that was fetched once still shows, however long the store is away. The initials of a team without a badge are kept for a day. Initials shown because of trouble aren't kept on the server, and browsers keep them for a minute.
- **The owner is told** when trouble has lasted a minute, and again when the store answers. The two processes share notes for this, in the site's cache on disk, so the notes outlive a restart.
- **A delete that the store didn't confirm is refused.** The document stays in the list and the page says so.

## Consequences

- With answers slower than about 0.1 seconds each, again and again, pages stay quick, and badges fill in over several visits. At 0.3 seconds, the rehearsal showed 4 of 20 at first, where the old code showed all of them. On the Pi, the slowest of 44,160 answers took 0.09 seconds.
- **After an outage, the first page can still show initials,** however long the store has been back: one badge in each process tries the store, and the others at that moment don't wait for it. The next page has the badges, once the browser's minute is over.
- The three seconds are for each wait for data, not for a whole answer. A store that trickles can hold a place for longer.
- A badge whose small copy can't be made is kept for good as the original, which is a bigger file. Changing a badge by hand means clearing the site's copies too ([deployment.md](../deployment.md#operations)).
- **Each message can come twice.** The processes meant to send one between them, but the cache can't settle who goes first when both ask within half a thousandth of a second. One page of badges often makes both try the store at the same moment: 4 of 12 rehearsed outages were told twice.
- The site notices trouble, and its end, only when somebody asks the store for something. Two faults with no question between them count as one, so the time in the message can be old. A store that fails and recovers over and over sends two messages each time.
- The notes can be lost with the cache: when somebody clears it, or when it passes 1,000 entries and Django removes some. Then a second message can come, or no all-clear. On a full disk each process may send its own.
- If the site stops in the instant after Telegram took a message and before that is noted, the message can come twice, or a second outage can go untold.
- If a big upload fails partway, hidden pieces can stay in the store. Whole files can stay too, if the store is still down when the site clears up.
- After a refused delete, the document can lose its preview picture and keeps a plain icon instead.
- If `--blocking-threads` changes, `AT_ONCE` in `home/file_store.py` must change with it.
