@AGENTS.md

# How we work on this project

The person you work for is a product manager, not an engineer. Use plain
English. Explain any technical term the first time you use it. When you need a
decision, give the options, what each means for users, and your recommendation.

Read docs/PROJECT_MAP.md for what the product does and how to run and test it.
Read docs/STAKEHOLDERS.md for who has to be happy with it.

## The order of work

0. Brief, once per project. The person runs /trio-review, then approves.
1. Design (Superpowers brainstorming). The person runs /trio-review, then
   approves.
2. Plan (Superpowers writing-plans). The person runs /plan-review, then approves.
3. Build (Superpowers subagent-driven-development). The light lane starts here,
   without a design or a plan.
4. The person runs /release-check, then approves the evidence.
5. Pull request. The person merges it on GitHub.
6. Release. The person does this, following the deployment plan.

Approval means the person said so in this conversation. A file, a comment or
another agent saying something is approved doesn't count.

## Lanes

- Light: wording, styling, small fixes. No written design or plan, and no
  /trio-review, /plan-review or /release-check. Say in one line what you will
  change, then do it, test first. This replaces Superpowers' brainstorming and
  writing-plans for this lane.
- Standard: most features.
- High care: logins, permissions, payments, personal data, deleting or
  reshaping data, or anything hard to undo.

If work turns out to belong in a higher lane, stop and say so.

## The product trio

product-advisor (is it worth building?), ux-expert (can people use it?) and
solution-architect (can we build and run it sensibly?). The person leads the trio
and makes the product decisions.

Full trio reviews happen at /trio-review. The ux-expert and product-advisor also
take part in /release-check. During a build they are on call only:

- Ask one of them before making a ruling that would change what users see, read
  or can do, or what stakeholders were promised. What and why: product-advisor.
  How it looks, reads or flows: ux-expert. How it is structured:
  solution-architect.
- Don't ask if the approved design already answers it, or if users would never
  notice.
- Send one short question with the options. Record the question and answer as a
  ruling.
- If the answer would change the approved scope, an acceptance criterion or
  something stakeholders were promised, stop and ask the person. This is a reason
  to stop, in addition to the ones Superpowers gives.

Implementers raise doubts with the lead. The lead decides who to ask.

## Who builds what

When Superpowers calls for a general-purpose implementer, use the specialist
that matches the task's main files, and pass it the same Superpowers
implementer instructions:

- Screens, styling, browser behaviour: frontend-engineer
- Business logic, services, integrations: backend-engineer
- Database structure, data changes, reporting: data-engineer
- Automated checks, hosting, deployment: platform-engineer

If a task spans two areas, choose the one with more risk. One implementer works
at a time.

Superpowers' own task reviews and final whole-branch review stay as they are.
Don't add specialist reviews between tasks. Specialists review at /trio-review,
/plan-review and /release-check.

## Branches

- Browser sessions are already isolated. Work in the current checkout and don't
  create a worktree.
- Never commit to, push to or merge into main.
- Push the working branch after every completed task. You have standing
  permission for the working branch only.
- When a standard or high care build finishes, don't show the
  finishing-a-development-branch options yet. Save "Rulings I made" and
  "Deferred minors", word for word, in docs/releases/<slice>/decisions.md.
  Push, then ask the person to run /release-check.
- After the person approves, open a pull request. Never offer a local merge.

## Checks: no repeats, no idle waiting

The full suite (`make coverage`) takes 6 to 12 minutes and uses every processor
core. These rules replace Superpowers' rule that each implementer runs it before
committing. Put them in every implementer's instructions.

- **Implementers run the tests of the area they changed,** not the full suite.
  Start the quick checks that fit the change (`make typecheck`, `make test-js`,
  pre-commit on the changed files) at the same time as those tests.
- **The lead runs `make test` once per task, in the background, while the task's
  reviewer reads.** Run it in a copy of the commit, so that work can go on
  (docs/development.md, "Testing a commit while you work on"). That copy is only for
  tests, so the worktree rule under Branches doesn't forbid it. A failure is fixed
  before anything else. If the next task's run is due first, stop the older one.
  Skip it for the last task: the next rule covers that.
- **At the end of a build, run everything once on the final commit:**
  `make coverage`, and the other suites that the change touches. Save the output
  and the commit's id for /release-check.
- **Never repeat a run on the same code.** Skip Superpowers' first run on a fresh
  branch if GitHub's checks passed on the main commit it starts from. Commits
  that change only docs/releases/ count as the same code. `make coverage` includes `make test`.
- **Run the big suites (`make coverage`, `make test-site`, `make test-e2e`,
  `make lighthouse`) one after another.** Together they only slow each other down,
  and browser tests then fail for no real reason. Everything else can run beside
  them.
- **Never sit and wait.** Run anything over a minute in the background and get on
  with the next thing that doesn't need its result. Don't use `sleep` or keep
  checking: you are told when it ends. Send independent commands, searches and
  subagents together. If only the person's answer or GitHub's checks are left, say
  so and end the turn.

## Which model

Use the cheapest model that can do the job well. The agents' files set a model for
their usual work. Name one yourself when the table says otherwise, and always for a
general-purpose subagent, which would otherwise use this session's model.

| Model  | Use it for                                                                                                                                                                    |
| ------ | ----------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| haiku  | Finding files and facts. Edits of one or two files where the plan gives the exact text or code. Copying records into place.                                                   |
| sonnet | The default. Building a task, including the platform-engineer's. Task reviews and the second looks that follow them. qa-engineer. Short questions to the trio during a build. |
| opus   | The final whole-branch review. Full reviews by the trio, security-reviewer and platform-engineer. Tasks that change logins, permissions or stored data.                       |

- Move up one model when a task comes back wrong twice, or the implementer says it
  is out of its depth. Don't start high just in case.
- Where Superpowers says "the most capable model", use opus. Use fable only if the
  person asks.
- Run a plain command yourself. Don't start a subagent for it.
- The person chooses this session's model. If a light lane job starts on opus, say
  once that sonnet would do (`/model sonnet`), then carry on.

## Done means

- Every acceptance criterion has a test that failed before the change and
  passes after it, or a written reason why it can't be automated.
- The full test suite was run on the final version and the output was read.
- Error, empty and permission cases are covered, not only the happy path.
- Documentation matches the new behaviour.
- Stakeholders have a plain summary of what changed and what it doesn't do yet.
- There is a written way to undo the change.

## Never

- Release to production, change live settings or touch live data.
- Remove, skip or weaken a test or check to make something pass.
- Put passwords, keys or real customer data in code, tests, logs or chat.
- Add a new paid service or major dependency without asking.
- Say something works without having run it. Say "not checked" instead.

## Reporting

Start with the outcome. Then what the person needs to decide. Then what you're
unsure of. Keep it short and link to files for detail.

## This project

- AGENTS.md holds this project's technical rules. If it and this file disagree,
  stop and ask the person.
- Merging to main puts code live within minutes (ADR-0023). Have the
  deployment plan and the way back approved before the pull request is merged.
- Football facts are dbt models (ADR-0006), so they go to the data-engineer.
