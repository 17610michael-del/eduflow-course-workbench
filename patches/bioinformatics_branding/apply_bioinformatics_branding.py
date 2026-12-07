#!/usr/bin/env python3
"""Install degree-instance bioinformatics branding into an EduFlow app copy.

The patcher is deliberately narrow:
  * templates/base.html      : display aliases + degree body class + common footer hook
  * templates/home.html      : two independent, preference-persisted panel toggles
  * templates/auth_base.html : display alias in title + degree body class + footer hook
  * templates/login.html     : display alias in title/body + degree body class + footer hook
  * static/app.css           : degree-scoped shell/footer/toggle styles
  * static/app.js            : footer logo fallback + panel toggle behaviour
  * templates/_bio_branding.html, templates/_site_footer.html (new partials)
  * static/branding/bua-logo.png, static/branding/college-logo.png (fixed assets)

It never edits app.py, config.py, .env, SQLite, nginx or systemd.  All changes
are gated by ``config.COURSE_ONLY_SLUG == 'degree'`` in the templates, so the
two bioinformatics instances keep their present display behaviour.  The degree
shells also append ``?v=eduflow-branding-4`` to app.css/app.js so browsers do
not keep serving the previous release from cache.

The two home-panel toggles are compact text buttons: they read ``隐藏`` while
the panel is open and ``展开`` after it is collapsed.

The footer stays a right-aligned cluster: both emblems, then 生物信息中心 and
the contact address.  The emblem frames are 34px on desktop and 30px on
mobile, with much tighter footer padding than v3.

The public patcher is fail-closed about previous releases.  It accepts the
original templates/static shape or its own v4 output, and refuses an app that
still carries v2 or v3 markers instead of guessing where that block ends.
Generate v4 from a pristine original app copy; an already-v2/v3 app must first
be restored from source control or from the backup files.

Dry-run is the default.  ``--apply`` writes timestamped backups and verifies
the written files; on failure it restores what it changed.  ``--revert``
restores the newest (or a named) backup set.
"""

from __future__ import annotations

import argparse
import difflib
import hashlib
import os
import shutil
import struct
import tempfile
import time
from pathlib import Path
from typing import Dict, List, Optional, Tuple

try:
    import jinja2
except ImportError:  # pragma: no cover - the production app installs Flask/Jinja
    jinja2 = None


class PatchError(RuntimeError):
    """Raised when the target is not the exact supported production shape."""


PATCH_DIR = Path(__file__).resolve().parent
BACKUP_INFIX = ".bioinfo-branding.bak."
CSS_MARKER = "/* --- bioinformatics branding v4 --- */"
JS_MARKER = "// --- bioinformatics branding v4 ---"
CSS_MARKER_V3 = "/* --- bioinformatics branding v3 --- */"
JS_MARKER_V3 = "// --- bioinformatics branding v3 ---"
CSS_MARKER_V2 = "/* --- bioinformatics branding v2 --- */"
JS_MARKER_V2 = "// --- bioinformatics branding v2 ---"
ASSET_VERSION = "eduflow-branding-4"
ASSET_VERSION_V3 = "eduflow-branding-3"
ASSET_VERSION_V2 = "eduflow-branding-2"
ASSET_VERSIONS_PREVIOUS = ((ASSET_VERSION_V3, "v3"), (ASSET_VERSION_V2, "v2"))
CSS_MARKERS_PREVIOUS = ((CSS_MARKER_V3, "v3"), (CSS_MARKER_V2, "v2"))
JS_MARKERS_PREVIOUS = ((JS_MARKER_V3, "v3"), (JS_MARKER_V2, "v2"))
ASSET_CSS_OLD = (
    '<link rel="stylesheet" href="{{ url_for(\'static\', filename=\'app.css\') }}">'
)
ASSET_CSS_NEW = (
    '<link rel="stylesheet" href="{{ url_for(\'static\', filename=\'app.css\') }}'
    "{% if config.get('COURSE_ONLY_SLUG') == 'degree' %}?v="
    + ASSET_VERSION
    + '{% endif %}">'
)
ASSET_JS_OLD = (
    '<script defer src="{{ url_for(\'static\', filename=\'app.js\') }}"></script>'
)
ASSET_JS_NEW = (
    '<script defer src="{{ url_for(\'static\', filename=\'app.js\') }}'
    "{% if config.get('COURSE_ONLY_SLUG') == 'degree' %}?v="
    + ASSET_VERSION
    + '{% endif %}"></script>'
)

IMPORT_LINE = (
    '{% from "_bio_branding.html" import course_name, course_subtitle, '
    'instance_course_name with context %}'
)
FOOTER_GATE = (
    '{% if config.get(\'COURSE_ONLY_SLUG\') == \'degree\' %}'
    '{% include "_site_footer.html" %}{% endif %}'
)

