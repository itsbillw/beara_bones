"""The form behind the About me page (ADR-0031).

It is the only way the owner's words get in, and there is no history to go back to. So it refuses an older copy
of itself, keeps what was typed when it refuses, and refuses before the database would: Postgres writes a command
that it refuses to its log, words and all.
"""

import hashlib
import json
from datetime import datetime
from typing import Any, ClassVar

from django import forms
from django.contrib import admin, messages
from django.contrib.admin.helpers import Fieldset, InlineAdminFormSet
from django.core.exceptions import PermissionDenied
from django.db import connection, models, transaction
from django.http import HttpRequest, HttpResponse, HttpResponseRedirect
from django.urls import reverse
from django.utils import timezone

from .about_me_access import is_public, is_shown
from .models import AboutMe, Course, Interest, Job, RightNowLine, WorkCard

SAVE_LOCK_ID = 0x61626F75  # "abou": nothing else in this database may lock it (data/pipeline_service.py has the other)

REMINDER = (
    "Everything here is public once the page is shown. Leave out phone numbers, home addresses and anything about "
    "other people. You can describe an employer instead of naming it: a transport company."
)
# Signing in on the page that Save then leads to opens a fresh form, without what was typed (ADR-0031).
KEEP_A_COPY = (
    "Writing for a while? Keep a copy in your notes. If a sign-in page appears when you press Save, don't sign in "
    "there. Open a new tab, sign in, then come back and press Back. Then make sure that 'Show this page to visitors' "
    "is as you want it, and add any new job or line again."
)
CARD_ADVICE = "A card says most with a link to a real decision, such as why the notes library was removed."
POSITION_HINT = "Lower numbers come first."
SHOW_NEEDS = "Fill this in before you show the page, or untick 'Show this page to visitors'."
STALE = (
    "This was saved after you opened it here, perhaps in another window or before you pressed Back. "
    "Copy anything new, then open the form again."
)
GONE = "This was deleted after you opened it here. Copy anything you need, then open the form again."
NOT_SAVED = "Nothing was saved."
STILL_PUBLIC = "Visitors still see the page as it was."
WHOLE_NUMBER = "Use a whole number, 0 or higher."


class WordsField(forms.CharField):
    """A box for words, of one line or several. It says how long they may be, and never cuts them."""

    default_error_messages = {
        "max_length": "This is %(show_value)d letters. Shorten it to %(limit_value)d or fewer.",
    }

    def __init__(self, *, max_length: int, help_text: str = "", **kwargs: Any) -> None:
        help_text = f"{help_text} Up to {max_length} letters.".strip()
        super().__init__(max_length=max_length, help_text=help_text, **kwargs)

    def to_python(self, value: Any) -> str:
        # A browser sends each line break as two characters, which would count as two letters.
        return (super().to_python(value) or "").replace("\r\n", "\n")

    def widget_attrs(self, widget: forms.Widget) -> dict[str, Any]:
        attrs = super().widget_attrs(widget)
        attrs.pop("maxlength", None)  # with it, a browser cuts a long paste without a word
        return attrs


class NumberField(forms.IntegerField):
    """A box for a whole number, which refuses anything else beside the box and keeps it there.

    It is an ordinary text box. In one for numbers, a browser drops what it can't read and sends nothing, and an
    empty To means now: "June 2018" became "to now", and Save said that all was well.
    """

    default_error_messages = {"invalid": WHOLE_NUMBER, "min_value": WHOLE_NUMBER}

    def __init__(self, **kwargs: Any) -> None:
        # "numeric" brings up a phone's number keypad. The admin would pass a box for numbers, hence the order.
        box = forms.TextInput(attrs={"class": "vIntegerField", "inputmode": "numeric"})
        super().__init__(**{**kwargs, "widget": box})

    def to_python(self, value: Any) -> int | None:
        return super().to_python(value.strip() if isinstance(value, str) else value)


class YearField(NumberField):
    default_error_messages = {"invalid": "Use only the year, such as 2018."}


