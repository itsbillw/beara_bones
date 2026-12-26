# ADR-0001: Record decisions as ADRs

**Status:** Accepted, 21 December 2026.

## Context

Code and specs cited rulings (R4, R7, R12…) made in a chat session. No file defined them, so a later reader, human or agent, could not look them up (repo review, 21 December 2026, §5.9).

## Decision

Keep one short Markdown file per decision in `docs/adr/`, numbered, with Status, Context, Decision and Consequences. Code cites `ADR-NNNN`, never a chat ruling. The decisions behind the existing design are backfilled; where a ruling had to be reconstructed, the ADR says from what.

## Consequences

- A decision that would surprise a reader of the code gets an ADR in the same pull request.
- A changed decision gets a new ADR that supersedes the old one; the old one stays, marked superseded.
- A design in `docs/superpowers/specs/` stays only while it still helps a reader understand the code. Plans, reviews and test evidence are removed once the work is live and anything left to do is in the [project map](../PROJECT_MAP.md#9-work-that-was-put-off); git keeps them. (Changed on 26 December 2026: until then, all of them stayed.)
