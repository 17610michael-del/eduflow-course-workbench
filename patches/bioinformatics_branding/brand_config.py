"""Apply only the main EduFlow site's course display names."""
import argparse
import hashlib
from pathlib import Path
import os
import stat
import tempfile

SITE_SHA = "11b9a56793b63f6ebac545dff6b9e03d4b99cc9783e1e9766ba361f10563ef42"
ANCHOR = '    if COURSE_ONLY_SLUG not in {"", "degree", "bioinformatics", "bio_undergrad"}:\n'
LABELS = '''    # Display branding only: the course slug, memberships and routes stay fixed.
    if COURSE_ONLY_SLUG == "degree":
        COURSE_NAME = "生物信息学"
        COURSE_SUBTITLE = "生物信息中心"
'''


def transform(old):
    if old.count(ANCHOR) != 1:
        raise ValueError("Course slug anchor not unique")
    if LABELS + ANCHOR in old:
        return old
    if LABELS.strip() in old or old.count('    COURSE_NAME =') != 1:
        raise ValueError("Unexpected existing branding configuration")
    new = old.replace(ANCHOR, LABELS + ANCHOR, 1)
    compile(new, "config.py", "exec")
    return new


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("config", type=Path)
    p.add_argument("--expect-sha256", default=SITE_SHA)
    p.add_argument("--apply", action="store_true")
    args = p.parse_args()
    cfg = args.config
    info = cfg.lstat()
    if not stat.S_ISREG(info.st_mode) or info.st_uid != os.geteuid():
        raise SystemExit("Expected owned regular config.py")
    original = cfg.read_bytes()
    text = original.decode("utf-8")
    output = transform(text)
    if output == text:
        print("BRAND_CONFIG_ALREADY_APPLIED")
        return
    if hashlib.sha256(original).hexdigest() != args.expect_sha256:
        raise SystemExit("Unverified config.py input; collect current file evidence first")
    if not args.apply:
        print("BRAND_CONFIG_PRECHECK_OK")
        return
    fd, tmp = tempfile.mkstemp(prefix=".eduflow-brand-", dir=cfg.parent)
    try:
        with os.fdopen(fd, "wb") as f:
            os.fchmod(f.fileno(), stat.S_IMODE(info.st_mode))
            f.write(output.encode("utf-8"))
            f.flush()
            os.fsync(f.fileno())
        if cfg.read_bytes() != original:
            raise ValueError("config.py changed during preflight")
        os.replace(tmp, cfg)
    finally:
        Path(tmp).unlink(missing_ok=True)
    print("BRAND_CONFIG_APPLIED")


if __name__ == "__main__":
    main()