BOXES: dict[type[models.Field[Any, Any]], dict[str, Any]] = {
    models.CharField: {"form_class": WordsField},
    models.TextField: {"form_class": WordsField},
    models.PositiveSmallIntegerField: {"form_class": NumberField},
    models.IntegerField: {"form_class": YearField},  # the only other numbers here are years
}


def _as_sent(saved_at: datetime | None) -> str:
    return saved_at.isoformat() if saved_at else ""


class AboutMeForm(forms.ModelForm):
    still_true = forms.BooleanField(
        required=False,
        label="Still true today",
        help_text="Moves the 'Updated' date without changing a line.",
    )
    # When the entry was last saved, as this copy of the form knows it.
    opened_at = forms.CharField(required=False, widget=forms.HiddenInput)

    class Meta:
        labels = {
            "shown": "Show this page to visitors",
            "bold_line_in_colour": "Bold line, second part in colour",
        }
        help_texts = {"shown": "While this is ticked, every save is public at once."}
        # After Back, a browser must not put an older tick into a fresh form, as Save would publish a hidden page.
        # Only this box: on the words it would keep the browser from giving typed text back.
        widgets = {"shown": forms.CheckboxInput(attrs={"autocomplete": "off"})}

    def __init__(self, *args: Any, **kwargs: Any) -> None:
        super().__init__(*args, **kwargs)
        self.initial["opened_at"] = _as_sent(self.instance.saved_at)

    def clean(self) -> dict[str, Any]:
        data = super().clean() or self.cleaned_data
        saved_at = AboutMe.objects.values_list("saved_at", flat=True).first()
        second_entry = saved_at is not None and self.instance._state.adding
        if _as_sent(saved_at) != data.get("opened_at") or second_entry:
            self.add_error(None, STALE)
        if data.get("shown"):
            for box in ("name", "bold_line"):
                if data.get(box) == "":  # not there at all if it has a mistake of its own
                    self.add_error(box, SHOW_NEEDS)
        return data


class ListFormSet(forms.BaseInlineFormSet):
    default_error_messages = {"too_many_forms": "There is room for %(num)d. Delete one, then save again."}

    def get_queryset(self) -> Any:
        # Django pairs the entries that were sent with those in the database, and leaves out what is over. If one
        # was deleted elsewhere since, the last one sent would vanish from the page that refuses them.
        if self.is_bound and "forms" in self.__dict__:
            return [form.instance for form in self.initial_forms]
        return super().get_queryset()

    def add_fields(self, form: Any, index: int | None) -> None:
        super().add_fields(form, index)
        # The hidden box with the entry's number. Django says "Select a valid choice", as if there were a list.
        form.fields["id"].error_messages["invalid_choice"] = GONE


class ListInline(admin.StackedInline):
    """What the five lists share. Labels and hints stand here, as on the models they would change the migration."""

    template = "admin/home/aboutme/list_inline.html"
    extra = 0
    classes = ("collapse",)
    formset = ListFormSet
    formfield_overrides = BOXES
    fields: ClassVar[tuple[str, ...]] = ()
    fold_items = False  # whether each entry folds under its own title
    advice = ""  # stands under the list's heading
    last_box = ""  # a box of the form's own that stands at the end of the list
    labels: dict[str, str] = {}
    help_texts: dict[str, str] = {}
    error_messages: dict[str, dict[str, str]] = {}

    def get_formset(self, request: HttpRequest, obj: AboutMe | None = None, **kwargs: Any) -> Any:
        fill_in = {"required": f"Fill this in, or remove this {self.verbose_name}."}
        return super().get_formset(
            request,
            obj,
            # Django sets the limit to 0 for somebody who may not add, and then drops what they add.
            validate_max=self.has_add_permission(request, obj),
            labels=self.labels,
            help_texts=self.help_texts,
            error_messages={box: {**fill_in, **self.error_messages.get(box, {})} for box in self.fields},
            **kwargs,
        )


class RightNowInline(ListInline):
    model = RightNowLine
    verbose_name = "line"
    verbose_name_plural = "Right now"
    max_num = 5
    advice = f"Up to {max_num} lines."
    last_box = "still_true"
    fields = ("position", "label", "text")
    help_texts = {"position": POSITION_HINT}


