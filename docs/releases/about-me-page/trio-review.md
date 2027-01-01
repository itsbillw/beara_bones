# Trio review: the About me page

1 January 2027. The product advisor, UX expert and solution architect each reviewed the [design](../../superpowers/specs/2027-01-01-about-me-page-design.md) as it stood at commit `03c76dc`, without seeing each other's reports. The owner then answered the questions below, and the design was updated.

**The result:** all three support the page, and all three wanted changes first.

## The owner's decisions

The owner answered each one. Where they gave no reason of their own, the reason is the one that came with the recommendation.

| #   | Question                                                                                                    | Decision                                        | Reason                                                                                                                                                |
| --- | ----------------------------------------------------------------------------------------------------------- | ----------------------------------------------- | ----------------------------------------------------------------------------------------------------------------------------------------------------- |
| 1   | Add the safety and form fixes?                                                                              | Yes                                             | The release stays easy to undo, employers' names stay out of the admin's history, demo data can't write over real text, and the form works on a phone |
| 2   | A link from the homepage: now, later or never?                                                              | Later                                           | The owner agrees with the product advisor: it can come later. The recommendation was "now"                                                            |
| 3   | Interest icons: none, four or twelve?                                                                       | Four                                            | The site already has pictures for four, so no page gets heavier                                                                                       |
| 4   | "Site \| Me" or "About the site \| About me"?                                                               | "About the site \| About me"                    | "Me" can look like an account button                                                                                                                  |
| 5   | Draft the real text before the build?                                                                       | Yes, outside the repository and not with Claude | It shows whether the boxes fit while they are cheap to change                                                                                         |
| 6   | Show the preview to three people before going live?                                                         | Yes                                             | Nothing else checks that the page does its job                                                                                                        |
| 7   | Add the portrait on shared links, a "Still true today" tick, and darker coloured words on both About pages? | Yes, all three                                  | A shared link fits the page, a page that is still right doesn't look stale, and the words can be read in light mode                                   |

**Put to the owner, who went on with the page:** the product advisor's strongest argument against it. It is the most expensive way to store the words, for visitors whom nobody has asked or counted. One line on the homepage would close the basic gap for almost nothing.

**Overruled:** the UX expert wanted the homepage link in this release. The product advisor wanted no icons. The solution architect would have left the picture on shared links as it is.

## Checked after the reviews

