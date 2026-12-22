---
name: trio-review
description: The product trio challenges a brief, roadmap or design before the person approves it.
argument-hint: "[file to review]"
disable-model-invocation: true
---

# Trio review

Run this on a brief, a roadmap or a design, before the person approves it. The
person leads the trio and makes the decisions.

1. Work out what to review. Use the file the person named. Otherwise use the design
   or brief this conversation has been working on. If more than one could apply,
   ask which.

2. If docs/STAKEHOLDERS.md is missing or mostly empty, say so. Offer to fill it in
   by asking up to five questions, one at a time. If the person would rather carry
   on, do so and list it as a gap.

3. Send these three subagents at the same time: product-advisor, ux-expert,
   solution-architect. Give each the paths to the document, docs/STAKEHOLDERS.md,
   docs/PROJECT_MAP.md and docs/ROADMAP.md if they exist, and any sketches in
   docs/ux/. Say "This is a trio review." Pass on the person's reasons as their
   reasons, not as facts. Don't share your own opinion. If nothing users see would
   change, leave out the ux-expert and say so.

4. Look for places where the three pull against each other, such as the best
   experience being the most expensive to build. Show these. Don't average them
   out.

5. Don't change the document yet. Tell the person, in plain English and under 400
   words:
   - The strongest argument against doing this as written
   - The riskiest assumptions, and the cheapest way to test each
   - The best alternative, including a smaller version, compared fairly
   - Where the trio disagrees
   - Your recommendation
   - The decisions they need to make, numbered, each answerable in one line

6. Work through their answers. If they overrule a concern, accept it, write down
   their reason and don't raise it again unless something new comes up. The
   exception is likely harm to people, their data or the law: say the risk plainly
   once more, then record their decision.

7. Update the document with what they decided. Save the three reports word for word,
   with the decisions and reasons, in docs/releases/<slice>/trio-review.md for a
   design, or next to the brief for a brief or roadmap. Commit and push the working
   branch.

8. Ask the person to approve the updated document. Don't start the next step until
   they do.
