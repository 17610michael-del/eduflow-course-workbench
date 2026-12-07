from __future__ import annotations

import unittest
from pathlib import Path

PATCH_DIR = Path(__file__).resolve().parents[1]


class StaticContractTests(unittest.TestCase):
    def test_css_contract(self):
        css = (PATCH_DIR / "branding.css").read_text(encoding="utf-8")
        for marker in (
            "/* --- bioinformatics branding v4 --- */",
            "width: 34px; height: 34px;",
            "width: 30px; height: 30px;",
            "padding: 8px 38px 10px;",
            "padding: 6px 12px 8px;",
            ".site-footer",
            ".site-footer-brand",
            ".site-footer-org--college .site-footer-logo-frame",
            ".bioinfo-degree .main-content",
            ".bioinfo-degree.login-page",
            "> :is(.page, .detail-shell) { width: 100%; }",
            ".panel-heading-actions",
            ".panel-toggle",
            ".panel-toggle:focus-visible",
            "height: 22px",
            "font-size: 11px",
            "[data-collapse-body][hidden]",
            "@media (max-width: 580px)",
        ):
            self.assertIn(marker, css)
        self.assertIn("background: #14532d", css)
        self.assertNotIn("transform: rotate(180deg)", css)

    def test_js_contract(self):
        js = (PATCH_DIR / "branding.js").read_text(encoding="utf-8")
        for marker in (
            "// --- bioinformatics branding v4 ---",
            "data-collapse-toggle",
            "data-site-logo",
            "data-toggle-label",
            "dataset.collapseText",
            "dataset.expandText",
            "localStorage",
            "home-attention",
            "#attention",
        ):
            self.assertIn(marker, js)

    def test_footer_has_no_remote_image(self):
        footer = (PATCH_DIR / "templates" / "_site_footer.html").read_text(encoding="utf-8")
        self.assertNotIn("http://", footer)
        self.assertNotIn("https://", footer)
        self.assertIn("bua-logo.png", footer)
        self.assertIn("college-logo.png", footer)


if __name__ == "__main__":
    unittest.main()
