# ADR-0022: Speed budgets count bytes strictly and seconds loosely

**Status:** Accepted, 22 December 2026.

## Context

The pages are light, and nothing would tell us if they stopped being so. Lighthouse measures a page as a mid-range phone on slow 4G would see it. Its headline score depends on how busy the computer is, though: the football page scored 79, 84 and 80 in three loads one after another.

## Decision

`make lighthouse` runs in CI on every pull request, on `/`, `/data`, `/about` and `/about/me`. It loads each page three times and takes the middle result. It ignores the performance score and checks what lies under it, against the budgets in `lighthouserc.cjs`:

- **Strict:** the size of everything downloaded, the size of the scripts, and how far the page jumps about while it loads. These come out the same on any computer. The sizes were first set a sixth to a quarter above what the pages weighed on the day. Some pages have less room now: the football page's scripts, which outgrew theirs, and `/about/me`, which has about 3% (both below).
- **Loose:** when the main content shows, and how long the page is too busy to answer a tap. These only catch a page that has become much slower.
- **Full marks** for accessibility, best practices and search engines, which all four pages have.

The site is served as production serves it: hashed, compressed files from Granian, and compressed pages. It holds the demo league, so the football page's size doesn't change with the real season. It also holds Robin Sample's About me page, who is made up, so that page's size doesn't change with the owner's words.

## Consequences

- A change that needs more room raises the budget in the same pull request, where a reviewer sees it.
- The football page's scripts did so on 27 December 2026. They reached 95.1 KB, just over their first budget of 95 KB, when the table and every number that uses points learnt to explain points deductions. The budget went to 100 KB while the same piece of work still had parts to add. The finished page's scripts are 98.0 KB, so the budget is now 99 KB.
- On 1 January 2027 that page learnt to open on the card that a link names. That is the first part of the work on links, previews and sharing, whose plan lets this release's scripts reach 100.5 KB. The budget could stay at 99 KB, because the two count differently. The plan counts 1,000 bytes to a KB and the budget 1,024, so the plan's 100.5 KB are 98.1 KB here. The scripts are now 99.6 KB as the plan counts, and 97.2 KB as the budget does. A later release raises the budget when it must. The script that goes to the card is about 2 KB more. Only visitors with such a link download it, so `make lighthouse` doesn't count it.
- On 2 January 2027 that page's address learnt to keep true to what it shows, and each card got a Share button. The scripts are now 101.0 KB as the plan counts, and 98.6 KB as the budget does, so the budget stays at 99 KB, with 366 bytes left. On the way, this release's allowance was raised from 100.5 KB to 101.1 KB. The 4 KB for all three releases stayed as it was. The Share menu itself is about 4 KB more, which `make lighthouse` doesn't count, as it is only downloaded when somebody presses Share. The next piece of work on this page has to make room or raise the budget.
- The first run found the football page jumping as it loaded, by three times what Google calls good. The page now keeps the space for what its script draws.
- It also found that page too busy to answer a tap for up to a second on a slow phone, mostly while its script plays out the rest of the season 5,000 times. That is allowed for now. Moving the sums to a web worker would fix it, and the budget should then come down.
- `/about/me` was added on 1 January 2027. It has the budget of `/about`, as its design asks, not one set from its own weight. With Robin Sample it weighed 121.8 KB of its 125 KB, so there is little room. If it outgrows that, the portrait gets smaller, not the budget bigger. The owner's own words aren't weighed.
- Lighthouse brings about 250 more packages for development; the server has none of them. `npm audit` covers them all, and can't wait for a fix as the Python audit does (ADR-0021).
