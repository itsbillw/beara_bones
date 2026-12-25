"""Markdown rendering, wikilinks, backlinks, frontmatter, and caching."""

import hashlib
import html
import re
from collections.abc import Mapping
from typing import TYPE_CHECKING, Any

import bleach
import frontmatter
import markdown as md_lib
import yaml
from django.core.cache import cache
from frontmatter.default_handlers import YAMLHandler

from football.object_store import StoreTrouble

if TYPE_CHECKING:
    from learning.models import LearningDocument

# No opening bracket inside a link: otherwise a page of them is searched to its end from every one.
WIKILINK_PATTERN = re.compile(r"\[\[([^\[\]|]+)(?:\|([^\[\]]+))?\]\]")

ALLOWED_TAGS = [
    "a",
    "blockquote",
    "br",
    "code",
    "del",
    "em",
    "h1",
    "h2",
    "h3",
    "h4",
    "h5",
    "h6",
    "hr",
    "li",
    "ol",
    "p",
    "pre",
    "strong",
    "table",
    "tbody",
    "td",
    "th",
    "thead",
    "tr",
    "ul",
    "span",
]
ALLOWED_ATTRIBUTES = {
    "a": ["href", "title", "class", "data-preview"],
    "span": ["class"],
    "code": ["class"],
    "pre": ["class"],
    "th": ["align"],
    "td": ["align"],
}


class _Header(YAMLHandler):
    """The YAML at the top of a note, without YAML's way to repeat a value: a few lines could fill the memory."""

    def load(self, fm: str, **kwargs: object) -> Any:
        if any(isinstance(event, yaml.AliasEvent) for event in yaml.parse(fm, Loader=yaml.SafeLoader)):
            raise ValueError("the header repeats a value")
        return super().load(fm, **kwargs)


def split_frontmatter(content: str) -> tuple[dict[str, Any], str]:
    """Return (metadata dict, body markdown). A header that can't be read is part of the body."""
    header = _Header()
    try:
        post = frontmatter.loads(content, handler=header if header.detect(content.lstrip()) else None)
    except Exception:  # each format has errors of its own, and one odd note must not break the pages of the others
        return {}, content
    meta = dict(post.metadata) if post.metadata else {}
    return meta, post.content


def strip_frontmatter(content: str) -> str:
    _, body = split_frontmatter(content)
    return body


def _build_link_index(documents: list[LearningDocument]) -> dict[str, str]:
    from django.urls import reverse

    index: dict[str, str] = {}
    for doc in documents:
        url = reverse("learning:document", kwargs={"doc_id": doc.id})
        index[doc.title.lower()] = url
        stem = doc.original_filename.rsplit(".", 1)[0].lower()
        index[stem.lower()] = url
    return index


def _preview_snippet(text: str, limit: int = 200) -> str:
    plain = WIKILINK_PATTERN.sub(r"\1", text)
    plain = re.sub(r"[#*_>`\-]", "", plain)
    plain = " ".join(plain.split())
    if len(plain) <= limit:
        return plain
    return plain[: limit - 1].rstrip() + "…"


def resolve_wikilinks(
    text: str,
    link_index: dict[str, str],
    previews: dict[str, str] | None = None,
) -> str:
    previews = previews or {}

    def replacer(match: re.Match[str]) -> str:
        target = match.group(1).strip()
        alias = (match.group(2) or target).strip()
        url = link_index.get(target.lower())
        if url:
            preview = previews.get(target.lower(), "")
            safe_preview = html.escape(preview, quote=True) if preview else ""
            # Shown as a hover/focus card by home/js/ui.js.
            preview_attr = f' data-preview="{safe_preview}"' if safe_preview else ""
            return f'<a href="{url}" class="wikilink"{preview_attr}>{alias}</a>'
        return f'<span class="wikilink-missing" title="Note not found">{alias}</span>'

    return WIKILINK_PATTERN.sub(replacer, text)


def find_backlinks(
    target: LearningDocument,
    documents: list[LearningDocument],
) -> list[LearningDocument]:
    """Documents that wikilink to the target note."""
    from .storage import open_file

    target_names = {
        target.title.lower(),
        target.original_filename.rsplit(".", 1)[0].lower(),
    }
    backlinks: list[LearningDocument] = []
    for doc in documents:
        if doc.id == target.id or doc.content_type != doc.ContentType.MARKDOWN:
            continue
        try:
            raw = open_file(doc.storage_key).decode("utf-8")
        except FileNotFoundError, UnicodeDecodeError:
            continue
        body = strip_frontmatter(raw)
        for match in WIKILINK_PATTERN.finditer(body):
            if match.group(1).strip().lower() in target_names:
                backlinks.append(doc)
                break
    return backlinks


def build_previews(documents: list[LearningDocument]) -> dict[str, str]:
    from .storage import open_file

    previews: dict[str, str] = {}
    for doc in documents:
        if doc.content_type != doc.ContentType.MARKDOWN:
            continue
        try:
            raw = open_file(doc.storage_key).decode("utf-8")
            body = strip_frontmatter(raw)
            snippet = _preview_snippet(body)
            previews[doc.title.lower()] = snippet
            previews[doc.original_filename.rsplit(".", 1)[0].lower()] = snippet
        except FileNotFoundError, UnicodeDecodeError:
            continue
    return previews


