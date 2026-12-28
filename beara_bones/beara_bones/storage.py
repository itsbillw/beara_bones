"""Where the static files are served from in production."""

from whitenoise.storage import CompressedManifestStaticFilesStorage


class StaticFilesStorage(CompressedManifestStaticFilesStorage):  # type: ignore[misc]  # untyped package
    """Hashed, compressed static files, whose JavaScript modules import each other by hashed name.

    Without that, a page would load the new entry file with modules the browser still had from the last deploy.
    """

    support_js_module_import_aggregation = True
    # A file's hash depends on those of the files it imports, so each pass settles one more level of imports.
    # The default of 5 is too few for the football page's modules; collectstatic fails when it runs out.
    max_post_process_passes = 20
