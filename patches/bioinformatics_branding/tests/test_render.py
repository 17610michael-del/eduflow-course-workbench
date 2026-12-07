from __future__ import annotations

import unittest
from pathlib import Path
from types import SimpleNamespace

try:
    from jinja2 import Environment, FileSystemLoader
except ImportError:  # pragma: no cover
    Environment = None

PATCH_DIR = Path(__file__).resolve().parents[1]


class TemplateRenderTests(unittest.TestCase):
    def setUp(self):
        if Environment is None:
            self.skipTest("jinja2 is not installed")
        self.env = Environment(loader=FileSystemLoader(str(PATCH_DIR / "templates")))

    def _module(self, config):
        return self.env.get_template("_bio_branding.html").make_module({"config": config})

    def test_degree_display_alias(self):
        module = self._module({"COURSE_ONLY_SLUG": "degree", "COURSE_NAME": "学位+"})
        course = SimpleNamespace(
            slug="degree", name="学位+", subtitle="193 内网服务器"
        )
        self.assertEqual(module.course_name(course), "生物信息学")
        self.assertEqual(module.course_subtitle(course), "生物信息中心")
        self.assertEqual(module.instance_course_name(), "生物信息学")

    def test_other_course_values_are_untouched(self):
        module = self._module({"COURSE_ONLY_SLUG": "degree", "COURSE_NAME": "学位+"})
        course = SimpleNamespace(slug="bioinformatics", name="生信（研）", subtitle="")
        self.assertEqual(module.course_name(course), "生信（研）")
        self.assertEqual(module.course_subtitle(course), "")

    def test_non_degree_instance_is_untouched(self):
        module = self._module(
            {"COURSE_ONLY_SLUG": "bioinformatics", "COURSE_NAME": "生信（研）"}
        )
        course = SimpleNamespace(slug="degree", name="学位+", subtitle="193 内网服务器")
        self.assertEqual(module.course_name(course), "学位+")
        self.assertEqual(module.course_subtitle(course), "193 内网服务器")
        self.assertEqual(module.instance_course_name(), "生信（研）")

    def test_already_renamed_values_are_idempotent(self):
        module = self._module(
            {"COURSE_ONLY_SLUG": "degree", "COURSE_NAME": "生物信息学"}
        )
        course = SimpleNamespace(
            slug="degree", name="生物信息学", subtitle="生物信息中心"
        )
        self.assertEqual(module.course_name(course), "生物信息学")
        self.assertEqual(module.course_subtitle(course), "生物信息中心")
        self.assertEqual(module.instance_course_name(), "生物信息学")

    def test_footer_contains_local_assets_and_contact(self):
        def url_for(endpoint, **values):
            return f"/{endpoint}/{values.get('filename', '')}"

        self.env.globals["url_for"] = url_for
        html = self.env.get_template("_site_footer.html").render(
            config={"COURSE_ONLY_SLUG": "degree"}
        )
        self.assertIn("branding/bua-logo.png", html)
        self.assertIn("branding/college-logo.png", html)
        self.assertIn("site-footer-brand", html)
        self.assertIn("mailto:sen.wang@bua.edu.cn", html)
        self.assertIn("生物信息中心", html)
        self.assertIn("北京农学院", html)
        self.assertIn("植物科学技术学院", html)
        self.assertIn("data-logo-fallback", html)
        self.assertNotIn("http://", html)
        self.assertNotIn("https://", html)


if __name__ == "__main__":
    unittest.main()