- **The coloured words are too pale in light mode.** Confirmed from the colours: 2.5 to 1 for the lilac and 2.3 for the coral, where large text needs 3. The poem page's darker mix gives 5.3 and 4.7. _Corrected later the same day, while planning: those figures are against the plain page. On a phone the words sit on the glows, where that mix measures 2.0. The owner then chose [darker colours](../../images/about-me-colours.webp)._
- **`/about` and the sitemap open without a database today.** Confirmed by asking for both with the database out of reach.
- **The guide to going back stops at anything but a new table, column or index.** Confirmed in its step 3.
- **The tool for the icon file finds only icons named in page templates and in the list of services.** Confirmed in `scripts/build_icon_sprite.py`.
- **The design was out of date about the off-site backup.** It said that nobody had confirmed that it runs. The owner had looked on 29 December: [it isn't set up](../no-lost-data/trio-review.md#checked-after-the-reviews). The design now says so.

## What happened to each finding

"Added" means the design now covers it. "My call" marks details that weren't in the summary the owner answered, so they need the owner's eye.

| Finding                                                           | Result                                                                                                           |
| ----------------------------------------------------------------- | ---------------------------------------------------------------------------------------------------------------- |
| UX 1, Product 3: few people will find the page                    | The homepage link comes later, decided by the owner                                                              |
| UX 2: no preview once the page is live                            | Added: the form says so, and each save says who can see it                                                       |
| UX 3: typing can be lost on a phone                               | Added: two Save buttons, the view link opens a new tab, limits are shown, and nothing is cut without a word      |
| UX 4, Architect 7: the form scrolls sideways                      | Added: stacked boxes, and sections that fold                                                                     |
| UX 5: the coloured words are too pale                             | Decided by the owner. The big numbers on `/about` get the same colours. My call                                  |
| UX 6, Architect's small catch: the wrong picture on shared links  | Decided by the owner                                                                                             |
| UX 7: "Me" is unclear                                             | Decided by the owner                                                                                             |
| UX 8: a page that is right can look stale                         | Decided by the owner                                                                                             |
| UX 9, Architect 4: what people read while the database is stopped | Added, with the UX expert's words. The sitemap leaves the page out                                               |
| UX 10: the phone picture lacks the menu button                    | The picture is corrected                                                                                         |
| Product 1: nothing checks that the page works                     | Decided by the owner. If one of the three can't say what the owner does, the opening is rewritten first. My call |
| Product 2: the form comes before the words                        | Decided by the owner                                                                                             |
| Product 4: "product manager" without proof                        | A hint beside "How I work" asks for a link to a real decision. It isn't a rule. My call                          |
| Architect 1: a detail could break the way back                    | Added: the database change only creates tables                                                                   |
| Architect 2: removed text stays in the admin's history            | Added: entries are called "Job 2", and the 04:00 backup is on the list of copies                                 |
| Architect 3: demo data could write over real text                 | Added: it refuses, also when forced                                                                              |
| Architect 5: nothing checks that private details stay off GitHub  | Added: a search by hand at the release check                                                                     |
| Architect 6, Product: the icons                                   | Decided by the owner                                                                                             |
| Architect's small catch: a name in the code is taken              | Left to the builder, and named in the design                                                                     |
| Architect, not checked: the portrait may not fit the speed limit  | Added: the portrait gets smaller, not the limit bigger. My call                                                  |
| Architect, not checked: a database that hangs instead of stopping | Left to the builder, and named in the design                                                                     |
| Architect: the owner's name would live in two places              | Noted beside the draft brief that it concerns                                                                    |

## The reports

Word for word, but for two things. A link in the architect's report now works from this folder. That report also had a part meant for the owner alone, which was given to them directly.

### Product advisor

**POSITION: SUPPORT WITH CHANGES**

The page is worth building. The owner decided on it, and it fills a real gap. I checked the homepage, the About page and the README: none says that the owner is a product manager. The changes below are small, and most need no code.

**What is strong**

- Privacy is handled well: hidden at first, a made-up person everywhere in the repository, and honesty about what can't be taken back.
- A page with its own address can be sent to somebody.
- The release can be undone without losing the text.

**What to change, most important first**

1. **Nothing checks that it works.** Goal 1 says a visitor knows "within seconds" who the owner is. None of the 13 checks tests that, and "It has failed if" lists only harm and upkeep.
2. **The form comes before the words.** The design doesn't say that any real text exists. Writing it first would show which boxes are needed.
3. **Few people may find it.** The homepage says "I tinker with data, Django and Raspberry Pis". Its links to About say "How it's built" and "Under the hood". A visitor must open a page about a small computer, then notice "Me". The design rules out a homepage link without marking that as the owner's decision.
4. **It may say "product manager" without showing it.** Links to proof are optional. I suggest that each "How I work" card links to a real decision, such as why the notes library was removed. This needs no extra code.

**STRONGEST ARGUMENT AGAINST**

This is the most expensive of the three ways to store the words, for occasional visitors nobody has asked or counted. Most of the text will likely change only every few years, so editing from a phone may matter little. A sentence on the homepage and a link to a professional profile might do most of the job.

**ASSUMPTIONS**

| Assumption                                | Evidence                                                                                                                                                                                                                                                                                                                                                                                | Risk if wrong                    | Cheapest test                                                                               |
| ----------------------------------------- | --------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | -------------------------------- | ------------------------------------------------------------------------------------------- |
| People sizing up the owner will read it   | Weak. [One product company](https://www.prodpad.com/blog/product-manager-portfolio/) doesn't require a portfolio, but wants to see how problems were solved. In [a survey about developers](https://dev.to/profydev/this-survey-among-60-hiring-managers-reveals-don-t-waste-your-time-on-a-react-portfolio-website-17ge), most looked at personal sites, but a site mostly didn't help | Effort with little effect        | Show the finished preview to three people for ten seconds. Ask who this is and what they do |
| The owner will write it and keep it fresh | None. "Updated January 2027" will show its age, and nothing reminds the owner                                                                                                                                                                                                                                                                                                           | An empty or stale page           | Draft it privately first, not in the repository or with Claude                              |
| People will find "Me"                     | None                                                                                                                                                                                                                                                                                                                                                                                    | Only people sent the link see it | Ask the same three to find it from the homepage                                             |

**ALTERNATIVES**

| Option                                                                                 | Gains                                                                       | Gives up                                                    |
| -------------------------------------------------------------------------------------- | --------------------------------------------------------------------------- | ----------------------------------------------------------- |
| **One homepage sentence** saying "product manager" (the smallest test)                 | Closes the basic gap at once. The repository already says it                | The biography, experience and interests the owner asked for |
| **Don't build; link to a profile elsewhere,** set on the server like the Mastodon link | Almost no work or upkeep, and no details in the repository                  | The owner's own design and voice, and the learning          |
| **One Markdown box** (the owner turned this down)                                      | Less to build                                                               | The designed look, and it needs a new package               |
| **This design without icons**                                                          | A little less to build, and nothing added to the icon file every page loads | Some decoration                                             |

I recommend the last. I wouldn't split the page into two releases: each would need the full high-care checks.

**STAKEHOLDERS**

Only the owner approves. What visitors want is mostly guessed in STAKEHOLDERS.md, so these are likely reactions.

- **Owner:** likely to enjoy the result and the control. May object to the upkeep.
- **Someone sizing up the work:** likely to like the clear opening. Will probably ask, "What did you decide, and why?"
- **Someone learning from the project:** may ask why this part is private. The design promises to record the reason.
- **Football follower:** unlikely to notice.

**WHAT WOULD CHANGE MY MIND**

- **Towards RETHINK:** the owner can't finish a private draft, or would send people a CV or profile instead.
- **Towards full SUPPORT:** the draft exists and fits the boxes, and the owner will mainly send the link directly.

**Not checked:** the live site, the cost of building each part, and the draft brief on the other branch.

**DECISIONS FOR THE OWNER**

1. Is the page mainly for people sizing up your work? (The design assumes so.)
2. Will you draft the real text privately before the build? (I recommend yes.)
3. Shall we add the three-person check before you tick "Show this page"? (Yes, keeping their answers about you out of the repository.)
4. Once it is live, shall a separate small change mention it on the homepage? (Yes, unless you will only send the link.)
5. Shall we drop the interest icons? (Yes.)
6. Will each "How I work" card link to a real decision? (Yes.)

### UX expert

**VERDICT: PASS WITH CONDITIONS.** The page is well thought out. Settle findings 1 to 5 before approval. None needs a redesign.

"Checked" means I read it in the code, the design or the picture. "Guess" means my judgement.

#### FINDINGS, worst first

**1. The people it is for may never find it.** The homepage says "Hi, I'm Bill", but its links to `/about` say "How it's built" and "Under the hood" (checked). Somebody curious about the person has no reason to press either. The design rules out a homepage link without saying whether the owner chose that.

- Affects: most visitors who start at the homepage (guess).
- Fix: one "More about me" link there, only while the page is shown. The homepage must still open when the database is stopped.

**2. Once the page is live, there is no preview.** Preview works only while it is hidden. After that every Save is public, including a half-written job.

- Affects: the owner, at every later edit.
- Fix: say so beside the tick box, and confirm each save: "Saved. Visitors can see this now" or "Saved. Only you can see this." Also, "untick the box. It is gone at once" should say "untick it and press Save".

**3. The owner could lose typing on a phone.** The form is long, and the sketch has one Save, at the bottom.

- The admin's usual "view" link opens in the same tab and shows the last saved version (checked). Pressing it before Save could lose the new text.
- The admin's usual length limit makes the browser cut a long paste without a word (limit checked, effect from general knowledge).
- Fix: Save at top and bottom, staying on the form. "View saved page" opens a new tab. Show limits beside the boxes, and refuse text that is too long instead of cutting it. As there is no history, advise keeping a copy always, not only until the off-site backup is confirmed.

**4. The form may scroll sideways on a phone.** The sketch puts a job's boxes in a row. The admin's row layout scrolls sideways on small screens (checked), and criterion 12 could still pass.

- Fix: stack the boxes, and add "no sideways scrolling" to criterion 12.

```
Experience
  v Senior product manager, 2022 to now
    Role   [                 ]
    Place  [                 ]
           You can describe it: "a transport company"
    From   [ 2022 ]
    To     [      ]  Empty means now
  > Data product manager, 2018 to 2022
  + Add a job
```

**5. The coloured half of the bold line is too pale in light mode.** The site's lilac and coral measure about 2.5:1 and 2.3:1 against the plain background. Large text needs 3:1 (WCAG AA, the usual accessibility standard). `/about` has the same fault today. The automatic check can't be relied on for colour-blended text, so criterion 10 may pass anyway.

- Affects: people with weaker sight, or a phone in sunlight.
- Fix: the darker blends the poem page already uses, about 5.2:1 and 4.7:1 by my sums. Check this by hand.

**6. A shared link shows the wrong picture.** Every page's preview picture reads "A Django playground on a Raspberry Pi" (checked). A hiring manager sent this link would see that beside "product manager".

- Fix: use the plain portrait for this page.

**7. "Me" is unclear.** With a person icon, it can look like "my account" (guess).

- Fix: "About the site | About me".

**8. An accurate page can look stale.** If the Right now lines are still true, the owner can't move the "Updated" date without changing one.

- Fix: a "Still true today" tick that moves it.

**9. What visitors read while the database is stopped is left to the builder.** The site's general error page says "Something broke on the Pi" (checked).

- Fix: agree the words now: "This page is taking a short break. Please try again in a few minutes", with a link to `/about`.

**10. The phone picture leaves out the site's menu button** (checked). The builder shouldn't copy that.

#### WORKS WELL

Keep its own address, hidden until ready, empty sections that vanish, proof links in How I work, and jobs that open without closing others. "See my experience" makes up for jobs sitting far down on a phone.

#### TEST WITH REAL PEOPLE

- From the homepage, can somebody find out what the owner does for a living?
- Do they open the closed jobs, or miss what is inside?
- Can the owner add one job on their own phone without help?

#### NOT CHECKED

I ran nothing, and nothing is built yet. I saw one picture, in light mode only. Dark mode, a real phone, a screen reader and the live site are unchecked.

#### DECISIONS FOR THE OWNER

1. Link from the homepage once the page is shown? I recommend yes.
2. Accept that edits to a live page are public at once, with clear messages? Yes for now.
3. Switch wording: "Site | Me" or "About the site | About me"? The second.
4. Add "Still true today"? Yes.
5. Use the portrait as the link preview picture? Yes.
6. Darken the coloured words on `/about` too? Yes.

### Solution architect

**VERDICT: PASS WITH CONDITIONS.** One person can build, run and undo this, and the structure is right. Findings 1 to 4 need a sentence each in the design before approval. None changes what the owner chose.

#### Findings, worst first

1. **The undo promise can break on a detail "left to the builder".**
   - The design says to press Revert. The [going-back guide](../../deployment.md#4-go-back-to-the-version-before), step 3, accepts only three kinds of database change: a new table, a new column or a new index. For anything else it says "Don't press Revert".
   - A change that also creates the one "About me" entry, or adds a separate rule to keep it to one, would hit that stop.
   - _Fix:_ say "the database change only creates tables". The entry is made when the owner first opens the form.

2. **Removed text stays in the admin's history.**
   - For each job or line added, changed or deleted, Django (the toolkit the site is built on) records its display name. If that name includes an employer, the employer stays there after the owner removes it, and goes into every new backup. Visitors can't see it.
   - The design's list of leftover copies misses this. It also misses the separate 04:00 backup, whose destination the project map says is unknown.
   - _Fix:_ give entries neutral names in the history ("Job 2"), test that, and add the 04:00 backup to the list.

3. **The demo command could overwrite the owner's real text.**
   - The demo league's command refuses on the live site unless someone adds `--force`. The speed check has to use `--force`. A forced demo league sits beside the real ones, but here there is only one entry to fill.
   - _Fix:_ it refuses, even when forced, if the entry holds anything but Robin Sample.

4. **Only `/about` is protected when the database stops.**
   - The sitemap needs no database today. It would start to, and would fail during the nightly stop.
   - What `/about/me` says then is left to the builder. "Page not found" would be wrong, as search engines may drop the page.
   - _Fix:_ the sitemap leaves the page out, and `/about/me` answers "try again later" (code 503).

5. **Goal 3, no personal details on GitHub, has no check.** An automatic test can't hold the details it looks for. _Fix:_ at release check, the owner searches the project on GitHub for their surname and employers.

6. **The icon list costs more than it looks.**
   - The tool that builds the icon file finds only icons named in the page templates and the services list. A test fails on any others. So icons picked in a form need changes to both, and about eight new icons load on every page (my estimate: about 2 KB).
   - _Smaller:_ start with football, books, home servers and code. The site already has icons that suit them.

7. **The form on a phone.** The sketch shows rows. In Django's row layout, wide rows scroll sideways on a phone, which criterion 12 rules out. _Fix:_ ask for the stacked layout, with sections that fold.

**Small catches**

- The code behind `/about` is already called `about_me`. Rename it first.
- A shared link would still show the site's general picture, described as "a Django playground".

#### Cost

- **Cheap:** the tables, the form, the limits on entries, the jobs that open and close, and the "Updated" month. Django or the browser does most of it.
- **Dearer:** the page's styling, hidden and preview modes, and the tests for 13 criteria.
- **Riskiest:** the change to `/about`, the only existing page that visitors would see break. A release counts as a success without opening any page.

**Simpler structures, compared**

- _One Markdown box:_ one table, and new sections need no release. But it needs a new package and looks plainer.
- _Fewer tables, with lists typed as lines of text:_ saves little, as Django builds the form for each table, and typing slips need their own messages.
- _A file on the Pi:_ no database change, but no editing from a phone.

I would keep the owner's choice.

#### What it commits the project to

- A new kind of section needs a release.
- Adding is easy to undo. Removing these tables later isn't.
- If the "site anyone can make their own" goes ahead, the owner's name would live in two places: its settings file and this form.

#### What is strong

Hidden until ticked, its own address, no new package, and honest about what taking the page down can't do.

#### Checked, by reading only

- **True as the design says:** `/about` needs no database for a visitor; the Pi doesn't go back by itself after a database change; 10 backups are kept on the Pi and 90 days off-site; leagues use a position number; the site has no Markdown package of its own.
- **Also read:** the views, settings, sitemap, alerts, demo command, speed limits, tests, going-back guide, the other draft brief, and the installed Django's admin code.

#### Not checked

- I ran nothing and didn't see the live site or the Pi.
- Whether `/about/me` fits `/about`'s 125 KB limit. The portrait adds 12 to 19 KB, so it may be tight.
- A database that hangs instead of stopping. No time limit is set in the settings, so `/about` could wait.

#### Decisions for the owner

1. Add the fixes in findings 1 to 5 to the design? (I recommend yes.)
2. Start with four icons, or all twelve? (Four.)
3. Stacked, folding sections in the form? (Yes.)
4. Is the general site picture fine for shared links at first? (Yes, and say so in the design.)