class WorkCardInline(ListInline):
    model = WorkCard
    verbose_name = "card"
    verbose_name_plural = "How I work"
    max_num = 3
    advice = f"Up to {max_num} cards. {CARD_ADVICE}"
    fields = ("position", "title", "text", "link_words", "link_address")
    help_texts = {"position": POSITION_HINT}


class JobInline(ListInline):
    model = Job
    verbose_name = "job"
    verbose_name_plural = "Experience"
    fold_items = True
    fields = ("role", "place", "from_year", "to_year", "what_you_did", "results", "skills")
    labels = {"from_year": "From", "to_year": "To"}
    help_texts = {
        "place": "You can describe it: a transport company.",
        "to_year": "Leave To empty for now.",
        "results": "One per line.",
        "skills": "One per line.",
    }
    error_messages = {"from_year": {"required": "Fill in the year it began."}}


class CourseInline(ListInline):
    model = Course
    verbose_name = "course"
    verbose_name_plural = "Education"
    fields = ("title", "place", "from_year", "to_year")
    labels = {"title": "Course", "from_year": "From", "to_year": "To"}
    help_texts = {"to_year": "Leave To empty for now. For only the year you finished, fill in To alone."}


class InterestInline(ListInline):
    model = Interest
    verbose_name = "interest"
    verbose_name_plural = "Interests"
    max_num = 6
    advice = f"Up to {max_num} interests."
    fields = ("position", "icon", "title", "text")
    help_texts = {"position": POSITION_HINT}


def _mark_unsaved(entries: InlineAdminFormSet) -> bool:
    """Mark each entry of a refused list that holds something not saved yet. True if any does."""
    forms: list[Any] = entries.forms if entries.is_bound else []
    for form in forms:
        if form in entries.formset.extra_forms or entries.has_change_permission:
            form.unsaved = form.has_changed()
        else:
            # Somebody who may not change it isn't shown its boxes, so every one of them comes back empty.
            form.unsaved = "DELETE" in form.changed_data
    return any(form.unsaved for form in forms)


def _fingerprint(request: HttpRequest) -> str:
    """The same for two presses of one Save, as the browser sends the same form twice."""
    return hashlib.sha256(repr(sorted(request.POST.lists())).encode()).hexdigest()