BASE_SWITCHER_OLD = (
    '{% for course in available_courses %}<option value="{{ course.slug }}" '
    '{% if course.id == current_course.id %}selected{% endif %}>{{ course.name }}</option>{% endfor %}'
)
BASE_SWITCHER_NEW = (
    '{% for course in available_courses %}<option value="{{ course.slug }}" '
    '{% if course.id == current_course.id %}selected{% endif %}>{{ course_name(course) }}</option>{% endfor %}'
)
BASE_SIDEBAR_OLD = (
    '      <div><strong>{{ current_course.name }}</strong><small>{{ current_course.subtitle }}'
    '{% if current_course.term %} · {{ current_course.term }}{% endif %}</small></div>'
)
BASE_SIDEBAR_NEW = (
    '      <div><strong>{{ course_name(current_course) }}</strong>'
    '<small>{{ course_subtitle(current_course) }}'
    '{% if current_course.term %} · {{ current_course.term }}{% endif %}</small></div>'
)

ATTENTION_HEADING_OLD = (
    '      <div class="panel-heading"><div><span class="pulse-dot"></span>'
    '<h2>Items that need your attention</h2></div>'
    '<a href="{{ url_for(\'assignments_page\') }}">查看全部 →</a></div>'
)
ATTENTION_BUTTON_V2 = (
    '{% if config.get(\'COURSE_ONLY_SLUG\') == \'degree\' %}'
    '<button class="panel-toggle" type="button" data-collapse-toggle="home-attention" '
    'aria-controls="home-attention-body" aria-expanded="true" '
    'aria-label="收起 Items that need your attention" title="收起" '
    'data-collapse-label="收起 Items that need your attention" '
    'data-expand-label="展开 Items that need your attention">'
    '<span aria-hidden="true">⌃</span></button>{% endif %}'
)
ATTENTION_BUTTON = (
    '{% if config.get(\'COURSE_ONLY_SLUG\') == \'degree\' %}'
    '<button class="panel-toggle" type="button" data-collapse-toggle="home-attention" '
    'aria-controls="home-attention-body" aria-expanded="true" '
    'aria-label="隐藏 Items that need your attention" '
    'title="隐藏 Items that need your attention" '
    'data-collapse-label="隐藏 Items that need your attention" '
    'data-expand-label="展开 Items that need your attention" '
    'data-collapse-text="隐藏" data-expand-text="展开">'
    '<span data-toggle-label aria-hidden="true">隐藏</span></button>{% endif %}'
)
ATTENTION_HEADING_NEW = (
    '      <div class="panel-heading'
    '{% if config.get(\'COURSE_ONLY_SLUG\') == \'degree\' %} panel-heading--branding{% endif %}">'
    '<div><span class="pulse-dot"></span><h2>Items that need your attention</h2></div>'
    '{% if config.get(\'COURSE_ONLY_SLUG\') == \'degree\' %}'
    '<div class="panel-heading-actions">'
    '<a href="{{ url_for(\'assignments_page\') }}">查看全部 →</a>'
    + ATTENTION_BUTTON
    + '</div>'
    '{% else %}<a href="{{ url_for(\'assignments_page\') }}">查看全部 →</a>{% endif %}'
    '</div>'
)
ATTENTION_HEADING_OLD_STRIPPED = ATTENTION_HEADING_OLD.lstrip(" ")
ATTENTION_HEADING_NEW_STRIPPED = ATTENTION_HEADING_NEW.lstrip(" ")
ATTENTION_LIST_OLD = '      <div class="attention-list">'
ATTENTION_LIST_NEW = (
    '      <div class="attention-list" id="home-attention-body" '
    'data-collapse-body="home-attention">'
)
ATTENTION_LIST_OLD_STRIPPED = ATTENTION_LIST_OLD.lstrip(" ")
ATTENTION_LIST_NEW_STRIPPED = ATTENTION_LIST_NEW.lstrip(" ")

UPDATES_HEADING_OLD = (
    '      <div class="panel-heading"><div><h2>Follow the latest updates</h2></div>'
    '<span class="muted">最近 8 条动态</span></div>'
)
UPDATES_BUTTON_V2 = (
    '{% if config.get(\'COURSE_ONLY_SLUG\') == \'degree\' %}'
    '<button class="panel-toggle" type="button" data-collapse-toggle="home-updates" '
    'aria-controls="home-updates-body" aria-expanded="true" '
    'aria-label="收起 Follow the latest updates" title="收起" '
    'data-collapse-label="收起 Follow the latest updates" '
    'data-expand-label="展开 Follow the latest updates">'
    '<span aria-hidden="true">⌃</span></button>{% endif %}'
)
UPDATES_BUTTON = (
    '{% if config.get(\'COURSE_ONLY_SLUG\') == \'degree\' %}'
    '<button class="panel-toggle" type="button" data-collapse-toggle="home-updates" '
    'aria-controls="home-updates-body" aria-expanded="true" '
    'aria-label="隐藏 Follow the latest updates" '
    'title="隐藏 Follow the latest updates" '
    'data-collapse-label="隐藏 Follow the latest updates" '
    'data-expand-label="展开 Follow the latest updates" '
    'data-collapse-text="隐藏" data-expand-text="展开">'
    '<span data-toggle-label aria-hidden="true">隐藏</span></button>{% endif %}'
)
UPDATES_HEADING_NEW = (
    '      <div class="panel-heading'
    '{% if config.get(\'COURSE_ONLY_SLUG\') == \'degree\' %} panel-heading--branding{% endif %}">'
    '<div><h2>Follow the latest updates</h2></div>'
    '{% if config.get(\'COURSE_ONLY_SLUG\') == \'degree\' %}'
    '<div class="panel-heading-actions"><span class="muted">最近 8 条动态</span>'
    + UPDATES_BUTTON
    + '</div>'
    '{% else %}<span class="muted">最近 8 条动态</span>{% endif %}'
    '</div>'
)
UPDATES_HEADING_OLD_STRIPPED = UPDATES_HEADING_OLD.lstrip(" ")
UPDATES_HEADING_NEW_STRIPPED = UPDATES_HEADING_NEW.lstrip(" ")
TIMELINE_OLD = '    <div class="timeline">'
TIMELINE_NEW = '    <div class="timeline" id="home-updates-body" data-collapse-body="home-updates">'
TIMELINE_OLD_STRIPPED = TIMELINE_OLD.lstrip(" ")
TIMELINE_NEW_STRIPPED = TIMELINE_NEW.lstrip(" ")

