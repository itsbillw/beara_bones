# ADR-0019: JavaScript modules, checked by tools but never built

**Status:** Accepted (December 2026).

## Context

The football page's script was one 3,800-line file with no tests, no linting and no types. A bundler or TypeScript would have brought all three, but also a build step, and Node on the Raspberry Pi to run it.

## Decision

- The page's script is a set of ES modules in `data/static/data/js/season/`. The browser loads them as they are written.
- Node is a development tool only. `make test-js` runs Biome (lint), TypeScript (checking types from JSDoc comments, writing nothing) and `node --test`. Prettier still does the formatting.
- `tsconfig.strict.json` lists the modules held to TypeScript's strict rules. The pure ones start there; add others as they gain types.
- Imports go one way. WhiteNoise names each file after a hash of its contents, and Django can't work out the hashes of two files that import each other. When a module has to tell one that imports it that something happened, it uses `events.js`.
- `main.js` names every module, so the browser fetches them all at once, not one level of imports at a time. One that most visitors never need is left out and loaded when it is needed: `landing.js`, for a link to one card.

## Consequences

- `make deploy` is unchanged, and the server needs no Node.
- An import circle fails a test (`home/tests/test_static_files.py`), and would otherwise fail `collectstatic`.
- The page makes about twenty small requests in place of two. They are cached for good, because a changed file gets a new name.
