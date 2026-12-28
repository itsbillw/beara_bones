"""Remove the learning vault's tables, and what Django's own records kept about it.

The admin's history named notes and invited people, so its rows go too. The rows of `django_migrations` go so
that the version before this one can make its tables again, empty, if the release is undone. Without that it
would believe that they are still there.

There is no CASCADE: if something that nobody knows of depends on one of these tables, the update must stop.
All of it happens in one transaction, so an update that stops has changed nothing.

The database remembers this migration by its name, also after an undo. To remove the vault again after that,
rename this file: under the same name Django would skip it, and the empty tables would stay.
"""

from django.db import migrations


class Migration(migrations.Migration):
    dependencies = [
        ("home", "0001_unique_lower_username"),
        ("admin", "0003_logentry_add_action_flag_choices"),
        ("auth", "0012_alter_user_first_name_max_length"),
        ("contenttypes", "0002_remove_content_type_name"),
    ]

    operations = [
        migrations.RunSQL(
            sql=[
                """
                DROP TABLE IF EXISTS
                    learning_learningdocument_tags, learning_learningstarred, learning_learningactivity,
                    learning_learningdocument, learning_learningtag, learning_learningdirectory,
                    learning_learninginvite
                """,
                """
                DELETE FROM django_admin_log WHERE content_type_id IN (
                    SELECT id FROM django_content_type WHERE app_label = 'learning'
                )
                """,
                """
                DELETE FROM auth_user_user_permissions WHERE permission_id IN (
                    SELECT auth_permission.id FROM auth_permission
                    JOIN django_content_type ON django_content_type.id = auth_permission.content_type_id
                    WHERE django_content_type.app_label = 'learning'
                )
                """,
                """
                DELETE FROM auth_group_permissions WHERE permission_id IN (
                    SELECT auth_permission.id FROM auth_permission
                    JOIN django_content_type ON django_content_type.id = auth_permission.content_type_id
                    WHERE django_content_type.app_label = 'learning'
                )
                """,
                """
                DELETE FROM auth_permission WHERE content_type_id IN (
                    SELECT id FROM django_content_type WHERE app_label = 'learning'
                )
                """,
                "DELETE FROM django_content_type WHERE app_label = 'learning'",
                "DELETE FROM django_migrations WHERE app = 'learning'",
            ],
            reverse_sql=migrations.RunSQL.noop,
        ),
    ]
