"""Learning app views, split by area. Re-exported here for urls.py."""

from .auth import (
    LearningLoginView,
    LearningLogoutView,
    join,
)
from .browse import (
    directory_detail,
    note_titles_api,
    search,
    vault,
)
from .directories import (
    directory_export_zip,
    directory_import_zip,
    directory_move,
    directory_rename,
)
from .documents import (
    document_delete,
    document_edit,
    document_meta,
    document_move,
    document_progress,
    document_raw,
    document_rename,
    document_star,
    document_thumbnail,
    document_view,
)
from .uploads import (
    create_note,
    mkdir,
    upload,
)

__all__ = [
    "LearningLoginView",
    "LearningLogoutView",
    "create_note",
    "directory_detail",
    "directory_export_zip",
    "directory_import_zip",
    "directory_move",
    "directory_rename",
    "document_delete",
    "document_edit",
    "document_meta",
    "document_move",
    "document_progress",
    "document_raw",
    "document_rename",
    "document_star",
    "document_thumbnail",
    "document_view",
    "join",
    "mkdir",
    "note_titles_api",
    "search",
    "upload",
    "vault",
]
