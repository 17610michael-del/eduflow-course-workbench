"""Minimal app fixture that carries the exact production anchors.

The real production files are larger; these fixtures only need the fragments
the patcher replaces, plus enough surrounding Jinja for parse validation.
"""

from __future__ import annotations

from pathlib import Path

BASE = """<!doctype html>
<html lang="zh-CN">
<head><title>x</title>
  <link rel="stylesheet" href="{{ url_for('static', filename='app.css') }}">
  <script defer src="{{ url_for('static', filename='app.js') }}"></script>
</head>
<body>
  <div class="top-actions">
      {% if available_courses|length > 1 %}
      <form class="course-switcher" action="{{ url_for('switch_course') }}" method="post">
        {% for course in available_courses %}<option value="{{ course.slug }}" {% if course.id == current_course.id %}selected{% endif %}>{{ course.name }}</option>{% endfor %}
      </form>
      {% endif %}
  </div>
  <aside class="sidebar">
    <div class="sidebar-bottom">
      <div><strong>{{ current_course.name }}</strong><small>{{ current_course.subtitle }}{% if current_course.term %} · {{ current_course.term }}{% endif %}</small></div>
    </div>
  </aside>
  <main class="main-content">
    {% block content %}{% endblock %}
  </main>
</body>
</html>
"""

HOME = """{% extends "base.html" %}
{% block content %}
<div class="page page-home">
  <div class="dashboard-grid">
    <section class="panel" id="attention">
      <div class="panel-heading"><div><span class="pulse-dot"></span><h2>Items that need your attention</h2></div><a href="{{ url_for('assignments_page') }}">查看全部 →</a></div>
      <div class="attention-list">
        {% for item in attention %}<a class="attention-item">{{ item }}</a>{% else %}<div class="empty-state">empty</div>{% endfor %}
      </div>
    </section>
    <aside class="panel quick-panel"><div class="panel-heading"><div><h2>Quick access</h2></div></div></aside>
  </div>
  <section class="panel updates-panel">
    <div class="panel-heading"><div><h2>Follow the latest updates</h2></div><span class="muted">最近 8 条动态</span></div>
    <div class="timeline">
      {% for item in activities %}<a class="timeline-item">{{ item }}</a>{% else %}<div class="empty-state">empty</div>{% endfor %}
    </div>
  </section>
</div>
{% endblock %}
"""

AUTH_BASE = """<!doctype html>
<html lang="zh-CN">
<head>
  <meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
  <title>{% block auth_page_title %}账号验证{% endblock %} · {{ config.COURSE_NAME }} · EduFlow</title>
  <link rel="stylesheet" href="{{ url_for('static', filename='app.css') }}">
  <script defer src="{{ url_for('static', filename='app.js') }}"></script>
</head>
<body class="login-page">
  <main class="login-shell">
    <section class="login-card"><div class="login-card-inner auth-card">{% block auth_content %}{% endblock %}</div></section>
  </main>
</body>
</html>
"""

LOGIN = """<!doctype html>
<html lang="zh-CN">
<head>
  <meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
  <title>登录 · {{ config.COURSE_NAME }} · EduFlow</title>
  <link rel="stylesheet" href="{{ url_for('static', filename='app.css') }}">
  <script defer src="{{ url_for('static', filename='app.js') }}"></script>
</head>
<body class="login-page">
  <main class="login-shell">
    <section class="login-card"><div class="login-card-inner"><span class="login-icon">↪</span><h2>登录{{ config.COURSE_NAME }}</h2></div></section>
  </main>
</body>
</html>
"""

CSS = """:root { --border: #dedbe3; --muted: #66616f; --purple: #6b4fbb; }
"""

JS = """(() => {
  const $ = (selector, root = document) => root.querySelector(selector);
  const $$ = (selector, root = document) => [...root.querySelectorAll(selector)];

  function escapeHtml(value) {
    return String(value);
  }
})();
"""


def make_app(root: Path) -> None:
    templates = root / "templates"
    static = root / "static"
    templates.mkdir(parents=True)
    static.mkdir(parents=True)
    (templates / "base.html").write_bytes(BASE.encode("utf-8"))
    (templates / "home.html").write_bytes(HOME.encode("utf-8"))
    (templates / "auth_base.html").write_bytes(AUTH_BASE.encode("utf-8"))
    (templates / "login.html").write_bytes(LOGIN.encode("utf-8"))
    (static / "app.css").write_bytes(CSS.encode("utf-8"))
    (static / "app.js").write_bytes(JS.encode("utf-8"))
