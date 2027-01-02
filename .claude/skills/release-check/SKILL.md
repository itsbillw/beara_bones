---
name: release-check
description: Independent QA, security, platform, UX and product checks on finished work, producing an evidence pack, deployment plan and stakeholder summary.
disable-model-invocation: true
---

# Release check

Run this when a build is finished and before a pull request is opened.

1. Confirm that every task in the plan is done, the final whole-branch review has
   happened, and everything is committed and pushed. If not, say what is missing
   and stop.

2. Find the full test run from the end of the build. If it ran on this commit, or
   only docs/releases/ has changed since, use it. Otherwise run the full suite now.
   Save the whole output to a file, with the command and the commit. If anything
   failed, stop and report it.

3. Round one: does it work? Send these four subagents at the same time: qa-engineer,
   security-reviewer, platform-engineer, ux-expert. Give each the paths to the
   design, the plan, docs/releases/<slice>/decisions.md, docs/PROJECT_MAP.md and
   docs/STAKEHOLDERS.md, plus the branch to compare against and the saved output of
   the full suite. Say "This is a release check. Run only the tests you need, not
   the full suite." Don't share your own opinion of the work. Ask the
   platform-engineer to write the deployment plan as well. If nothing users see has
   changed, leave out the ux-expert and say so.

4. For every BLOCK, send the fix to the specialist who owns that area, with a test
   that proves it. Then send the fix back to the reviewer who raised it: continue
   that same subagent, which already knows the work, rather than start a new one. Do
   this at most twice. If something is still blocked after that, stop and explain it.
   If a fix would change the approved design, ask the person first.

5. If anything was fixed, run the full test suite once more, after the last fix and
   not after each one. Start it in the background and write step 6 meanwhile.

6. Write docs/releases/<slice>/evidence.md with:
   - The test command and result, and the exact version (commit) tested
   - Every acceptance criterion: result, proof, and how the person can check it
   - The verdicts, word for word
   - "Not checked": everything nobody tested, gathered from all the reports
   - "Needs a human": anything the reviewers said a qualified person should see,
     and anything the ux-expert said to test with real people

7. Round two: is it acceptable? Send the product-advisor the paths to the brief, the
   design, evidence.md, decisions.md and docs/STAKEHOLDERS.md. Say "This is a
   release check of finished work." It writes stakeholder-summary.md. Add its
   position to evidence.md, word for word. Take its concerns to the person. Don't
   fix them yourself.

8. Commit, push, and tell the person in plain English and under 350 words:
   - Go or no-go, and why
   - What the product-advisor thinks stakeholders will say
   - Three things to try themselves, including one that should fail
   - The judgement calls in decisions.md worth their attention
   - What wasn't checked
   - How the change would be undone

Then wait for their approval. Don't open a pull request yet.

Never turn a BLOCK into a PASS yourself. Only the reviewer who raised it, or the
person, can clear it.
