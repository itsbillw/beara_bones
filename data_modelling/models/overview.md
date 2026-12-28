{% docs __overview__ %}

# Football data on itsbillw.eu

These are the tables behind the [football page](https://itsbillw.eu/data). Every fact on it is a model here,
built from raw API-Football pulls: [how the whole pipeline works](https://itsbillw.eu/data/how-it-works).

- **staging** flattens the raw pulls. `fixtures_under_test` is the pull being checked; `fixtures_current` is the
  newest pull that passed, per league and season.
- **intermediate** works out match states, sides and Elo ratings.
- **marts** are the finished tables. The ones tagged `serving` have an enforced contract and are copied into Postgres
  for the site.

The green button at the bottom right draws the lineage. The column types come from a small made-up season, not from
live data. The code is on [GitHub](https://github.com/itsbillw/beara_bones/tree/main/data_modelling), with the
[decisions behind it](https://github.com/itsbillw/beara_bones/tree/main/docs/adr).

{% enddocs %}
