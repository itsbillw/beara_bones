# ADR-0018: dbt-project-evaluator runs from its own dbt project

**Status:** Accepted, 21 December 2026.

## Context

dbt-project-evaluator checks a dbt project's structure: layers, naming, tests and descriptions. It works as a dbt package, with about 60 models of its own. Installed in `data_modelling/`, the Pi would download it on every deploy, and every `dbt build` in the pipeline would have to leave it out.

## Decision

`dbt_checks/` is a small dbt project that imports `data_modelling/` and the evaluator. `make dbt-checks` and CI run it. Any finding fails, and each thing the project does on purpose is a line with a reason, naming one model or source, in `dbt_checks/seeds/dbt_project_evaluator_exceptions.csv`.

## Consequences

- The pipeline's dbt project has no packages and needs no `dbt deps`.
- A new model needs a description and a uniqueness test, or CI fails. One the site reads also needs every column described: `tests/test_dbt_marts.py` makes it join the site's exposure, and the evaluator then asks for the rest.
- Breaking a structure rule on purpose means adding a line with a reason, so the exception is reviewed.
- The versions are pinned exactly. Evaluator 2.x needs dbt 2, so it moves when dbt does.