@admin.register(AboutMe)
class AboutMeAdmin(admin.ModelAdmin):
    """One entry, so the list and "add" lead to it, and every save stays on it."""

    form = AboutMeForm
    formfield_overrides = BOXES
    inlines = (RightNowInline, WorkCardInline, JobInline, CourseInline, InterestInline)
    save_on_top = True
    fieldsets = (
        (
            None,
            {
                "fields": (
                    "shown",
                    "name",
                    "role",
                    "bold_line",
                    "bold_line_in_colour",
                    "intro",
                    "tag_1",
                    "tag_2",
                    "tag_3",
                    "opened_at",
                ),
            },
        ),
    )

    class Media:
        css = {"all": ("home/css/admin_about_me.css",)}

    def has_delete_permission(self, request: HttpRequest, obj: AboutMe | None = None) -> bool:
        return False  # it can be emptied or hidden

    def changelist_view(self, request: HttpRequest, extra_context: dict[str, Any] | None = None) -> HttpResponse:
        if not self.has_view_or_change_permission(request):
            raise PermissionDenied
        entry = AboutMe.objects.first()
        return self._to_form(entry) if entry else HttpResponseRedirect(reverse("admin:home_aboutme_add"))

    def changeform_view(
        self,
        request: HttpRequest,
        object_id: str | None = None,
        form_url: str = "",
        extra_context: dict[str, Any] | None = None,
    ) -> HttpResponse:
        # Every address, as one that names an entry that has gone is treated as "add" further down.
        if not self.has_view_or_change_permission(request):
            raise PermissionDenied
        # Save stays on the form, so the other two buttons would do nothing of their own.
        extra = {**(extra_context or {}), "show_save_and_add_another": False, "show_save_and_continue": False}
        if request.method != "POST":
            entry = AboutMe.objects.first() if object_id is None else None
            return self._to_form(entry) if entry else super().changeform_view(request, object_id, form_url, extra)

        with transaction.atomic():
            # One save at a time, the first ever included, when there is no row to lock yet.
            with connection.cursor() as cursor:
                cursor.execute("SELECT pg_advisory_xact_lock(%s)", [SAVE_LOCK_ID])
            # The row as well: the command that hides the page in a hurry knows nothing of the lock above, and a
            # save under way would show the page again.
            entry = AboutMe.objects.select_for_update().first()
            if entry is None:
                object_id = None  # gone since the form was opened: Django would send the browser away from the text
            elif self.has_change_permission(request, entry) and entry.saved_form == _fingerprint(request):
                return self._saved(request, entry)  # a second press of the same Save
            return super().changeform_view(request, object_id, form_url, extra)

    def render_change_form(
        self,
        request: HttpRequest,
        context: dict[str, Any],
        add: bool = False,
        change: bool = False,
        form_url: str = "",
        obj: AboutMe | None = None,
    ) -> HttpResponse:
        form = context["adminform"].form
        context["reminders"] = (REMINDER, KEEP_A_COPY)
        if request.method == "POST":  # a save that was refused, as any other leads away from here
            # From the database: the form may hold another tick than the one that visitors live by.
            self.message_user(request, f"{NOT_SAVED} {STILL_PUBLIC}" if is_shown() else NOT_SAVED, messages.ERROR)
        for entries in context["inline_admin_formsets"]:
            in_sight = _mark_unsaved(entries) or bool(entries.non_form_errors())
            last_box = entries.opts.last_box
            if last_box and (add or self.has_change_permission(request, obj)):
                entries.last_box = Fieldset(form, fields=(last_box,))
                in_sight = in_sight or bool(form[last_box].value())
            if in_sight:
                entries.is_collapsible = False  # Django itself does this only for a mistake inside an entry
        # On Back, a browser fetches the form anew and then fills in what was typed there before. That may be older
        # than what was saved since, and it would pass for new. Browsers tell forms apart by where they are sent, so
        # each saved state gets an address of its own. The part after "#" stays in the browser.
        opened_at = form["opened_at"].value()
        return super().render_change_form(request, context, add, change, f"#{opened_at}" if opened_at else "", obj)

    def get_inline_formsets(self, *args: Any, **kwargs: Any) -> list[Any]:
        lists = super().get_inline_formsets(*args, **kwargs)
        for entries in lists:
            # Django writes "Add another Job".
            data = json.loads(entries.inline_formset_data())
            data["options"]["addText"] = f"Add another {entries.opts.verbose_name}"
            entries.inline_formset_data = json.dumps(data)
        return lists

    def save_model(self, request: HttpRequest, obj: AboutMe, form: Any, change: Any) -> None:
        obj.saved_form = _fingerprint(request)
        super().save_model(request, obj, form, change)

    def save_related(self, request: HttpRequest, form: Any, formsets: Any, change: Any) -> None:
        super().save_related(request, form, formsets, change)
        lines_changed = any(entries.model is RightNowLine and entries.has_changed() for entries in formsets)
        if lines_changed or form.cleaned_data["still_true"]:
            AboutMe.objects.filter(pk=form.instance.pk).update(right_now_updated=timezone.localdate())

    def response_add(self, request: HttpRequest, obj: AboutMe, post_url_continue: str | None = None) -> HttpResponse:
        return self._saved(request, obj)

    def response_change(self, request: HttpRequest, obj: AboutMe) -> HttpResponse:
        return self._saved(request, obj)

    def _saved(self, request: HttpRequest, entry: AboutMe) -> HttpResponse:
        seen_by = "Visitors can see this now." if is_public(entry) else "Only you can see this."
        self.message_user(request, f"Saved. {seen_by}", messages.SUCCESS)
        return self._to_form(entry)

    def _to_form(self, entry: AboutMe) -> HttpResponse:
        return HttpResponseRedirect(reverse("admin:home_aboutme_change", args=[entry.pk]))
