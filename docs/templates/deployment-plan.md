# Deployment plan: [slice]

**Version being released (commit):**
**Version to go back to (commit):**
**Planned date and time:**
**Person releasing:** the owner, alone. No step may rest on asking somebody else.

## In plain English

What changes for users, and the worst that could realistically happen.

## Before

- [ ] All automated checks are green
- [ ] Evidence approved by the person releasing
- [ ] Tried on staging by the person releasing
- [ ] Rollback rehearsed on staging. Date: ____ Time taken: ____
- [ ] Backup taken and restore tested (if data changes). Date: ____
- [ ] New settings and keys added to live
- [ ] Anyone affected has been told, using stakeholder-summary.md

## Release steps

| #   | Do exactly this | You should see | If you don't |
| --- | --------------- | -------------- | ------------ |
| 1   |                 |                |              |

**Point of no return:** none / after step __, because __

## Live checks, straight after

| Check | Healthy | Actual |
| ----- | ------- | ------ |
|       |         |        |

## Watch for

How long: ____ Where to look: ____

| Number | Normal | Roll back if |
| ------ | ------ | ------------ |
|        |        |              |

## Rollback

Do this as soon as a "roll back if" number is reached. Don't try to fix it first.

**Code**

1.

**Settings**

1.

**Data**

1.

**How you know the rollback worked:**

**What is lost by rolling back:**

## Afterwards

Result, times, surprises, and one thing to improve:
