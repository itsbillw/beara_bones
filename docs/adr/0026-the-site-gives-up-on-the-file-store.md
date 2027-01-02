# ADR-0026: The site gives up on the file store in seconds, then leaves it alone for a minute

**Status:** Accepted, 23 December 2026.

**Note, 28 December 2026:** the learning vault has been removed ([ADR-0030](0030-the-learning-vault-is-removed.md)), and the site now uses the store for badges only. What this record says about vault pages, documents, uploads and the clean-up after them no longer applies.

## Context

A football page needs the file store only for its badges. Yet the site waited up to five minutes for each answer, several times over, and it can answer eight requests at once. So a store that took the call and never answered filled the site up, and every page waited behind the badges. In a rehearsal, a football page then hadn't come after two minutes (its record is in git: `git show 775e8b8:docs/releases/file-store-outage/rehearsal.md`). The vault also said "Document deleted" when the store had never answered.

Three ways out were weighed:

- **Give up after three seconds.** The smallest change, but a page full of badges could still slow the site for about 20 seconds, again and again.
- **Give up, then leave the store alone for a minute.** One short pause, then normal pages. The site has to remember the trouble and notice when it is over.
- **Keep the badges out of the store,** as files that NGINX sends. Football pages would never depend on the store, but it touches the refresh and the server's set-up, and the vault would still need the first.

## Decision

The second. Every question the website asks goes through `home/file_store.py`. The pipeline, the worker and the commands don't use it and keep their long waits: nobody is watching a page there.

- **Limits:** one second to connect and three to answer, with no second try. For sending a file, 30 seconds each, for each 5 MB piece.
- **A cap:** at most two of each process's four threads may be at the store at once, so the store itself can't hold them all. A request that waits for a place holds a thread too, so waiting has limits. A badge gives up its place in the queue when nobody has been let through for half a second, or when badges have been queuing for four seconds on end. A vault page waits up to three seconds, and nothing cuts a queue of vault pages short.
- **A pause:** after trouble, nobody asks for 60 seconds. Then one request tries. Vault pages still get the quick reply until the store has answered it. Badges wait for the outcome, half a second at most, as the store is often back by then. Once one of them has waited in vain, the others don't wait for that try. Each process remembers for itself. Only the clean-up after a failed upload asks during the pause, so that a member's file doesn't stay behind.
- **"No such file" is an answer.** Everything else that isn't a good answer is trouble. There are two exceptions. Each fails alone and starts no pause, and a vault page that fails on it sends the general message ([ADR-0025](0025-alerts-for-site-errors.md)):
  - **A question that the store calls bad.** "No such bucket" counts as one too. Otherwise a wrong name in the settings, or a lost bucket, would look like teams without a badge.
  - **An answer that begins and then breaks off.** That is how Garage answers when it has lost part of a file, or the part is damaged. It says nothing about the other files.
- **Real badges are kept on the server for good,** and by browsers for a day. That is safe because the pipeline never replaces a badge that it has. So a badge that was fetched once still shows, however long the store is away. The initials of a team without a badge are kept for a day. Initials shown because of trouble aren't kept on the server, and browsers keep them for a minute.
- **The owner is told** when trouble has lasted a minute, and again when the store answers. That takes two failures at least a minute apart, with no answer in between. If more than an hour passes without a failure, the next one is new trouble: nobody knows what the store did in between. The two processes share notes for this in a cache folder of their own, `beara_bones/cache/file_store_notes/`. So the notes outlive a restart, and the clean-up of a full cache can't remove them. A lock on a small file there settles which process sends a message: a cache of files can't, as it looks first and writes second.
- **A delete that the store didn't confirm is refused.** The document stays in the list and the page says so.

## Consequences

