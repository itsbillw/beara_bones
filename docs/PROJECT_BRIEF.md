# Project brief: a site anyone can make their own

Status: draft, for the owner to correct. Not approved yet. Written 26 December 2026.

"The owner" is the person behind itsbillw.eu. "A stranger" is anyone who finds the project on GitHub and wants to run it.

## The problem

The project works well as one person's site. It doesn't work as something a stranger can take and use.

What a stranger gets today:

- **Somebody else's site.** The name, logo, cartoon portrait, greeting, social links and list of services are written into about 30 files of code. The About page is 355 lines about one person and one Raspberry Pi.
- **Somebody else's contact address.** Their copy tells visitors to report security problems to the owner of itsbillw.eu.
- **Everything at once.** Football, the notes library ("the vault") and the server statistics are always in the menu, set up or not.
- **A big jump from trying it to running it.** Trying it on a computer takes eight commands. Putting it on a server means a guide of about 11,600 words, written around one particular setup.

How we know: from reading the code and following the README ourselves. No stranger has told us this. We don't know how many people want it.

## The outcome

Two things are true at the same time:

1. **A stranger can make it theirs.** They install a plain, tidy site, fill in one settings file, and it has their name on it. They never edit code.
2. **itsbillw.eu shows what it can do.** It runs the same code with everything filled in, and visitors notice no difference.

How we'll measure it:

- Somebody who has never seen the project gets a plain site with their own name and logo running on their computer in 15 minutes or less, using only the README.
- A fresh install shows nothing about the owner on any page, in any message it sends, or in the files browsers and search engines read. An automatic test checks this. The licence and the credit to the project stay.
- Pictures of every public page of itsbillw.eu, taken before and after each release, match.

## Must have

- **One settings file for everything visitors see:** name, logo, pictures, colours, greeting, About text, contact address, social links, list of services, time zone.
- **A plain site when that file is empty:** a home page, a short About page and the admin. It looks finished, not broken.
- **Sections that appear only when they are set up:** football, the vault, server statistics, live status of services. A section that is off has no menu entry, no link and no working address.
- **Football needs two things to appear:** a key for the football data, and at least one league added in the admin. No league is built in. The places that lead to Europe or relegation are set in the admin too.
- **Football works with a key bought today.** The data provider, API-Football, now sends new users to its own sign-up. The project only understands keys from RapidAPI, a shop for data services. It needs to accept both.
- **Passwords and keys stay apart.** They stay in the private `.env` file. The settings file holds nothing secret, so it is safe to share.
- **The full example:** itsbillw.eu's own settings file is in the project, so a stranger can see how everything is used. The automatic tests run on both the plain site and the full example.
- **Clear messages for mistakes.** A wrong or missing setting says which one, and what to write instead.
- **A short guide to putting it on a server,** with the extras (file store, football updates, automatic releases, backups) as separate, optional steps.

## Nice to have

- One command that asks for a name and writes the first settings file.
- A page in the admin that shows which sections are on, and what the others still need.
- A few ready-made colour schemes.
- Pictures in the README of the plain site beside itsbillw.eu.

## Not doing

- Renaming the project or its code. "beara_bones" stays as the internal name. Visitors don't see it, and changing it would touch almost everything.
- A second repository or a separate "template" copy. Two copies drift apart.
- A way for others to add their own sections as plug-ins.
- Other languages, or other sports.
- Hosting it for people, or promising support.
- New features for the vault. It becomes a section that is off by default. Whether to keep it at all is a separate decision.

## What good looks like

Suggestions, for the owner to swap for their own favourites:

- **[Homepage](https://gethomepage.dev)**, a start page for home servers. It is all settings files, and people proudly share theirs.
- **Themes for [Hugo](https://gohugo.io)**, a tool for building websites. Many come with a complete example site, so you start from something that works.

## What would make this a failure

Even if it technically works:

- itsbillw.eu loses something, or looks more ordinary than it does now.
- The plain site is so bare that nobody sees why they'd want it.
- The settings file becomes so long that editing the code would have been easier.
- A stranger's site sends its visitors, alerts or security reports to the owner.
- A stranger's server installs the owner's changes by itself, without the stranger having chosen that.
- Changing the owner's own site becomes more work than it is today.

## Limits

- One person owns this and makes every decision. Each step must be small enough to check and undo.
- Everything merged goes live on itsbillw.eu within minutes. So each step has to leave the live site as it was.
- No new paid services. The plain site must run without any paid account.
- It must still run well on a Raspberry Pi 4.
- The project's own rules stay: tests first, and decisions written down.

## Data

- The settings file is public information about the site's owner: name, links, contact address. It needs a warning not to put anything private in it.
- Passwords and keys are never in the settings file or in the project.
- The live site's leagues, results and notes stay as they are. Any change to how they are stored needs a copy of the database first.
- The football data and team badges belong to others, and the project's licence doesn't cover them. A stranger has to agree their own terms with the data provider.

## What I'm assuming

Partly checked, from search results about [the provider's pricing](https://www.api-football.com/pricing) and [its beginner's guide](https://www.api-football.com/news/post/how-to-get-started-with-api-football-the-complete-beginners-guide), not from the pages themselves:

- **A stranger can try football for free, but only with past seasons.** The free plan seems to cover 2022 to 2024. The season being played seems to need a paid plan, listed at about 15 to 19 dollars a month. The site must say this plainly before somebody signs up.

Not checked:

- Whether RapidAPI still accepts new customers for this data.
- The provider's terms let a small public site show the results and badges.
- Strangers will run it on Linux or a Mac. Windows hasn't been tried.
- One settings file is enough, and people are happy to edit a text file.

## Things I'm unsure about

For the owner:

1. **The made-up demo league.** Today it lets a stranger see the football pages without a key. Suggestion: keep it as an optional command, clearly marked as a demo, and off in a plain install.
2. **The cartoon portrait and the logo.** The licence lets anyone reuse them. Suggestion: keep them in the full example, but say in the licence that they are the owner's and not for reuse.
3. **How far "install" goes.** Suggestion: we promise it works on your own computer and on one ordinary Linux server, and nothing more.
4. **The real test.** AI testers can follow the README, but they aren't people. Is there one person, even online, who could try it before it is announced?
