from __future__ import annotations

import contextlib
import io
import sys
import tempfile
import unittest
from pathlib import Path

TESTS_DIR = Path(__file__).resolve().parent
PATCH_DIR = TESTS_DIR.parent
try:
    from . import fixtures
except ImportError:  # supports `python -m unittest discover -s tests -t .`
    sys.path.insert(0, str(TESTS_DIR))
    import fixtures

sys.path.insert(0, str(PATCH_DIR))

import apply_bioinformatics_branding as patcher  # noqa: E402


class PatcherTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory(prefix="bioinfo-branding-test-")
        self.root = Path(self.temporary.name)
        fixtures.make_app(self.root)
        self.originals = {
            path.relative_to(self.root).as_posix(): path.read_text(encoding="utf-8")
            for path in self.root.rglob("*")
            if path.is_file()
        }

    def tearDown(self):
        self.temporary.cleanup()

    def _run(self, *extra: str) -> int:
        output = io.StringIO()
        with contextlib.redirect_stdout(output):
            return patcher.main(["--app-dir", str(self.root), *extra])

    def test_apply_is_complete_and_idempotent(self):
        self.assertEqual(self._run("--apply"), 0)
        base = (self.root / "templates" / "base.html").read_text(encoding="utf-8")
        home = (self.root / "templates" / "home.html").read_text(encoding="utf-8")
        auth = (self.root / "templates" / "auth_base.html").read_text(encoding="utf-8")
        login = (self.root / "templates" / "login.html").read_text(encoding="utf-8")
        css = (self.root / "static" / "app.css").read_text(encoding="utf-8")
        js = (self.root / "static" / "app.js").read_text(encoding="utf-8")

        self.assertIn("_bio_branding.html", base)
        self.assertIn("{{ course_name(course) }}", base)
        self.assertIn("{{ course_name(current_course) }}", base)
        self.assertIn("{{ course_subtitle(current_course) }}", base)
        self.assertIn("_site_footer.html", base)
        self.assertIn('data-collapse-toggle="home-attention"', home)
        self.assertIn('data-collapse-toggle="home-updates"', home)
        self.assertIn('id="home-attention-body"', home)
        self.assertIn('id="home-updates-body"', home)
        self.assertIn("instance_course_name()", auth)
        self.assertIn("instance_course_name()", login)
        self.assertIn("_site_footer.html", auth)
        self.assertIn("_site_footer.html", login)
        for name, text in (("base", base), ("auth", auth), ("login", login)):
            self.assertEqual(text.count("?v=eduflow-branding-4"), 2, name)
            self.assertNotIn("?v=eduflow-branding-3", text, name)
            self.assertNotIn("?v=eduflow-branding-2", text, name)
            self.assertIn("bioinfo-degree", text, name)
            self.assertIn("config.get('COURSE_ONLY_SLUG') == 'degree'", text, name)
        self.assertIn('class="panel-heading-actions"', home)
        self.assertIn("panel-heading--branding", home)
        self.assertEqual(home.count("data-toggle-label"), 2)
        self.assertEqual(home.count(">隐藏</span>"), 2)
        self.assertNotIn("⌃", home)
        self.assertIn("height: 22px", css)
        self.assertIn(".panel-toggle:focus-visible", css)
        self.assertNotIn("transform: rotate(180deg)", css)
        self.assertIn(patcher.CSS_MARKER, css)
        self.assertIn(patcher.JS_MARKER, js)
        self.assertTrue((self.root / "templates" / "_bio_branding.html").is_file())
        self.assertTrue((self.root / "templates" / "_site_footer.html").is_file())
        self.assertEqual(
            (self.root / "static" / "branding" / "bua-logo.png").read_bytes(),
            (PATCH_DIR / "assets" / "bua-logo.png").read_bytes(),
        )
        self.assertEqual(
            (self.root / "static" / "branding" / "college-logo.png").read_bytes(),
            (PATCH_DIR / "assets" / "college-logo.png").read_bytes(),
        )

        before_second = {
            path.relative_to(self.root).as_posix(): path.read_text(encoding="utf-8", errors="replace")
            for path in self.root.rglob("*")
            if path.is_file() and path.suffix in {".html", ".css", ".js"}
        }
        self.assertEqual(self._run("--apply"), 0)
        after_second = {
            path.relative_to(self.root).as_posix(): path.read_text(encoding="utf-8", errors="replace")
            for path in self.root.rglob("*")
            if path.is_file() and path.suffix in {".html", ".css", ".js"}
        }
        self.assertEqual(before_second, after_second)
        self.assertEqual(self._run("--check"), 0)

    def test_v2_shell_is_refused(self):
        self.assertEqual(self._run("--apply"), 0)
        base = (self.root / "templates" / "base.html").read_text(encoding="utf-8")
        v2 = base.replace("?v=eduflow-branding-4", "?v=eduflow-branding-2")
        with self.assertRaisesRegex(patcher.PatchError, "v2"):
            patcher.patch_base_text(v2)

    def test_v3_shell_is_refused(self):
        base, _ = patcher.patch_base_text(fixtures.BASE)
        with self.assertRaises(patcher.PatchError):
            patcher.patch_base_text(base.replace("?v=eduflow-branding-4", "?v=eduflow-branding-3"))

    def test_v2_home_toggle_is_refused(self):
        home = (self.root / "templates" / "home.html").read_text(encoding="utf-8")
        patched, _status = patcher.patch_home_text(home)
        v2 = patched.replace(patcher.ATTENTION_BUTTON, patcher.ATTENTION_BUTTON_V2)
        v2 = v2.replace(patcher.UPDATES_BUTTON, patcher.UPDATES_BUTTON_V2)
        with self.assertRaisesRegex(patcher.PatchError, "v2"):
            patcher.patch_home_text(v2)

    def test_v2_css_is_refused_without_rewriting(self):
        text = (
            fixtures.CSS
            + "\n\n/* --- bioinformatics branding v2 --- */\n"
            + ".sentinel { color: red; }\n"
        )
        with self.assertRaisesRegex(patcher.PatchError, "v2"):
            patcher.patch_css_text(text)

    def test_v2_js_is_refused_without_rewriting(self):
        block = (
            "  // --- bioinformatics branding v2 ---\n"
            "  (() => { const keep = true; })();\n\n"
        )
        text = fixtures.JS.replace(
            "  function escapeHtml(value) {",
            block + "  function escapeHtml(value) {",
            1,
        )
        with self.assertRaisesRegex(patcher.PatchError, "v2"):
            patcher.patch_js_text(text)

    def test_v2_app_is_refused_before_any_write(self):
        self.assertEqual(self._run("--apply"), 0)
        home = self.root / "templates" / "home.html"
        text = home.read_text(encoding="utf-8")
        text = text.replace(patcher.ATTENTION_BUTTON, patcher.ATTENTION_BUTTON_V2)
        home.write_text(text, encoding="utf-8")
        before = {
            path.relative_to(self.root).as_posix(): path.read_text(encoding="utf-8", errors="replace")
            for path in self.root.rglob("*")
            if path.is_file() and path.suffix in {".html", ".css", ".js"}
        }
        self.assertEqual(self._run("--apply"), 2)
        after = {
            path.relative_to(self.root).as_posix(): path.read_text(encoding="utf-8", errors="replace")
            for path in self.root.rglob("*")
            if path.is_file() and path.suffix in {".html", ".css", ".js"}
        }
        self.assertEqual(before, after)

    def test_revert_restores_originals(self):
        self.assertEqual(self._run("--apply"), 0)
        backups = sorted((self.root / "templates").glob("base.html.bioinfo-branding.bak.*"))
        self.assertTrue(backups)
        stamp = backups[-1].name.rsplit(patcher.BACKUP_INFIX, 1)[1]
        self.assertEqual(self._run("--revert", "--backup-stamp", stamp), 0)
        for relative, original in self.originals.items():
            if relative in {"templates/base.html", "templates/home.html",
                            "templates/auth_base.html", "templates/login.html",
                            "static/app.css", "static/app.js"}:
                self.assertEqual(
                    (self.root / relative).read_text(encoding="utf-8"),
                    original,
                    relative,
                )

    def test_four_space_updates_heading_is_accepted(self):
        home = self.root / "templates" / "home.html"
        text = home.read_text(encoding="utf-8")
        text = text.replace(
            '      <div class="panel-heading"><div><h2>Follow the latest updates</h2></div>',
            '    <div class="panel-heading"><div><h2>Follow the latest updates</h2></div>',
            1,
        )
        patched, status = patcher.patch_home_text(text)
        self.assertEqual(status, "patched")
        self.assertIn(
            '    <div class="panel-heading'
            '{% if config.get(\'COURSE_ONLY_SLUG\') == \'degree\' %} '
            'panel-heading--branding{% endif %}">'
            '<div><h2>Follow the latest updates</h2></div>',
            patched,
        )
        self.assertIn(
            '{% if config.get(\'COURSE_ONLY_SLUG\') == \'degree\' %}'
            '<div class="panel-heading-actions"><span class="muted">最近 8 条动态</span>',
            patched,
        )

    def test_home_toggle_order_and_other_site_markup(self):
        home = (self.root / "templates" / "home.html").read_text(encoding="utf-8")
        patched, status = patcher.patch_home_text(home)
        self.assertEqual(status, "patched")
        self.assertLess(
            patched.index("查看全部 →"),
            patched.index('data-collapse-toggle="home-attention"'),
        )
        self.assertLess(
            patched.index("最近 8 条动态"),
            patched.index('data-collapse-toggle="home-updates"'),
        )
        self.assertIn(
            '{% else %}<a href="{{ url_for(\'assignments_page\') }}">查看全部 →</a>{% endif %}',
            patched,
        )
        self.assertIn(
            '{% else %}<span class="muted">最近 8 条动态</span>{% endif %}',
            patched,
        )

    def test_missing_anchor_is_refused(self):
        home = self.root / "templates" / "home.html"
        home.write_text(
            home.read_text(encoding="utf-8").replace(
                "Items that need your attention", "Items that need review"
            ),
            encoding="utf-8",
        )
        with self.assertRaises(patcher.PatchError):
            patcher.patch_home_text(home.read_text(encoding="utf-8"))

    def test_asset_size_contract(self):
        self.assertEqual(patcher.png_size(PATCH_DIR / "assets" / "bua-logo.png"), (358, 358))
        self.assertEqual(patcher.png_size(PATCH_DIR / "assets" / "college-logo.png"), (93, 89))

    def test_footer_paths_are_exact(self):
        footer = (PATCH_DIR / "templates" / "_site_footer.html").read_text(encoding="utf-8")
        self.assertIn("branding/bua-logo.png", footer)
        self.assertIn("branding/college-logo.png", footer)
        self.assertIn("mailto:sen.wang@bua.edu.cn", footer)
        self.assertIn("生物信息中心", footer)
        self.assertIn("植物科学技术学院", footer)
        self.assertNotIn("http://", footer)
        self.assertNotIn("https://", footer)


if __name__ == "__main__":
    unittest.main()
