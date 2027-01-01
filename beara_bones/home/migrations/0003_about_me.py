"""Add the six tables behind the About me page (ADR-0031). It only creates tables, so the version before runs
beside them, and the release can be undone.

The database remembers this file by its name, also after an undo. Once it has been on the live site, never change
it; put every correction in a new file.
"""

import django.core.validators
import django.db.models.deletion
import django.db.models.functions.comparison
from django.db import migrations, models

import home.about_me_rules


class Migration(migrations.Migration):
    initial = True

    dependencies = [
        ("home", "0002_drop_learning_vault"),
    ]

    operations = [
        migrations.CreateModel(
            name="AboutMe",
            fields=[
                ("id", models.PositiveSmallIntegerField(default=1, editable=False, primary_key=True, serialize=False)),
                ("shown", models.BooleanField(default=False)),
                ("name", models.CharField(blank=True, max_length=60)),
                ("role", models.CharField(blank=True, max_length=80)),
                ("bold_line", models.CharField(blank=True, max_length=80)),
                ("bold_line_in_colour", models.CharField(blank=True, max_length=60)),
                (
                    "intro",
                    models.TextField(
                        blank=True, max_length=600, validators=[django.core.validators.MaxLengthValidator(600)]
                    ),
                ),
                ("tag_1", models.CharField(blank=True, max_length=20)),
                ("tag_2", models.CharField(blank=True, max_length=20)),
                ("tag_3", models.CharField(blank=True, max_length=20)),
                ("right_now_updated", models.DateField(blank=True, editable=False, null=True)),
                ("saved_at", models.DateTimeField(auto_now=True)),
                ("saved_form", models.CharField(blank=True, editable=False, max_length=64)),
            ],
            options={
                "verbose_name": "About me",
                "verbose_name_plural": "About me",
            },
        ),
        migrations.CreateModel(
            name="Course",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("title", models.CharField(max_length=100)),
                ("place", models.CharField(blank=True, max_length=80)),
                ("from_year", models.IntegerField(blank=True, null=True, validators=[home.about_me_rules.check_year])),
                ("to_year", models.IntegerField(blank=True, null=True, validators=[home.about_me_rules.check_year])),
                (
                    "about_me",
                    models.ForeignKey(
                        on_delete=django.db.models.deletion.CASCADE, related_name="courses", to="home.aboutme"
                    ),
                ),
            ],
            options={
                "ordering": (
                    models.Case(
                        models.When(from_year=None, then=2, to_year=None), models.When(then=0, to_year=None), default=1
                    ),
                    models.OrderBy(models.F("to_year"), descending=True, nulls_last=True),
                    models.OrderBy(
                        django.db.models.functions.comparison.Coalesce("from_year", "to_year"), descending=True
                    ),
                    "pk",
                ),
                "abstract": False,
            },
        ),
        migrations.CreateModel(
            name="Interest",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("position", models.PositiveSmallIntegerField(default=0)),
                (
                    "icon",
                    models.CharField(
                        blank=True,
                        choices=[
                            ("football", "Football"),
                            ("books", "Books"),
                            ("servers", "Home servers"),
                            ("code", "Code"),
                        ],
                        max_length=10,
                    ),
                ),
                ("title", models.CharField(max_length=40)),
                (
                    "text",
                    models.TextField(
                        blank=True, max_length=200, validators=[django.core.validators.MaxLengthValidator(200)]
                    ),
                ),
                (
                    "about_me",
                    models.ForeignKey(
                        on_delete=django.db.models.deletion.CASCADE, related_name="interests", to="home.aboutme"
                    ),
                ),
            ],
            options={
                "ordering": ["position", "pk"],
                "abstract": False,
            },
        ),
        migrations.CreateModel(
            name="Job",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("role", models.CharField(max_length=80)),
                ("place", models.CharField(blank=True, max_length=80)),
                ("from_year", models.IntegerField(validators=[home.about_me_rules.check_year])),
                ("to_year", models.IntegerField(blank=True, null=True, validators=[home.about_me_rules.check_year])),
                (
                    "what_you_did",
                    models.TextField(
                        blank=True, max_length=800, validators=[django.core.validators.MaxLengthValidator(800)]
                    ),
                ),
                (
                    "results",
                    models.TextField(
                        blank=True, max_length=1000, validators=[django.core.validators.MaxLengthValidator(1000)]
                    ),
                ),
                (
                    "skills",
                    models.TextField(
                        blank=True, max_length=300, validators=[django.core.validators.MaxLengthValidator(300)]
                    ),
                ),
                (
                    "about_me",
                    models.ForeignKey(
                        on_delete=django.db.models.deletion.CASCADE, related_name="jobs", to="home.aboutme"
                    ),
                ),
            ],
            options={
                "ordering": (
                    models.Case(
                        models.When(from_year=None, then=2, to_year=None), models.When(then=0, to_year=None), default=1
                    ),
                    models.OrderBy(models.F("to_year"), descending=True, nulls_last=True),
                    models.OrderBy(
                        django.db.models.functions.comparison.Coalesce("from_year", "to_year"), descending=True
                    ),
                    "pk",
                ),
                "abstract": False,
            },
        ),
        migrations.CreateModel(
            name="RightNowLine",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("position", models.PositiveSmallIntegerField(default=0)),
                ("label", models.CharField(max_length=30)),
                ("text", models.CharField(max_length=160)),
                (
                    "about_me",
                    models.ForeignKey(
                        on_delete=django.db.models.deletion.CASCADE, related_name="right_now", to="home.aboutme"
                    ),
                ),
            ],
            options={
                "ordering": ["position", "pk"],
                "abstract": False,
            },
        ),
        migrations.CreateModel(
            name="WorkCard",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("position", models.PositiveSmallIntegerField(default=0)),
                ("title", models.CharField(max_length=50)),
                (
                    "text",
                    models.TextField(
                        blank=True, max_length=300, validators=[django.core.validators.MaxLengthValidator(300)]
                    ),
                ),
                ("link_words", models.CharField(blank=True, max_length=40)),
                (
                    "link_address",
                    models.CharField(blank=True, max_length=200, validators=[home.about_me_rules.check_link]),
                ),
                (
                    "about_me",
                    models.ForeignKey(
                        on_delete=django.db.models.deletion.CASCADE, related_name="cards", to="home.aboutme"
                    ),
                ),
            ],
            options={
                "ordering": ["position", "pk"],
                "abstract": False,
            },
        ),
    ]
