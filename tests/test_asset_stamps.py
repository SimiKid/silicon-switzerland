"""Every page must point to the current version of its style sheets and scripts. If this fails,
run: uv run python -m src.export_web"""
import hashlib
import re
from pathlib import Path

from src.export_web import ASSET_REF

SITE = Path("web")


def test_pages_point_to_the_current_styles_and_scripts():
    pages = sorted(SITE.glob("*.html")) + sorted(SITE.glob("*/*.html"))
    assert len(pages) >= 5
    for page in pages:
        refs = list(ASSET_REF.finditer(page.read_text()))
        assert refs, f"{page} loads no style sheet or script"
        for m in refs:
            full = m.group(0)
            target = (page.parent / m["path"]).resolve()
            want = hashlib.sha256(target.read_bytes()).hexdigest()[:10]
            assert full.endswith(f'?v={want}"'), f"{page}: {m['path']} is stamped with an old version"
