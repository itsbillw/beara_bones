"""``{% icon "name" %}``: an inline SVG icon from the site's sprite.

Icons are Bootstrap Icons (MIT), shipped as one sprite holding only the icons the
site uses. Regenerate it with ``scripts/build_icon_sprite.py`` after using a new one.
"""

from django import template
from django.templatetags.static import static
from django.utils.html import format_html
from django.utils.safestring import SafeString, mark_safe

register = template.Library()

SPRITE_PATH = "home/icons/sprite.svg"


@register.simple_tag
def icon(name: str, class_name: str = "", label: str = "") -> SafeString:
    """Render an icon. Decorative by default; pass ``label`` to give it an accessible name."""
    classes = f"bi bi-{name} {class_name}".strip()
    a11y = (
        format_html('role="img" aria-label="{}"', label) if label else mark_safe('aria-hidden="true"')  # nosec B308 B703: constant markup
    )
    return format_html(
        '<svg class="{}" width="1em" height="1em" focusable="false" {}><use href="{}#{}"></use></svg>',
        classes,
        a11y,
        static(SPRITE_PATH),
        name,
    )
