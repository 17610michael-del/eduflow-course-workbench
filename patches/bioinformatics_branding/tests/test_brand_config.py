from __future__ import annotations

import sys
import unittest
from pathlib import Path

PATCH_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PATCH_DIR))

import brand_config  # noqa: E402


OLD = """import os


class Config:
    COURSE_NAME = os.environ.get("COURSE_NAME", "课程工作台")
    COURSE_SUBTITLE = os.environ.get("COURSE_SUBTITLE", "193 内网服务器")
    COURSE_BADGE = os.environ.get("COURSE_BADGE", "CS")
    COURSE_ONLY_SLUG = os.environ.get("COURSE_ONLY_SLUG", "").strip()
    if COURSE_ONLY_SLUG not in {"", "degree", "bioinformatics", "bio_undergrad"}:
        raise RuntimeError("COURSE_ONLY_SLUG must be degree, bioinformatics or bio_undergrad")
    SECRET_KEY = os.environ.get("SECRET_KEY")
"""


class BrandConfigTests(unittest.TestCase):
    def test_degree_gets_display_labels(self):
        new = brand_config.transform(OLD)
        self.assertIn('if COURSE_ONLY_SLUG == "degree":', new)
        self.assertIn('COURSE_NAME = "生物信息学"', new)
        self.assertIn('COURSE_SUBTITLE = "生物信息中心"', new)
        compile(new, "config.py", "exec")

    def test_transform_is_idempotent(self):
        once = brand_config.transform(OLD)
        twice = brand_config.transform(once)
        self.assertEqual(once, twice)

    def test_unexpected_shape_is_refused(self):
        with self.assertRaises(ValueError):
            brand_config.transform(OLD.replace("COURSE_ONLY_SLUG", "SOMETHING_ELSE"))

    def test_other_slugs_are_not_mentioned_in_new_block(self):
        new = brand_config.transform(OLD)
        start = new.index('if COURSE_ONLY_SLUG == "degree":')
        end = new.index("    if COURSE_ONLY_SLUG not in", start)
        block = new[start:end]
        self.assertEqual(new.count('if COURSE_ONLY_SLUG == "degree":'), 1)
        self.assertNotIn("bioinformatics", block)
        self.assertNotIn("bio_undergrad", block)


if __name__ == "__main__":
    unittest.main()
