# ADR-0004: dlt, dbt and Soda are blocking gates that fail closed

**Status:** Accepted (Project A, December 2026; backfilled). The design is in git: `git show f9398f3:docs/superpowers/specs/2026-12-19-pipeline-gates-design.md`.

## Context

The pipeline as first built loaded whatever the API returned and checked it afterwards, if at all. A bad pull could reach the site.

## Decision

A pull becomes current only after dlt's schema contract, the dbt build of staging with its tests, and the Soda contract all pass. Any failure, including a tool crashing, leaves the pull `failed` with the reasons in its outcome, sends one Telegram alert and makes the command exit non-zero. The site keeps serving the last publish.

## Consequences

- A league-season either passes every gate or changes nothing the site shows.
- The serving marts are built only by the publish at the end of a run, so a failing mart stops the publish, never a league-season's load.
- Gates are slow-ish on a Pi; the nightly refresh fetches only current seasons to keep runs short.
