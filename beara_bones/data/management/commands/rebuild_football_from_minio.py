"""Deprecated alias for ``rebuild_football_from_storage`` (kept so existing cron jobs keep working)."""

from data.management.commands.rebuild_football_from_storage import Command as _StorageCommand


class Command(_StorageCommand):
    help = "Deprecated: use rebuild_football_from_storage. " + _StorageCommand.help
