---
name: plan-review
description: Four technical specialists critique the current implementation plan before the person approves it.
disable-model-invocation: true
---

# Plan review

Run this after an implementation plan is written and before any building.

1. Find the plan in docs/superpowers/plans/ and the design it names in
   docs/superpowers/specs/. If more than one could apply, ask which.

2. Send these four subagents at the same time: solution-architect, qa-engineer,
   security-reviewer, platform-engineer. Give each one the paths to the plan, the
   design and docs/PROJECT_MAP.md, and say "This is a plan review." Don't tell
   them what you think of the plan or what the others said.

3. Collect the four reports. If two disagree, don't pick a side quietly. Put the
   disagreement to the person with your recommendation.

4. Fix the plan for every BLOCK and every condition you agree with. If a fix
   changes what users get, ask the person first. If you reject a finding, record
   why.

5. Send the revised plan back to only the reviewers who raised a BLOCK, all at the
   same time. Continue those same subagents, which already know the plan, rather
   than start new ones. Do this at most twice. If something is still blocked after
   that, stop and explain it.

6. Save docs/releases/<slice>/plan-review.md with each verdict word for word, what
   changed, and what was rejected and why. Commit it with the updated plan and
   push the working branch.

7. Tell the person, in plain English and under 300 words:
   - Ready to approve, or not
   - The most important things that changed
   - Decisions only they can make
   - What the reviewers couldn't judge
   - Whether the lane still looks right

Then wait for their approval. Don't start building.
