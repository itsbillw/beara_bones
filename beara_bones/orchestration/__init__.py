"""
Dagster for the football pipeline (ADR-0024): what starts the nightly refresh, and the page that shows every run.

The work itself is data.batch_runner, the same with Dagster as without. Only commands and Dagster's own services
import this package: the web service's environment doesn't have Dagster.
"""