def render_markdown(content: str, documents: list[LearningDocument]) -> str:
    """Render markdown to sanitized HTML with wikilinks and hover previews."""
    _, body = split_frontmatter(content)
    link_index = _build_link_index(documents)
    previews = build_previews(documents)
    with_wikilinks = resolve_wikilinks(body, link_index, previews)
    html = md_lib.markdown(
        with_wikilinks,
        extensions=["fenced_code", "tables", "nl2br"],
        output_format="html5",
    )
    return str(
        bleach.clean(
            html,
            tags=ALLOWED_TAGS,
            attributes=ALLOWED_ATTRIBUTES,
            strip=True,
        ),
    )


def render_markdown_cached(
    document: LearningDocument,
    documents: list[LearningDocument],
    raw: str,
) -> str:
    cache_key = f"learning:md:{document.id}:{document.updated_at.timestamp()}"
    cached = cache.get(cache_key)
    if cached is not None:
        return str(cached)
    html = render_markdown(raw, documents)
    cache.set(cache_key, html, timeout=3600)
    return html


def parse_frontmatter(content: str) -> tuple[dict[str, Any], str]:
    """Alias used by views."""
    return split_frontmatter(content)


def build_preview_index(
    documents: list[LearningDocument],
    raw_contents: Mapping[str, str | None],
) -> dict[str, str]:
    """Build wikilink preview snippets from preloaded raw content."""
    previews: dict[str, str] = {}
    for doc in documents:
        if doc.content_type != doc.ContentType.MARKDOWN:
            continue
        raw = raw_contents.get(str(doc.id))
        if raw is None:
            continue
        body = strip_frontmatter(raw)
        snippet = _preview_snippet(body)
        previews[doc.title.lower()] = snippet
        previews[doc.original_filename.rsplit(".", 1)[0].lower()] = snippet
    return previews


def cached_render_markdown(
    document: LearningDocument,
    body: str,
    documents: list[LearningDocument],
    previews: dict[str, str],
    *,
    keep: bool = True,
) -> str:
    """The note as HTML, from the cache if it is there. Pass ``keep=False`` if a preview is missing for now."""
    cache_key = f"learning:md:{document.id}:{document.updated_at.timestamp()}"
    cached = cache.get(cache_key)
    if cached is not None:
        return str(cached)
    link_index = _build_link_index(documents)
    with_wikilinks = resolve_wikilinks(body, link_index, previews)
    html = md_lib.markdown(
        with_wikilinks,
        extensions=["fenced_code", "tables", "nl2br"],
        output_format="html5",
    )
    result = str(
        bleach.clean(
            html,
            tags=ALLOWED_TAGS,
            attributes=ALLOWED_ATTRIBUTES,
            strip=True,
        ),
    )
    if keep:
        cache.set(cache_key, result, timeout=3600)
    return result


def _markdown_fingerprint(docs: list[LearningDocument]) -> str:
    parts = sorted(f"{d.id}:{d.content_hash}:{d.updated_at.timestamp()}" for d in docs)
    return hashlib.sha256("|".join(parts).encode()).hexdigest()


def get_user_markdown_raw_contents(
    user_id: int,
    documents: list[LearningDocument],
) -> dict[str, str | None]:
    """Load markdown bodies with a cache keyed by content fingerprints.

    A note is None if the store has lost part of it. Then nothing is kept, so that it is back once repaired.
    """
    from minio.error import S3Error

    from .storage import open_file

    markdown_docs = [d for d in documents if d.content_type == d.ContentType.MARKDOWN]
    fingerprint = _markdown_fingerprint(markdown_docs)
    cache_key = f"learning:raw_index:{user_id}:{fingerprint}"
    cached = cache.get(cache_key)
    if cached is not None:
        return dict(cached)

    raw_contents: dict[str, str | None] = {}
    for doc in markdown_docs:
        try:
            raw_contents[str(doc.id)] = open_file(doc.storage_key).decode("utf-8")
        except FileNotFoundError, UnicodeDecodeError, S3Error:  # S3Error here means a missing file
            continue
        except StoreTrouble as trouble:
            if not trouble.broke_off:  # about the store, not this note
                raise
            raw_contents[str(doc.id)] = None
    if None not in raw_contents.values():
        cache.set(cache_key, raw_contents, timeout=3600)
    return raw_contents


def find_backlinks_with_contents(
    target: LearningDocument,
    documents: list[LearningDocument],
    raw_contents: Mapping[str, str | None],
) -> list[LearningDocument]:
    """Documents that wikilink to target, using preloaded content."""
    target_names = {
        target.title.lower(),
        target.original_filename.rsplit(".", 1)[0].lower(),
    }
    backlinks: list[LearningDocument] = []
    for doc in documents:
        if doc.id == target.id or doc.content_type != doc.ContentType.MARKDOWN:
            continue
        raw = raw_contents.get(str(doc.id))
        if raw is None:
            continue
        body = strip_frontmatter(raw)
        for match in WIKILINK_PATTERN.finditer(body):
            if match.group(1).strip().lower() in target_names:
                backlinks.append(doc)
                break
    return backlinks