AUTH_TITLE_OLD = (
    '  <title>{% block auth_page_title %}账号验证{% endblock %} · '
    '{{ config.COURSE_NAME }} · EduFlow</title>'
)
AUTH_TITLE_NEW = (
    '  <title>{% block auth_page_title %}账号验证{% endblock %} · '
    '{{ instance_course_name() }} · EduFlow</title>'
)
LOGIN_TITLE_OLD = '  <title>登录 · {{ config.COURSE_NAME }} · EduFlow</title>'
LOGIN_TITLE_NEW = '  <title>登录 · {{ instance_course_name() }} · EduFlow</title>'
LOGIN_H2_OLD = '<h2>登录{{ config.COURSE_NAME }}</h2>'
LOGIN_H2_NEW = '<h2>登录{{ instance_course_name() }}</h2>'
BASE_BODY_OLD = "<body>"
BASE_BODY_NEW = (
    '<body{% if config.get(\'COURSE_ONLY_SLUG\') == \'degree\' %} '
    'class="bioinfo-degree"{% endif %}>'
)
LOGIN_BODY_OLD = '<body class="login-page">'
LOGIN_BODY_NEW = (
    '<body class="login-page'
    '{% if config.get(\'COURSE_ONLY_SLUG\') == \'degree\' %} bioinfo-degree{% endif %}">'
)

TEXT_TARGETS = [
    ("templates/base.html", "html"),
    ("templates/home.html", "html"),
    ("templates/auth_base.html", "html"),
    ("templates/login.html", "html"),
    ("static/app.css", "css"),
    ("static/app.js", "js"),
]
PARTIALS = ["_bio_branding.html", "_site_footer.html"]
ASSETS = {
    "bua-logo.png": (358, 358),
    "college-logo.png": (93, 89),
}
PNG_SIGNATURE = b"\x89PNG\r\n\x1a\n"


def _read_text(path: Path) -> str:
    return path.read_text(encoding="utf-8")


