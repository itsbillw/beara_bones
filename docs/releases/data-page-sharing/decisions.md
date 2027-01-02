# Decisions: links and previews on the football page

## Guards taken out

Each guard was taken out once, to see that a test notices, and then put back. A "guard" is a line that stops something going wrong. Afterwards `git diff` showed nothing left over and the same five tests passed.

| Guard                                          | What was changed                                                                            | Which test failed                                                                                            | Its words                                                                                                                                       |
| ---------------------------------------------- | ------------------------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------ | ----------------------------------------------------------------------------------------------------------------------------------------------- |
| Nothing is drawn or kept for an unknown league | `data/views.py`: dropped `or not known_season(league, season)`                              | `test_previews.py`, `test_what_doesn_t_exist_is_not_found_and_nothing_is_drawn_or_kept`                      | `AssertionError: Items in the first set but not the second:` followed by new files in the site's cache                                          |
| The third request gets the stand-in at once    | `data/previews.py`: `BoundedSemaphore(AT_ONCE)` became `BoundedSemaphore(1000)`             | `test_previews.py`, `test_the_third_for_a_third_picture_doesn_t_wait` and `test_ten_at_once_for_one_picture` | `AssertionError: 20.00043804699999 not less than 0.5`, and `AssertionError: Lists differ: [b'a picture', None] != [b'a picture', b'a picture']` |
| The page survives when the link's words fail   | `data/views.py`, the words' own `try` in `link_tags`: made to catch nothing that can happen | `test_headlines.py`, `test_a_fault_keeps_today_s_words_and_tells_the_owner`                                  | `RuntimeError: data.views.words_for` (also `data.how_it_works.updated_on` and `data.views.elo_history`)                                         |
| The page survives when reading the link fails  | `data/views.py`, the `try` around the whole link in `link_tags`: the same change            | `test_share_link.py`, `test_a_fault_hides_the_link_and_tells_the_owner`                                      | `RuntimeError: broken`, with `Internal Server Error: /data`                                                                                     |

Without the first guard, still nothing is drawn: a league with no games has no link to draw. What the guard stops is an empty set of figures being kept for every made-up number.

## The rush

Run on 2 January 2027 on the builder's computer, not on the Pi, with the site served as in production. "Middle" and "slowest" are the times of 30 loads of the football page, in seconds. Every limit was met.

The load of `/about` is the heaviest, because that page comes back at once and each asker then asks again: 18,350 answers, against about 3,000 in the row with new pictures. So "at most 1.2 times the one with `/about`" is easy to meet. The limit that says something is the other one: no page took a second.

| While                                                                                    | Middle | Slowest | Pass or fail                                                 |
| ---------------------------------------------------------------------------------------- | ------ | ------- | ------------------------------------------------------------ |
| Nothing else                                                                             | 0.018  | 0.022   | For comparison                                               |
| 40 at a time ask for `/about`, which draws nothing                                       | 1.063  | 2.132   | For comparison                                               |
| 40 at a time ask for different new pictures                                              | 0.214  | 0.361   | Pass: 353 pictures were drawn, and the others got the mascot |
| The same, with each drawing slowed by 5 seconds                                          | 0.088  | 0.257   | Pass                                                         |
| The same, with each drawing failing                                                      | 0.183  | 0.445   | Pass                                                         |
| The same, with a file store that takes questions and never answers, and badges asked for | 0.188  | 0.894   | Pass: 0.4 seconds longer than with the badges alone          |
| Extra: new pictures just after the cache version has changed                             | 0.190  | 0.277   | Pass                                                         |
