# ADR-0021: The dependency audit waits only for faults with no fix

**Status:** Accepted, 22 December 2026.

## Context

`make audit` compares the locked packages with the public lists of known vulnerabilities. Its first run found five in two packages, and neither package had a fixed release. An audit that is always red gets ignored, and a plain ignore list hides a fault long after its fix is out.

## Decision

- The audit uses `uv audit`, which reads `uv.lock` directly, and `npm audit`. uv calls its command experimental; the other candidate, pip-audit, can't do the next point.
- A fault with no fix goes in `AUDIT_WAITING` in the Makefile, which passes it to uv as `--ignore-until-fixed`. The audit passes until a fixed release exists, then fails until we take it.
- Each one needs a reason here:

| Package | Faults                                                             | Why it can wait                                                                                                                                                                                                                        |
| ------- | ------------------------------------------------------------------ | -------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Pillow  | CVE-2026-137940                                                    | A crash in `ImageMath`, which we never use. We only open, resize and save crests.                                                                                                                                                      |
| orjson  | CVE-2026-111182, CVE-2026-111186, CVE-2026-111189, CVE-2026-120506 | In the pipeline, only dlt called it. `football/warehouse.py` sets `DLT_USE_JSON=simplejson`, so dlt uses another library. dbt still loads orjson but never calls it, and the web service doesn't have it. mypy uses it in development. |

- It runs daily, and on a pull request only when that changes the lockfiles, the Makefile or the audit itself, so a new finding rarely gets in the way of unrelated work.
- npm has no such option. A JavaScript fault with no fix would keep the audit red until we decide what to do; there are none today, and the packages are only for development.

## Consequences

- GitHub sends an email when a daily run fails. A failure means a fault is new, or that one we were waiting on has a fix.
- When orjson is fixed, take the update and remove its four entries and the `DLT_USE_JSON` line together.