- With answers slower than about 0.1 seconds each, again and again, pages stay quick, and badges fill in over several visits. At 0.3 seconds, the rehearsal showed 4 of 20 at first, where the old code showed all of them. On the Pi, the slowest of 44,160 answers took 0.09 seconds.
- **After an outage, the first page has its badges, if the store is quick again.** The badge that tries asks two questions, and the others wait half a second for both. So if each answer takes more than about a quarter of a second, that page still shows mostly initials. The badges then fill in on later visits, once the browser's minute is over.
- While the store is down, a page can take about half a second longer, about once a minute, as its badges wait for the request that tries.
- **Preview pictures in a vault folder can hold up other pages if the store is slow.** Each asks the store, and those that wait for a place hold a thread. Ten previews and then a page were tried with one process of four threads. With 2.5 seconds for each answer, the page waited 7.5 to 10 seconds (5 before this change); with 1 second, 3 to 4 (2 before); with 0.08, close to the slowest answer measured on the Pi, 0.3 (0.2 before). More pictures take longer. This is to be settled before anyone is invited to the vault.
- The three seconds are for each wait for data, not for a whole answer. A store that trickles can hold a place for longer.
- A badge whose small copy can't be made is kept for good as the original, which is a bigger file. Changing a badge by hand means clearing the site's copies too ([deployment.md](../deployment.md#operations)).
- **Each message comes once, with rare exceptions.** On a full disk nothing can be noted, so each process may send its own. If the site stops in the instant after Telegram took a message and before that is noted, the message can come twice, or a second outage can go untold. If somebody clears the folder with the notes during an outage, the first message can come again, or the all-clear not at all.
- The site notices trouble, and its end, only when somebody asks the store for something. Two faults within an hour, with no question between them, count as one. In a real outage on a very quiet day, the message can come later, or not at all while the tries are more than an hour apart. If the store recovers after the first message and fails again before anybody has asked it, the second outage isn't told: the owner still believes that the first one lasts. Very rarely, a short fault that another process saw end leaves its start time behind, for an hour at most. Then a message in that hour can come early, with that time. A store that fails and recovers over and over sends two messages each time.
- **A file whose data is lost or damaged affects only itself, but if Garage's own database is damaged, even for one file, that still pauses the store.** The answer is then an error like any other. Garage keeps files under about 3 KB, so most short notes, inside that database. If their bytes change there, neither Garage nor the site notices, as before.
- **A damaged note leaves the member's other notes alone.** Each note's page reads all of that member's notes, for previews and links, and skips the damaged one. That set isn't kept for the usual hour, so that the note is back as soon as its file is. The price: until then, every note page reads all of the member's notes again. The damaged note's own page still fails, and so do editing it, a PDF with it alongside, and exporting its folder: an export never leaves a file out without saying so.
- A store that breaks off all its answers sends the general message, not the one about an outage, and the site keeps asking it. If it has crashed, it refuses the next question, and the pause begins with that.
- If a big upload fails partway, hidden pieces can stay in the store. Whole files can stay too, if the store is still down when the site clears up.
- **A short hiccup lasts longer for the vault.** After a store that froze for a few seconds, vault pages are refused for the rest of the minute. A note saved in that time gives the error page, where the old code saved it. Nobody is told, as nothing was asked.
- After the message that the store answers again, some vault pages can still fail for up to a minute: the other process may not have tried it yet.
- A store that froze can carry out a delete after the site has given up on it and has said "Not deleted". The document then stays in the list without its file. A PDF can be deleted again. A note can't, as its page needs the file, so the owner deletes it in the admin.
- While the store is away, a vault folder shows the browser's broken-picture mark for each PDF that has a preview. After a refused delete, a document can also have lost its preview, and then has a plain icon.
- An upload begins with a short question under the usual limits. So a store that takes over three seconds before every answer refuses it in seconds. The longer limits help a store that is slow with the pieces of a file.
- If `--blocking-threads` changes, `AT_ONCE` in `home/file_store.py` must change with it.
- **Since 1 January 2027, the pictures for links have a limit like this one** ([ADR-0032](0032-the-site-draws-its-own-link-previews.md)), and the two add up. While the store is slow, badges can hold two of a process's four threads, and pictures the other two. Pages then wait a few seconds, until one of them gives up or is done.