def _sha256_text(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def _replace_once(text: str, old: str, new: str, label: str) -> str:
    count = text.count(old)
    if count != 1:
        raise PatchError(f"{label}: expected exactly one anchor, found {count}")
    return text.replace(old, new, 1)


def _replace_line_by_stripped(
    text: str,
    old_stripped: str,
    new_stripped: str,
    label: str,
    allowed_indents: Tuple[int, ...] = (4, 6),
) -> str:
    """Replace one exact line while preserving its original indentation.

    The live degree home.html uses four spaces before the updates panel
    heading, while one staging copy used six.  Matching the stripped line
    keeps the anchor exact without making indentation significant.
    """
    lines = text.splitlines(keepends=True)
    matches = []
    for index, line in enumerate(lines):
        indent = line[: len(line) - len(line.lstrip(" "))]
        content = line[len(indent):].rstrip("\r\n")
        if content == old_stripped and len(indent) in allowed_indents:
            matches.append((index, indent, line[len(indent) + len(content):]))
    if len(matches) != 1:
        raise PatchError(
            f"{label}: expected exactly one stripped-line anchor, found {len(matches)}"
        )
    index, indent, ending = matches[0]
    lines[index] = indent + new_stripped + ending
    return "".join(lines)


def _require(text: str, marker: str, label: str) -> None:
    if marker not in text:
        raise PatchError(f"{label}: missing marker: {marker}")


def _forbid(text: str, marker: str, label: str) -> None:
    if marker in text:
        raise PatchError(f"{label}: old marker still present: {marker}")


def _refuse_previous_version(
    text: str,
    label: str,
    *,
    asset: bool = False,
    markers: Tuple[Tuple[str, str], ...] = (),
) -> None:
    """Fail closed on v2/v3 output instead of deleting an unknown block."""
    if asset:
        for version, tag in ASSET_VERSIONS_PREVIOUS:
            if "?v=" + version in text:
                raise PatchError(
                    f"{label}: already carries {tag} branding ({version}); restore "
                    "the original file before applying v4"
                )
    for marker, tag in markers:
        if marker in text:
            raise PatchError(
                f"{label}: already carries the {tag} branding marker; restore the "
                "original file before applying v4"
            )


def _parse_jinja(text: str, label: str) -> None:
    if jinja2 is None:
        return
    try:
        jinja2.Environment().parse(text)
    except Exception as exc:
        raise PatchError(f"{label}: invalid Jinja: {exc}") from exc


def _insert_import(text: str) -> str:
    doctype = "<!doctype html>\n"
    if text.count(doctype) != 1:
        raise PatchError("template: expected exactly one <!doctype html> line")
    return text.replace(doctype, doctype + IMPORT_LINE + "\n", 1)


def _version_assets(text: str, label: str) -> str:
    """Cache-bust app.css/app.js for the degree instance only.

    Jinja appends the query string only when the instance is degree, so the two
    bioinformatics instances keep their original static URLs and files.
    """
    _refuse_previous_version(text, label, asset=True)
    if ASSET_VERSION in text:
        if text.count("?v=" + ASSET_VERSION) != 2:
            raise PatchError(f"{label}: expected exactly two versioned static URLs")
        return text
    text = _replace_once(text, ASSET_CSS_OLD, ASSET_CSS_NEW, f"{label} app.css URL")
    text = _replace_once(text, ASSET_JS_OLD, ASSET_JS_NEW, f"{label} app.js URL")
    return text


def _validate_asset_version(text: str, label: str) -> None:
    if text.count("?v=" + ASSET_VERSION) != 2:
        raise PatchError(f"{label}: expected exactly two versioned static URLs")
    _forbid(text, ASSET_CSS_OLD, label)
    _forbid(text, ASSET_JS_OLD, label)
    for version, _tag in ASSET_VERSIONS_PREVIOUS:
        _forbid(text, "?v=" + version, label)


def _insert_base_footer(text: str) -> str:
    close = "  </main>"
    if text.count(close) != 1:
        raise PatchError("base.html: expected exactly one '  </main>' anchor")
    return text.replace(close, "    " + FOOTER_GATE + "\n" + close, 1)


def _insert_auth_footer(text: str, label: str) -> str:
    anchor = "  </main>\n</body>"
    if text.count(anchor) != 1:
        raise PatchError(f"{label}: expected exactly one '</main>\\n</body>' anchor")
    return text.replace(
        anchor,
        "  </main>\n  " + FOOTER_GATE + "\n</body>",
        1,
    )


def patch_base_text(text: str) -> Tuple[str, str]:
    if "_bio_branding.html" in text:
        if (
            "{{ course_name(course) }}" in text
            and "{{ course_name(current_course) }}" in text
            and "{{ course_subtitle(current_course) }}" in text
            and "_site_footer.html" in text
            and "bioinfo-degree" in text
        ):
            if ASSET_VERSION in text:
                validate_base_text(text)
                return text, "already patched"
            _refuse_previous_version(text, "base.html", asset=True)
        raise PatchError("base.html is partially patched; review before retrying")
    if "_site_footer.html" in text:
        raise PatchError("base.html already contains a footer include without the alias import")
    text = _insert_import(text)
    text = _replace_once(text, BASE_BODY_OLD, BASE_BODY_NEW, "base.html body class")
    text = _replace_once(text, BASE_SWITCHER_OLD, BASE_SWITCHER_NEW, "base.html course switcher")
    text = _replace_once(text, BASE_SIDEBAR_OLD, BASE_SIDEBAR_NEW, "base.html sidebar course label")
    text = _version_assets(text, "base.html")
    text = _insert_base_footer(text)
    validate_base_text(text)
    return text, "patched"


def validate_base_text(text: str) -> None:
    _require(text, IMPORT_LINE, "base.html")
    _require(text, "class=\"bioinfo-degree\"", "base.html")
    _require(text, "{{ course_name(course) }}", "base.html")
    _require(text, "{{ course_name(current_course) }}", "base.html")
    _require(text, "{{ course_subtitle(current_course) }}", "base.html")
    _require(text, "_site_footer.html", "base.html")
    _require(text, "config.get('COURSE_ONLY_SLUG') == 'degree'", "base.html")
    _validate_asset_version(text, "base.html")
    _forbid(text, "{{ course.name }}", "base.html")
    _forbid(text, "{{ current_course.name }}", "base.html")
    _forbid(text, "{{ current_course.subtitle }}", "base.html")
    _parse_jinja(text, "base.html")


def patch_home_text(text: str) -> Tuple[str, str]:
    has_attention = 'data-collapse-toggle="home-attention"' in text
    has_updates = 'data-collapse-toggle="home-updates"' in text
    if has_attention or has_updates:
        if has_attention and has_updates:
            if text.count("data-toggle-label") == 2:
                validate_home_text(text)
                return text, "already patched"
            if ATTENTION_BUTTON_V2 in text or UPDATES_BUTTON_V2 in text:
                raise PatchError(
                    "home.html already carries v2 toggle buttons; restore the "
                    "original template before applying v4"
                )
        raise PatchError("home.html is partially patched; review before retrying")
    text = _replace_line_by_stripped(
        text,
        ATTENTION_HEADING_OLD_STRIPPED,
        ATTENTION_HEADING_NEW_STRIPPED,
        "home.html attention heading",
    )
    text = _replace_line_by_stripped(
        text,
        ATTENTION_LIST_OLD_STRIPPED,
        ATTENTION_LIST_NEW_STRIPPED,
        "home.html attention list",
    )
    text = _replace_line_by_stripped(
        text,
        UPDATES_HEADING_OLD_STRIPPED,
        UPDATES_HEADING_NEW_STRIPPED,
        "home.html updates heading",
    )
    text = _replace_line_by_stripped(
        text,
        TIMELINE_OLD_STRIPPED,
        TIMELINE_NEW_STRIPPED,
        "home.html updates timeline",
    )
    validate_home_text(text)
    return text, "patched"


def validate_home_text(text: str) -> None:
    _require(text, 'data-collapse-toggle="home-attention"', "home.html")
    _require(text, 'data-collapse-toggle="home-updates"', "home.html")
    _require(text, 'id="home-attention-body"', "home.html")
    _require(text, 'id="home-updates-body"', "home.html")
    _require(text, 'data-collapse-body="home-attention"', "home.html")
    _require(text, 'data-collapse-body="home-updates"', "home.html")
    _require(text, 'class="panel-heading-actions"', "home.html")
    _require(text, 'data-collapse-text="隐藏"', "home.html")
    _require(text, 'data-expand-text="展开"', "home.html")
    _require(text, "data-toggle-label", "home.html")
    _require(text, "config.get('COURSE_ONLY_SLUG') == 'degree'", "home.html")
    _forbid(text, 'class="attention-list">', "home.html")
    _forbid(text, 'class="timeline">', "home.html")
    _forbid(text, 'data-collapse-label="收起', "home.html")
    _forbid(text, '<span aria-hidden="true">⌃</span>', "home.html")
    if text.count('data-collapse-text="隐藏"') != 2:
        raise PatchError("home.html: expected two compact hide labels")
    if text.count('data-expand-text="展开"') != 2:
        raise PatchError("home.html: expected two compact expand labels")
    if text.count("data-toggle-label") != 2:
        raise PatchError("home.html: expected two visible toggle labels")
    if text.count('class="panel-heading-actions"') != 2:
        raise PatchError("home.html: expected two right-aligned panel action groups")
    if text.count('data-collapse-toggle="home-attention"') != 1:
        raise PatchError("home.html: attention toggle is not unique")
    if text.count('data-collapse-toggle="home-updates"') != 1:
        raise PatchError("home.html: updates toggle is not unique")
    _parse_jinja(text, "home.html")


def patch_auth_base_text(text: str) -> Tuple[str, str]:
    if "_bio_branding.html" in text:
        if (
            "{{ instance_course_name() }}" in text
            and "_site_footer.html" in text
            and "bioinfo-degree" in text
        ):
            if ASSET_VERSION in text:
                validate_auth_base_text(text)
                return text, "already patched"
            _refuse_previous_version(text, "auth_base.html", asset=True)
        raise PatchError("auth_base.html is partially patched; review before retrying")
    if "_site_footer.html" in text or "{{ instance_course_name() }}" in text:
        raise PatchError("auth_base.html already contains part of the patch")
    text = _insert_import(text)
    text = _replace_once(text, LOGIN_BODY_OLD, LOGIN_BODY_NEW, "auth_base.html body class")
    text = _replace_once(text, AUTH_TITLE_OLD, AUTH_TITLE_NEW, "auth_base.html title")
    text = _version_assets(text, "auth_base.html")
    text = _insert_auth_footer(text, "auth_base.html")
    validate_auth_base_text(text)
    return text, "patched"


def validate_auth_base_text(text: str) -> None:
    _require(text, IMPORT_LINE, "auth_base.html")
    _require(text, "{{ instance_course_name() }}", "auth_base.html")
    _require(text, "_site_footer.html", "auth_base.html")
    _require(text, "class=\"login-page", "auth_base.html")
    _require(text, "bioinfo-degree", "auth_base.html")
    _require(text, "config.get('COURSE_ONLY_SLUG') == 'degree'", "auth_base.html")
    _validate_asset_version(text, "auth_base.html")
    _forbid(text, "{{ config.COURSE_NAME }}", "auth_base.html")
    _parse_jinja(text, "auth_base.html")


def patch_login_text(text: str) -> Tuple[str, str]:
    if "_bio_branding.html" in text:
        if (
            "{{ instance_course_name() }}" in text
            and "_site_footer.html" in text
            and "bioinfo-degree" in text
        ):
            if ASSET_VERSION in text:
                validate_login_text(text)
                return text, "already patched"
            _refuse_previous_version(text, "login.html", asset=True)
        raise PatchError("login.html is partially patched; review before retrying")
    if "_site_footer.html" in text or "{{ instance_course_name() }}" in text:
        raise PatchError("login.html already contains part of the patch")
    text = _insert_import(text)
    text = _replace_once(text, LOGIN_BODY_OLD, LOGIN_BODY_NEW, "login.html body class")
    text = _replace_once(text, LOGIN_TITLE_OLD, LOGIN_TITLE_NEW, "login.html title")
    text = _replace_once(text, LOGIN_H2_OLD, LOGIN_H2_NEW, "login.html heading")
    text = _version_assets(text, "login.html")
    text = _insert_auth_footer(text, "login.html")
    validate_login_text(text)
    return text, "patched"


def validate_login_text(text: str) -> None:
    _require(text, IMPORT_LINE, "login.html")
    _require(text, "{{ instance_course_name() }}", "login.html")
    _require(text, "_site_footer.html", "login.html")
    _require(text, "class=\"login-page", "login.html")
    _require(text, "bioinfo-degree", "login.html")
    _require(text, "config.get('COURSE_ONLY_SLUG') == 'degree'", "login.html")
    _validate_asset_version(text, "login.html")
    _forbid(text, "{{ config.COURSE_NAME }}", "login.html")
    _parse_jinja(text, "login.html")


def patch_css_text(text: str) -> Tuple[str, str]:
    if CSS_MARKER in text:
        validate_css_text(text)
        return text, "already patched"
    _refuse_previous_version(text, "app.css", markers=CSS_MARKERS_PREVIOUS)
    if ".site-footer" in text or "[data-collapse-body][hidden]" in text:
        raise PatchError("app.css appears partially patched; review before retrying")
    block = _read_text(PATCH_DIR / "branding.css").strip("\n")
    text = text.rstrip("\n") + "\n\n" + block + "\n"
    validate_css_text(text)
    return text, "patched"


def validate_css_text(text: str) -> None:
    _require(text, CSS_MARKER, "app.css")
    _require(text, ".bioinfo-degree .main-content", "app.css")
    _require(text, ".bioinfo-degree.login-page", "app.css")
    _require(text, "> :is(.page, .detail-shell) { width: 100%; }", "app.css")
    _require(text, ".site-footer-brand", "app.css")
    _require(text, ".site-footer-inner", "app.css")
    _require(text, ".site-footer-org--college .site-footer-logo-frame", "app.css")
    _require(text, ".panel-heading-actions", "app.css")
    _require(text, ".panel-toggle:focus-visible", "app.css")
    _require(text, "data-collapse-body][hidden]", "app.css")
    _require(text, "@media (max-width: 580px)", "app.css")
    _require(text, "padding: 8px 38px 10px;", "app.css")
    _require(text, "width: 34px; height: 34px;", "app.css")
    _require(text, "padding: 6px 12px 8px;", "app.css")
    _require(text, "width: 30px; height: 30px;", "app.css")
    _forbid(text, "width: 64px; height: 64px;", "app.css")
    _forbid(text, "width: 56px; height: 56px;", "app.css")
    for marker, _tag in CSS_MARKERS_PREVIOUS:
        _forbid(text, marker, "app.css")
    _forbid(text, "transform: rotate(180deg)", "app.css")


def patch_js_text(text: str) -> Tuple[str, str]:
    if JS_MARKER in text:
        validate_js_text(text)
        return text, "already patched"
    _refuse_previous_version(text, "app.js", markers=JS_MARKERS_PREVIOUS)
    anchor = "  function escapeHtml(value) {"
    if "data-site-logo" in text or "data-collapse-toggle" in text:
        raise PatchError("app.js appears partially patched; review before retrying")
    if text.count(anchor) != 1:
        raise PatchError("app.js: expected exactly one escapeHtml anchor")
    block = _read_text(PATCH_DIR / "branding.js").strip("\n")
    text = text.replace(anchor, block + "\n\n" + anchor, 1)
    validate_js_text(text)
    return text, "patched"


def validate_js_text(text: str) -> None:
    _require(text, JS_MARKER, "app.js")
    _require(text, "data-collapse-toggle", "app.js")
    _require(text, "data-site-logo", "app.js")
    _require(text, "data-toggle-label", "app.js")
    _require(text, "dataset.collapseText", "app.js")
    _require(text, "localStorage", "app.js")
    anchor = "  function escapeHtml(value) {"
    _require(text, anchor, "app.js")
    for marker, _tag in JS_MARKERS_PREVIOUS:
        _forbid(text, marker, "app.js")
    if text.find(JS_MARKER) > text.find(anchor):
        raise PatchError("app.js: branding block was inserted after escapeHtml")


def validate_partial_text(text: str, name: str) -> None:
    _parse_jinja(text, name)
    _require(text, "bioinformatics branding v4", name)
    if name == "_bio_branding.html":
        for marker in ("macro course_name", "macro course_subtitle", "macro instance_course_name"):
            _require(text, marker, name)
        _require(text, "COURSE_ONLY_SLUG", name)
    elif name == "_site_footer.html":
        for marker in (
            "site-footer",
            "site-footer-brand",
            "branding/bua-logo.png",
            "branding/college-logo.png",
            "生物信息中心",
            "mailto:sen.wang@bua.edu.cn",
            "植物科学技术学院",
        ):
            _require(text, marker, name)
    else:
        raise PatchError(f"unknown partial: {name}")


def png_size(path: Path) -> Tuple[int, int]:
    data = path.read_bytes()
    if len(data) < 24 or not data.startswith(PNG_SIGNATURE) or data[12:16] != b"IHDR":
        raise PatchError(f"not a PNG with an IHDR chunk: {path}")
    width, height = struct.unpack(">II", data[16:24])
    return width, height


def _atomic_write_bytes(path: Path, data: bytes, mode: int) -> None:
    fd, temporary = tempfile.mkstemp(prefix=path.name + ".", suffix=".tmp", dir=str(path.parent))
    temp_path = Path(temporary)
    try:
        with os.fdopen(fd, "wb") as handle:
            handle.write(data)
            handle.flush()
            os.fsync(handle.fileno())
        os.chmod(temp_path, mode)
        os.replace(temp_path, path)
    except Exception:
        try:
            temp_path.unlink()
        except OSError:
            pass
        raise


def _backup(path: Path, stamp: str) -> Path:
    backup = path.with_name(path.name + BACKUP_INFIX + stamp)
    shutil.copy2(path, backup)
    return backup


def _print_diff(path: Path, before: str, after: str) -> None:
    diff = difflib.unified_diff(
        before.splitlines(keepends=True),
        after.splitlines(keepends=True),
        fromfile=str(path),
        tofile=str(path) + " (patched)",
    )
    print("".join(diff), end="")


def _build_outputs(app_dir: Path) -> Dict[str, str]:
    outputs: Dict[str, str] = {}
    for relative, _kind in TEXT_TARGETS:
        path = app_dir / relative
        if not path.is_file():
            raise PatchError(f"required file is missing: {path}")
        before = _read_text(path)
        if relative == "templates/base.html":
            after, status = patch_base_text(before)
        elif relative == "templates/home.html":
            after, status = patch_home_text(before)
        elif relative == "templates/auth_base.html":
            after, status = patch_auth_base_text(before)
        elif relative == "templates/login.html":
            after, status = patch_login_text(before)
        elif relative == "static/app.css":
            after, status = patch_css_text(before)
        elif relative == "static/app.js":
            after, status = patch_js_text(before)
        else:  # pragma: no cover
            raise PatchError(f"unhandled target: {relative}")
        print(f"{relative}: {status} sha256={_sha256_text(before)}")
        outputs[relative] = after
    return outputs


def _validate_all(app_dir: Path, outputs: Dict[str, str]) -> None:
    validate_base_text(outputs["templates/base.html"])
    validate_home_text(outputs["templates/home.html"])
    validate_auth_base_text(outputs["templates/auth_base.html"])
    validate_login_text(outputs["templates/login.html"])
    validate_css_text(outputs["static/app.css"])
    validate_js_text(outputs["static/app.js"])


def _install_partials(app_dir: Path, apply: bool, stamp: str) -> Tuple[Dict[Path, Path], List[Path]]:
    backups: Dict[Path, Path] = {}
    created: List[Path] = []
    target_dir = app_dir / "templates"
    for name in PARTIALS:
        source = PATCH_DIR / "templates" / name
        if not source.is_file():
            raise PatchError(f"patch partial is missing: {source}")
        content = _read_text(source)
        validate_partial_text(content, name)
        target = target_dir / name
        if target.exists() and _read_text(target) == content:
            print(f"partial unchanged: {target}")
            continue
        print(f"partial {'write' if apply else 'would write'}: {target}")
        if apply:
            target_dir.mkdir(parents=True, exist_ok=True)
            if target.exists():
                backups[target] = _backup(target, stamp)
            else:
                created.append(target)
            _atomic_write_bytes(target, content.encode("utf-8"), 0o640)
    return backups, created


def _install_assets(app_dir: Path, apply: bool, stamp: str) -> Tuple[Dict[Path, Path], List[Path]]:
    backups: Dict[Path, Path] = {}
    created: List[Path] = []
    target_dir = app_dir / "static" / "branding"
    for name, expected in ASSETS.items():
        source = PATCH_DIR / "assets" / name
        if not source.is_file():
            raise PatchError(f"fixed asset is missing: {source}")
        width, height = png_size(source)
        if (width, height) != expected:
            raise PatchError(
                f"{name}: expected {expected[0]}x{expected[1]}, got {width}x{height}"
            )
        target = target_dir / name
        data = source.read_bytes()
        if target.exists() and target.read_bytes() == data:
            print(f"asset unchanged: {target}")
            continue
        print(f"asset {'write' if apply else 'would write'}: {target}")
        if apply:
            target_dir.mkdir(parents=True, exist_ok=True)
            if target.exists():
                backups[target] = _backup(target, stamp)
            else:
                created.append(target)
            _atomic_write_bytes(target, data, 0o644)
    return backups, created


def _revert(app_dir: Path, stamp: str) -> int:
    targets = [app_dir / rel for rel, _ in TEXT_TARGETS]
    targets += [app_dir / "templates" / name for name in PARTIALS]
    targets += [app_dir / "static" / "branding" / name for name in ASSETS]
    restored = 0
    for path in targets:
        if stamp:
            backup = path.with_name(path.name + BACKUP_INFIX + stamp)
            candidates = [backup] if backup.exists() else []
        else:
            candidates = sorted(
                path.parent.glob(path.name + BACKUP_INFIX + "*"),
                key=lambda item: item.stat().st_mtime,
            )
        if not candidates:
            continue
        shutil.copy2(candidates[-1], path)
        print(f"restored: {path} <- {candidates[-1]}")
        restored += 1
    if not restored:
        print("error: no matching backups found")
        return 2
    print(f"revert complete: {restored} file(s)")
    return 0


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--app-dir", required=True, type=Path, help="staging/production app root")
    parser.add_argument("--apply", action="store_true", help="write changes (default dry-run)")
    parser.add_argument("--check", action="store_true", help="validate only, print no diff")
    parser.add_argument("--revert", action="store_true", help="restore timestamped backups")
    parser.add_argument("--backup-stamp", default="", help="with --revert, restore this exact stamp")
    parser.add_argument(
        "--expect-sha256",
        action="append",
        default=[],
        metavar="RELATIVE_PATH=SHA256",
        help="optional input hash lock; repeatable",
    )
    args = parser.parse_args(argv)
    if args.apply and args.check:
        print("error: --apply and --check are mutually exclusive")
        return 2
    if args.revert and (args.apply or args.check):
        print("error: --revert cannot be combined with --apply/--check")
        return 2
    app_dir = args.app_dir.resolve()
    if not app_dir.is_dir():
        print(f"error: app directory not found: {app_dir}")
        return 2

    if args.revert:
        return _revert(app_dir, args.backup_stamp)

    for spec in args.expect_sha256:
        if "=" not in spec:
            print(f"error: bad --expect-sha256 value: {spec}")
            return 2
        relative, expected = spec.split("=", 1)
        path = app_dir / relative
        if not path.is_file():
            print(f"error: hash-locked file is missing: {path}")
            return 2
        actual = hashlib.sha256(path.read_bytes()).hexdigest()
        if actual.lower() != expected.strip().lower():
            print(f"error: sha256 mismatch for {relative}: {actual}")
            return 2

    try:
        outputs = _build_outputs(app_dir)
        _validate_all(app_dir, outputs)
        # Validate source partials/assets before printing a dry-run success.
        for name in PARTIALS:
            validate_partial_text(_read_text(PATCH_DIR / "templates" / name), name)
        for name, expected in ASSETS.items():
            if png_size(PATCH_DIR / "assets" / name) != expected:
                raise PatchError(f"fixed asset size mismatch: {name}")
    except PatchError as exc:
        print(f"error: {exc}")
        return 2

    if args.check:
        print("check: patched templates/CSS/JS are valid; no files written")
        return 0

    for relative, _ in TEXT_TARGETS:
        before = _read_text(app_dir / relative)
        after = outputs[relative]
        if before != after:
            _print_diff(app_dir / relative, before, after)
    _install_partials(app_dir, False, "")
    _install_assets(app_dir, False, "")

    if not args.apply:
        print("dry-run: no files written")
        return 0

    stamp = time.strftime("%Y%m%d%H%M%S")
    backups: Dict[Path, Path] = {}
    created: List[Path] = []
    try:
        for relative, _ in TEXT_TARGETS:
            path = app_dir / relative
            before = _read_text(path)
            after = outputs[relative]
            if before == after:
                continue
            backups[path] = _backup(path, stamp)
            _atomic_write_bytes(path, after.encode("utf-8"), path.stat().st_mode & 0o777)
        partial_backups, partial_created = _install_partials(app_dir, True, stamp)
        asset_backups, asset_created = _install_assets(app_dir, True, stamp)
        backups.update(partial_backups)
        backups.update(asset_backups)
        created.extend(partial_created)
        created.extend(asset_created)

        # Re-read and re-verify what is actually on disk.
        verify: Dict[str, str] = {}
        for relative, _ in TEXT_TARGETS:
            verify[relative] = _read_text(app_dir / relative)
        _validate_all(app_dir, verify)
        for name in PARTIALS:
            validate_partial_text(_read_text(app_dir / "templates" / name), name)
        for name, expected in ASSETS.items():
            if png_size(app_dir / "static" / "branding" / name) != expected:
                raise PatchError(f"installed asset size mismatch: {name}")
        print(f"verified: templates/CSS/JS, {len(PARTIALS)} partials, {len(ASSETS)} PNG assets")
        print(f"backup stamp: {stamp}")
        return 0
    except Exception as exc:
        print(f"error after write: {exc}; restoring backups")
        for path, backup in backups.items():
            try:
                shutil.copy2(backup, path)
                print(f"restored: {path}")
            except Exception as restore_exc:  # pragma: no cover - last-resort reporting
                print(f"RESTORE FAILED: {path}: {restore_exc}")
        for path in created:
            try:
                path.unlink()
                print(f"removed newly created: {path}")
            except OSError:
                pass
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
